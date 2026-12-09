package com.contentstudio.app

import android.app.ActivityManager
import android.app.Application
import android.app.NotificationChannel
import android.app.NotificationManager
import android.content.Context
import android.content.Intent
import android.os.Build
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
        val processName = resolveProcessName()
        if (CrashRecoveryPolicy.isMainProcess(packageName, processName)) {
            StudioSettings.initialize(this)
            createNotificationChannel()
            installCrashHandler()
        }
    }

    private fun resolveProcessName(): String? {
        if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.P) {
            return Application.getProcessName()
        }
        @Suppress("DEPRECATION")
        val manager = getSystemService(Context.ACTIVITY_SERVICE) as? ActivityManager
        @Suppress("DEPRECATION")
        return manager?.runningAppProcesses
            ?.firstOrNull { it.pid == Process.myPid() }
            ?.processName
    }

    /**
     * Persist the failure, then request the isolated recovery process directly.
     * Do not post to the main looper: this handler may itself be running on the
     * crashed main thread, which cannot process a queued launch callback.
     */
    private fun installCrashHandler() {
        Thread.setDefaultUncaughtExceptionHandler { thread, throwable ->
            runCatching { CrashStore.record(this, thread, throwable) }
            runCatching {
                val intent = Intent(this, CrashActivity::class.java).apply {
                    addFlags(Intent.FLAG_ACTIVITY_NEW_TASK or Intent.FLAG_ACTIVITY_CLEAR_TASK)
                }
                startActivity(intent)
            }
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
