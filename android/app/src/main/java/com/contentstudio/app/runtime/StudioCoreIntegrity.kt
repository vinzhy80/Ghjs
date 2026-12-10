package com.contentstudio.app.runtime

import java.io.File

internal val REQUIRED_STUDIO_CORE_FILES = listOf(
    "engine/studio_cli.py",
    "engine/llm_hub.py",
    "engine/provider_config.py",
    "engine/runtime.py",
    "engine/context_manager.py",
    "engine/workspace_paths.py",
    "AGENTS.md",
)

/** Returns required core files that are absent, not regular files, or empty. */
internal fun missingStudioCoreFiles(root: File): List<String> =
    REQUIRED_STUDIO_CORE_FILES.filter { relative ->
        val file = File(root, relative)
        !file.isFile || file.length() <= 0L
    }
