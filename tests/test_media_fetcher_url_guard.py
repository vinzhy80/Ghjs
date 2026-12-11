import socket
import unittest
from unittest.mock import patch

from engine import media_fetcher


class MediaDownloadUrlGuardTests(unittest.TestCase):
    def public_dns(self, host, port, type):
        return [(socket.AF_INET, socket.SOCK_STREAM, 6, "", ("93.184.216.34", port))]

    def test_accepts_https_url_with_public_dns_and_preserves_input(self):
        url = "https://media.example.org/video.mp4?token=opaque"
        with patch("engine.public_network.socket.getaddrinfo", side_effect=self.public_dns):
            self.assertEqual(media_fetcher._validate_media_download_url(url), url)

    def test_accepts_youtube_watch_url_with_public_dns(self):
        url = "https://www.youtube.com/watch?v=abcdefghijk"
        with patch("engine.public_network.socket.getaddrinfo", side_effect=self.public_dns):
            self.assertEqual(media_fetcher._validate_media_download_url(url), url)

    def test_accepts_public_ip_literal_without_dns_lookup(self):
        url = "https://93.184.216.34/video.mp4"
        with patch("engine.public_network.socket.getaddrinfo") as resolver:
            self.assertEqual(media_fetcher._validate_media_download_url(url), url)
            resolver.assert_not_called()

    def test_rejects_non_http_schemes_and_missing_hosts(self):
        for url in ("file:///etc/passwd", "ftp://example.com/video.mp4",
                    "data:text/plain,hello", "//example.com/video.mp4", "https:///missing-host"):
            with self.subTest(url=url):
                with self.assertRaises(ValueError):
                    media_fetcher._validate_media_download_url(url)

    def test_rejects_local_and_private_ip_literals(self):
        for host in ("localhost", "service.local", "127.0.0.1", "10.0.0.8",
                     "172.16.0.5", "192.168.1.9", "169.254.169.254", "[::1]", "[fc00::1]"):
            with self.subTest(host=host):
                url = f"http://{host}/media"
                with self.assertRaises(ValueError):
                    media_fetcher._validate_media_download_url(url)

    def test_mixed_dns_answers_pin_only_a_public_address(self):
        from engine.public_network import resolve_public_http_target

        mixed = [
            (socket.AF_INET, socket.SOCK_STREAM, 6, "", ("10.0.0.7", 443)),
            (socket.AF_INET, socket.SOCK_STREAM, 6, "", ("93.184.216.34", 443)),
            (socket.AF_INET6, socket.SOCK_STREAM, 6, "", ("fd00::7", 443, 0, 0)),
        ]
        with patch("engine.public_network.socket.getaddrinfo", return_value=mixed):
            parsed, pinned_ip = resolve_public_http_target("https://mixed.example.org/media")
        self.assertEqual(parsed.hostname, "mixed.example.org")
        self.assertEqual(pinned_ip, "93.184.216.34")

    def test_dns_answer_with_only_non_public_addresses_still_fails_closed(self):
        private = [
            (socket.AF_INET, socket.SOCK_STREAM, 6, "", ("10.0.0.7", 443)),
            (socket.AF_INET6, socket.SOCK_STREAM, 6, "", ("fd00::7", 443, 0, 0)),
        ]
        with patch("engine.public_network.socket.getaddrinfo", return_value=private):
            with self.assertRaisesRegex(ValueError, "non-publik"):
                media_fetcher._validate_media_download_url("https://private-only.example.org/media")

    def test_dns_failure_fails_closed(self):
        with patch("engine.public_network.socket.getaddrinfo", side_effect=OSError("DNS unavailable")):
            with self.assertRaisesRegex(ValueError, "tidak dapat di-resolve"):
                media_fetcher._validate_media_download_url("https://missing.example.org/media")

    def test_rejects_nonstandard_http_and_https_ports(self):
        for url in ("https://93.184.216.34:8443/video", "http://93.184.216.34:8080/video"):
            with self.subTest(url=url):
                with self.assertRaisesRegex(ValueError, "port HTTP 80"):
                    media_fetcher._validate_media_download_url(url)

    def test_rejects_embedded_credentials_invalid_ports_and_controls(self):
        urls = ("https://user:pass@example.com/video", "https://example.com:99999/video", "https://example.com:0/video",
                "https://example.com/video\n--exec=touch")
        for url in urls:
            with self.subTest(url=url):
                with self.assertRaises(ValueError):
                    media_fetcher._validate_media_download_url(url)


    def test_rejects_reserved_internal_dns_suffixes(self):
        for host in ("host.internal", "host.test", "host.invalid", "host.home.arpa"):
            with self.subTest(host=host):
                with self.assertRaises(ValueError):
                    media_fetcher._validate_media_download_url(f"https://{host}/media")

    def test_rejects_explicit_zero_port(self):
        with self.assertRaises(ValueError):
            media_fetcher._validate_media_download_url("https://example.org:0/media")

    def test_rejects_invalid_url_before_bootstrapping_or_creating_downloads(self):
        with patch.object(media_fetcher, "_ensure_cache_bin", side_effect=AssertionError("must not bootstrap")):
            with self.assertRaises(ValueError):
                media_fetcher.download(["--url", "file:///etc/passwd"])


if __name__ == "__main__":
    unittest.main()
