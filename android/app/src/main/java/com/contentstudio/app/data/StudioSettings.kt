package com.contentstudio.app.data

import android.content.Context
import android.content.SharedPreferences
import android.util.Base64
import com.contentstudio.app.ui.theme.StudioThemeMode
import android.security.keystore.KeyGenParameterSpec
import android.security.keystore.KeyProperties
import java.security.KeyStore
import javax.crypto.KeyGenerator
import javax.crypto.Mac
import javax.crypto.SecretKey
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import java.io.File

/** Tiga blok struktur kreatif milik satu Workspace (Tahap 1: tersimpan, siap dihubungkan ke engine). */
data class StudioGuide(
    val niche: String = "",
    val audience: String = "",
    val format: String = "",
    val narration: String = "",
    val banned: String = "",
    val referenceNotes: String = "",
    val referenceAssets: String = "",
    val agentPresets: String = "",
) {
    val isEmpty: Boolean
        get() = listOf(
            niche, audience, format, narration, banned,
            referenceNotes, referenceAssets, agentPresets
        ).all { it.isBlank() }
}

/**
 * Preferensi aplikasi yang persisten lintas sesi.
 * Ringan (SharedPreferences) dan tidak menyentuh runtime/bridge.
 */
object StudioSettings {

    private const val PREFS_NAME = "contentstudio_settings"
    private const val KEY_THEME = "theme_mode"
    private const val KEY_RESEARCH = "research_mode"
    private const val KEY_AUTO = "auto_mode"
    private const val KEY_CONFIRM = "confirm_sensitive"
    private const val KEY_USER_STOPPED = "runtime_user_stopped"
    private const val BRIDGE_KEY_ALIAS = "contentstudio_local_bridge_hmac_v1"

    private var prefs: SharedPreferences? = null

    val RESEARCH_MODES = listOf("Mode Riset", "Riset Cepat", "Riset Mendalam")
    val AUTO_MODES = listOf("Auto", "Gemini", "Groq", "OpenRouter", "Antigravity", "Custom")

    private val _themeMode = MutableStateFlow(StudioThemeMode.SYSTEM)
    val themeMode: StateFlow<StudioThemeMode> = _themeMode.asStateFlow()

    private val _researchMode = MutableStateFlow(RESEARCH_MODES.first())
    val researchMode: StateFlow<String> = _researchMode.asStateFlow()

    private val _autoMode = MutableStateFlow(AUTO_MODES.first())
    val autoMode: StateFlow<String> = _autoMode.asStateFlow()

    private val _confirmSensitive = MutableStateFlow(true)
    val confirmSensitive: StateFlow<Boolean> = _confirmSensitive.asStateFlow()

    private val _runtimeUserStopped = MutableStateFlow(false)
    val runtimeUserStopped: StateFlow<Boolean> = _runtimeUserStopped.asStateFlow()

    fun initialize(context: Context) {
        if (prefs != null) return
        val store = context.applicationContext.getSharedPreferences(PREFS_NAME, Context.MODE_PRIVATE)
        prefs = store
        _themeMode.value = StudioThemeMode.from(store.getString(KEY_THEME, null))
        _researchMode.value = store.getString(KEY_RESEARCH, null) ?: RESEARCH_MODES.first()
        _autoMode.value = store.getString(KEY_AUTO, null) ?: AUTO_MODES.first()
        _confirmSensitive.value = store.getBoolean(KEY_CONFIRM, true)
        _runtimeUserStopped.value = store.getBoolean(KEY_USER_STOPPED, false)
    }

    /**
     * Derives a stable per-install bridge token from a non-exportable Android Keystore HMAC key.
     * The token is never persisted in plaintext preferences or included in backups.
     */
    @Synchronized
    fun getOrCreateBridgeToken(context: Context): String {
        initialize(context)
        val keyStore = KeyStore.getInstance("AndroidKeyStore").apply { load(null) }
        if (!keyStore.containsAlias(BRIDGE_KEY_ALIAS)) {
            val generator = KeyGenerator.getInstance(
                KeyProperties.KEY_ALGORITHM_HMAC_SHA256,
                "AndroidKeyStore"
            )
            val spec = KeyGenParameterSpec.Builder(
                BRIDGE_KEY_ALIAS,
                KeyProperties.PURPOSE_SIGN or KeyProperties.PURPOSE_VERIFY
            ).setDigests(KeyProperties.DIGEST_SHA256).build()
            generator.init(spec)
            generator.generateKey()
        }
        val key = keyStore.getKey(BRIDGE_KEY_ALIAS, null) as SecretKey
        val mac = Mac.getInstance("HmacSHA256")
        mac.init(key)
        val token = mac.doFinal("ContentStudio local bridge authentication v1".toByteArray(Charsets.UTF_8))
        return Base64.encodeToString(token, Base64.URL_SAFE or Base64.NO_WRAP)
    }

    fun setThemeMode(mode: StudioThemeMode) {
        _themeMode.value = mode
        prefs?.edit()?.putString(KEY_THEME, mode.name)?.apply()
    }

    fun setResearchMode(label: String) {
        if (label.isBlank()) return
        _researchMode.value = label
        prefs?.edit()?.putString(KEY_RESEARCH, label)?.apply()
    }

    fun setAutoMode(label: String) {
        if (label.isBlank()) return
        _autoMode.value = label
        prefs?.edit()?.putString(KEY_AUTO, label)?.apply()
    }

    fun setConfirmSensitive(enabled: Boolean) {
        _confirmSensitive.value = enabled
        prefs?.edit()?.putBoolean(KEY_CONFIRM, enabled)?.apply()
    }

    /** Penanda berhenti manual: mencegah server lokal hidup lagi sendiri saat aplikasi dibuka. */
    fun isRuntimeUserStopped(): Boolean =
        prefs?.getBoolean(KEY_USER_STOPPED, false) ?: false

    fun setRuntimeUserStopped(stopped: Boolean) {
        _runtimeUserStopped.value = stopped
        prefs?.edit()?.putBoolean(KEY_USER_STOPPED, stopped)?.apply()
    }

    // ── Panduan per Workspace ─────────────────────────────────────────────────

    private fun guideKey(name: String, field: String) = "guide::$name::$field"

    fun loadGuide(name: String): StudioGuide {
        val store = prefs ?: return StudioGuide()
        fun read(field: String) = store.getString(guideKey(name, field), "").orEmpty()
        return StudioGuide(
            niche = read("niche"),
            audience = read("audience"),
            format = read("format"),
            narration = read("narration"),
            banned = read("banned"),
            referenceNotes = read("reference_notes"),
            referenceAssets = read("reference_assets"),
            agentPresets = read("agent_presets"),
        )
    }

    fun saveGuide(name: String, guide: StudioGuide) {
        prefs?.edit()?.apply {
            putString(guideKey(name, "niche"), guide.niche)
            putString(guideKey(name, "audience"), guide.audience)
            putString(guideKey(name, "format"), guide.format)
            putString(guideKey(name, "narration"), guide.narration)
            putString(guideKey(name, "banned"), guide.banned)
            putString(guideKey(name, "reference_notes"), guide.referenceNotes)
            putString(guideKey(name, "reference_assets"), guide.referenceAssets)
            putString(guideKey(name, "agent_presets"), guide.agentPresets)
        }?.apply()
    }

    // ── Penyimpanan ───────────────────────────────────────────────────────────

    fun cacheSizeBytes(context: Context): Long = directorySize(context.applicationContext.cacheDir)

    fun clearCache(context: Context): Long {
        val cacheDir = context.applicationContext.cacheDir ?: return 0L
        val freed = directorySize(cacheDir)
        cacheDir.listFiles()?.forEach { runCatching { it.deleteRecursively() } }
        return freed
    }

    fun formatBytes(bytes: Long): String {
        if (bytes <= 0L) return "0 B"
        val units = arrayOf("B", "KB", "MB", "GB")
        var value = bytes.toDouble()
        var index = 0
        while (value >= 1024 && index < units.lastIndex) {
            value /= 1024
            index++
        }
        return if (index == 0) "${value.toInt()} ${units[index]}" else String.format("%.1f %s", value, units[index])
    }

    private fun directorySize(dir: File?): Long {
        if (dir == null || !dir.exists()) return 0L
        if (dir.isFile) return dir.length()
        val files = dir.listFiles() ?: return 0L
        var total = 0L
        for (file in files) {
            total += if (file.isDirectory) directorySize(file) else file.length()
        }
        return total
    }
}
