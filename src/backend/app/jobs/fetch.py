"""Download a source page for the change check, with limits that keep the server safe.

Source URLs are typed in by administrators, and the job requests them from the server, so the
fetcher refuses anything that could reach the server's own network (SSRF):
- only http and https;
- the host must resolve to public addresses only (no loopback, private, link-local, reserved or
  multicast address); this is checked again for every redirect, which is followed by hand
  (at most MAX_REDIRECTS);
- a timeout and a size limit.
A remaining gap: the address is resolved once for the check and again by the HTTP client, so a
host that changes its DNS answer in between (DNS rebinding) is not caught.
"""

import ipaddress
import socket
import urllib.error
import urllib.request
from typing import Callable, NamedTuple
from urllib.parse import urljoin, urlsplit

TIMEOUT_SECONDS = 15
MAX_BYTES = 5 * 1024 * 1024
MAX_REDIRECTS = 3
USER_AGENT = "PathlySourceCheck/0.1"

# Returns the address strings a host name resolves to.
Resolver = Callable[[str], list]


class FetchError(Exception):
    """The page could not be fetched safely; the message names the reason, not the content."""


def _resolve(host: str) -> list:
    return [info[4][0] for info in socket.getaddrinfo(host, None)]


def check_url(url: str, resolve: Resolver = _resolve) -> None:
    """Raise FetchError unless `url` is http(s) and its host has only public addresses."""
    parts = urlsplit(url)
    if parts.scheme not in ("http", "https") or not parts.hostname:
        raise FetchError("Only http and https URLs with a host can be checked")
    try:
        addresses = resolve(parts.hostname)
    except OSError as exc:
        raise FetchError("The host cannot be resolved") from exc
    if not addresses:
        raise FetchError("The host cannot be resolved")
    for address in addresses:
        ip = ipaddress.ip_address(address.split("%")[0])
        if isinstance(ip, ipaddress.IPv6Address) and ip.ipv4_mapped is not None:
            ip = ip.ipv4_mapped  # ::ffff:127.0.0.1 is loopback too
        if not ip.is_global or ip.is_multicast:
            raise FetchError("The host resolves to a non-public address")


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None  # the caller follows redirects itself, after checking the new address


_OPENER = urllib.request.build_opener(_NoRedirect)


class Document(NamedTuple):
    content: bytes
    # Media type without parameters, in lower case, for example "text/html".
    content_type: str


def media_type(header: str) -> str:
    """'Text/HTML; charset=utf-8' -> 'text/html'; unusable -> 'application/octet-stream'."""
    value = (header or "").split(";", 1)[0].strip().lower()
    return value if value.count("/") == 1 and " " not in value else "application/octet-stream"


def fetch_page(url: str, resolve: Resolver = _resolve) -> bytes:
    """Return the body of `url` (at most MAX_BYTES). Raises FetchError on any failure."""
    return fetch_document(url, resolve).content


def fetch_document(url: str, resolve: Resolver = _resolve) -> Document:
    """Return the body and media type of `url`. Raises FetchError on any failure."""
    for _ in range(MAX_REDIRECTS + 1):
        check_url(url, resolve)
        request = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
        try:
            with _OPENER.open(request, timeout=TIMEOUT_SECONDS) as response:
                body = response.read(MAX_BYTES + 1)
                content_type = media_type(response.headers.get("Content-Type", ""))
        except urllib.error.HTTPError as exc:
            location = (
                exc.headers.get("Location") if exc.code in (301, 302, 303, 307, 308) else None
            )
            if location:
                url = urljoin(url, location)
                continue
            raise FetchError("The server answered HTTP %d" % exc.code) from exc
        except (urllib.error.URLError, OSError, ValueError) as exc:
            raise FetchError("The page could not be downloaded") from exc
        if len(body) > MAX_BYTES:
            raise FetchError("The page is larger than %d bytes" % MAX_BYTES)
        return Document(body, content_type)
    raise FetchError("Too many redirects")
