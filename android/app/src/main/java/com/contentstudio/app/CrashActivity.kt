package com.contentstudio.app

import android.content.ClipData
import android.content.ClipboardManager
import android.content.Context
import android.content.Intent
import android.os.Bundle
import android.widget.Toast
import androidx.activity.ComponentActivity
import androidx.activity.compose.setContent
import androidx.compose.foundation.layout.navigationBarsPadding
import androidx.compose.foundation.layout.statusBarsPadding
import androidx.compose.ui.Modifier
import com.contentstudio.app.data.StudioSettings
import com.contentstudio.app.runtime.CrashStore
import com.contentstudio.app.ui.screens.crash.CrashScreen
import com.contentstudio.app.ui.theme.ContentStudioTheme

/** Layar error adaptif: menampilkan stacktrace lokal, bisa disalin dan memulai ulang aplikasi. */
class CrashActivity : ComponentActivity() {

    companion object {
        const val EXTRA_LOG = "crash_log"
    }

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        StudioSettings.initialize(this)
        val log = intent.getStringExtra(EXTRA_LOG) ?: CrashStore.read(this).orEmpty()

        setContent {
            ContentStudioTheme {
                CrashScreen(
                    log = log,
                    modifier = Modifier
                        .statusBarsPadding()
                        .navigationBarsPadding(),
                    onCopy = {
                        val clipboard = getSystemService(Context.CLIPBOARD_SERVICE) as ClipboardManager
                        clipboard.setPrimaryClip(ClipData.newPlainText("ContentStudio crash log", log))
                        Toast.makeText(this, "Log disalin", Toast.LENGTH_SHORT).show()
                    },
                    onRestart = { restartApp() },
                )
            }
        }
    }

    private fun restartApp() {
        val intent = Intent(this, MainActivity::class.java).apply {
            flags = Intent.FLAG_ACTIVITY_NEW_TASK or Intent.FLAG_ACTIVITY_CLEAR_TASK
        }
        startActivity(intent)
        Runtime.getRuntime().exit(0)
    }
}
