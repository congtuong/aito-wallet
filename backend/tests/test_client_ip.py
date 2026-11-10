"""Client IP resolution behind the ingress proxy.

The API is served through nginx, so the socket peer is the proxy. The rate
limiter and the audit trail need the real client address, but only when the
request was written by our ingress: nginx overwrites ``X-Client-IP`` and
stamps a shared secret into ``X-Proxy-Auth``. A client can send either
header; neither is believed without the secret.
"""

from __future__ import annotations

import ipaddress

import pytest

from courtpay.shared.client_ip import resolve_client_ip, trusted_proxy_networks

TOKEN = "test-proxy-secret"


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


def _settings(token: str = TOKEN, cidrs: str = ""):
    return type(
        "S",
        (),
        {"PROXY_AUTH_TOKEN": token, "TRUSTED_PROXY_CIDRS": cidrs},
    )


def _trust(monkeypatch, token: str = TOKEN, cidrs: str = ""):
    monkeypatch.setattr(
        "courtpay.shared.client_ip.settings", _settings(token=token, cidrs=cidrs)
    )


def test_the_proxy_secret_authorises_the_forwarded_address(monkeypatch):
    _trust(monkeypatch)
    request = _FakeRequest(
        "172.20.0.3",
        {"x-proxy-auth": TOKEN, "x-client-ip": "198.51.100.7"},
    )

    assert resolve_client_ip(request, networks=[]) == "198.51.100.7"


def test_a_forged_client_ip_without_the_secret_is_ignored(monkeypatch):
    _trust(monkeypatch)
    request = _FakeRequest(
        "203.0.113.9",
        {"x-client-ip": "198.51.100.7"},
    )

    assert resolve_client_ip(request, networks=[]) == "203.0.113.9"


def test_a_wrong_secret_is_ignored(monkeypatch):
    _trust(monkeypatch)
    request = _FakeRequest(
        "203.0.113.9",
        {"x-proxy-auth": "not-the-secret", "x-client-ip": "198.51.100.7"},
    )

    assert resolve_client_ip(request, networks=[]) == "203.0.113.9"


def test_without_a_configured_secret_every_forwarded_address_is_ignored(monkeypatch):
    """Fail closed: no secret means the proxy's header is not evidence."""
    _trust(monkeypatch, token="")
    request = _FakeRequest(
        "172.20.0.3",
        {"x-proxy-auth": "", "x-client-ip": "198.51.100.7"},
    )

    assert resolve_client_ip(request, networks=[]) == "172.20.0.3"


def test_x_forwarded_for_is_not_used_for_identity(monkeypatch):
    """XFF is a client-controlled chain; only ``X-Client-IP`` counts."""
    _trust(monkeypatch)
    request = _FakeRequest(
        "172.20.0.3",
        {"x-proxy-auth": TOKEN, "x-forwarded-for": "198.51.100.7"},
    )

    assert resolve_client_ip(request, networks=[]) == "172.20.0.3"


def test_a_chain_in_the_client_ip_header_is_rejected(monkeypatch):
    _trust(monkeypatch)
    request = _FakeRequest(
        "172.20.0.3",
        {"x-proxy-auth": TOKEN, "x-client-ip": "198.51.100.7, 203.0.113.9"},
    )

    assert resolve_client_ip(request, networks=[]) == "172.20.0.3"


def test_an_invalid_client_ip_falls_back_to_the_peer(monkeypatch):
    _trust(monkeypatch)
    request = _FakeRequest(
        "172.20.0.3",
        {"x-proxy-auth": TOKEN, "x-client-ip": "not-an-ip"},
    )

    assert resolve_client_ip(request, networks=[]) == "172.20.0.3"


def test_optional_cidr_gate_rejects_an_untrusted_peer(monkeypatch):
    _trust(monkeypatch)
    request = _FakeRequest(
        "203.0.113.9",
        {"x-proxy-auth": TOKEN, "x-client-ip": "198.51.100.7"},
    )

    assert resolve_client_ip(request, networks=NETWORKS) == "203.0.113.9"


def test_optional_cidr_gate_accepts_a_trusted_peer(monkeypatch):
    _trust(monkeypatch)
    request = _FakeRequest(
        "172.20.0.3",
        {"x-proxy-auth": TOKEN, "x-client-ip": "198.51.100.7"},
    )

    assert resolve_client_ip(request, networks=NETWORKS) == "198.51.100.7"


def test_missing_client_falls_back_to_unknown(monkeypatch):
    _trust(monkeypatch)
    request = _FakeRequest(
        None,
        {"x-proxy-auth": TOKEN, "x-client-ip": "198.51.100.7"},
    )

    assert resolve_client_ip(request, networks=[]) == "unknown"


def test_trusted_proxy_networks_parses_the_setting(monkeypatch):
    monkeypatch.setattr(
        "courtpay.shared.client_ip.settings",
        _settings(cidrs="172.16.0.0/12, 10.0.0.0/8"),
    )

    networks = trusted_proxy_networks()

    assert len(networks) == 2
    assert ipaddress.ip_address("172.20.0.1") in networks[0]
    assert ipaddress.ip_address("10.1.2.3") in networks[1]


def test_trusted_proxy_networks_skips_malformed_entries(monkeypatch):
    monkeypatch.setattr(
        "courtpay.shared.client_ip.settings",
        _settings(cidrs="not-an-ip, 10.0.0.0/8"),
    )

    assert len(trusted_proxy_networks()) == 1


def test_trusted_proxy_networks_is_empty_when_unset(monkeypatch):
    monkeypatch.setattr(
        "courtpay.shared.client_ip.settings",
        _settings(cidrs=""),
    )

    assert trusted_proxy_networks() == []


@pytest.mark.parametrize("value", ["", "   ", "unknown", "1.2.3.4:80", "::1, 1.2.3.4"])
def test_non_ip_header_values_are_rejected(value, monkeypatch):
    _trust(monkeypatch)
    request = _FakeRequest(
        "172.20.0.3",
        {"x-proxy-auth": TOKEN, "x-client-ip": value},
    )

    assert resolve_client_ip(request, networks=[]) == "172.20.0.3"
