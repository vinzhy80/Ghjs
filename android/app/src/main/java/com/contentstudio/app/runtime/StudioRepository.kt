package com.contentstudio.app.runtime

import kotlinx.coroutines.CoroutineScope
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.SupervisorJob
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.launch
import kotlinx.coroutines.withContext
import org.json.JSONObject

/** Model terverifikasi untuk pemilih model (tidak ada hardcode model BYOK). */
data class VerifiedModel(
    val provider: String,
    val id: String,
    val label: String,
)

data class ModelsState(
    val activeProvider: String = "auto",
    val activeModel: String = "smart-auto",
    val effort: String = "medium",
    val autoFallback: Boolean = true,
    val verified: List<VerifiedModel> = emptyList(),
    val configuredProviders: Set<String> = emptySet(),
    val providers: List<HubProviderInfo> = emptyList(),
    val loading: Boolean = false,
    val error: String? = null,
) {
    val activeLabel: String
        get() = when {
            activeProvider == "auto" -> "Auto"
            activeProvider == "antigravity" -> "Antigravity"
            else -> verified.firstOrNull { it.provider == activeProvider && it.id == activeModel }?.label
                ?: activeModel.ifBlank { activeProvider }
        }
}

data class RuntimeStatus(
    val serverRunning: Boolean = false,
    val bridgeReady: Boolean = false,
    val port: Int = LinuxRuntimeManager.BRIDGE_PORT,
    val activeWorkspace: String = "",
    val lastError: String? = null,
)

/**
 * SSOT data studio. Setiap mutasi memperbarui StateFlow lebih dulu (optimistic),
 * lalu menyegarkan ulang dari server agar UI tidak pernah menampilkan data zombie.
 */
object StudioRepository {

    private val scope = CoroutineScope(SupervisorJob() + Dispatchers.IO)

    private val _workspaces = MutableStateFlow<List<WorkspaceSummary>>(emptyList())
    val workspaces: StateFlow<List<WorkspaceSummary>> = _workspaces.asStateFlow()
    private val _workspaceError = MutableStateFlow<String?>(null)
    val workspaceError: StateFlow<String?> = _workspaceError.asStateFlow()

    private val _galleryTree = MutableStateFlow(GalleryTreeResult())
    val galleryTree: StateFlow<GalleryTreeResult> = _galleryTree.asStateFlow()
    private val _galleryError = MutableStateFlow<String?>(null)
    val galleryError: StateFlow<String?> = _galleryError.asStateFlow()

    private val _modelsState = MutableStateFlow(ModelsState())
    val modelsState: StateFlow<ModelsState> = _modelsState.asStateFlow()

    private val _runtimeStatus = MutableStateFlow(RuntimeStatus())
    val runtimeStatus: StateFlow<RuntimeStatus> = _runtimeStatus.asStateFlow()

    private var bootstrapped = false

    // ── Refresh ──────────────────────────────────────────────────────────────

    suspend fun refreshWorkspaces(): List<WorkspaceSummary> = withContext(Dispatchers.IO) {
        try {
            val parsed = parseWorkspaces(StudioApiClient.getBlocking("/workspaces"))
            _workspaces.value = parsed
            _workspaceError.value = null
            if (_runtimeStatus.value.activeWorkspace.isBlank() && parsed.isNotEmpty()) {
                LinuxRuntimeManager.setActiveWorkspace(parsed.first().name)
            }
            parsed
        } catch (err: Exception) {
            _workspaceError.value = err.message ?: "Workspace tidak dapat dimuat dari runtime"
            throw err
        }
    }

    suspend fun refreshGallery(): GalleryTreeResult = withContext(Dispatchers.IO) {
        val tree = LinuxRuntimeManager.fetchGalleryTree()
        _galleryTree.value = tree
        _galleryError.value = tree.error
        tree
    }

    suspend fun refreshRuntime(): RuntimeStatus = withContext(Dispatchers.IO) {
        val health = try {
            LinuxRuntimeManager.refreshHealth()
        } catch (_: Exception) {
            null
        }
        // refreshHealth juga memperbarui StateFlow server; baca status sesudah probe.
        val running = LinuxRuntimeManager.isServerRunning.value
        val bridgeReady = health?.optString("status") == "ok"
        val lastError = when {
            !running -> "Runtime server tidak berjalan"
            health == null -> "Health check bridge gagal"
            !bridgeReady -> health.optString("error").ifBlank { "Bridge merespons dengan status tidak sehat" }
            else -> null
        }
        val status = RuntimeStatus(
            serverRunning = running,
            bridgeReady = bridgeReady,
            port = LinuxRuntimeManager.BRIDGE_PORT,
            activeWorkspace = LinuxRuntimeManager.activeWorkspace.value,
            lastError = lastError,
        )
        _runtimeStatus.value = status
        status
    }

    suspend fun refreshModels(): ModelsState = withContext(Dispatchers.IO) {
        _modelsState.value = _modelsState.value.copy(loading = true, error = null)
        val snapshot = try {
            LinuxRuntimeManager.getHubSettings()
        } catch (_: Exception) {
            null
        }
        val next = if (snapshot == null) {
            _modelsState.value.copy(loading = false, error = "Pengaturan model tidak dapat dimuat")
        } else {
            val verified = mutableListOf<VerifiedModel>()
            snapshot.providers.forEach { provider ->
                if (!provider.isReady) return@forEach
                if (provider.id !in ALLOWED_PROVIDERS) return@forEach
                provider.models.forEach { m ->
                    verified.add(
                        VerifiedModel(
                            provider = provider.id,
                            id = m.id,
                            label = m.label.ifBlank { m.id },
                        ),
                    )
                }
            }
            _modelsState.value.copy(
                activeProvider = snapshot.activeProvider.ifBlank { "auto" },
                activeModel = snapshot.activeModel.ifBlank { "smart-auto" },
                effort = snapshot.effort.ifBlank { "medium" },
                autoFallback = snapshot.autoFallback,
                verified = verified.distinctBy { it.provider to it.id },
                configuredProviders = snapshot.configured.filterValues { it }.keys,
                providers = snapshot.providers.filter { it.id in ALLOWED_PROVIDERS || it.id == "antigravity" },
                loading = false,
                error = null,
            )
        }
        _modelsState.value = next
        next
    }

    /** Muat semua data sekali saat aplikasi pertama tampil. */
    fun bootstrap() {
        if (bootstrapped) return
        bootstrapped = true
        scope.launch {
            runCatching { refreshRuntime() }
            runCatching { refreshWorkspaces() }
            runCatching { refreshModels() }
        }
    }

    fun refreshAll() {
        scope.launch {
            runCatching { refreshRuntime() }
            runCatching { refreshWorkspaces() }
            runCatching { refreshGallery() }
            runCatching { refreshModels() }
        }
    }

    // ── Mutasi ───────────────────────────────────────────────────────────────

    /** Hapus proyek secara fisik (anti-zombie) lalu segarkan SSOT. */
    fun deleteWorkspace(name: String): JSONObject {
        val res = StudioApiClient.deleteBlocking("/workspaces/$name")
        if (res.isOk) {
            val remaining = _workspaces.value.filterNot { it.name == name }
            _workspaces.value = remaining
            _galleryTree.value = GalleryTreeResult(
                projects = _galleryTree.value.projects.filterNot { it.projectName == name },
                general = _galleryTree.value.general,
            )
            if (LinuxRuntimeManager.activeWorkspace.value == name) {
                LinuxRuntimeManager.setActiveWorkspace(remaining.firstOrNull()?.name.orEmpty())
            }
            scope.launch { refreshWorkspaces() }
            scope.launch { refreshGallery() }
        }
        return res.body
    }

    fun createWorkspace(name: String, channelId: String? = null): JSONObject {
        val payload = JSONObject().apply {
            put("name", name)
            if (!channelId.isNullOrBlank()) put("channel_id", channelId)
        }
        val res = StudioApiClient.postBlocking("/workspaces", payload)
        if (res.isOk) {
            LinuxRuntimeManager.setActiveWorkspace(name)
            scope.launch { refreshWorkspaces() }
        }
        return res.body
    }

    suspend fun deleteMedia(paths: List<String>): Boolean = withContext(Dispatchers.IO) {
        if (paths.isEmpty()) return@withContext false
        val arr = org.json.JSONArray()
        paths.forEach { arr.put(it) }
        val res = StudioApiClient.postBlocking("/api/media/delete", JSONObject().put("paths", arr))
        val ok = res.isOk && res.body.optBoolean("ok", false) &&
            (res.body.optJSONArray("failed")?.length() ?: 0) == 0
        if (ok) {
            _galleryTree.value = stripDeleted(_galleryTree.value, paths.toSet())
            scope.launch { refreshGallery() }
        }
        ok
    }

    suspend fun setActiveModel(provider: String, model: String, effort: String? = null): JSONObject =
        withContext(Dispatchers.IO) {
            val cleanProvider = provider.trim().lowercase().ifBlank { "auto" }
            val cleanModel = if (cleanProvider == "auto") "smart-auto" else model.trim()
            val payload = JSONObject().apply {
                put("active_provider", cleanProvider)
                put("active_model", cleanModel)
                put("reasoning_effort", effort ?: _modelsState.value.effort)
                put("auto_fallback", _modelsState.value.autoFallback)
            }
            val res = StudioApiClient.postBlocking("/api/settings/providers", payload)
            // Jangan tampilkan pilihan model sebagai aktif sebelum backend mengonfirmasi.
            // Respons gagal harus mempertahankan state yang sebelumnya valid.
            if (!res.isOk) {
                return@withContext res.body
            }
            _modelsState.value = _modelsState.value.copy(
                activeProvider = cleanProvider,
                activeModel = cleanModel,
                effort = effort ?: _modelsState.value.effort,
                error = null,
            )
            ChatController.setHubSelection(cleanProvider, cleanModel, effort ?: _modelsState.value.effort)
            scope.launch { refreshModels() }
            res.body
        }

    /** Tes koneksi nyata provider CLI/OAuth lalu segarkan katalog status. */
    suspend fun testProviderConnection(provider: String): JSONObject = withContext(Dispatchers.IO) {
        val res = LinuxRuntimeManager.getProviderStatus(provider, force = true)
        scope.launch { refreshModels() }
        res
    }

    /** Mulai sesi login CLI/OAuth headless untuk provider (mis. Antigravity). */
    suspend fun loginProvider(provider: String): JSONObject = withContext(Dispatchers.IO) {
        val res = LinuxRuntimeManager.loginProvider(provider)
        scope.launch { refreshModels() }
        res
    }

    /** Status sesi login CLI yang sedang berjalan. */
    suspend fun getProviderLoginStatus(provider: String): JSONObject = withContext(Dispatchers.IO) {
        LinuxRuntimeManager.getProviderLoginStatus(provider)
    }

    /** Kirim kode otorisasi ke sesi login CLI yang tetap hidup. */
    suspend fun submitProviderLoginCode(provider: String, code: String): JSONObject =
        withContext(Dispatchers.IO) {
            val res = LinuxRuntimeManager.submitProviderLoginCode(provider, code)
            if (res.optBoolean("ok", false) || res.optString("state") == "success") {
                scope.launch { refreshModels() }
            }
            res
        }

    suspend fun testAndSaveProvider(
        provider: String,
        apiKey: String,
        baseUrl: String = "",
        modelId: String = "",
    ): JSONObject = withContext(Dispatchers.IO) {
        val payload = JSONObject().apply {
            put("provider", provider.trim().lowercase())
            put("api_key", apiKey.trim())
            if (baseUrl.isNotBlank()) put("base_url", baseUrl.trim())
            if (modelId.isNotBlank()) put("model_id", modelId.trim())
        }
        val test = StudioApiClient.postBlocking("/api/settings/providers/test", payload, 40_000)
        val ok = test.isOk && test.body.optBoolean("ok", false)
        if (ok) {
            scope.launch { refreshModels() }
            test.body
        } else {
            JSONObject().apply {
                put("ok", false)
                put("error", test.body.optString("error", "Verifikasi gagal"))
            }
        }
    }

    // ── Parsing defensif ─────────────────────────────────────────────────────

    private fun parseWorkspaces(res: StudioApiResponse): List<WorkspaceSummary> {
        val arr = res.optJSONArray("workspaces")
            ?: throw IllegalStateException("Respons API workspace tidak memiliki daftar workspaces yang valid")
        val list = mutableListOf<WorkspaceSummary>()
        for (i in 0 until arr.length()) {
            val obj = arr.optJSONObject(i)
                ?: throw IllegalStateException("Entri workspace ke-${i + 1} bukan objek JSON yang valid")
            val name = obj.optString("name", "")
            if (name.isBlank()) throw IllegalStateException("Entri workspace ke-${i + 1} tidak memiliki nama")
            val proj = obj.optJSONObject("project")
            list.add(
                WorkspaceSummary(
                    name = name,
                    path = obj.optString("path", ""),
                    filesCount = obj.optInt("files_count", 0),
                    updatedAt = obj.optLong("updated_at", 0L),
                    channelId = proj?.optString("channel_id", "").orEmpty(),
                    aspectRatio = proj?.optString("aspect_ratio", "9:16") ?: "9:16",
                    stage = proj?.optString("stage", "script") ?: "script",
                    error = obj.optString("project_error").takeIf { it.isNotBlank() },
                ),
            )
        }
        return list
    }

    private fun stripDeleted(tree: GalleryTreeResult, removed: Set<String>): GalleryTreeResult {
        fun keep(item: GalleryFileItem) = item.path !in removed && item.fullPath !in removed
        fun prune(folder: GalleryProjectFolder): GalleryProjectFolder {
            val fin = folder.finished.filter(::keep)
            val raw = folder.raw.filter(::keep)
            return folder.copy(
                finished = fin,
                raw = raw,
                finishedCount = fin.size,
                rawCount = raw.size,
            )
        }
        return GalleryTreeResult(
            projects = tree.projects.map(::prune),
            general = tree.general.copy(items = tree.general.items.filter(::keep)),
        )
    }

    val ALLOWED_PROVIDERS: Set<String> =
        setOf("auto", "antigravity", "gemini", "groq", "cerebras", "openrouter", "custom")
}
