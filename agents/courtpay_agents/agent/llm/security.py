"""Outbound URL safety for user-supplied provider endpoints."""

from __future__ import annotations

import ipaddress
import socket
from collections.abc import Iterable
from urllib.parse import urlsplit

from courtpay_agents.agent.llm.domain import LLMConfigError


class NetworkBaseUrlGuard:
    """Allow HTTPS endpoints, with an explicit allowlist for local providers.

    The guard resolves hostnames before accepting them, so a public-looking
    hostname that resolves to a private address is still rejected.
    """

    def __init__(
        self,
        *,
        allowed_hosts: Iterable[str] = (),
        resolver=socket.getaddrinfo,
    ) -> None:
        self._allowed_hosts = {host.lower() for host in allowed_hosts}
        self._resolve = resolver

    def validate(self, url: str, *, field: str = "api_base") -> None:
        try:
            parsed = urlsplit(url)
        except ValueError as exc:
            raise self._error(field, "Enter a valid URL.") from exc

        if not parsed.scheme or not parsed.hostname:
            raise self._error(field, "Enter a complete URL including a host.")

        host = parsed.hostname.lower()
        allowlisted = host in self._allowed_hosts
        if parsed.scheme not in ("http", "https"):
            raise self._error(field, "Only http and https URLs are supported.")
        if parsed.scheme == "http" and not allowlisted:
            raise self._error(
                field, "Use https, or ask an admin to allowlist this local host."
            )
        if parsed.username or parsed.password:
            raise self._error(field, "URLs must not contain credentials.")

        if allowlisted:
            return

        literal = self._as_ip(host)
        if literal is not None:
            if self._is_private(literal):
                raise self._error(field, "Private or local addresses are not allowed.")
            return

        try:
            addresses = self._resolve(host, parsed.port or 443, type=socket.SOCK_STREAM)
        except OSError as exc:
            raise self._error(field, "Could not resolve the provider host.") from exc
        for address in addresses:
            ip = self._as_ip(address[4][0])
            if ip is not None and self._is_private(ip):
                raise self._error(field, "The host resolves to a private address.")

    @staticmethod
    def _as_ip(value: str):
        try:
            return ipaddress.ip_address(value)
        except ValueError:
            return None

    @staticmethod
    def _is_private(ip) -> bool:
        return (
            ip.is_private
            or ip.is_loopback
            or ip.is_link_local
            or ip.is_reserved
            or ip.is_multicast
            or ip.is_unspecified
        )

    @staticmethod
    def _error(field: str, message: str) -> LLMConfigError:
        return LLMConfigError(
            message,
            code="unsafe_provider_url",
            fields={field: message},
        )
