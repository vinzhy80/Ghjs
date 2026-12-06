import unittest
from pathlib import Path


class AndroidBridgeAuthenticationWiringTests(unittest.TestCase):
    def test_all_android_bridge_connections_use_authenticated_factory(self):
        source = Path("android/app/src/main/java/com/contentstudio/app/runtime/LinuxRuntimeManager.kt").read_text(encoding="utf-8")
        direct = [
            (index + 1, line.strip())
            for index, line in enumerate(source.splitlines())
            if "BRIDGE_BASE_URL" in line and "openConnection()" in line
        ]
        self.assertEqual(len(direct), 1, f"Unexpected unauthenticated bridge connections: {direct}")
        self.assertIn("X-ContentStudio-Token", source)
        self.assertIn("openBridgeConnection(path)", source)


    def test_explicit_runtime_stop_is_not_undone_by_connection_recovery(self):
        source = Path("android/app/src/main/java/com/contentstudio/app/runtime/LinuxRuntimeManager.kt").read_text(encoding="utf-8")
        self.assertIn("!StudioSettings.isRuntimeUserStopped()", source)
        self.assertIn("Start dibatalkan: runtime dihentikan secara manual", source)
        self.assertIn("@Synchronized\n    fun shutdownServerCleanly()", source)


    def test_chat_audio_preview_waits_for_preparation_and_surfaces_failures(self):
        source = Path("android/app/src/main/java/com/contentstudio/app/ui/screens/ChatScreen.kt").read_text(encoding="utf-8")
        self.assertIn("remember(media.downloadUrl)", source)
        self.assertIn("setOnPreparedListener", source)
        self.assertIn("setOnErrorListener", source)
        self.assertIn("clickable(enabled = isPrepared && playbackError == null)", source)
        self.assertIn("Gagal memuat audio:", source)
        self.assertIn("mediaPlayer.release()", source)

    def test_speech_recognition_launch_errors_are_visible(self):
        source = Path("android/app/src/main/java/com/contentstudio/app/ui/screens/ChatScreen.kt").read_text(encoding="utf-8")
        self.assertIn("Tidak dapat membuka input suara:", source)


    def test_home_screen_resolves_attachment_uri_before_adding_to_chat(self):
        source = Path("android/app/src/main/java/com/contentstudio/app/ui/screens/home/HomeScreen.kt").read_text(encoding="utf-8")
        self.assertIn("LinuxRuntimeManager.uploadHubAttachment(context, uri)", source)
        self.assertIn("LinuxRuntimeManager.copyUriToAttachmentCache(context, uri)", source)
        self.assertNotIn("ChatController.addAttachment(uri.toString())", source)
        self.assertIn('pickAttachment.launch(arrayOf("image/*", "video/*"))', source)

    def test_chat_attachment_picker_only_offers_supported_media_types(self):
        source = Path("android/app/src/main/java/com/contentstudio/app/ui/screens/ChatScreen.kt").read_text(encoding="utf-8")
        self.assertIn('attachLauncher.launch(arrayOf("image/*", "video/*"))', source)

    def test_chat_attachment_failure_is_not_saved_as_a_fake_filename(self):
        source = Path("android/app/src/main/java/com/contentstudio/app/ui/screens/ChatScreen.kt").read_text(encoding="utf-8")
        self.assertIn("if (!localPath.isNullOrBlank())", source)
        self.assertIn("Gagal menambahkan lampiran:", source)
        self.assertNotIn("ChatController.addAttachment(label)", source)


    def test_project_audio_preview_releases_failed_player_and_reports_errors(self):
        source = Path("android/app/src/main/java/com/contentstudio/app/ui/screens/ProjectBoardScreen.kt").read_text(encoding="utf-8")
        self.assertIn('errorMessage = "File audio tidak ditemukan:', source)
        self.assertIn("player?.let { runCatching { it.release() } }", source)
        self.assertIn('errorMessage = "Gagal memutar audio', source)


    def test_chat_video_preview_surfaces_media_player_errors(self):
        source = Path("android/app/src/main/java/com/contentstudio/app/ui/screens/ChatScreen.kt").read_text(encoding="utf-8")
        self.assertIn("setOnErrorListener", source)
        self.assertIn("Video gagal diputar", source)
        self.assertIn('endsWith(".mkv", ignoreCase = true)', source)
        self.assertIn('endsWith(".avi", ignoreCase = true)', source)
        self.assertIn('endsWith(".m4v", ignoreCase = true)', source)

    def test_project_board_displays_render_history_recovery_errors(self):
        source = Path("android/app/src/main/java/com/contentstudio/app/ui/screens/ProjectBoardScreen.kt").read_text(encoding="utf-8")
        self.assertIn('optString("restore_error")', source)

    def test_agent_chat_waits_for_child_stdio_close_and_guards_disconnected_sse(self):
        source = Path("android/app/src/main/assets/studio-bridge.js").read_text(encoding="utf-8")
        handler = source.split("async function handleHubChat(", 1)[1].split("\nasync function handleChat(", 1)[0]
        self.assertIn("proc.on('close', (code, signal)", handler)
        self.assertNotIn("proc.on('exit', (code)", handler)
        self.assertIn("!res.writableEnded && !res.destroyed", handler)
        self.assertIn("req.once('aborted', onClose)", handler)
        self.assertNotIn("req.once('close', onClose)", handler)

    def test_agent_chat_reports_session_persistence_failure_without_uncaught_throw(self):
        source = Path("android/app/src/main/assets/studio-bridge.js").read_text(encoding="utf-8")
        handler = source.split("async function handleHubChat(", 1)[1].split("\nasync function handleChat(", 1)[0]
        self.assertIn("function saveAssistantReply(content, type, meta = null)", handler)
        self.assertIn("Jawaban tidak dapat disimpan ke riwayat sesi:", handler)
        self.assertIn("saveAssistantReply(finalReply, 'done', metaSent)", handler)

    def test_chat_attachment_reads_are_bounded_before_memory_and_cache_growth(self):
        source = Path("android/app/src/main/java/com/contentstudio/app/runtime/LinuxRuntimeManager.kt").read_text(encoding="utf-8")
        self.assertIn("MAX_CHAT_ATTACHMENT_BYTES = 25L * 1024L * 1024L", source)
        self.assertIn("total > MAX_CHAT_ATTACHMENT_BYTES", source)
        self.assertIn("partialFile?.delete()", source)
        upload = source.split("suspend fun uploadHubAttachment(", 1)[1].split("fun sendChatStream(", 1)[0]
        self.assertNotIn("it.readBytes()", upload)
        self.assertIn("ByteArrayOutputStream()", upload)

    def test_bridge_upload_and_python_vision_support_m4v_consistently(self):
        bridge = Path("android/app/src/main/assets/studio-bridge.js").read_text(encoding="utf-8")
        hub = Path("engine/llm_hub.py").read_text(encoding="utf-8")
        self.assertIn("'.m4v'", bridge)
        self.assertIn('".m4v"', hub)

    def test_workspace_refresh_failures_are_preserved_and_visible(self):
        repository = Path("android/app/src/main/java/com/contentstudio/app/runtime/StudioRepository.kt").read_text(encoding="utf-8")
        self.assertIn("val workspaceError: StateFlow<String?>", repository)
        self.assertIn("_workspaceError.value = err.message", repository)
        self.assertIn("Respons API workspace tidak memiliki daftar workspaces yang valid", repository)
        self.assertNotIn("?: return _workspaces.value", repository)
        for path in (
            "android/app/src/main/java/com/contentstudio/app/ui/screens/home/HomeScreen.kt",
            "android/app/src/main/java/com/contentstudio/app/ui/screens/workspace/WorkspaceListScreen.kt",
            "android/app/src/main/java/com/contentstudio/app/ui/screens/workspace/WorkspaceDetailsScreen.kt",
        ):
            self.assertIn("StudioRepository.workspaceError.collectAsState()", Path(path).read_text(encoding="utf-8"))

    def test_gallery_api_failures_are_not_rendered_as_an_empty_successful_gallery(self):
        runtime = Path("android/app/src/main/java/com/contentstudio/app/runtime/LinuxRuntimeManager.kt").read_text(encoding="utf-8")
        repository = Path("android/app/src/main/java/com/contentstudio/app/runtime/StudioRepository.kt").read_text(encoding="utf-8")
        gallery = Path("android/app/src/main/java/com/contentstudio/app/ui/screens/gallery/GalleryScreen.kt").read_text(encoding="utf-8")
        self.assertIn("val error: String? = null", runtime)
        self.assertIn("GalleryTreeResult(error =", runtime)
        self.assertIn("val galleryError: StateFlow<String?>", repository)
        self.assertIn("Galeri tidak dapat dimuat:", gallery)

    def test_model_catalog_refresh_failures_are_visible_in_ai_settings(self):
        source = Path("android/app/src/main/java/com/contentstudio/app/ui/screens/settings/SettingsModelSection.kt").read_text(encoding="utf-8")
        self.assertIn("models.error?.let", source)
        self.assertIn("Gagal memuat pengaturan/model AI:", source)

    def test_bridge_token_is_derived_from_android_keystore_not_plaintext_preferences(self):
        source = Path("android/app/src/main/java/com/contentstudio/app/data/StudioSettings.kt").read_text(encoding="utf-8")
        self.assertIn('"AndroidKeyStore"', source)
        self.assertIn("HmacSHA256", source)
        self.assertIn("KeyGenParameterSpec", source)
        self.assertNotIn("putString(KEY_BRIDGE_TOKEN", source)


if __name__ == "__main__":
    unittest.main()
