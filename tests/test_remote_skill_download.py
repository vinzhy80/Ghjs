import io
import os
import tempfile
import unittest
import urllib.error
from unittest.mock import patch

from engine import skills


class FakeResponse:
    def __init__(self, body, content_length=None, chunk_size=7):
        self.body = body
        self.content_length = str(content_length if content_length is not None else len(body))
        self.chunk_size = chunk_size
        self.offset = 0

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc, tb):
        return None

    def getheader(self, name):
        return self.content_length if name.lower() == "content-length" else None

    def read(self, amount=None):
        if self.offset >= len(self.body):
            return b""
        size = min(amount or self.chunk_size, self.chunk_size)
        result = self.body[self.offset:self.offset + size]
        self.offset += len(result)
        return result


class RemoteSkillDownloadTests(unittest.TestCase):
    def test_fetch_requires_public_https_and_reads_stream_in_bounded_chunks(self):
        body = b"skill content" * 5
        response = FakeResponse(body, chunk_size=3)
        with patch("engine.skills.validate_public_url") as validate, patch(
            "engine.skills.open_request", return_value=response
        ) as opener:
            result = skills._fetch_remote_bytes("https://example.com/SKILL.md", 1024)
        self.assertEqual(result, body)
        validate.assert_called_once_with(
            "https://example.com/SKILL.md", allowed_schemes=("https",)
        )
        opener.assert_called_once()

    def test_fetch_rejects_declared_oversized_response_before_reading(self):
        response = FakeResponse(b"small", content_length=5000)
        with patch("engine.skills.validate_public_url"), patch(
            "engine.skills.open_request", return_value=response
        ):
            with self.assertRaises(urllib.error.URLError):
                skills._fetch_remote_bytes("https://example.com/SKILL.md", 10)
        self.assertEqual(response.offset, 0)

    def test_fetch_rejects_streamed_response_over_limit(self):
        response = FakeResponse(b"x" * 20, content_length=20, chunk_size=4)
        with patch("engine.skills.validate_public_url"), patch(
            "engine.skills.open_request", return_value=response
        ):
            with self.assertRaises(urllib.error.URLError):
                skills._fetch_remote_bytes("https://example.com/SKILL.md", 10)

    def test_fetch_rejects_truncated_response(self):
        response = FakeResponse(b"short", content_length=10, chunk_size=2)
        with patch("engine.skills.validate_public_url"), patch(
            "engine.skills.open_request", return_value=response
        ):
            with self.assertRaises(urllib.error.URLError):
                skills._fetch_remote_bytes("https://example.com/SKILL.md", 100)

    def test_remote_zip_download_streams_to_file(self):
        body = b"zip-data" * 100
        response = FakeResponse(body, chunk_size=11)
        with tempfile.NamedTemporaryFile(delete=False) as output:
            destination = output.name
        self.addCleanup(lambda: os.path.exists(destination) and os.remove(destination))
        with patch("engine.skills.validate_public_url"), patch(
            "engine.skills.open_request", return_value=response
        ):
            written = skills._download_remote_file(
                "https://example.com/skill.zip", destination, 4096
            )
        self.assertEqual(written, len(body))
        with open(destination, "rb") as stream:
            self.assertEqual(stream.read(), body)

    def test_remote_zip_download_rejects_size_limit(self):
        response = FakeResponse(b"small", content_length=5000)
        with tempfile.NamedTemporaryFile(delete=False) as output:
            destination = output.name
        self.addCleanup(lambda: os.path.exists(destination) and os.remove(destination))
        with patch("engine.skills.validate_public_url"), patch(
            "engine.skills.open_request", return_value=response
        ):
            with self.assertRaises(urllib.error.URLError):
                skills._download_remote_file(
                    "https://example.com/skill.zip", destination, 10
                )
        self.assertEqual(os.path.getsize(destination), 0)

    def test_safe_slug_never_returns_empty_or_path_segments(self):
        self.assertEqual(skills._safe_skill_slug("../"), "custom-skill")
        self.assertEqual(skills._safe_skill_slug("My Skill"), "my-skill")
        self.assertNotIn("/", skills._safe_skill_slug("../../.env"))

    def test_remote_markdown_install_uses_safe_slug_and_atomic_file(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        payload = b"---\nname: Safe Remote\ndescription: demo\n---\nInstructions."
        with patch("engine.skills.get_skills_dir", return_value=temp.name), patch(
            "engine.skills._fetch_remote_bytes", return_value=payload
        ):
            result = skills.install_skill("https://example.com/SKILL.md")
        self.assertEqual(result.get("status"), "ok", result)
        target = os.path.join(temp.name, "safe-remote", "SKILL.md")
        self.assertTrue(os.path.isfile(target))
        with open(target, "rb") as stream:
            self.assertEqual(stream.read(), payload)

    def test_remote_http_source_is_rejected(self):
        result = skills.install_skill("http://example.com/SKILL.md")
        self.assertEqual(result.get("status"), "error")

    def test_malformed_https_url_returns_error_without_raising(self):
        result = skills.install_skill("https://[")
        self.assertEqual(result.get("status"), "error")


if __name__ == "__main__":
    unittest.main()
