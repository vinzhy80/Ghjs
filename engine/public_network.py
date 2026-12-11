"""Lightweight HTTP(S) destination validation with no TLS/HTTP client imports.

This module is intentionally limited to URL parsing, DNS resolution and IP
classification so Android's yt-dlp parent process can use the egress proxy
without importing Python's ssl module or loading libcrypto.
"""
from __future__ import annotations

import ipaddress
import socket
import urllib.parse


def resolve_public_http_target(url: str):
    """Validate an HTTP(S) destination and return its parsed URL and one public IP.

    DNS is resolved immediately before connection; the connection handler uses
    that exact IP while retaining the original Host header and TLS hostname.
    Redirects are validated and resolved independently.
    """
    parsed = urllib.parse.urlsplit(str(url or "").strip())
    if parsed.scheme not in ("http", "https") or not parsed.hostname:
        raise ValueError("URL harus berupa HTTP(S) dengan hostname yang valid")
    if parsed.username or parsed.password:
        raise ValueError("URL dengan kredensial tertanam tidak diizinkan")
    try:
        explicit_port = parsed.port
        port = explicit_port if explicit_port is not None else (443 if parsed.scheme == "https" else 80)
    except ValueError as exc:
        raise ValueError("Port URL tidak valid") from exc
    if not 1 <= port <= 65535:
        raise ValueError("Port URL tidak valid")

    host = parsed.hostname.rstrip(".").lower()
    if "%" in host or host == "localhost" or host.endswith((
        ".localhost", ".local", ".internal", ".test", ".invalid", ".home.arpa"
    )):
        raise ValueError("Host lokal/internal tidak diizinkan")

    try:
        addresses = [ipaddress.ip_address(host)]
    except ValueError:
        try:
            infos = socket.getaddrinfo(host, port, type=socket.SOCK_STREAM)
        except OSError as exc:
            raise ValueError(f"Host URL tidak dapat di-resolve: {host}") from exc
        addresses = []
        for info in infos:
            try:
                addresses.append(ipaddress.ip_address(info[4][0].split("%", 1)[0]))
            except (ValueError, IndexError, TypeError):
                continue

    # DNS answers can include private/special-use records alongside public
    # records in split-horizon and hosted CI networks. Never connect to those
    # addresses: discard them and pin only an explicitly global IP. If no
    # public destination remains, fail closed. The proxy connects to this exact
    # IP, so DNS cannot rebind the request to a private address after validation.
    public_addresses = [address for address in addresses if address.is_global]
    if not public_addresses:
        raise ValueError("URL menuju alamat IP non-publik tidak diizinkan")
    return parsed, str(public_addresses[0])
