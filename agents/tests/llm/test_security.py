import socket

import pytest

from courtpay_agents.agent.llm.domain import LLMConfigError
from courtpay_agents.agent.llm.security import NetworkBaseUrlGuard


def _resolve_public(host, port, **kwargs):
    return [(socket.AF_INET, socket.SOCK_STREAM, 6, "", ("93.184.216.34", port))]


def _resolve_private(host, port, **kwargs):
    return [(socket.AF_INET, socket.SOCK_STREAM, 6, "", ("10.0.0.5", port))]


def test_https_public_host_is_allowed():
    NetworkBaseUrlGuard(resolver=_resolve_public).validate("https://api.example.com/v1")


def test_http_is_rejected_unless_allowlisted():
    with pytest.raises(LLMConfigError):
        NetworkBaseUrlGuard(resolver=_resolve_public).validate("http://api.example.com")


def test_loopback_and_private_literals_are_rejected():
    guard = NetworkBaseUrlGuard(resolver=_resolve_public)
    for url in ("https://127.0.0.1", "https://10.0.0.1", "https://169.254.169.254"):
        with pytest.raises(LLMConfigError):
            guard.validate(url)


def test_public_name_resolving_private_is_rejected():
    with pytest.raises(LLMConfigError):
        NetworkBaseUrlGuard(resolver=_resolve_private).validate("https://rebind.example.com")


def test_allowlisted_local_host_may_use_http():
    NetworkBaseUrlGuard(
        allowed_hosts=["host.docker.internal"], resolver=_resolve_public
    ).validate("http://host.docker.internal:11434")


def test_credentials_in_url_are_rejected():
    with pytest.raises(LLMConfigError):
        NetworkBaseUrlGuard(resolver=_resolve_public).validate(
            "https://user:pass@api.example.com"
        )
