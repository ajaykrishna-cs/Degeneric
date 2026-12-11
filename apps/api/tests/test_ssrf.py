"""URL and SSRF guard tests. No real internal service is contacted."""

import pytest
from degeneric_api.core.errors import (
    TargetBlockedError,
    TargetUnreachableError,
    UnsupportedInputError,
)
from degeneric_api.ingestion.ssrf import (
    ALLOWED_PORTS,
    UrlGuard,
    _is_public,
    normalise_url,
)


def resolver_for(*addresses: str):
    def resolve(host: str, port: int) -> list[str]:
        return list(addresses)

    return resolve


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        ("example.com", "https://example.com/"),
        ("https://example.com", "https://example.com/"),
        ("HTTPS://Example.COM/Path?q=1#frag", "https://example.com/Path?q=1"),
        ("http://example.com:80/", "http://example.com/"),
        ("https://example.com:443/", "https://example.com/"),
        ("example.com/a b", "https://example.com/a b"),
    ],
)
def test_normalise_url(raw: str, expected: str) -> None:
    assert normalise_url(raw).url == expected


@pytest.mark.parametrize(
    "raw",
    [
        "",
        "ftp://example.com/",
        "javascript:alert(1)",
        "file:///etc/passwd",
        "https://user:secret@example.com/",
        "https://example.com:8080/",
    ],
)
def test_normalise_url_rejects_unsupported_input(raw: str) -> None:
    with pytest.raises(UnsupportedInputError):
        normalise_url(raw)


@pytest.mark.parametrize(
    "host",
    [
        "localhost",
        "LOCALHOST.",
        "metadata.google.internal",
        "service.internal",
        "printer.local",
        "intranet",
    ],
)
def test_blocked_host_names_are_rejected(host: str) -> None:
    with pytest.raises(TargetBlockedError):
        normalise_url(f"http://{host}/")


def test_public_resolution_is_accepted() -> None:
    guard = UrlGuard(resolver=resolver_for("93.184.216.34"))
    target = guard.resolve("example.com")
    assert target.ip == "93.184.216.34"
    assert target.url == "https://example.com/"


@pytest.mark.parametrize(
    "address",
    [
        "127.0.0.1",
        "10.0.0.5",
        "172.16.0.1",
        "192.168.1.1",
        "169.254.169.254",
        "100.64.0.1",
        "0.0.0.0",
        "::1",
        "fd00::1",
        "fe80::1",
    ],
)
def test_private_and_special_destinations_are_blocked(address: str) -> None:
    guard = UrlGuard(resolver=resolver_for(address))
    with pytest.raises(TargetBlockedError):
        guard.resolve("https://example.com/")


@pytest.mark.parametrize(
    "address",
    ["127.0.0.1", "10.1.2.3", "169.254.169.254", "::1", "fd00::1", "100.64.0.1"],
)
def test_literal_private_addresses_are_blocked(address: str) -> None:
    host = f"[{address}]" if ":" in address else address
    guard = UrlGuard()
    with pytest.raises(TargetBlockedError):
        guard.resolve(f"http://{host}/")


def test_mixed_resolution_is_rejected() -> None:
    # A name that returns both a public and a private address is not trusted.
    guard = UrlGuard(resolver=resolver_for("93.184.216.34", "10.0.0.5"))
    with pytest.raises(TargetBlockedError):
        guard.resolve("https://example.com/")


def test_unresolvable_host_is_reported_as_unreachable() -> None:
    guard = UrlGuard(resolver=resolver_for())
    with pytest.raises(TargetUnreachableError):
        guard.resolve("https://example.com/")


def test_request_guard_blocks_private_subresources() -> None:
    def resolver(host: str, port: int) -> list[str]:
        if host == "example.com":
            return ["93.184.216.34"]
        return ["10.0.0.5"]

    guard = UrlGuard(resolver=resolver)
    assert guard.is_request_allowed("https://example.com/app.js")
    assert guard.is_request_allowed("data:image/png;base64,AAAA")
    assert not guard.is_request_allowed("http://internal.example/secret")
    assert guard.blocked_urls


def test_private_network_switch_is_explicit() -> None:
    guard = UrlGuard(allow_private_network=True)
    assert guard.resolve("http://127.0.0.1:8123/").ip == "127.0.0.1"
    assert guard.allowed_ports != ALLOWED_PORTS


def test_ip_classification_examples() -> None:
    assert _is_public(normalise_public_ip("93.184.216.34"))
    assert not _is_public(normalise_public_ip("192.168.0.1"))


def normalise_public_ip(value: str):
    import ipaddress

    return ipaddress.ip_address(value)
