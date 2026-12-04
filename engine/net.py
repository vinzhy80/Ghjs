#!/usr/bin/env python3
"""
ContentStudio Network Helper (V3.8)

Pemisahan timeout koneksi dan timeout baca untuk permintaan HTTP:

- connect timeout : 10 detik (jaringan seluler lambat tidak menahan lama saat
                     handshake/DNS).
- read timeout    : maksimal 45 detik (menunggu balasan model/API).

Modul ini TIDAK memakai proxy environment (tidak diperlukan di APK) dan tidak
mengubah header permintaan; ia hanya mengatur dua fase timeout secara terpisah,
sesuatu yang tidak bisa dilakukan `urllib.request.urlopen(timeout=...)`.
"""

import http.client
import io
import urllib.error
import urllib.parse

CONNECT_TIMEOUT_SECONDS = 10.0
READ_TIMEOUT_SECONDS = 45.0


class _SplitResponse:
    """Pembungkus respons http.client agar mendukung `with ... as resp` + read()."""

    def __init__(self, resp: http.client.HTTPResponse, conn: http.client.HTTPConnection):
        self._resp = resp
        self._conn = conn

    @property
    def status(self) -> int:
        return int(getattr(self._resp, "status", 0) or 0)

    @property
    def headers(self):
        return self._resp.headers

    def read(self, amt=None) -> bytes:
        return self._resp.read(amt)

    def close(self) -> None:
        try:
            self._resp.close()
        except Exception:
            pass
        try:
            self._conn.close()
        except Exception:
            pass

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc, tb) -> None:
        self.close()


def open_request(req, connect_timeout: float = CONNECT_TIMEOUT_SECONDS,
                 read_timeout: float = READ_TIMEOUT_SECONDS) -> _SplitResponse:
    """
    Buka `urllib.request.Request` dengan connect timeout terpisah dari read
    timeout. Status >= 400 tetap melempar `urllib.error.HTTPError` seperti
    urlopen, sehingga pemanggil lama tidak perlu berubah.
    """
    url = getattr(req, "full_url", "") or req.get_full_url()
    parsed = urllib.parse.urlsplit(url)
    if parsed.scheme not in ("http", "https") or not parsed.hostname:
        raise urllib.error.URLError(f"URL tidak valid: {url[:120]}")

    conn_cls = (http.client.HTTPSConnection if parsed.scheme == "https"
                else http.client.HTTPConnection)
    conn = conn_cls(parsed.hostname, parsed.port, timeout=max(1.0, connect_timeout))
    try:
        conn.connect()
        if conn.sock is not None:
            conn.sock.settimeout(max(1.0, read_timeout))
        path = (parsed.path or "/") + (("?" + parsed.query) if parsed.query else "")
        method = req.get_method() if hasattr(req, "get_method") else "GET"
        conn.putrequest(method, path, skip_host=True, skip_accept_encoding=True)
        headers = {}
        try:
            headers = {str(k): str(v) for k, v in req.header_items()}
        except Exception:
            headers = {}
        headers.setdefault("Host", parsed.netloc)
        for key, value in headers.items():
            conn.putheader(key, value)
        data = getattr(req, "data", None)
        if data is not None:
            conn.putheader("Content-Length", str(len(data)))
        conn.endheaders(data)
        resp = conn.getresponse()
    except Exception as exc:
        try:
            conn.close()
        except Exception:
            pass
        if isinstance(exc, urllib.error.URLError):
            raise
        raise urllib.error.URLError(exc)

    if int(getattr(resp, "status", 0) or 0) >= 400:
        try:
            body = resp.read()
        except Exception:
            body = b""
        try:
            conn.close()
        except Exception:
            pass
        raise urllib.error.HTTPError(url, resp.status, resp.reason, resp.headers,
                                     io.BytesIO(body))
    return _SplitResponse(resp, conn)
