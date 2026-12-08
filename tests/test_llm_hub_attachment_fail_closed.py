import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from engine import llm_hub


class MultimodalAttachmentFailClosedTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)

    def tearDown(self):
        self.temp.cleanup()

    def _file(self, name="image.jpg", size=128):
        path = self.root / name
        with path.open("wb") as stream:
            stream.truncate(size)
        return str(path)

    def test_missing_attachment_raises_instead_of_being_dropped(self):
        with self.assertRaisesRegex(llm_hub.HubError, "tidak ditemukan"):
            llm_hub.encode_attachment(str(self.root / "missing.jpg"))

    def test_unsupported_document_extension_is_explicitly_rejected(self):
        path = self._file("notes.pdf")
        with self.assertRaisesRegex(llm_hub.HubError, "belum didukung"):
            llm_hub.encode_attachment(path)

    def test_video_without_ffmpeg_fails_instead_of_becoming_text_only(self):
        path = self._file("clip.mp4")
        with patch.object(llm_hub, "make_contact_sheet", return_value=None):
            with self.assertRaisesRegex(llm_hub.HubError, "FFmpeg"):
                llm_hub.build_vision_content("openai", "analyze this", [path])

    def test_large_image_is_resized_before_payload_limit_is_applied(self):
        path = self._file("large.jpg", llm_hub.MAX_IMAGE_BYTES + 1024)
        resized = self._file("resized.jpg", 2048)
        with patch.object(llm_hub, "_resize_image", return_value=resized) as resize:
            encoded = llm_hub.encode_attachment(path)
        resize.assert_called_once_with(path)
        self.assertTrue(encoded["base64"])
        self.assertEqual(encoded["mime"], "image/jpeg")

    def test_image_still_over_limit_after_resize_fails_explicitly(self):
        path = self._file("large.jpg", llm_hub.MAX_IMAGE_BYTES + 1)
        with patch.object(llm_hub, "_resize_image", return_value=path):
            with self.assertRaisesRegex(llm_hub.HubError, "6 MiB"):
                llm_hub.encode_attachment(path)

    def test_prepare_attachments_does_not_silently_return_partial_list(self):
        valid = self._file("valid.jpg")
        missing = str(self.root / "missing.jpg")
        with self.assertRaises(llm_hub.HubError):
            llm_hub.prepare_attachments([valid, missing])

    def test_cli_candidate_is_skipped_when_attachments_are_present(self):
        route = {
            "provider": "cline",
            "model": "default",
            "kind": "cli",
            "configured": True,
            "profile": {"task_type": "fast_chat"},
        }
        with patch.object(llm_hub.pc, "load_config", return_value={"auto_fallback": True}), \
             patch.object(llm_hub, "_sync_working_memory"), \
             patch.object(llm_hub, "_prefetch_url_context", return_value=("", [])), \
             patch.object(llm_hub, "_resolve_route", return_value=route), \
             patch.object(llm_hub, "_fallback_chain_for", return_value=[]), \
             patch.object(llm_hub.pc, "CLI_PROVIDERS", {"cline"}), \
             patch.object(llm_hub, "run_cli_agent") as cli:
            with self.assertRaisesRegex(llm_hub.HubError, "tidak menerima lampiran"):
                llm_hub.run_agent_turn(
                    "Tolong analisis file ini",
                    attachments=["/tmp/attachment.jpg"],
                    provider="auto",
                )
        cli.assert_not_called()


if __name__ == "__main__":
    unittest.main()
