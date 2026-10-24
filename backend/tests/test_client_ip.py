"""Client IP resolution behind a reverse proxy.

The API is served through nginx, so the socket peer is the proxy. The
rate limiter and the audit trail need the address of the real client —
but only when the header was written by a proxy we trust.
"""

from __future__ import annotations

import ipaddress


from courtpay.shared.client_ip import resolve_client_ip, trusted_proxy_networks


class _FakeClient:
    def __init__(self, host: str | None):
        self.host = host


class _FakeRequest:
    def __init__(self, peer: str | None, headers: dict[str, str] | None = None):
        self.client = _FakeClient(peer)
        self.headers = headers or {}


NETWORKS = [
    ipaddress.ip_network("172.16.0.0/12"),
    ipaddress.ip_network("10.0.0.0/8"),
]


def test_peer_address_is_used_when_no_proxy_is_trusted():
    request = _FakeRequest("203.0.113.9", {"x-forwarded-for": "198.51.100.7"})

    assert resolve_client_ip(request, networks=[]) == "203.0.113.9"


def test_peer_address_is_used_when_the_peer_is_not_a_trusted_proxy():
    """A header from an untrusted peer is not evidence of anything."""
    request = _FakeRequest("203.0.113.9", {"x-forwarded-for": "198.51.100.7"})

    assert resolve_client_ip(request, networks=NETWORKS) == "203.0.113.9"


def test_forwarded_address_is_used_when_the_peer_is_a_trusted_proxy():
    request = _FakeRequest("172.20.0.3", {"x-forwarded-for": "198.51.100.7"})

    assert resolve_client_ip(request, networks=NETWORKS) == "198.51.100.7"


def test_the_rightmost_untrusted_address_wins():
    """The chain is walked from the right: the first address that is not
    a proxy is the closest one to the client."""
    request = _FakeRequest(
        "172.20.0.3",
        {"x-forwarded-for": "198.51.100.7, 172.18.0.5"},
    )

    assert resolve_client_ip(request, networks=NETWORKS) == "198.51.100.7"


def test_a_forged_header_by_an_untrusted_peer_cannot_change_the_address():
    request = _FakeRequest(
        "203.0.113.9",
        {"x-forwarded-for": "10.0.0.1, 198.51.100.7"},
    )

    assert resolve_client_ip(request, networks=NETWORKS) == "203.0.113.9"


def test_a_chain_of_only_trusted_proxies_falls_back_to_the_leftmost():
    request = _FakeRequest(
        "172.20.0.3",
        {"x-forwarded-for": "10.0.0.1, 172.18.0.5"},
    )

    assert resolve_client_ip(request, networks=NETWORKS) == "10.0.0.1"


def test_missing_header_falls_back_to_the_peer():
    request = _FakeRequest("172.20.0.3")

    assert resolve_client_ip(request, networks=NETWORKS) == "172.20.0.3"


def test_empty_header_falls_back_to_the_peer():
    request = _FakeRequest("172.20.0.3", {"x-forwarded-for": "   "})

    assert resolve_client_ip(request, networks=NETWORKS) == "172.20.0.3"


def test_missing_client_falls_back_to_unknown():
    request = _FakeRequest(None, {"x-forwarded-for": "198.51.100.7"})

    assert resolve_client_ip(request, networks=NETWORKS) == "unknown"


def test_trusted_proxy_networks_parses_the_setting(monkeypatch):
    monkeypatch.setattr(
        "courtpay.shared.client_ip.settings",
        type("S", (), {"TRUSTED_PROXY_CIDRS": "172.16.0.0/12, 10.0.0.0/8"}),
    )

    networks = trusted_proxy_networks()

    assert len(networks) == 2
    assert ipaddress.ip_address("172.20.0.1") in networks[0]
    assert ipaddress.ip_address("10.1.2.3") in networks[1]


def test_trusted_proxy_networks_skips_malformed_entries(monkeypatch):
    monkeypatch.setattr(
        "courtpay.shared.client_ip.settings",
        type("S", (), {"TRUSTED_PROXY_CIDRS": "not-an-ip, 10.0.0.0/8"}),
    )

    networks = trusted_proxy_networks()

    assert len(networks) == 1


def test_trusted_proxy_networks_is_empty_when_unset(monkeypatch):
    monkeypatch.setattr(
        "courtpay.shared.client_ip.settings",
        type("S", (), {"TRUSTED_PROXY_CIDRS": ""}),
    )

    assert trusted_proxy_networks() == []
