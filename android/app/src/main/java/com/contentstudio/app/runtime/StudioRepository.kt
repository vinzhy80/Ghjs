package com.contentstudio.app.runtime

import kotlinx.coroutines.CancellationException
import kotlinx.coroutines.CoroutineScope
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.SupervisorJob
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.launch
import kotlinx.coroutines.sync.Mutex
import kotlinx.coroutines.sync.withLock
import kotlinx.coroutines.withContext
import org.json.JSONObject

/**
 * Do not convert coroutine cancellation into an ordinary refresh failure.
 */
internal fun rethrowCancellationIfNeeded(
    error: Exception,
    onCancellation: () -> Unit,
) {
    if (error is CancellationException) {
        onCancellation()
        throw error
    }
}

/** Model terverifikasi untuk pemilih model (tidak ada hardcode model BYOK). */
data class VerifiedModel(
    val provider: String,
    val id: String,
    val label: String,
    val free: Boolean = false,
)

internal fun findVerifiedFreeModel(providerId: String, models: List<VerifiedModel>): VerifiedModel? {
    val requestedProvider = providerId.trim().lowercase()
    if (requestedProvider.isBlank()) return null
    return models.firstOrNull { it.provider == requestedProvider && it.free }
}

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

data class GalleryRefreshState(
    val loading: Boolean = false,
    val error: String? = null,
    val hasLoaded: Boolean = false,
    val lastSuccessAt: Long = 0L,
)

data class WorkspaceRefreshState(
    val loading: Boolean = false,
    val error: String? = null,
    val hasLoaded: Boolean = false,
    val lastSuccessAt: Long = 0L,
)

/**
 * SSOT data studio. Setiap mutasi memperbarui StateFlow lebih dulu (optimistic),
 * lalu menyegarkan ulang dari server agar UI tidak pernah menampilkan data zombie.
 */
object StudioRepository {

    private val scope = CoroutineScope(SupervisorJob() + Dispatchers.IO)

    private val _workspaces = MutableStateFlow<List<WorkspaceSummary>>(emptyList())
    val workspaces: StateFlow<List<WorkspaceSummary>> = _workspaces.asStateFlow()

    private val _workspaceRefreshState = MutableStateFlow(WorkspaceRefreshState())
    val workspaceRefreshState: StateFlow<WorkspaceRefreshState> = _workspaceRefreshState.asStateFlow()

    private val workspaceRefreshMutex = Mutex()

    private val _galleryTree = MutableStateFlow(GalleryTreeResult())
    val galleryTree: StateFlow<GalleryTreeResult> = _galleryTree.asStateFlow()

    private val _galleryRefreshState = MutableStateFlow(GalleryRefreshState())
    val galleryRefreshState: StateFlow<GalleryRefreshState> = _galleryRefreshState.asStateFlow()

    private val _modelsState = MutableStateFlow(ModelsState())
    val modelsState: StateFlow<ModelsState> = _modelsState.asStateFlow()

    private val _runtimeStatus = MutableStateFlow(RuntimeStatus())
    val runtimeStatus: StateFlow<RuntimeStatus> = _runtimeStatus.asStateFlow()

    private var bootstrapped = false

    // ── Refresh ──────────────────────────────────────────────────────────────

    suspend fun refreshWorkspaces(): List<WorkspaceSummary> = withContext(Dispatchers.IO) {
        workspaceRefreshMutex.withLock {
            _workspaceRefreshState.value = _workspaceRefreshState.value.copy(
                loading = true,
                error = null,
            )
            try {
                val parsed = WorkspaceResponseContract.parse(
                    StudioApiClient.getBlocking("/workspaces"),
                )
                _workspaces.value = parsed
                if (_runtimeStatus.value.activeWorkspace.isBlank() && parsed.isNotEmpty()) {
                    LinuxRuntimeManager.setActiveWorkspace(parsed.first().name)
                }
                _workspaceRefreshState.value = WorkspaceRefreshState(
                    loading = false,
                    hasLoaded = true,
                    lastSuccessAt = System.currentTimeMillis(),
                )
                parsed
            } catch (error: Exception) {
                rethrowCancellationIfNeeded(error) {
                    _workspaceRefreshState.value = _workspaceRefreshState.value.copy(loading = false)
                }
                // Keep the last successful list. An HTTP/network/schema failure
                // must never be presented as a valid empty workspace collection.
                _workspaceRefreshState.value = _workspaceRefreshState.value.copy(
                    loading = false,
                    error = error.message ?: "Daftar workspace tidak dapat diperbarui",
                )
                _workspaces.value
            }
        }
    }

    suspend fun refreshGallery(): GalleryTreeResult = withContext(Dispatchers.IO) {
        _galleryRefreshState.value = _galleryRefreshState.value.copy(loading = true, error = null)
        try {
            val tree = LinuxRuntimeManager.fetchGalleryTree()
            _galleryTree.value = tree
            _galleryRefreshState.value = GalleryRefreshState(
                loading = false,
                hasLoaded = true,
                lastSuccessAt = System.currentTimeMillis(),
            )
            tree
        } catch (error: Exception) {
            rethrowCancellationIfNeeded(error) {
                _galleryRefreshState.value = _galleryRefreshState.value.copy(loading = false)
            }
            // Keep the last known-good snapshot. An outage must never look like
            // a successful empty Gallery and must not erase previously shown media.
            _galleryRefreshState.value = _galleryRefreshState.value.copy(
                loading = false,
                error = error.message ?: "Gallery tidak dapat diperbarui",
            )
            _galleryTree.value
        }
    }

    suspend fun refreshRuntime(): RuntimeStatus = withContext(Dispatchers.IO) {
        val running = LinuxRuntimeManager.isServerRunning.value
        val health = try {
            LinuxRuntimeManager.refreshHealth()
        } catch (_: Exception) {
            null
        }
        val bridgeReady = health?.optString("status") == "ok"
        val status = RuntimeStatus(
            serverRunning = running && bridgeReady,
            bridgeReady = bridgeReady,
            port = LinuxRuntimeManager.BRIDGE_PORT,
            activeWorkspace = LinuxRuntimeManager.activeWorkspace.value,
            lastError = if (bridgeReady) null else health?.optString("error")
                ?.takeIf { it.isNotBlank() } ?: if (running) "Bridge belum merespons health check yang valid" else "Engine lokal belum berjalan",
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
                            free = m.free,
                        ),
                    )
                }
            }
            _modelsState.value.copy(
                activeProvider = snapshot.activeProvider.ifBlank { "auto" }.let {
                    if (it == "antigravity" || it !in ALLOWED_PROVIDERS) "auto" else it
                },
                activeModel = snapshot.activeModel.ifBlank { "smart-auto" },
                effort = snapshot.effort.ifBlank { "medium" },
                autoFallback = snapshot.autoFallback,
                verified = verified.distinctBy { it.provider to it.id },
                configuredProviders = snapshot.configured.filterValues { it }.keys,
                providers = snapshot.providers.filter { it.id in ALLOWED_PROVIDERS },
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
            refreshRuntime()
            refreshWorkspaces()
            refreshModels()
        }
    }

    fun refreshAll() {
        scope.launch {
            refreshRuntime()
            refreshWorkspaces()
            refreshGallery()
            refreshModels()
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
        if (!res.isOk) return res.body

        val createdName = try {
            WorkspaceCreationContract.parse(
                WorkspaceCreationPayload(
                    successful = true,
                    httpStatus = res.status,
                    workspaceName = res.body.optJSONObject("workspace")?.optString("name"),
                    error = res.error,
                ),
            )
        } catch (error: Exception) {
            return JSONObject().apply {
                put("status", "error")
                put("error", error.message ?: "Bridge tidak mengembalikan nama workspace yang valid")
            }
        }

        // The Bridge canonicalizes names (for example, spaces become underscores).
        // Keep the active-workspace pointer aligned with the actual directory it created.
        LinuxRuntimeManager.setActiveWorkspace(createdName)
        scope.launch { refreshWorkspaces() }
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
            val requestedProvider = provider.trim().lowercase().ifBlank { "auto" }
            val cleanProvider = if (requestedProvider in ALLOWED_PROVIDERS) requestedProvider else "auto"
            val cleanModel = if (cleanProvider == "auto") "smart-auto" else model.trim()
            val payload = JSONObject().apply {
                put("active_provider", cleanProvider)
                put("active_model", cleanModel)
                put("reasoning_effort", effort ?: _modelsState.value.effort)
                put("auto_fallback", _modelsState.value.autoFallback)
            }
            val res = StudioApiClient.postBlocking("/api/settings/providers", payload)
            if (res.isOk) {
                _modelsState.value = _modelsState.value.copy(
                    activeProvider = cleanProvider,
                    activeModel = cleanModel,
                    effort = effort ?: _modelsState.value.effort,
                )
                ChatController.setHubSelection(cleanProvider, cleanModel, effort ?: _modelsState.value.effort)
            }
            scope.launch { refreshModels() }
            res.body
        }

    /** Tes koneksi nyata provider API lalu segarkan katalog status. */
    suspend fun testProviderConnection(provider: String): JSONObject = withContext(Dispatchers.IO) {
        val res = LinuxRuntimeManager.getProviderStatus(provider, force = true)
        scope.launch { refreshModels() }
        res
    }

    /** Login provider API tidak menggunakan sesi CLI headless. */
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
        setOf("auto", "gemini", "groq", "cerebras", "openrouter", "custom")
}
