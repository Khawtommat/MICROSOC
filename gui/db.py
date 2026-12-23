"""
db.py — อ่านข้อมูลจาก microsoc.db แบบ read-only เท่านั้น

กติกา:
  - ไม่มีการ DROP/DELETE/UPDATE ใดๆ ในไฟล์นี้เลย (อ่านอย่างเดียว)
  - เปิด connection แบบ read-only (file: URI mode=ro) เพื่อกันการเขียนพลาด
  - เช็คว่าตาราง/คอลัมน์มีอยู่จริงก่อน query เสมอ (DB อาจยังไม่ถูกสร้าง
    โดย script ใดเลย หรือสร้างจาก schema คนละเวอร์ชัน)
  - ถ้าไม่มีตาราง/ไม่มีข้อมูล ให้คืนค่า None/[] แล้วให้ชั้น UI แสดง
    "No Data" เอง — ห้าม fabricate ข้อมูลตัวอย่างเด็ดขาด
"""
from __future__ import annotations

import os
import sqlite3
from contextlib import contextmanager
from typing import List, Optional, Sequence


class DBUnavailable(Exception):
    """DB file ไม่มีอยู่ หรือเปิดไม่ได้"""


@contextmanager
def ro_connect(db_path: str):
    if not db_path or not os.path.isfile(db_path):
        raise DBUnavailable(f"ไม่พบไฟล์ฐานข้อมูล: {db_path}")
    uri = f"file:{os.path.abspath(db_path)}?mode=ro"
    conn = sqlite3.connect(uri, uri=True, timeout=5)
    conn.row_factory = sqlite3.Row
    try:
        yield conn
    finally:
        conn.close()


def table_exists(conn: sqlite3.Connection, name: str) -> bool:
    cur = conn.execute(
        "SELECT 1 FROM sqlite_master WHERE type='table' AND name=? LIMIT 1", (name,)
    )
    return cur.fetchone() is not None


def _safe_scalar(conn, sql: str, params: Sequence = ()) -> Optional[int]:
    try:
        cur = conn.execute(sql, params)
        row = cur.fetchone()
        return row[0] if row else None
    except sqlite3.Error:
        return None


def _safe_rows(conn, sql: str, params: Sequence = ()) -> List[sqlite3.Row]:
    try:
        cur = conn.execute(sql, params)
        return cur.fetchall()
    except sqlite3.Error:
        return []


# ---------------------------------------------------------------------
# Overview
# ---------------------------------------------------------------------
def get_overview_stats(db_path: str) -> dict:
    """
    คืนค่า dict ของสถิติภาพรวม — key ใดไม่มีข้อมูล/ไม่มีตารางจะเป็น None
    (ชั้น UI ต้องแสดง 'No Data' เองเมื่อเจอ None ไม่ใช่เติม 0 มั่ว)
    """
    stats = {
        "total_events": None,
        "unique_ips_detected": None,
        "banned_ips": None,
        "open_ports": None,
        "targets_scanned": None,
        "last_scan_at": None,
        "last_log_scan_at": None,
    }
    try:
        with ro_connect(db_path) as conn:
            if table_exists(conn, "ips_logs"):
                stats["total_events"] = _safe_scalar(conn, "SELECT COUNT(*) FROM ips_logs")
                stats["unique_ips_detected"] = _safe_scalar(
                    conn, "SELECT COUNT(DISTINCT ip) FROM ips_logs"
                )
                stats["banned_ips"] = _safe_scalar(
                    conn, "SELECT COUNT(DISTINCT ip) FROM ips_logs WHERE action='banned'"
                )
                stats["last_log_scan_at"] = _safe_scalar(
                    conn, "SELECT MAX(detected_at) FROM ips_logs"
                )
            if table_exists(conn, "recon_assets"):
                stats["open_ports"] = _safe_scalar(
                    conn, "SELECT COUNT(*) FROM recon_assets WHERE state='open'"
                )
            if table_exists(conn, "recon_scans"):
                stats["targets_scanned"] = _safe_scalar(
                    conn, "SELECT COUNT(DISTINCT target) FROM recon_scans"
                )
                stats["last_scan_at"] = _safe_scalar(
                    conn, "SELECT MAX(scanned_at) FROM recon_scans"
                )
    except DBUnavailable:
        pass
    return stats


def get_recent_scans(db_path: str, limit: int = 10) -> List[sqlite3.Row]:
    try:
        with ro_connect(db_path) as conn:
            if not table_exists(conn, "recon_scans"):
                return []
            return _safe_rows(
                conn,
                """SELECT id, target, scan_type, scan_scope, status,
                          new_ports_count, total_ports, started_at,
                          finished_at, scanned_at
                   FROM recon_scans ORDER BY id DESC LIMIT ?""",
                (limit,),
            )
    except DBUnavailable:
        return []


def get_module_last_run(db_path: str) -> dict:
    """เวลาที่แต่ละ module ทำงานล่าสุด (ใช้โชว์ Module Status บน Overview)"""
    out = {"log_sentinel": None, "smart_recon": None, "ip_intel": None}
    try:
        with ro_connect(db_path) as conn:
            if table_exists(conn, "ips_logs"):
                out["log_sentinel"] = _safe_scalar(conn, "SELECT MAX(detected_at) FROM ips_logs")
            if table_exists(conn, "recon_scans"):
                out["smart_recon"] = _safe_scalar(conn, "SELECT MAX(scanned_at) FROM recon_scans")
            if table_exists(conn, "ip_investigation_history"):
                out["ip_intel"] = _safe_scalar(
                    conn, "SELECT MAX(performed_at) FROM ip_investigation_history"
                )
    except DBUnavailable:
        pass
    return out


# ---------------------------------------------------------------------
# Log Analysis
# ---------------------------------------------------------------------
def get_ips_logs(db_path: str, limit: int = 100) -> List[sqlite3.Row]:
    try:
        with ro_connect(db_path) as conn:
            if not table_exists(conn, "ips_logs"):
                return []
            return _safe_rows(
                conn,
                """SELECT id, ip, fail_count, window_seconds, source_log,
                          action, detected_at, banned_at
                   FROM ips_logs ORDER BY id DESC LIMIT ?""",
                (limit,),
            )
    except DBUnavailable:
        return []


# ---------------------------------------------------------------------
# Network Recon
# ---------------------------------------------------------------------
def get_recon_assets(db_path: str, target: Optional[str] = None,
                      limit: int = 300) -> List[sqlite3.Row]:
    try:
        with ro_connect(db_path) as conn:
            if not table_exists(conn, "recon_assets"):
                return []
            if target:
                return _safe_rows(
                    conn,
                    """SELECT target, port, protocol, service, version_info, state,
                              first_seen, last_seen, last_checked_at, is_new
                       FROM recon_assets WHERE target=? ORDER BY port LIMIT ?""",
                    (target, limit),
                )
            return _safe_rows(
                conn,
                """SELECT target, port, protocol, service, version_info, state,
                          first_seen, last_seen, last_checked_at, is_new
                   FROM recon_assets ORDER BY last_seen DESC LIMIT ?""",
                (limit,),
            )
    except DBUnavailable:
        return []


def get_web_recon_results(db_path: str, target: Optional[str] = None,
                           limit: int = 100) -> List[sqlite3.Row]:
    try:
        with ro_connect(db_path) as conn:
            if not table_exists(conn, "web_recon_results"):
                return []
            if target:
                return _safe_rows(
                    conn,
                    """SELECT target, url, tool, status, findings_count, summary,
                              report_path, started_at, finished_at, error_message
                       FROM web_recon_results WHERE target=? ORDER BY id DESC LIMIT ?""",
                    (target, limit),
                )
            return _safe_rows(
                conn,
                """SELECT target, url, tool, status, findings_count, summary,
                          report_path, started_at, finished_at, error_message
                   FROM web_recon_results ORDER BY id DESC LIMIT ?""",
                (limit,),
            )
    except DBUnavailable:
        return []


def get_known_targets(db_path: str) -> List[str]:
    try:
        with ro_connect(db_path) as conn:
            if not table_exists(conn, "recon_scans"):
                return []
            rows = _safe_rows(
                conn, "SELECT DISTINCT target FROM recon_scans ORDER BY target"
            )
            return [r["target"] for r in rows]
    except DBUnavailable:
        return []


# ---------------------------------------------------------------------
# IP Intelligence
# ---------------------------------------------------------------------
def get_known_ips(db_path: str, limit: int = 200) -> List[str]:
    try:
        with ro_connect(db_path) as conn:
            if not table_exists(conn, "ips_logs"):
                return []
            rows = _safe_rows(
                conn,
                """SELECT ip, MAX(detected_at) AS last_seen FROM ips_logs
                   GROUP BY ip ORDER BY last_seen DESC LIMIT ?""",
                (limit,),
            )
            return [r["ip"] for r in rows]
    except DBUnavailable:
        return []


def get_ip_intelligence(db_path: str, ip: str) -> Optional[sqlite3.Row]:
    try:
        with ro_connect(db_path) as conn:
            if not table_exists(conn, "ip_intelligence"):
                return None
            rows = _safe_rows(
                conn, "SELECT * FROM ip_intelligence WHERE ip=?", (ip,)
            )
            return rows[0] if rows else None
    except DBUnavailable:
        return None


def get_ip_reputation(db_path: str, ip: str) -> List[sqlite3.Row]:
    try:
        with ro_connect(db_path) as conn:
            if not table_exists(conn, "ip_reputation"):
                return []
            return _safe_rows(
                conn,
                """SELECT * FROM ip_reputation WHERE ip=? ORDER BY fetched_at DESC""",
                (ip,),
            )
    except DBUnavailable:
        return []


def get_ip_risk_latest(db_path: str, ip: str) -> Optional[sqlite3.Row]:
    try:
        with ro_connect(db_path) as conn:
            if not table_exists(conn, "ip_risk_assessments"):
                return None
            rows = _safe_rows(
                conn,
                """SELECT * FROM ip_risk_assessments WHERE ip=?
                   ORDER BY assessed_at DESC LIMIT 1""",
                (ip,),
            )
            return rows[0] if rows else None
    except DBUnavailable:
        return None


def get_all_investigated_ips(db_path: str, limit: int = 200) -> List[sqlite3.Row]:
    """ใช้แสดงตารางสรุปในหน้า IP Intelligence: IP + risk ล่าสุด + country"""
    try:
        with ro_connect(db_path) as conn:
            if not table_exists(conn, "ip_intelligence"):
                return []
            sql = "SELECT ip, country, as_org, status, fetched_at FROM ip_intelligence"
            if table_exists(conn, "ip_risk_assessments"):
                sql = """
                    SELECT i.ip, i.country, i.as_org, i.status, i.fetched_at,
                           r.risk_score, r.risk_level
                    FROM ip_intelligence i
                    LEFT JOIN (
                        SELECT ip, risk_score, risk_level, assessed_at,
                               ROW_NUMBER() OVER (PARTITION BY ip ORDER BY assessed_at DESC) rn
                        FROM ip_risk_assessments
                    ) r ON r.ip = i.ip AND r.rn = 1
                """
            sql += " ORDER BY i.fetched_at DESC LIMIT ?"
            return _safe_rows(conn, sql, (limit,))
    except DBUnavailable:
        return []


# ---------------------------------------------------------------------
# Reports
# ---------------------------------------------------------------------
def get_schema_summary(db_path: str) -> List[str]:
    """รายชื่อตารางที่มีอยู่จริงใน DB ตอนนี้ — ใช้ตรวจสอบก่อนเขียน SQL อื่นๆ"""
    try:
        with ro_connect(db_path) as conn:
            rows = _safe_rows(
                conn,
                "SELECT name FROM sqlite_master WHERE type='table' "
                "AND name NOT LIKE 'sqlite_%' ORDER BY name",
            )
            return [r["name"] for r in rows]
    except DBUnavailable:
        return []
