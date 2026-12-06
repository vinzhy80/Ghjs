package com.contentstudio.app.runtime

import android.app.Notification
import android.app.NotificationChannel
import android.app.NotificationManager
import android.app.PendingIntent
import android.app.Service
import android.content.Intent
import android.content.pm.ServiceInfo
import android.os.Build
import android.os.Handler
import android.os.IBinder
import android.os.Looper
import android.widget.Toast
import androidx.core.app.NotificationCompat
import com.contentstudio.app.MainActivity
import kotlinx.coroutines.CoroutineScope
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.SupervisorJob
import kotlinx.coroutines.cancel
import kotlinx.coroutines.launch
import com.contentstudio.app.data.StudioSettings

/**
 * Satu-satunya layanan latar belakang:
 * - menjaga server lokal tetap hidup saat aplikasi di background;
 * - menyediakan tombol aksi HENTIKAN di notifikasi yang mematikan server bersih;
 * - tetap hidup ketika task UI dibuang dari recents agar pekerjaan latar belakang tidak terputus;
 * - memulihkan bridge setelah service direstart sistem, kecuali pengguna menghentikannya manual.
 */
class StudioForegroundService : Service() {

    private val serviceScope = CoroutineScope(SupervisorJob() + Dispatchers.IO)

    companion object {
        const val ACTION_START = "com.contentstudio.app.action.START"
        const val ACTION_STOP = "com.contentstudio.app.action.STOP"

        private const val CHANNEL_ID = "contentstudio_runtime"
        private const val NOTIFICATION_ID = 101

        fun start(context: android.content.Context) {
            val intent = Intent(context, StudioForegroundService::class.java)
                .setAction(ACTION_START)
            if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.O) {
                context.startForegroundService(intent)
            } else {
                context.startService(intent)
            }
        }
    }

    override fun onBind(intent: Intent?): IBinder? = null

    override fun onCreate() {
        super.onCreate()
        StudioSettings.initialize(this)
        createNotificationChannel()
        if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.Q) {
            startForeground(NOTIFICATION_ID, buildNotification(), ServiceInfo.FOREGROUND_SERVICE_TYPE_DATA_SYNC)
        } else {
            startForeground(NOTIFICATION_ID, buildNotification())
        }
    }

    override fun onStartCommand(intent: Intent?, flags: Int, startId: Int): Int {
        if (intent?.action == ACTION_STOP) {
            stopRuntimeFromUser()
            return START_NOT_STICKY
        }

        if (StudioSettings.isRuntimeUserStopped()) {
            stopForegroundCompat()
            stopSelf()
            return START_NOT_STICKY
        }

        StudioSettings.setRuntimeUserStopped(false)
        refreshNotification()
        // Normal app startup delegates bootstrap to MainActivity. Only a system restart
        // (null intent under START_STICKY) needs to revive the already-installed bridge.
        if (intent == null) {
            serviceScope.launch {
                val ready = runCatching { LinuxRuntimeManager.ensureServerRunning(this@StudioForegroundService) }
                    .getOrDefault(false)
                if (ready) refreshNotification()
            }
        }
        // Sticky restart allows Android to recreate the runtime service after process death.
        return START_STICKY
    }

    override fun onTaskRemoved(rootIntent: Intent?) {
        // Removing the UI task must not terminate active background work.
        // The notification's explicit HENTIKAN action remains the user-controlled stop path.
        super.onTaskRemoved(rootIntent)
    }

    override fun onDestroy() {
        serviceScope.cancel()
        super.onDestroy()
    }

    /** Tombol HENTIKAN: matikan server bersih, beri umpan balik, lalu tutup layanan. */
    private fun stopRuntimeFromUser() {
        StudioSettings.setRuntimeUserStopped(true)
        runCatching { LinuxRuntimeManager.shutdownServerCleanly() }
        Handler(Looper.getMainLooper()).post {
            runCatching {
                Toast.makeText(this, "Server lokal dihentikan", Toast.LENGTH_SHORT).show()
            }
        }
        stopForegroundCompat()
        stopSelf()
    }

    private fun stopForegroundCompat() {
        runCatching {
            if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.N) {
                stopForeground(STOP_FOREGROUND_REMOVE)
            } else {
                @Suppress("DEPRECATION")
                stopForeground(true)
            }
        }
    }

    private fun refreshNotification() {
        runCatching {
            val manager = getSystemService(NotificationManager::class.java)
            manager.notify(NOTIFICATION_ID, buildNotification())
        }
    }

    private fun createNotificationChannel() {
        if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.O) {
            val channel = NotificationChannel(
                CHANNEL_ID,
                "ContentStudio Linux Runtime",
                NotificationManager.IMPORTANCE_LOW
            ).apply {
                description = "Menjaga server lokal ContentStudio tetap aktif di background"
                setShowBadge(false)
            }
            val manager = getSystemService(NotificationManager::class.java)
            manager.createNotificationChannel(channel)
        }
    }

    private fun buildNotification(): Notification {
        val launchIntent = Intent(this, MainActivity::class.java).apply {
            flags = Intent.FLAG_ACTIVITY_SINGLE_TOP
        }
        val openApp = PendingIntent.getActivity(
            this,
            0,
            launchIntent,
            PendingIntent.FLAG_IMMUTABLE or PendingIntent.FLAG_UPDATE_CURRENT
        )
        val stopIntent = Intent(this, StudioForegroundService::class.java).setAction(ACTION_STOP)
        val stopRuntime = PendingIntent.getService(
            this,
            1,
            stopIntent,
            PendingIntent.FLAG_IMMUTABLE or PendingIntent.FLAG_UPDATE_CURRENT
        )

        return NotificationCompat.Builder(this, CHANNEL_ID)
            .setContentTitle("ContentStudio aktif")
            .setContentText(
                if (LinuxRuntimeManager.isServerRunning.value) {
                    "Server lokal berjalan di background"
                } else {
                    "Server lokal siap dinyalakan kembali"
                }
            )
            .setSmallIcon(android.R.drawable.stat_notify_sync)
            .setContentIntent(openApp)
            .setOngoing(true)
            .setSilent(true)
            .addAction(0, "HENTIKAN", stopRuntime)
            .build()
    }
}
