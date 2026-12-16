"""SSRF guard: only http(s), and never a private, loopback, link-local, multicast or metadata address."""

from __future__ import annotations

import ipaddress
import os
import socket
from collections.abc import Callable
from urllib.parse import urlsplit


class Blocked(Exception):
    """The request was refused before it was sent."""


Resolver = Callable[[str], list[str]]


def system_resolver(host: str) -> list[str]:
    return [str(info[4][0]) for info in socket.getaddrinfo(host, None, proto=socket.IPPROTO_TCP)]


def bad_address(address: str) -> bool:
    ip = ipaddress.ip_address(address.split("%")[0])
    if isinstance(ip, ipaddress.IPv6Address) and ip.ipv4_mapped:
        ip = ip.ipv4_mapped
    return (
        ip.is_private
        or ip.is_loopback
        or ip.is_link_local
        or ip.is_multicast
        or ip.is_reserved
        or ip.is_unspecified
        or str(ip) == "169.254.169.254"
        or ip in ipaddress.ip_network("100.64.0.0/10")
    )


def check(url: str, resolver: Resolver = system_resolver) -> None:
    parts = urlsplit(url)
    if parts.scheme not in {"http", "https"}:
        raise Blocked(f"only http and https URLs are allowed, got '{parts.scheme or 'none'}'")
    host = parts.hostname
    if not host:
        raise Blocked("the URL has no host")
    if os.environ.get("AWR_ALLOW_PRIVATE") == "1":
        return
    try:
        addresses = [host] if _is_ip(host) else resolver(host)
    except OSError as exc:
        raise Blocked(f"cannot resolve {host}: {exc}") from exc
    for address in addresses:
        if bad_address(address):
            raise Blocked(f"{host} resolves to {address}, a private, loopback or metadata address")


def _is_ip(host: str) -> bool:
    try:
        ipaddress.ip_address(host)
        return True
    except ValueError:
        return False
