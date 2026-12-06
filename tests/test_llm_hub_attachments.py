import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from engine import llm_hub


class ChatAttachmentValidationTests(unittest.TestCase):
    def test_missing_attachment_fails_instead_of_being_silently_omitted(self):
        with tempfile.TemporaryDirectory() as root:
            missing = str(Path(root) / "missing.jpg")
            with self.assertRaisesRegex(llm_hub.HubError, "Lampiran tidak ditemukan"):
                llm_hub.prepare_attachments([missing])

    def test_oversized_attachment_returns_explicit_size_error(self):
        with tempfile.TemporaryDirectory() as root:
            large = Path(root) / "large.jpg"
            with large.open("wb") as stream:
                stream.truncate(llm_hub.MAX_IMAGE_BYTES + 1)
            with self.assertRaisesRegex(llm_hub.HubError, "melebihi batas ukuran visual"):
                llm_hub.prepare_attachments([str(large)])

    def test_video_attachment_requires_a_successful_contact_sheet(self):
        with tempfile.TemporaryDirectory() as root:
            video = Path(root) / "wildlife.mp4"
            video.write_bytes(b"video-placeholder")
            with patch.object(llm_hub, "make_contact_sheet", return_value=None):
                with self.assertRaisesRegex(llm_hub.HubError, "FFmpeg/FFprobe"):
                    llm_hub.prepare_attachments([str(video)])

    def test_unsupported_file_is_rejected_instead_of_mislabeled_as_jpeg(self):
        with tempfile.TemporaryDirectory() as root:
            document = Path(root) / "brief.pdf"
            document.write_bytes(b"%PDF-1.7")
            with self.assertRaisesRegex(llm_hub.HubError, "Format lampiran .pdf tidak didukung") as caught:
                llm_hub.prepare_attachments([str(document)])
            self.assertEqual(caught.exception.status, 415)

    def test_valid_attachment_is_encoded_for_vision_provider(self):
        with tempfile.TemporaryDirectory() as root:
            image = Path(root) / "wildlife.jpg"
            image.write_bytes(b"jpeg-placeholder")
            prepared = llm_hub.prepare_attachments([str(image)])
            self.assertEqual(len(prepared), 1)
            self.assertEqual(prepared[0]["kind"], "image")
            self.assertTrue(prepared[0]["base64"])
            self.assertTrue(prepared[0]["data_url"].startswith("data:image/jpeg;base64,"))


if __name__ == "__main__":
    unittest.main()
