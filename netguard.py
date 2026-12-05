"""Outbound HTTP for the visualizer.

Every request refuses redirects and checks the peer address after connecting, so
a public hostname cannot bounce the download into localhost, the LAN or a
cloud-metadata endpoint (DNS rebinding included).
"""

from __future__ import annotations

import http.client
import ipaddress
import ssl
from urllib.parse import urlparse

DEFAULT_MAX_BYTES = 6 * 1024 * 1024
DEFAULT_TIMEOUT = 8.0
REDIRECT_CODES = (301, 302, 303, 307, 308)


class BlockedPeer(OSError):
    """The connection landed on a non-public address."""


def is_public_ip(text: str) -> bool:
    try:
        ip = ipaddress.ip_address(text.split("%")[0])
    except ValueError:
        return False
    return not (
        ip.is_private
        or ip.is_loopback
        or ip.is_link_local
        or ip.is_multicast
        or ip.is_reserved
        or ip.is_unspecified
    )


class _HTTPConnection(http.client.HTTPConnection):
    def connect(self) -> None:
        super().connect()
        if not is_public_ip(self.sock.getpeername()[0]):
            self.close()
            raise BlockedPeer("peer is not public")


class _HTTPSConnection(http.client.HTTPSConnection):
    def connect(self) -> None:
        super().connect()
        if not is_public_ip(self.sock.getpeername()[0]):
            self.close()
            raise BlockedPeer("peer is not public")


def fetch(
    url: str,
    *,
    headers: dict[str, str] | None = None,
    timeout: float = DEFAULT_TIMEOUT,
    max_bytes: int = DEFAULT_MAX_BYTES,
) -> tuple[bytes, str] | None:
    """GET `url`; returns (body, content-type) or None. Never follows redirects."""
    parsed = urlparse(url)
    if parsed.scheme not in ("http", "https") or not parsed.hostname:
        return None
    port = parsed.port or (443 if parsed.scheme == "https" else 80)
    path = parsed.path or "/"
    if parsed.query:
        path += "?" + parsed.query

    connection_class = _HTTPSConnection if parsed.scheme == "https" else _HTTPConnection
    connection = connection_class(parsed.hostname, port, timeout=timeout)
    request_headers = {
        "User-Agent": "SpotatuiVisualizer/2",
        "Accept": "*/*",
    }
    if headers:
        request_headers.update(headers)
    try:
        connection.request("GET", path, headers=request_headers)
        response = connection.getresponse()
        if response.status in REDIRECT_CODES or response.status != 200:
            return None
        content_type = (response.getheader("Content-Type") or "").split(";")[0].strip().lower()
        body = response.read(max_bytes + 1)
        if not body or len(body) > max_bytes:
            return None
        return body, content_type
    except (OSError, http.client.HTTPException, ssl.SSLError):
        return None
    finally:
        connection.close()
