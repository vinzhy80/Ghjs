import unittest
from unittest.mock import patch

from engine import llm_hub


class MultimodalAttachmentHandlingTests(unittest.TestCase):
    @patch("engine.llm_hub.prepare_attachments", return_value=[
        {"path": "/tmp/photo.jpg", "kind": "image", "base64": "", "skipped": "file terlalu besar"}
    ])
    def test_rejects_request_when_attachment_was_skipped(self, _prepare):
        with self.assertRaises(llm_hub.HubError) as caught:
            llm_hub.build_vision_content("openai", "Describe this", ["/tmp/photo.jpg"])
        self.assertEqual(caught.exception.status, 422)
        self.assertIn("tidak berhasil diproses", str(caught.exception))
        self.assertIn("photo.jpg", str(caught.exception))

    @patch("engine.llm_hub.prepare_attachments", return_value=[
        {"path": "/tmp/photo.jpg", "kind": "image", "base64": "YWJj",
         "data_url": "data:image/jpeg;base64,YWJj", "mime": "image/jpeg"}
    ])
    def test_successful_image_is_included_in_openai_payload(self, _prepare):
        result = llm_hub.build_vision_content("openai", "Describe this", ["/tmp/photo.jpg"])
        self.assertEqual(result["images"], 1)
        self.assertEqual(result["content"][1]["type"], "image_url")

    @patch("engine.llm_hub.prepare_attachments", return_value=[
        {"path": "/tmp/clip.mp4", "kind": "video", "base64": "", "skipped": "ffmpeg tidak tersedia"}
    ])
    def test_video_without_ffmpeg_is_not_silently_downgraded(self, _prepare):
        with self.assertRaises(llm_hub.HubError) as caught:
            llm_hub.build_vision_content("gemini", "Summarize this clip", ["/tmp/clip.mp4"])
        self.assertEqual(caught.exception.status, 422)
        self.assertIn("ffmpeg tidak tersedia", str(caught.exception))

    @patch("engine.llm_hub.os.path.exists", return_value=True)
    @patch("engine.llm_hub._resize_image", side_effect=lambda path: path + ".small")
    @patch("engine.llm_hub.os.path.getsize", side_effect=[7 * 1024 * 1024, 1024])
    @patch("builtins.open")
    @patch("engine.llm_hub.base64.b64encode", return_value=b"YWJj")
    def test_large_image_is_resized_before_provider_size_limit(
        self, _exists, _b64, mock_open, _getsize, mock_resize
    ):
        mock_open.return_value.__enter__.return_value.read.return_value = b"abc"
        with patch("engine.llm_hub.mimetypes.guess_type", return_value=("image/jpeg", None)):
            item = llm_hub.encode_attachment("/tmp/photo.jpg")
        mock_resize.assert_called_once_with("/tmp/photo.jpg")
        self.assertEqual(item["base64"], "YWJj")


if __name__ == "__main__":
    unittest.main()
