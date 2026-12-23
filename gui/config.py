"""
config.py — โหลด/บันทึกค่าตั้งค่าของ GUI เอง (ไม่ใช่ config ของ MICROSOC backend)

เก็บแค่: project_dir, db_file, export_dir ล่าสุดที่ผู้ใช้ตั้งไว้ใน GUI
บันทึกไว้ที่ ~/.microsoc_gui_config.json — ไฟล์นี้ไม่เคยเก็บ secret ใดๆ
(ไม่เก็บ API key / bot token เด็ดขาด — ค่าพวกนั้นอ่านจาก telegram.env /
ip_intel.env โดยตัว bash script เองเท่านั้น ตามพฤติกรรมเดิมของระบบ)
"""
from __future__ import annotations

import json
import os
from pathlib import Path

CONFIG_PATH = Path.home() / ".microsoc_gui_config.json"

DEFAULTS = {
    "project_dir": str(Path.cwd()),
    "db_file": "microsoc.db",
    "export_dir": "exports",
    "dashboard_file": "dashboard.html",
    "ip_investigation_file": "ip_investigation.html",
    # Log collection is deliberately opt-in.  Scheduled runs use the existing
    # microsoc_remote/microsoc_cron.sh workflow, which keeps Auto-Ban off.
    "log_collection_mode": "manual",
}


def load_config() -> dict:
    cfg = dict(DEFAULTS)
    if CONFIG_PATH.exists():
        try:
            with open(CONFIG_PATH, "r", encoding="utf-8") as f:
                saved = json.load(f)
            if isinstance(saved, dict):
                cfg.update({k: v for k, v in saved.items() if k in DEFAULTS})
        except (OSError, json.JSONDecodeError):
            pass
    return cfg


def save_config(cfg: dict) -> None:
    try:
        with open(CONFIG_PATH, "w", encoding="utf-8") as f:
            json.dump({k: cfg.get(k, v) for k, v in DEFAULTS.items()}, f,
                       indent=2, ensure_ascii=False)
    except OSError:
        pass


def resolve_path(project_dir: str, maybe_relative: str) -> str:
    """ถ้า path เป็น relative ให้ประกอบกับ project_dir; ถ้า absolute ใช้ตรงๆ"""
    if not maybe_relative:
        return maybe_relative
    p = Path(maybe_relative)
    if p.is_absolute():
        return str(p)
    return str(Path(project_dir) / p)
