"""Client IP resolution for requests that arrive through the ingress proxy.

Every deployment serves the API behind nginx, so the socket peer is always
the proxy container, not the browser. The proxy resolves the real client
(optionally with nginx's ``real_ip`` module when a CDN or L4 balancer sits in
front) and writes it to a dedicated header. This module reads that header —
but only when the request also carries the shared proxy secret.

Why a dedicated header and a secret instead of parsing ``X-Forwarded-For``:

- ``X-Forwarded-For`` is a client-controlled chain. Walking it is only safe
  when the rightmost address is an untrusted client address, which is not
  true on Docker Desktop (the peer is the bridge gateway) or behind another
  proxy whose address is in a trusted CIDR. In those topologies the walk
  reaches a value the client wrote, and the rate limiter silently keys on an
  attacker-chosen address.
- nginx overwrites ``X-Client-IP`` with the address it resolved, and stamps
  ``X-Proxy-Auth`` with the shared secret. A client can send either header,
  but cannot know the secret, so the backend ignores its values.
- If the secret is unset, the resolver fails closed: it uses the socket peer.
  That degrades to one shared bucket behind the proxy, but never lets a
  caller choose their bucket.

``TRUSTED_PROXY_CIDRS`` remains available as an optional second gate (pin it
to the proxy network). The token is the primary trust anchor because it is
independent of the container IP, which changes across restarts and
deployments.
"""

from __future__ import annotations

import hmac
import ipaddress

from fastapi import Request

from courtpay.config import settings

CLIENT_IP_HEADER = "x-client-ip"
PROXY_AUTH_HEADER = "x-proxy-auth"


def _parse_network(
    candidate: str,
) -> ipaddress.IPv4Network | ipaddress.IPv6Network | None:
    """Parse one CIDR entry, or ``None`` when it is malformed."""
    try:
        return ipaddress.ip_network(candidate, strict=False)
    except ValueError:
        # A malformed entry must not silently widen the trust: skip it.
        return None


def _parse_networks(raw: str) -> list[ipaddress.IPv4Network | ipaddress.IPv6Network]:
    """Parse a comma-separated list of CIDR entries."""
    networks: list[ipaddress.IPv4Network | ipaddress.IPv6Network] = []
    for chunk in raw.split(","):
        candidate = chunk.strip()
        if not candidate:
            continue
        network = _parse_network(candidate)
        if network is not None:
            networks.append(network)
    return networks


def trusted_proxy_networks() -> list[ipaddress.IPv4Network | ipaddress.IPv6Network]:
    """Parse ``TRUSTED_PROXY_CIDRS`` into networks.

    Empty means "no CIDR check": the proxy secret alone decides whether a
    forwarded address is trusted.
    """
    raw = (settings.TRUSTED_PROXY_CIDRS or "").strip()
    if not raw:
        return []
    return _parse_networks(raw)


def _is_trusted(address: str, networks: list) -> bool:
    try:
        ip = ipaddress.ip_address(address)
    except ValueError:
        return False
    return any(ip in network for network in networks)


def _peer_address(request: Request) -> str:
    """Return the socket peer address, or ``"unknown"`` when there is none."""
    host = request.client.host if request.client else None
    return host or "unknown"


def _valid_ip(value: str | None) -> str | None:
    """Return the canonical form of a single IP address, or ``None``.

    A comma means the sender wrote a chain; a proxy that overwrites the
    header writes exactly one address, so a chain is not evidence.
    """
    if not value:
        return None
    candidate = value.strip()
    if not candidate or "," in candidate:
        return None
    try:
        return str(ipaddress.ip_address(candidate))
    except ValueError:
        return None


def _proxy_token_matches(request: Request) -> bool:
    """Whether the request carries the configured proxy secret."""
    expected = (getattr(settings, "PROXY_AUTH_TOKEN", "") or "").strip()
    if not expected:
        return False
    presented = request.headers.get(PROXY_AUTH_HEADER, "")
    return hmac.compare_digest(presented, expected)


def resolve_client_ip(
    request: Request,
    networks: list[ipaddress.IPv4Network | ipaddress.IPv6Network] | None = None,
) -> str:
    """Return the address of the real client behind the ingress proxy.

    The socket peer is returned unless the request carries the proxy secret
    (and, when configured, the peer is in a trusted proxy network) and a
    valid ``X-Client-IP``. ``X-Forwarded-For`` is deliberately ignored: it is
    a client-controlled chain, and nginx writes the resolved address to the
    dedicated header instead.
    """
    peer = _peer_address(request)
    if peer == "unknown":
        return peer
    if not _proxy_token_matches(request):
        return peer

    if networks is None:
        networks = trusted_proxy_networks()
    if networks and not _is_trusted(peer, networks):
        return peer

    return _valid_ip(request.headers.get(CLIENT_IP_HEADER)) or peer
