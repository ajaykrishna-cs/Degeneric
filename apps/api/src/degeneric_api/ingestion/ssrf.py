"""SSRF-safe URL handling for website ingestion.

Submitted URLs are untrusted. This module does three things:

1. Normalises a typed address into an absolute http(s) URL.
2. Resolves the host name and rejects every destination that is not public.
3. Gives the renderer a per-request check, so a redirect or a subresource
   cannot reach an internal address.

String checks alone are not enough: ``127.1``, ``2130706433`` and a public
name that resolves to ``10.0.0.5`` all pass a naive check. The decision here is
made on resolved IP addresses, and the browser resolves the primary host
through a pinned address to reduce DNS rebinding risk.
"""

from __future__ import annotations

import ipaddress
import socket
import time
from collections.abc import Callable, Iterable
from dataclasses import dataclass
from urllib.parse import urlsplit, urlunsplit

from degeneric_api.core.errors import (
    TargetBlockedError,
    TargetUnreachableError,
    UnsupportedInputError,
)

Resolver = Callable[[str, int], list[str]]
IPAddress = ipaddress.IPv4Address | ipaddress.IPv6Address

ALLOWED_PORTS = frozenset({80, 443})
BLOCKED_HOSTNAMES = frozenset(
    {
        "localhost",
        "localhost.localdomain",
        "metadata",
        "metadata.google.internal",
        "metadata.goog",
        "instance-data",
    }
)
BLOCKED_SUFFIXES = (".localhost", ".local", ".internal", ".home.arpa", ".lan", ".corp")
PASSTHROUGH_SCHEMES = ("data:", "blob:", "about:")


@dataclass(frozen=True)
class SafeTarget:
    """A URL whose host resolved to a public address."""

    url: str
    scheme: str
    host: str
    port: int
    ip: str


@dataclass(frozen=True)
class _ParsedUrl:
    url: str
    scheme: str
    host: str
    port: int
    is_ip_literal: bool


def _default_resolver(host: str, port: int) -> list[str]:
    """Return unique resolved addresses. IPv4 first, which is the common case."""
    try:
        infos = socket.getaddrinfo(host, port, type=socket.SOCK_STREAM)
    except socket.gaierror as exc:
        raise TargetUnreachableError("The website address could not be resolved.") from exc
    addresses: list[str] = []
    for info in infos:
        address = str(info[4][0])
        if address not in addresses:
            addresses.append(address)
    addresses.sort(key=lambda address: ":" in address)
    return addresses


def _parse_host(host: str) -> IPAddress | None:
    try:
        return ipaddress.ip_address(host)
    except ValueError:
        return None


def _is_public(address: IPAddress) -> bool:
    """True only for globally routable unicast addresses."""
    if isinstance(address, ipaddress.IPv6Address) and address.ipv4_mapped is not None:
        address = address.ipv4_mapped
    if (
        address.is_private
        or address.is_loopback
        or address.is_link_local
        or address.is_multicast
        or address.is_reserved
        or address.is_unspecified
    ):
        return False
    # ``is_global`` also rejects carrier-grade NAT (100.64.0.0/10), documentation
    # ranges and other special-purpose blocks that ``is_private`` misses.
    return address.is_global


def _is_blocked_hostname(host: str) -> bool:
    if host in BLOCKED_HOSTNAMES:
        return True
    return any(host == suffix.lstrip(".") or host.endswith(suffix) for suffix in BLOCKED_SUFFIXES)


def normalise_url(raw: str, *, allowed_ports: Iterable[int] = ALLOWED_PORTS) -> _ParsedUrl:
    """Return a normalised URL or raise a structured input error.

    Rules: http(s) only, no credentials, no fragments, default port removed,
    lower-case IDNA host, empty path becomes ``/``. Explicit ports are limited
    to 80 and 443 so the API cannot be used to scan other public services.
    """
    value = raw.strip()
    if not value:
        raise UnsupportedInputError("Enter a website address.")
    if len(value) > 2048:
        raise UnsupportedInputError("The website address is too long.")
    if "://" not in value:
        value = f"https://{value}"

    try:
        parts = urlsplit(value)
        port = parts.port
    except ValueError as exc:
        raise UnsupportedInputError("That does not look like a website address.") from exc

    scheme = parts.scheme.lower()
    if scheme not in {"http", "https"}:
        raise UnsupportedInputError("Only http and https addresses are supported.")
    if parts.username or parts.password:
        raise UnsupportedInputError("Addresses with a username or password are not accepted.")

    host = parts.hostname
    if not host:
        raise UnsupportedInputError("That does not look like a website address.")

    try:
        ascii_host = host.encode("idna").decode("ascii").lower().rstrip(".")
    except UnicodeError as exc:
        raise UnsupportedInputError("The website host name is not valid.") from exc
    if not ascii_host or len(ascii_host) > 253:
        raise UnsupportedInputError("The website host name is not valid.")
    if _is_blocked_hostname(ascii_host):
        raise TargetBlockedError("Local and internal addresses are not accepted.")

    is_ip_literal = _parse_host(ascii_host) is not None
    if not is_ip_literal and "." not in ascii_host:
        raise TargetBlockedError("Internal host names are not accepted.")

    if port is None:
        port = 443 if scheme == "https" else 80
    if port not in allowed_ports:
        raise UnsupportedInputError("Only ports 80 and 443 are supported.")

    display_host = f"[{ascii_host}]" if ":" in ascii_host else ascii_host
    default_port = 443 if scheme == "https" else 80
    netloc = display_host if port == default_port else f"{display_host}:{port}"
    path = parts.path or "/"
    url = urlunsplit((scheme, netloc, path, parts.query, ""))
    return _ParsedUrl(
        url=url, scheme=scheme, host=ascii_host, port=port, is_ip_literal=is_ip_literal
    )


class UrlGuard:
    """Validate destinations before and during a render.

    ``allow_private_network`` exists for tests against a local controlled
    server. It must stay false in production: it disables the IP checks.
    """

    def __init__(
        self,
        *,
        allow_private_network: bool = False,
        resolver: Resolver | None = None,
        cache_ttl_seconds: float = 30.0,
    ) -> None:
        self.allow_private_network = allow_private_network
        self._resolver = resolver or _default_resolver
        self._cache_ttl = cache_ttl_seconds
        self._cache: dict[tuple[str, int], tuple[float, SafeTarget]] = {}
        self.blocked_urls: list[str] = []

    @property
    def allowed_ports(self) -> frozenset[int]:
        # Tests need a random high port on loopback; production is 80/443 only.
        return frozenset(range(1, 65_536)) if self.allow_private_network else ALLOWED_PORTS

    def resolve(self, raw: str) -> SafeTarget:
        """Normalise and resolve a URL, rejecting private or special addresses."""
        parsed = normalise_url(raw, allowed_ports=self.allowed_ports)
        return self._resolve_parsed(parsed)

    def _resolve_parsed(self, parsed: _ParsedUrl) -> SafeTarget:
        cache_key = (parsed.host, parsed.port)
        cached = self._cache.get(cache_key)
        if cached and time.monotonic() - cached[0] < self._cache_ttl:
            return SafeTarget(
                url=parsed.url,
                scheme=parsed.scheme,
                host=parsed.host,
                port=parsed.port,
                ip=cached[1].ip,
            )

        literal = _parse_host(parsed.host)
        addresses = (
            [str(literal)]
            if literal is not None
            else self._resolver(parsed.host, parsed.port)
        )
        if not addresses:
            raise TargetUnreachableError("The website address did not resolve to a host.")

        approved: list[str] = []
        for address_text in addresses:
            try:
                address = ipaddress.ip_address(address_text)
            except ValueError:
                continue
            if self.allow_private_network or _is_public(address):
                approved.append(str(address))
            else:
                raise TargetBlockedError(
                    "The website resolves to a private or internal address.",
                    details={"host": parsed.host},
                )
        if not approved:
            raise TargetUnreachableError("The website address did not resolve to a public host.")

        target = SafeTarget(
            url=parsed.url,
            scheme=parsed.scheme,
            host=parsed.host,
            port=parsed.port,
            ip=approved[0],
        )
        self._cache[cache_key] = (time.monotonic(), target)
        return target

    def is_request_allowed(self, url: str) -> bool:
        """Check one request the browser is about to make.

        Data and blob URLs are local to the page. Every network request is
        resolved and checked again, so a redirect or a subresource cannot
        smuggle an internal address past the first navigation check.
        """
        if url.startswith(PASSTHROUGH_SCHEMES):
            return True
        try:
            self.resolve(url)
        except Exception:  # noqa: BLE001 - any failure means "do not load this"
            self.blocked_urls.append(url[:2048])
            return False
        return True

    def host_resolver_rule(self, target: SafeTarget) -> str:
        """Pin the primary host to the address that passed validation.

        This closes the window between our DNS check and Chromium's own
        lookup for the page host. Subresource hosts are still checked per
        request; a full proxy is the next step if that proves insufficient.
        """
        host = f"[{target.host}]" if ":" in target.host else target.host
        address = f"[{target.ip}]" if ":" in target.ip else target.ip
        return f"MAP {host} {address}"


def blocked_target_error(exc: Exception) -> TargetBlockedError:
    """Reuse a guard failure as a request-level error."""
    if isinstance(exc, TargetBlockedError):
        return exc
    return TargetBlockedError("The website destination is not allowed.")
