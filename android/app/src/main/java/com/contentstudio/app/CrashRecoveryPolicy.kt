package com.contentstudio.app

/** Keeps crash UI isolated from the main process that may have corrupted runtime state. */
internal object CrashRecoveryPolicy {
    fun isMainProcess(packageName: String, processName: String?): Boolean =
        processName == packageName
}
