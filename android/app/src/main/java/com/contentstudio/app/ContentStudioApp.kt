package com.contentstudio.app

import android.app.Application
import android.app.NotificationChannel
import android.app.NotificationManager
import android.content.Intent
import android.os.Build
import android.os.Handler
import android.os.Looper
import android.os.Process
import com.contentstudio.app.data.StudioSettings
import com.contentstudio.app.runtime.CrashStore
import kotlin.system.exitProcess

class ContentStudioApp : Application() {

    companion object {
        const val CHANNEL_ID = "contentstudio_agent_channel"
    }

    override fun onCreate() {
        super.onCreate()
        StudioSettings.initialize(this)
        createNotificationChannel()
        installCrashHandler()
    }

    /** Simpan stacktrace lokal lalu tampilkan layar error adaptif (bukan crash-loop). */
    private fun installCrashHandler() {
        Thread.setDefaultUncaughtExceptionHandler { thread, throwable ->
            runCatching { CrashStore.record(this, thread, throwable) }
            runCatching {
                val log = CrashStore.read(this).orEmpty()
                val intent = Intent(this, CrashActivity::class.java).apply {
                    addFlags(Intent.FLAG_ACTIVITY_NEW_TASK or Intent.FLAG_ACTIVITY_CLEAR_TASK)
                    putExtra(CrashActivity.EXTRA_LOG, log)
                }
                Handler(Looper.getMainLooper()).post {
                    runCatching { startActivity(intent) }
                }
            }
            Thread.sleep(600)
            Process.killProcess(Process.myPid())
            exitProcess(10)
        }
    }

    private fun createNotificationChannel() {
        if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.O) {
            val channel = NotificationChannel(
                CHANNEL_ID,
                getString(R.string.channel_name),
                NotificationManager.IMPORTANCE_LOW
            ).apply {
                description = getString(R.string.channel_desc)
                setShowBadge(false)
            }
            val manager = getSystemService(NotificationManager::class.java)
            manager.createNotificationChannel(channel)
        }
    }
}
