"""Install and inspect the one MICROSOC log-collection cron entry.

The GUI never edits arbitrary crontab lines: it owns only the line marked
``MICROSOC_GUI_LOG_COLLECTION`` and preserves every other user entry.
"""
from __future__ import annotations

import os
import shlex
import shutil
import subprocess
from pathlib import Path

MARKER = "MICROSOC_GUI_LOG_COLLECTION"
MODES = {
    "manual": None,
    "daily": "0 0 * * *",
    # Sunday at midnight is exactly once per seven days and predictable.
    "weekly": "0 0 * * 0",
}


def cron_available() -> bool:
    return shutil.which("crontab") is not None


def _read_crontab() -> list[str]:
    if not cron_available():
        raise RuntimeError("ไม่พบคำสั่ง crontab — ติดตั้ง cron ก่อนใช้งานการตั้งเวลา")
    result = subprocess.run(["crontab", "-l"], text=True, capture_output=True, check=False)
    if result.returncode == 0:
        return result.stdout.splitlines()
    # crontab returns 1 when the current user simply has no crontab yet.
    if "no crontab" in (result.stderr or "").lower():
        return []
    raise RuntimeError((result.stderr or "อ่าน crontab ไม่สำเร็จ").strip())


def configured_mode() -> str:
    try:
        lines = _read_crontab()
    except RuntimeError:
        return "unavailable"
    for line in lines:
        if MARKER not in line:
            continue
        for mode, expr in MODES.items():
            if expr and line.lstrip().startswith(expr):
                return mode
        return "custom"
    return "manual"


def apply_mode(project_dir: str, mode: str) -> None:
    """Replace only the GUI-owned job with the requested schedule."""
    if mode not in MODES:
        raise ValueError("รูปแบบตั้งเวลาไม่ถูกต้อง")
    lines = [line for line in _read_crontab() if MARKER not in line]
    expression = MODES[mode]
    if expression:
        script = Path(project_dir) / "microsoc_remote" / "microsoc_cron.sh"
        if not script.is_file():
            raise RuntimeError(f"ไม่พบสคริปต์ดึง Log: {script}")
        log_file = Path(project_dir) / "microsoc_remote" / "cron.log"
        command = (
            f"/bin/bash {shlex.quote(str(script))} "
            f">> {shlex.quote(str(log_file))} 2>&1 # {MARKER}"
        )
        lines.append(f"{expression} {command}")
    payload = "\n".join(lines) + "\n"
    result = subprocess.run(["crontab", "-"], input=payload, text=True,
                            capture_output=True, check=False)
    if result.returncode != 0:
        raise RuntimeError((result.stderr or "บันทึก crontab ไม่สำเร็จ").strip())


def next_run_hint(mode: str) -> str:
    return {
        "manual": "Manual — เลือกไฟล์และกด Start Analysis เอง",
        "daily": "ทุกวัน เวลา 00:00",
        "weekly": "ทุก 7 วัน — วันอาทิตย์ เวลา 00:00",
        "unavailable": "ไม่พบ crontab",
        "custom": "พบรายการตั้งเวลา MICROSOC ที่กำหนดเอง",
    }.get(mode, "ไม่ทราบสถานะ")
