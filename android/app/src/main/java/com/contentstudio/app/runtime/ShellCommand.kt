package com.contentstudio.app.runtime

/** Quote one argument for a POSIX-compatible shell command. */
internal fun shellQuotePosixArgument(value: String): String =
    "'" + value.replace("'", "'\\''") + "'"
