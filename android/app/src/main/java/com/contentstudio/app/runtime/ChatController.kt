package com.contentstudio.app.runtime

import com.contentstudio.app.ui.components.ThinkingEntry
import kotlinx.coroutines.CompletableDeferred
import kotlinx.coroutines.CoroutineScope
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.Job
import kotlinx.coroutines.SupervisorJob
import kotlinx.coroutines.flow.MutableSharedFlow
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.SharedFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asSharedFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.launch
import java.util.concurrent.ConcurrentHashMap

object ChatController {

    /**
     * State chat INDEPENDEN per sesi/tab. Sesi yang sedang menjawab TIDAK
     * dibatalkan saat pengguna pindah tab atau mengirim prompt baru; hasilnya
     * tetap disimpan pada sessionId miliknya masing-masing.
     */
    data class SessionChatState(
        val messages: List<ChatMessageItem> = emptyList(),
        val isStreaming: Boolean = false,
        val liveStatus: String = "",
        val thinkingStartTimeMs: Long? = null,
        val thinkingSteps: List<String> = emptyList(),
        val thinkingEntries: List<ThinkingEntry> = emptyList(),
        val error: String? = null,
    )

    private val scope = CoroutineScope(SupervisorJob() + Dispatchers.IO)
    private val sendLock = Any()
    private val creationLock = Any()
    // Prevent a slow session fetch from overriding a newer user selection.
    private var sessionLoadGeneration = 0L

    private val sessionStates = ConcurrentHashMap<String, SessionChatState>()
    private val sessionJobs = ConcurrentHashMap<String, Job>()
    private val sessionConnections = ConcurrentHashMap<String, java.net.HttpURLConnection>()
    private val sessionFailedPrompts = ConcurrentHashMap<String, String>()
    private val sessionFailedAttachments = ConcurrentHashMap<String, List<String>>()

    private var creationDeferred: CompletableDeferred<String>? = null
    private var forceNewSessionOnNextSend = false
    private var isInitialized = false
    private val initialHubSnapshotGate = InitialHubSnapshotGate()

    /**
     * Sanitasi defensif terakhir sebelum teks agent disimpan/ditampilkan:
     * buang baris [SUGGESTIONS] / [ACTION_PLAN] beserta pecahan JSON yang bocor
     * akibat marker terpotong di tengah chunk jaringan.
     */
    private fun sanitizeAgentText(raw: String): String {
        if (raw.isBlank()) return raw
        var text = raw
        for (marker in listOf("[SUGGESTIONS]", "[ACTION_PLAN]")) {
            text = text.split('\n')
                .filterNot { it.trim().startsWith(marker) }
                .joinToString("\n")
        }
        val remnant = Regex("^[^\"\\[\\]{}]{0,80}\"[^\"\\n]*\"(\\s*,\\s*\"[^\"\\n]*\")*\\s*\\]\\s*$")
        text = text.split('\n')
            .filterNot { remnant.matches(it.trim()) }
            .joinToString("\n")
        return text.trim()
    }

    // ── Proyeksi sesi aktif untuk UI (API publik tetap sama) ────────────────

    private val _messages = MutableStateFlow<List<ChatMessageItem>>(emptyList())
    val messages: StateFlow<List<ChatMessageItem>> = _messages.asStateFlow()

    private val _isStreaming = MutableStateFlow(false)
    val isStreaming: StateFlow<Boolean> = _isStreaming.asStateFlow()

    private val _activeSessionId = MutableStateFlow("")
    val activeSessionId: StateFlow<String> = _activeSessionId.asStateFlow()

    private val _runningSessionIds = MutableStateFlow<Set<String>>(emptySet())
    /** Sesi yang masih memproses di latar belakang (untuk indikator strip tab). */
    val runningSessionIds: StateFlow<Set<String>> = _runningSessionIds.asStateFlow()

    private val _sessions = MutableStateFlow<List<ChatSessionSummary>>(emptyList())
    val sessions: StateFlow<List<ChatSessionSummary>> = _sessions.asStateFlow()

    private val _errorMessage = MutableStateFlow<String?>(null)
    val errorMessage: StateFlow<String?> = _errorMessage.asStateFlow()

    private val _lastError = MutableStateFlow<String?>(null)
    val lastError: StateFlow<String?> = _lastError.asStateFlow()

    private val _liveStatus = MutableStateFlow("")
    val liveStatus: StateFlow<String> = _liveStatus.asStateFlow()

    private val _thinkingStartTimeMs = MutableStateFlow<Long?>(null)
    val thinkingStartTimeMs: StateFlow<Long?> = _thinkingStartTimeMs.asStateFlow()

    private val _thinkingSteps = MutableStateFlow<List<String>>(emptyList())
    val thinkingSteps: StateFlow<List<String>> = _thinkingSteps.asStateFlow()

    private val _thinkingEntries = MutableStateFlow<List<ThinkingEntry>>(emptyList())
    val thinkingEntries: StateFlow<List<ThinkingEntry>> = _thinkingEntries.asStateFlow()

    private val _chatMode = MutableStateFlow("director")
    val chatMode: StateFlow<String> = _chatMode.asStateFlow()

    private val _hubProvider = MutableStateFlow("auto")
    val hubProvider: StateFlow<String> = _hubProvider.asStateFlow()

    private val _hubModel = MutableStateFlow("smart-auto")
    val hubModel: StateFlow<String> = _hubModel.asStateFlow()

    private val _hubEffort = MutableStateFlow("medium")
    val hubEffort: StateFlow<String> = _hubEffort.asStateFlow()

    private val _hubQuotaStatus = MutableStateFlow("ok")
    val hubQuotaStatus: StateFlow<String> = _hubQuotaStatus.asStateFlow()

    private val _uiSyncEvents = MutableSharedFlow<Pair<String, String>>(extraBufferCapacity = 16)
    val uiSyncEvents: SharedFlow<Pair<String, String>> = _uiSyncEvents.asSharedFlow()

    private val _draftText = MutableStateFlow("")
    val draftText: StateFlow<String> = _draftText.asStateFlow()

    private val _pendingAttachments = MutableStateFlow<List<String>>(emptyList())
    val pendingAttachments: StateFlow<List<String>> = _pendingAttachments.asStateFlow()

    private val _draftPrompt = MutableStateFlow("")
    val draftPrompt: StateFlow<String> = _draftPrompt.asStateFlow()

    private val _mediaConfig = MutableStateFlow<StockMediaConfig?>(null)
    val mediaConfig: StateFlow<StockMediaConfig?> = _mediaConfig.asStateFlow()

    private val _projectMemories = MutableStateFlow<List<MemoryEntry>>(emptyList())
    val projectMemories: StateFlow<List<MemoryEntry>> = _projectMemories.asStateFlow()

    private val _globalMemories = MutableStateFlow<List<MemoryEntry>>(emptyList())
    val globalMemories: StateFlow<List<MemoryEntry>> = _globalMemories.asStateFlow()

    // ── Helper state per sesi ───────────────────────────────────────────────

    private fun newLocalSessionKey(): String =
        "local_${System.currentTimeMillis()}_${(100..999).random()}"

    private fun isLocalSessionKey(key: String): Boolean = key.startsWith("local_")

    private fun stateFor(key: String): SessionChatState =
        sessionStates[key] ?: SessionChatState()

    private fun isSessionRunning(key: String): Boolean =
        sessionJobs[key]?.isActive == true || stateFor(key).isStreaming

    private fun publishToActiveFlow(key: String) {
        if (_activeSessionId.value != key) return
        val st = stateFor(key)
        _messages.value = st.messages
        _isStreaming.value = st.isStreaming
        _liveStatus.value = st.liveStatus
        _thinkingStartTimeMs.value = st.thinkingStartTimeMs
        _thinkingSteps.value = st.thinkingSteps
        _thinkingEntries.value = st.thinkingEntries
        _errorMessage.value = st.error
        if (st.error != null) _lastError.value = st.error
    }

    private fun updateSession(key: String, transform: (SessionChatState) -> SessionChatState) {
        synchronized(sessionStates) {
            sessionStates[key] = transform(stateFor(key))
        }
        publishToActiveFlow(key)
    }

    private fun activateSession(key: String) {
        if (_activeSessionId.value == key) {
            publishToActiveFlow(key)
            return
        }
        _activeSessionId.value = key
        publishToActiveFlow(key)
    }

    private fun migrateSessionState(from: String, to: String) {
        if (from == to) return
        synchronized(sessionStates) {
            val moved = sessionStates.remove(from) ?: SessionChatState()
            sessionStates[to] = moved
        }
        sessionJobs.remove(from)?.let { job -> if (job.isActive) sessionJobs[to] = job }
        sessionConnections.remove(from)?.let { conn -> sessionConnections[to] = conn }
        sessionFailedPrompts.remove(from)?.let { prompt -> sessionFailedPrompts[to] = prompt }
        sessionFailedAttachments.remove(from)?.let { attachments -> sessionFailedAttachments[to] = attachments }
        if (_activeSessionId.value == from) _activeSessionId.value = to
        publishToActiveFlow(to)
        updateRunningSessions()
    }

    private fun updateRunningSessions() {
        _runningSessionIds.value = sessionJobs.entries
            .filter { it.value.isActive }
            .map { it.key }
            .toSet()
    }

    private fun removeSessionLocals(key: String) {
        sessionJobs.remove(key)?.cancel()
        sessionConnections.remove(key)?.let { conn ->
            try { conn.disconnect() } catch (_: Exception) {}
        }
        sessionStates.remove(key)
        sessionFailedPrompts.remove(key)
        sessionFailedAttachments.remove(key)
        updateRunningSessions()
    }

    private suspend fun resolveServerSessionId(workspace: String): String {
        val pending = synchronized(creationLock) { creationDeferred }
        if (pending != null) {
            val id = pending.await()
            if (id.isNotBlank()) return id
        }
        return try {
            val res = LinuxRuntimeManager.createSession("Sesi Baru", workspace)
            if (res.optString("status") == "ok") {
                res.optJSONObject("session")?.optString("id", "") ?: ""
            } else ""
        } catch (_: Exception) {
            ""
        }
    }

    // ── Hub settings ───────────────────────────────────────────────────────

    fun setHubQuotaStatus(status: String) {
        _hubQuotaStatus.value = status.ifBlank { "ok" }
    }

    private fun applyHubSnapshotValues(provider: String, model: String, effort: String) {
        val requestedProvider = provider.ifBlank { "auto" }.lowercase()
        _hubProvider.value = if (requestedProvider == "antigravity") "auto" else requestedProvider
        _hubModel.value = model.ifBlank { "smart-auto" }
        _hubEffort.value = effort.ifBlank { "medium" }
    }

    fun setHubSelection(provider: String, model: String = "smart-auto", effort: String = "medium") {
        initialHubSnapshotGate.recordSelection()
        applyHubSnapshotValues(provider, model, effort)
        _hubEffort.value = effort.ifBlank { "medium" }.lowercase()
    }

    fun setHubEffort(effort: String) {
        initialHubSnapshotGate.recordSelection()
        _hubEffort.value = effort.ifBlank { "medium" }.lowercase()
    }

    fun applyHubSnapshot(provider: String, model: String, effort: String) {
        initialHubSnapshotGate.recordSelection()
        applyHubSnapshotValues(provider, model, effort)
    }

    fun setChatMode(mode: String) {
        val clean = mode.trim().lowercase()
        if (clean in listOf("director", "scriptwriter", "researcher", "fast")) {
            _chatMode.value = clean
        }
    }

    // ── Draft, lampiran, memori ────────────────────────────────────────────

    fun updateDraft(text: String) {
        _draftText.value = text
    }

    fun addAttachment(pathOrName: String) {
        val clean = pathOrName.trim()
        if (clean.isEmpty()) return
        if (!_pendingAttachments.value.contains(clean)) {
            _pendingAttachments.value = _pendingAttachments.value + clean
        }
    }

    fun removeAttachment(pathOrName: String) {
        _pendingAttachments.value = _pendingAttachments.value.filter { it != pathOrName }
    }

    fun clearAttachments() {
        _pendingAttachments.value = emptyList()
    }

    fun refreshMemories(projectName: String?) {
        scope.launch {
            val (pList, gList) = LinuxRuntimeManager.getMemories(projectName)
            _projectMemories.value = pList
            _globalMemories.value = gList
        }
    }

    fun addMemory(projectName: String?, note: String, category: String = "decision") {
        scope.launch {
            val ok = LinuxRuntimeManager.addMemory(projectName, note, category)
            if (ok) refreshMemories(projectName)
        }
    }

    fun deleteMemory(projectName: String?, id: String) {
        scope.launch {
            val ok = LinuxRuntimeManager.deleteMemory(projectName, id)
            if (ok) refreshMemories(projectName)
        }
    }

    fun refreshMediaConfig() {
        scope.launch {
            _mediaConfig.value = LinuxRuntimeManager.getMediaConfig()
        }
    }

    fun setDraftPrompt(prompt: String) {
        _draftPrompt.value = prompt
        _draftText.value = prompt
    }

    fun consumeDraftPrompt(): String {
        val current = _draftPrompt.value
        _draftPrompt.value = ""
        return current
    }

    // ── Aksi pada pesan sesi aktif ────────────────────────────────────────

    fun approveActionPlan(messageIndex: Int, projectName: String?) {
        val key = _activeSessionId.value
        val st = stateFor(key)
        if (messageIndex !in st.messages.indices) return
        val item = st.messages[messageIndex]
        val plan = item.actionPlan
        if (plan != null && plan.status == "pending") {
            updateSession(key) { s ->
                val list = s.messages.toMutableList()
                list[messageIndex] = item.copy(actionPlan = plan.copy(status = "approved"))
                s.copy(messages = list)
            }
            sendMessage(plan.approvePrompt, projectName.orEmpty())
        }
    }

    fun dismissActionPlan(messageIndex: Int) {
        val key = _activeSessionId.value
        val st = stateFor(key)
        if (messageIndex !in st.messages.indices) return
        val item = st.messages[messageIndex]
        val plan = item.actionPlan
        if (plan != null && plan.status == "pending") {
            updateSession(key) { s ->
                val list = s.messages.toMutableList()
                list[messageIndex] = item.copy(actionPlan = plan.copy(status = "dismissed"))
                s.copy(messages = list)
            }
        }
    }

    fun togglePinMessage(messageIndex: Int) {
        val key = _activeSessionId.value
        val st = stateFor(key)
        if (messageIndex in st.messages.indices) {
            updateSession(key) { s ->
                val list = s.messages.toMutableList()
                list[messageIndex] = list[messageIndex].copy(isPinned = !list[messageIndex].isPinned)
                s.copy(messages = list)
            }
        }
    }

    // ── Sesi & inisialisasi ───────────────────────────────────────────────

    fun ensureInitialized() {
        if (isInitialized) return
        isInitialized = true
        refreshSessions()
        // A slow initial settings request must not overwrite a newer provider/model
        // selected by the user (or by a settings refresh) while it was in flight.
        val initialHubRevision = initialHubSnapshotGate.capture()
        scope.launch {
            val snap = LinuxRuntimeManager.getHubSettings() ?: return@launch
            val applied = initialHubSnapshotGate.applyIfUnchanged(initialHubRevision) {
                applyHubSnapshotValues(snap.activeProvider, snap.activeModel, snap.effort)
            }
            if (!applied) return@launch
            val quota = if (snap.activeProvider == "auto") {
                snap.quota.values.firstOrNull { it.status == "exhausted" }
                    ?: snap.quota.values.firstOrNull { it.status == "warning" }
                    ?: snap.quota.values.firstOrNull()
            } else {
                snap.quota[snap.activeProvider]
            }
            setHubQuotaStatus(quota?.status ?: "ok")
        }
    }

    fun clearError() {
        val key = _activeSessionId.value
        updateSession(key) { it.copy(error = null) }
        _errorMessage.value = null
        _lastError.value = null
    }

    fun refreshSessions() {
        scope.launch {
            try {
                val res = LinuxRuntimeManager.listSessions()
                if (res.optString("status") == "ok") {
                    val arr = res.optJSONArray("sessions")
                    if (arr == null) {
                        reportSessionMutationError(
                            _activeSessionId.value,
                            "Respons server tidak berisi daftar sesi yang valid."
                        )
                        return@launch
                    }
                    val list = mutableListOf<ChatSessionSummary>()
                    run {
                        for (i in 0 until arr.length()) {
                            val item = arr.optJSONObject(i) ?: continue
                            val count = item.optInt("message_count", 0)
                            if (count > 0) {
                                list.add(
                                    ChatSessionSummary(
                                        id = item.optString("id", ""),
                                        title = item.optString("title", "Sesi Baru"),
                                        updatedAt = item.optLong("updated_at", 0L),
                                        messageCount = count,
                                    )
                                )
                            }
                        }
                    }
                    _sessions.value = list
                    val currentActive = _activeSessionId.value
                    if (currentActive.isBlank()) {
                        val activeFromRes = res.optString("active_session_id", "")
                        if (activeFromRes.isNotBlank()) {
                            loadSession(activeFromRes)
                        } else if (list.isNotEmpty()) {
                            loadSession(list.first().id)
                        }
                    }
                } else {
                    reportSessionMutationError(
                        _activeSessionId.value,
                        res.optString("error").ifBlank { "Gagal memuat daftar sesi dari server." }
                    )
                }
            } catch (e: Exception) {
                reportSessionMutationError(
                    _activeSessionId.value,
                    e.message ?: "Koneksi gagal saat memuat daftar sesi."
                )
            }
        }
    }

    /** Pindah tab/sesi: state sesi tujuan langsung ditampilkan tanpa menimpa proses lain. */
    fun loadSession(id: String) {
        if (id.isBlank()) return
        val requestGeneration = synchronized(sendLock) { ++sessionLoadGeneration }
        synchronized(sendLock) {
            if (requestGeneration != sessionLoadGeneration) return
            if (id == _activeSessionId.value && !isSessionRunning(id)) {
                // Tab yang sama: cukup tampilkan state yang sudah tersimpan.
                activateSession(id)
                return
            }
            if (isSessionRunning(id) || sessionStates.containsKey(id) && !isLocalSessionKey(id) && sessionStates[id]?.messages?.isNotEmpty() == true) {
                activateSession(id)
                return
            }
        }
        scope.launch {
            try {
                val res = LinuxRuntimeManager.getSession(id)
                if (res.optString("status") == "ok") {
                    if (synchronized(sendLock) { requestGeneration != sessionLoadGeneration }) return@launch
                    val sessionObj = res.optJSONObject("session")
                    if (sessionObj != null) {
                        val sid = sessionObj.optString("id", id)
                        val list = mutableListOf<ChatMessageItem>()
                        val msgsArr = sessionObj.optJSONArray("messages")
                        if (msgsArr != null) {
                            for (i in 0 until msgsArr.length()) {
                                val m = msgsArr.optJSONObject(i) ?: continue
                                val role = m.optString("role", "user")
                                val content = m.optString("content", "")
                                list.add(
                                    ChatMessageItem(
                                        id = "msg_${i}_${System.currentTimeMillis()}",
                                        isUser = role == "user",
                                        text = content,
                                        isStreaming = false,
                                    )
                                )
                            }
                        }
                        synchronized(sendLock) {
                            if (requestGeneration != sessionLoadGeneration) return@launch
                            synchronized(sessionStates) {
                                val existing = sessionStates[sid]
                                if (existing == null || !isSessionRunning(sid)) {
                                    sessionStates[sid] = (existing ?: SessionChatState()).copy(
                                        messages = list,
                                        error = null,
                                    )
                                }
                            }
                            activateSession(sid)
                        }
                    } else if (synchronized(sendLock) { requestGeneration == sessionLoadGeneration }) {
                        reportSessionMutationError(id, "Server tidak mengirim data sesi yang valid.")
                    }
                } else if (synchronized(sendLock) { requestGeneration == sessionLoadGeneration }) {
                    reportSessionMutationError(
                        id,
                        res.optString("error").ifBlank { "Gagal memuat riwayat sesi." }
                    )
                }
            } catch (e: Exception) {
                if (synchronized(sendLock) { requestGeneration == sessionLoadGeneration }) {
                    reportSessionMutationError(
                        id,
                        e.message ?: "Koneksi gagal saat memuat riwayat sesi."
                    )
                }
            }
        }
    }

    fun requestNewSessionOnNextSend() {
        forceNewSessionOnNextSend = true
    }

    /**
     * Buka sesi kosong baru SEGERA. Sesi lama TIDAK dibatalkan: ia tetap
     * berjalan di latar belakang dengan state-nya sendiri.
     */
    fun startNewSession(workspace: String = "") {
        synchronized(sendLock) { sessionLoadGeneration++ }
        val key = newLocalSessionKey()
        val deferred = CompletableDeferred<String>()
        synchronized(creationLock) {
            creationDeferred = deferred
            sessionStates[key] = SessionChatState()
            _activeSessionId.value = key
        }
        publishToActiveFlow(key)
        scope.launch {
            var sid = ""
            try {
                val res = LinuxRuntimeManager.createSession("Sesi Baru", workspace)
                if (res.optString("status") == "ok") {
                    sid = res.optJSONObject("session")?.optString("id", "") ?: ""
                }
            } catch (_: Exception) {}
            synchronized(creationLock) {
                if (creationDeferred === deferred) creationDeferred = null
            }
            if (sid.isNotBlank()) migrateSessionState(key, sid)
            deferred.complete(sid)
            refreshSessions()
        }
    }

    private fun reportSessionMutationError(id: String, message: String) {
        val clean = message.ifBlank { "Operasi sesi gagal. Silakan coba lagi." }
        if (id.isNotBlank()) {
            updateSession(id) { it.copy(error = clean) }
        }
        _lastError.value = clean
        if (_activeSessionId.value == id || id.isBlank()) _errorMessage.value = clean
    }

    fun deleteSession(id: String) {
        if (id.isBlank()) return
        scope.launch {
            try {
                val result = LinuxRuntimeManager.deleteSession(id)
                if (result.optString("status") != "ok") {
                    reportSessionMutationError(
                        id,
                        result.optString("error").ifBlank { "Server menolak penghapusan sesi." }
                    )
                    return@launch
                }

                // Local state/jobs are removed only after the server confirms deletion.
                removeSessionLocals(id)
                val wasActive = _activeSessionId.value == id
                _sessions.value = _sessions.value.filter { it.id != id }
                if (wasActive) {
                    _activeSessionId.value = ""
                    _messages.value = emptyList()
                    _isStreaming.value = false
                    _liveStatus.value = ""
                    _thinkingStartTimeMs.value = null
                    _thinkingSteps.value = emptyList()
                    _thinkingEntries.value = emptyList()
                    _errorMessage.value = null
                    val remaining = _sessions.value
                    if (remaining.isNotEmpty()) {
                        loadSession(remaining.first().id)
                    } else {
                        startNewSession()
                    }
                }
                refreshSessions()
            } catch (e: Exception) {
                reportSessionMutationError(
                    id,
                    e.message ?: "Gagal menghapus sesi. Data lokal dipertahankan."
                )
            }
        }
    }

    fun renameSession(id: String, newTitle: String) {
        val cleanTitle = newTitle.trim()
        if (id.isBlank() || cleanTitle.isBlank()) return
        scope.launch {
            try {
                val result = LinuxRuntimeManager.renameSession(id, cleanTitle)
                if (result.optString("status") != "ok") {
                    reportSessionMutationError(
                        id,
                        result.optString("error").ifBlank { "Server menolak perubahan nama sesi." }
                    )
                    return@launch
                }
                refreshSessions()
            } catch (e: Exception) {
                reportSessionMutationError(
                    id,
                    e.message ?: "Gagal mengubah nama sesi."
                )
            }
        }
    }

    /** Stop hanya menghentikan stream sesi yang sedang dibuka, bukan sesi lain. */
    fun stopStreaming() {
        val key = _activeSessionId.value
        if (key.isBlank()) return
        sessionConnections.remove(key)?.let { conn ->
            try { conn.disconnect() } catch (_: Exception) {}
        }
        sessionJobs.remove(key)?.cancel()
        // Hentikan proses milik sesi ini saja di bridge (sesi lain tetap hidup).
        LinuxRuntimeManager.stopChat(key)
        val st = stateFor(key)
        val durationMs = st.thinkingStartTimeMs
            ?.let { (System.currentTimeMillis() - it).coerceAtLeast(0L) } ?: 0L
        val recordedSteps = st.thinkingSteps
        updateSession(key) { s ->
            s.copy(
                isStreaming = false,
                liveStatus = "",
                thinkingStartTimeMs = null,
                thinkingEntries = emptyList(),
                messages = s.messages.map { item ->
                    if (!item.isUser && item.isStreaming) {
                        item.copy(
                            isStreaming = false,
                            processSteps = recordedSteps,
                            processDurationMs = durationMs,
                        )
                    } else item
                },
            )
        }
        updateRunningSessions()
    }

    fun undoLastUserMessage(): String? {
        val key = _activeSessionId.value
        if (isSessionRunning(key)) stopStreaming()
        val current = stateFor(key).messages
        val lastUserIdx = current.indexOfLast { it.isUser }
        if (lastUserIdx == -1) return null
        val userText = current[lastUserIdx].text
        updateSession(key) { s ->
            s.copy(messages = current.subList(0, lastUserIdx).toList(), error = null)
        }
        _draftText.value = userText
        _lastError.value = null
        return userText
    }

    fun editAndResend(messageIndex: Int, newText: String, projectName: String?) {
        val clean = newText.trim()
        if (clean.isEmpty()) return
        val key = _activeSessionId.value
        if (isSessionRunning(key)) stopStreaming()
        val current = stateFor(key).messages
        if (messageIndex in current.indices) {
            updateSession(key) { s -> s.copy(messages = current.subList(0, messageIndex).toList()) }
        }
        sendMessage(clean, projectName ?: "")
    }

    fun regenerateLastResponse(projectName: String?) {
        val key = _activeSessionId.value
        if (isSessionRunning(key)) stopStreaming()
        val current = stateFor(key).messages
        val lastUserIdx = current.indexOfLast { it.isUser }
        if (lastUserIdx == -1) return
        val lastUserText = current[lastUserIdx].text
        updateSession(key) { s -> s.copy(messages = current.subList(0, lastUserIdx).toList()) }
        sendMessage(lastUserText, projectName ?: "")
    }

    fun retryLastFailed(projectName: String?) {
        val key = _activeSessionId.value
        val prompt = sessionFailedPrompts[key]
            ?: stateFor(key).messages.lastOrNull { it.isUser }?.text
            ?: return
        clearError()
        // Retry the exact request payload, including Bridge-stored attachment
        // paths. sendMessage consumes this list just like a fresh attachment.
        _pendingAttachments.value = sessionFailedAttachments[key].orEmpty()
        val current = stateFor(key).messages
        val lastUserIdx = current.indexOfLast { it.isUser }
        if (lastUserIdx != -1) {
            // Remove the failed user turn and any partial assistant output/error
            // after it, while preserving all prior conversation turns.
            updateSession(key) { s -> s.copy(messages = current.subList(0, lastUserIdx).toList()) }
        }
        sendMessage(prompt, projectName ?: "")
    }

    fun dispatchSlashCommand(command: String, workspace: String): Boolean {
        val parts = command.trim().removePrefix("/").split(" ", limit = 2)
        val cmd = parts.getOrElse(0) { "" }.lowercase()
        val arg = parts.getOrElse(1) { "" }.trim()
        return when (cmd) {
            "clear" -> {
                val key = _activeSessionId.value
                updateSession(key) { it.copy(messages = emptyList(), error = null) }
                _errorMessage.value = null
                _lastError.value = null
                true
            }
            "media" -> {
                val prompt = if (arg.isNotBlank()) "Cari media stock: $arg" else "Tampilkan status media engine"
                sendMessage(prompt, workspace)
            }
            "dl" -> {
                if (arg.isBlank()) false
                else sendMessage("Unduh media dari URL: $arg", workspace)
            }
            "script" -> sendMessage("Tulis naskah narasi untuk proyek $workspace", workspace)
            "scenes" -> sendMessage("Pecah naskah menjadi daftar adegan untuk proyek $workspace", workspace)
            "hook" -> sendMessage("Buat hook pembuka yang kuat untuk proyek $workspace", workspace)
            "publish" -> sendMessage("Buat publish kit (judul, deskripsi, hashtag) untuk proyek $workspace", workspace)
            else -> sendMessage(command, workspace)
        }
    }

    // ── Kirim pesan (stream per sesi) ─────────────────────────────────────

    /**
     * Kirim prompt ke sesi aktif. Bila sesi aktif masih memproses, prompt baru
     * otomatis masuk ke sesi BARU (sesi lama tetap berjalan di latar belakang).
     */
    fun sendMessage(prompt: String, workspace: String): Boolean {
        val cleanPrompt = prompt.trim()
        if (cleanPrompt.isEmpty()) return false

        val activeBefore = _activeSessionId.value
        val targetKey: String
        synchronized(sendLock) {
            val forceNew = forceNewSessionOnNextSend
            forceNewSessionOnNextSend = false
            val targetRunning = isSessionRunning(activeBefore)
            targetKey = when {
                forceNew -> newLocalSessionKey()
                activeBefore.isBlank() -> newLocalSessionKey()
                isLocalSessionKey(activeBefore) && targetRunning -> newLocalSessionKey()
                targetRunning -> newLocalSessionKey()
                else -> activeBefore
            }
            sessionStates.putIfAbsent(targetKey, SessionChatState())
            if (_activeSessionId.value != targetKey) {
                _activeSessionId.value = targetKey
            }
        }
        publishToActiveFlow(targetKey)

        sessionFailedPrompts[targetKey] = cleanPrompt
        val currentAttachments = _pendingAttachments.value.toList()
        _pendingAttachments.value = emptyList()
        // Keep the exact last request payload until it completes successfully,
        // so a transient server/provider error can be retried without losing files.
        sessionFailedAttachments[targetKey] = currentAttachments
        val activeMode = _chatMode.value
        val activeProvider = _hubProvider.value
        val activeModel = _hubModel.value
        val activeEffort = _hubEffort.value
        val startMs = System.currentTimeMillis()

        val userItem = ChatMessageItem(
            isUser = true,
            text = cleanPrompt,
            isStreaming = false,
        )
        val assistantId = "stream_${System.currentTimeMillis()}"
        val assistantItem = ChatMessageItem(
            id = assistantId,
            isUser = false,
            text = "",
            isStreaming = true,
        )

        updateSession(targetKey) { s ->
            s.copy(
                messages = s.messages + listOf(userItem, assistantItem),
                isStreaming = true,
                liveStatus = "Menghubungkan engine lokal",
                thinkingStartTimeMs = startMs,
                thinkingSteps = emptyList(),
                thinkingEntries = emptyList(),
                error = null,
            )
        }

        fun failSend(sessionKey: String, message: String) {
            sessionJobs.remove(sessionKey)
            sessionConnections.remove(sessionKey)
            updateSession(sessionKey) { s ->
                s.copy(
                    messages = s.messages.filterNot { it.id == assistantId },
                    isStreaming = false,
                    liveStatus = "",
                    thinkingStartTimeMs = null,
                    thinkingEntries = emptyList(),
                    error = message,
                )
            }
            _errorMessage.value = message
            _lastError.value = message
            updateRunningSessions()
        }

        val job = scope.launch {
            val self = coroutineContext[Job]
            if (self != null) {
                sessionJobs[targetKey] = self
                updateRunningSessions()
            }
            val serverReady = LinuxRuntimeManager.ensureServerRunning()
            if (!serverReady) {
                failSend(targetKey, "Server lokal tidak merespons. Silakan coba lagi.")
                return@launch
            }

            var sid = targetKey
            if (isLocalSessionKey(targetKey)) {
                val resolved = resolveServerSessionId(workspace)
                if (resolved.isBlank()) {
                    failSend(targetKey, "Gagal membuat sesi chat baru. Silakan coba lagi.")
                    return@launch
                }
                migrateSessionState(targetKey, resolved)
                sid = resolved
            }
            val streamKey = sid

            val responseBuilder = StringBuilder()
            var receivedActionPlan: ActionPlanCardData? = null
            var receivedSuggestions: List<String> = emptyList()
            var receivedMeta: HubMeta? = null

            LinuxRuntimeManager.sendChatStream(
                sessionId = streamKey,
                message = cleanPrompt,
                workspace = workspace,
                mode = activeMode,
                provider = activeProvider,
                model = activeModel,
                effort = activeEffort,
                attachments = currentAttachments,
                onMeta = { meta ->
                    receivedMeta = meta
                    updateSession(streamKey) { s ->
                        val list = s.messages.toMutableList()
                        val idx = list.indexOfLast { it.id == assistantId }
                        if (idx != -1) {
                            list[idx] = list[idx].copy(hubMeta = meta)
                        }
                        s.copy(messages = list)
                    }
                },
                onConnectionCreated = { conn ->
                    sessionConnections[streamKey] = conn
                },
                onStatus = { st ->
                    val cleanSt = st.trim()
                    if (cleanSt.isNotEmpty()) {
                        updateSession(streamKey) { s ->
                            val steps = if (s.thinkingSteps.lastOrNull() != cleanSt) {
                                (s.thinkingSteps + cleanSt).takeLast(30)
                            } else s.thinkingSteps
                            s.copy(liveStatus = cleanSt, thinkingSteps = steps)
                        }
                    }
                },
                onThinking = { kind, thoughtText ->
                    val cleanThought = thoughtText.trim()
                    if (cleanThought.isNotEmpty()) {
                        updateSession(streamKey) { s ->
                            val entries = s.thinkingEntries
                            val last = entries.lastOrNull()
                            if (last == null || last.kind != kind || last.text != cleanThought) {
                                val entry = ThinkingEntry(
                                    kind = if (kind == "thought") "thought" else "step",
                                    text = cleanThought,
                                    timestampMs = System.currentTimeMillis(),
                                )
                                s.copy(thinkingEntries = (entries + entry).takeLast(60))
                            } else s
                        }
                    }
                },
                onUiSync = { scopeName, target ->
                    _uiSyncEvents.tryEmit(Pair(scopeName, target))
                },
                onActionPlan = { plan ->
                    receivedActionPlan = plan
                },
                onSuggestions = { sugs ->
                    receivedSuggestions = sugs
                },
                onReset = {
                    // Kandidat gagal/timeout: buang SEMUA teks parsialnya agar
                    // tidak bercampur dengan jawaban model fallback.
                    responseBuilder.setLength(0)
                    updateSession(streamKey) { s ->
                        val list = s.messages.toMutableList()
                        val idx = list.indexOfLast { it.id == assistantId }
                        if (idx != -1) {
                            list[idx] = list[idx].copy(text = "", isStreaming = true)
                        }
                        s.copy(messages = list)
                    }
                },
                onDelta = { delta ->
                    responseBuilder.append(delta)
                    val textSoFar = sanitizeAgentText(responseBuilder.toString())
                    updateSession(streamKey) { s ->
                        val list = s.messages.toMutableList()
                        val idx = list.indexOfLast { it.id == assistantId }
                        if (idx != -1) {
                            list[idx] = list[idx].copy(text = textSoFar, isStreaming = true)
                        }
                        s.copy(messages = list)
                    }
                },
                onDone = { finalText ->
                    sessionConnections.remove(streamKey)
                    sessionFailedPrompts.remove(streamKey)
                    sessionFailedAttachments.remove(streamKey)
                    val durationMs = (System.currentTimeMillis() - startMs).coerceAtLeast(0L)
                    val resolved = sanitizeAgentText(
                        if (finalText.isNotBlank()) finalText else responseBuilder.toString()
                    )
                    val effectiveSuggestions = if (receivedSuggestions.isNotEmpty()) {
                        receivedSuggestions
                    } else if (workspace.isNullOrBlank()) {
                        listOf("Buat Project Baru", "Riset Ide Niche")
                    } else {
                        listOf("Pecah ke Scenes", "Cari Stok Media", "Generate Voiceover")
                    }
                    updateSession(streamKey) { s ->
                        val recordedSteps = s.thinkingSteps
                        val list = s.messages.toMutableList()
                        val idx = list.indexOfLast { it.id == assistantId }
                        if (idx != -1) {
                            list[idx] = list[idx].copy(
                                text = resolved.ifBlank { "Selesai tanpa output teks." },
                                isStreaming = false,
                                processSteps = recordedSteps,
                                processDurationMs = durationMs,
                                actionPlan = receivedActionPlan,
                                suggestions = effectiveSuggestions,
                                hubMeta = receivedMeta,
                            )
                        }
                        s.copy(
                            messages = list,
                            isStreaming = false,
                            liveStatus = "",
                            thinkingStartTimeMs = null,
                            thinkingEntries = emptyList(),
                            error = null,
                        )
                    }
                    sessionJobs.remove(streamKey)
                    updateRunningSessions()
                    refreshSessions()
                },
                onError = { err ->
                    sessionConnections.remove(streamKey)
                    val textSoFar = sanitizeAgentText(responseBuilder.toString())
                    updateSession(streamKey) { s ->
                        val list = s.messages.toMutableList()
                        val idx = list.indexOfLast { it.id == assistantId }
                        if (idx != -1) {
                            if (textSoFar.isNotBlank()) {
                                list[idx] = list[idx].copy(
                                    text = "$textSoFar\n\nError: $err",
                                    isStreaming = false,
                                )
                            } else {
                                list.removeAt(idx)
                            }
                        }
                        s.copy(
                            messages = list,
                            isStreaming = false,
                            liveStatus = "",
                            thinkingStartTimeMs = null,
                            thinkingEntries = emptyList(),
                            error = err,
                        )
                    }
                    _errorMessage.value = err
                    _lastError.value = err
                    sessionJobs.remove(streamKey)
                    updateRunningSessions()
                    refreshSessions()
                }
            )
        }
        job.invokeOnCompletion {
            synchronized(sessionJobs) {
                val keys = sessionJobs.entries.filter { it.value === job }.map { it.key }
                for (key in keys) sessionJobs.remove(key)
            }
            updateRunningSessions()
        }
        return true
    }
}
