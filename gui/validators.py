"""
validators.py — ตรวจสอบ input ทุกช่องก่อนเรียก subprocess จริง
(ตามข้อกำหนด Security Requirements ข้อ "ตรวจสอบ Input ทุกช่องก่อนเรียกใช้งาน")
"""
from __future__ import annotations

import ipaddress
import re

_HOSTNAME_RE = re.compile(
    r"^(?=.{1,253}$)(?!-)[A-Za-z0-9-]{1,63}(?<!-)"
    r"(\.(?!-)[A-Za-z0-9-]{1,63}(?<!-))*$"
)


def is_valid_ip(value: str) -> bool:
    try:
        ipaddress.ip_address(value.strip())
        return True
    except ValueError:
        return False


def is_valid_target(value: str) -> bool:
    """ยอมรับ IPv4/IPv6, CIDR, หรือ hostname/domain ที่หน้าตาถูกต้อง"""
    value = (value or "").strip()
    if not value:
        return False
    try:
        ipaddress.ip_address(value)
        return True
    except ValueError:
        pass
    try:
        ipaddress.ip_network(value, strict=False)
        return True
    except ValueError:
        pass
    return bool(_HOSTNAME_RE.match(value))


def is_positive_int(value: str) -> bool:
    return value.strip().isdigit() and int(value.strip()) > 0


def is_non_negative_int(value: str) -> bool:
    return value.strip().isdigit()
