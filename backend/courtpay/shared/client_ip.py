"""Client IP resolution for requests that arrive through a reverse proxy.

The API is served by nginx in every compose environment, so the socket
peer is the proxy container, not the browser. A rate limiter that keys on
the peer address would then treat every visitor of a tenant as one
client: the per-IP window would collapse into a per-member window, the
audit rows would all carry the proxy address, and the account-lockout
counter could never be reached (it needs attempts from distinct
addresses).

The proxy sets ``X-Forwarded-For`` to the chain of addresses the request
came through. This module picks the real client out of that chain — but
only when the peer itself is a trusted proxy. A header is only believed
when it was written by something we control, otherwise anyone could
forge an address and defeat the limiter (or lock out a victim member by
flooding their account from forged addresses).
"""

from __future__ import annotations

import ipaddress

from fastapi import Request

from courtpay.config import settings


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

    An empty setting trusts nobody: the peer address is used as-is, which
    is the safe default for a deployment that is not behind a proxy.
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


def _client_from_forwarded_chain(
    chain: list[str],
    networks: list[ipaddress.IPv4Network | ipaddress.IPv6Network],
) -> str:
    """Pick the closest untrusted address from an X-Forwarded-For chain."""
    for address in reversed(chain):
        if not _is_trusted(address, networks):
            return address
    # Every address in the chain is a trusted proxy — the leftmost one is
    # the closest thing to a client address we have.
    return chain[0]


def _peer_address(request: Request) -> str:
    """Return the socket peer address, or ``"unknown"`` when there is none."""
    host = request.client.host if request.client else None
    return host or "unknown"


def _forwarded_chain(request: Request) -> list[str]:
    """Return the ``X-Forwarded-For`` chain of the request (empty when absent)."""
    forwarded_for = request.headers.get("x-forwarded-for")
    if not forwarded_for:
        return []
    return [part.strip() for part in forwarded_for.split(",") if part.strip()]


def resolve_client_ip(
    request: Request,
    networks: list[ipaddress.IPv4Network | ipaddress.IPv6Network] | None = None,
) -> str:
    """Return the address of the real client behind the proxy.

    The peer address is returned unless the peer is a trusted proxy and
    the request carries an ``X-Forwarded-For`` chain. The chain is walked
    from right to left and the first address that is not itself a trusted
    proxy wins — that is the closest address to the client that we did not
    let anyone forge.
    """
    peer = _peer_address(request)
    if networks is None:
        networks = trusted_proxy_networks()
    if not networks:
        return peer
    if not _is_trusted(peer, networks):
        # The peer is not a proxy we trust, so its header is not evidence.
        return peer

    chain = _forwarded_chain(request)
    if not chain:
        return peer

    return _client_from_forwarded_chain(chain, networks)
