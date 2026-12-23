"""
dependency_check.py — ตรวจสอบเครื่องมือที่จำเป็น/ไม่บังคับ และไฟล์ตั้งค่า

สำคัญ: ฟังก์ชันในไฟล์นี้ตรวจสอบแค่ "มีไฟล์ไหม / ตั้งค่าคีย์ที่จำเป็นไว้
หรือยัง" เท่านั้น — ไม่มีการอ่านค่า token/API key ออกมาแสดงบนหน้าจอ
หรือ log ใดๆ ทั้งสิ้น ตามข้อกำหนดด้านความปลอดภัยของโปรเจกต์
"""
from __future__ import annotations

import os
import re
import shutil
from dataclasses import dataclass
from typing import List, Optional

REQUIRED_TOOLS = ["python3", "bash", "sqlite3", "nmap"]
OPTIONAL_TOOLS = ["gobuster", "nikto", "curl", "iptables", "ip6tables"]

REQUIRED_SCRIPTS = [
    "MICROSOC.sh", "Log_Sentinel.sh", "Smart_Recon.sh", "Micro_SOC_Report.sh",
]
OPTIONAL_SCRIPTS = ["IP_Intel.sh"]

INSTALL_HINTS = {
    "nmap": "sudo apt install nmap",
    "gobuster": "sudo apt install gobuster",
    "nikto": "sudo apt install nikto",
    "curl": "sudo apt install curl",
    "sqlite3": "sudo apt install sqlite3",
    "iptables": "sudo apt install iptables",
    "ip6tables": "sudo apt install iptables  # ip6tables มากับแพ็กเกจเดียวกัน",
    "bash": "sudo apt install bash",
    "python3": "sudo apt install python3",
}


@dataclass
class ToolStatus:
    name: str
    found: bool
    path: Optional[str]
    required: bool
    hint: str = ""


def check_tools() -> List[ToolStatus]:
    results: List[ToolStatus] = []
    for name in REQUIRED_TOOLS:
        path = shutil.which(name)
        results.append(ToolStatus(name, path is not None, path, True,
                                   INSTALL_HINTS.get(name, "")))
    for name in OPTIONAL_TOOLS:
        path = shutil.which(name)
        results.append(ToolStatus(name, path is not None, path, False,
                                   INSTALL_HINTS.get(name, "")))
    return results


@dataclass
class ScriptStatus:
    name: str
    found: bool
    executable: bool
    required: bool


def check_scripts(project_dir: str) -> List[ScriptStatus]:
    results: List[ScriptStatus] = []
    for name in REQUIRED_SCRIPTS:
        p = os.path.join(project_dir, name)
        found = os.path.isfile(p)
        results.append(ScriptStatus(name, found, found and os.access(p, os.X_OK), True))
    for name in OPTIONAL_SCRIPTS:
        p = os.path.join(project_dir, name)
        found = os.path.isfile(p)
        results.append(ScriptStatus(name, found, found and os.access(p, os.X_OK), False))
    return results


@dataclass
class EnvFileStatus:
    label: str
    file_path: str
    file_found: bool
    keys_present: List[str]
    keys_missing: List[str]
    note: str = ""


def _scan_env_keys(path: str, required_keys: List[str]) -> List[str]:
    """
    คืนรายชื่อ key ที่ถูก "ตั้งค่าไว้" (ไม่ใช่ค่าว่าง) ในไฟล์ .env
    อ่านแค่ชื่อ key ด้านซ้ายของเครื่องหมาย '=' เท่านั้น ไม่เก็บ/คืนค่าทางขวา
    """
    present = []
    if not os.path.isfile(path):
        return present
    try:
        with open(path, "r", encoding="utf-8", errors="ignore") as f:
            content = f.read()
    except OSError:
        return present
    for key in required_keys:
        m = re.search(rf'^\s*(?:export\s+)?{re.escape(key)}\s*=\s*(.+)$',
                       content, re.MULTILINE)
        if m:
            value = m.group(1).strip().strip('"').strip("'")
            if value:
                present.append(key)
    return present


def check_telegram_config(project_dir: str) -> EnvFileStatus:
    path = os.path.join(project_dir, "telegram.env")
    required = ["TELEGRAM_BOT_TOKEN", "TELEGRAM_CHAT_ID"]
    present = _scan_env_keys(path, required)
    # env var ที่ export ไว้ใน shell ปัจจุบันก็นับว่า "ตั้งค่าแล้ว" เช่นกัน
    for key in required:
        if key not in present and os.environ.get(key):
            present.append(key)
    missing = [k for k in required if k not in present]
    return EnvFileStatus(
        label="Telegram",
        file_path=path,
        file_found=os.path.isfile(path),
        keys_present=present,
        keys_missing=missing,
        note="ไม่พบไฟล์ telegram.env และไม่มี env var ตั้งไว้ — ฟีเจอร์แจ้งเตือน "
             "Telegram จะถูกข้ามโดยอัตโนมัติ (ไม่ใช่ error)" if not present else "",
    )


def check_abuseipdb_config(project_dir: str) -> EnvFileStatus:
    path = os.path.join(project_dir, "ip_intel.env")
    required = ["ABUSEIPDB_API_KEY"]
    present = _scan_env_keys(path, required)
    for key in required:
        if key not in present and os.environ.get(key):
            present.append(key)
    missing = [k for k in required if k not in present]
    return EnvFileStatus(
        label="AbuseIPDB",
        file_path=path,
        file_found=os.path.isfile(path),
        keys_present=present,
        keys_missing=missing,
        note="ไม่พบ ABUSEIPDB_API_KEY — IP_Intel.sh จะยังทำงานได้ด้วย RDAP/GeoIP "
             "เพียงอย่างเดียว (ไม่มี Reputation Score)" if not present else "",
    )


def is_root() -> bool:
    try:
        return os.geteuid() == 0
    except AttributeError:
        return False
