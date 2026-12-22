-- ==========================================================
-- microsoc.db schema (v2)
-- ระบบ Micro-SOC: Log Sentinel (IPS) + Smart Recon (CASM)
--
-- เป้าหมายของ v2 เทียบกับฉบับเดิม:
--   1) แยก "สถานะปัจจุบัน" ของพอร์ต (recon_assets) ออกจาก
--      "ประวัติการสแกนรายครั้ง" (recon_port_history) อย่างชัดเจน
--   2) เพิ่ม scope/สถานะของการสแกน (recon_scans) เพื่อให้ตัวแอป
--      ตัดสินใจได้เองว่าพอร์ตที่ "ไม่พบ" ในรอบสแกนหนึ่ง ๆ
--      ควรถือเป็น "ปิด" หรือไม่ -- schema นี้ไม่ได้ฟันธงเองว่า
--      ไม่พบ = ปิด เพราะสแกนที่ไม่ครอบคลุม (เช่น fast/top-1000)
--      ไม่สามารถสรุปแบบนั้นได้
--   3) เพิ่มตาราง web_recon_results รองรับผล Gobuster / Nikto
--
-- หมายเหตุด้าน Migration: ดูไฟล์/ส่วนแยกต่างหาก (ไม่ได้รวมในไฟล์นี้)
-- ไฟล์นี้ใช้ CREATE TABLE IF NOT EXISTS ทั้งหมด จึงปลอดภัยสำหรับ
-- ฐานข้อมูลใหม่ แต่ "คอลัมน์ใหม่" ในตารางเดิม (recon_assets,
-- recon_scans) ต้องเพิ่มด้วย ALTER TABLE แยกต่างหากสำหรับ DB เดิม
-- เพราะ CREATE TABLE IF NOT EXISTS จะไม่แก้ตารางที่มีอยู่แล้ว
-- ==========================================================

PRAGMA foreign_keys = ON;

-- ----------------------------------------------------------
-- ตาราง ips_logs
-- เก็บ IP ที่ log-sentinel ตรวจพบว่า login ผิดพลาดเกินเกณฑ์
-- และสถานะการ Auto-Ban ผ่าน iptables
-- (ไม่มีการเปลี่ยนแปลงจากฉบับเดิม)
-- ----------------------------------------------------------
CREATE TABLE IF NOT EXISTS ips_logs (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    ip              TEXT    NOT NULL,
    fail_count      INTEGER NOT NULL,          -- จำนวนครั้งที่ login พลาดสูงสุดใน window
    window_seconds  INTEGER NOT NULL,          -- ขนาด time window ที่ใช้ตรวจจับ (วินาที)
    source_log      TEXT,                      -- path ของไฟล์ log ต้นทาง
    action          TEXT    NOT NULL DEFAULT 'alerted'
                    CHECK (action IN ('alerted', 'banned', 'ban_failed', 'already_banned')),
    detected_at     TEXT    NOT NULL DEFAULT (datetime('now', 'localtime')),
    banned_at       TEXT                       -- เวลาที่สั่ง iptables บล็อกจริง (NULL ถ้าไม่ได้แบน)
);

CREATE INDEX IF NOT EXISTS idx_ips_logs_ip ON ips_logs(ip);
CREATE INDEX IF NOT EXISTS idx_ips_logs_detected_at ON ips_logs(detected_at);

-- ----------------------------------------------------------
-- ตาราง recon_scans
-- Metadata ของแต่ละรอบสแกน (เครือข่าย/พอร์ต)
-- เพิ่ม scan_scope / status / started_at / finished_at
-- เพื่อให้รู้ว่าสแกนรอบนั้น "ครอบคลุม" อะไรบ้าง และจบแบบไหน
-- ----------------------------------------------------------
CREATE TABLE IF NOT EXISTS recon_scans (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    target          TEXT    NOT NULL,
    scan_type       TEXT    NOT NULL DEFAULT 'fast',   -- fast | deep | custom
    scan_scope      TEXT,                              -- เช่น 'top-1000', '1-65535', '22,80,443'
                                                         -- ใช้ตัดสินว่าพอร์ตที่ "ไม่พบ" ในรอบนี้
                                                         -- อยู่ในขอบเขตที่สแกนจริงหรือไม่
    status          TEXT    NOT NULL DEFAULT 'completed'
                    CHECK (status IN ('running', 'completed', 'failed', 'partial')),
    new_ports_count INTEGER NOT NULL DEFAULT 0,
    total_ports     INTEGER NOT NULL DEFAULT 0,
    started_at      TEXT,                              -- เวลาที่เริ่มสแกน (NULL ได้ถ้าไม่ทราบ)
    finished_at     TEXT,                               -- เวลาที่สแกนเสร็จ/หยุด
    scanned_at      TEXT    NOT NULL DEFAULT (datetime('now', 'localtime'))
                                                         -- คงคอลัมน์เดิมไว้เพื่อความเข้ากันได้ย้อนหลัง
                                                         -- (แนะนำให้ใช้ started_at/finished_at ต่อจากนี้)
);

CREATE INDEX IF NOT EXISTS idx_recon_scans_target ON recon_scans(target);
CREATE INDEX IF NOT EXISTS idx_recon_scans_status ON recon_scans(status);

-- ----------------------------------------------------------
-- ตาราง recon_assets
-- "สถานะปัจจุบัน" ของพอร์ต/เซอร์วิสต่อเป้าหมาย (snapshot ล่าสุด)
-- 1 แถว ต่อ 1 (target, port, protocol) เท่านั้น
--
-- last_seen       = ครั้งล่าสุดที่ "พบ" พอร์ตนี้จริง ๆ จากการสแกน
-- last_checked_at = ครั้งล่าสุดที่มีการสแกนที่ "ครอบคลุม" พอร์ตนี้
--                    ไม่ว่าจะพบหรือไม่ก็ตาม
-- ส่วนต่างระหว่าง last_checked_at กับ last_seen คือสัญญาณว่า
-- "ไม่พบในการสแกนล่าสุด" แต่ "ปิดจริงหรือไม่" ต้องดูประกอบกับ
-- recon_scans.scan_scope ของ last_scan_id (เป็นหน้าที่ของแอป
-- ไม่ใช่ schema ที่จะฟันธง state='closed' เอง)
-- ----------------------------------------------------------
CREATE TABLE IF NOT EXISTS recon_assets (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    target          TEXT    NOT NULL,
    port            INTEGER NOT NULL,
    protocol        TEXT    NOT NULL DEFAULT 'tcp',
    service         TEXT,
    version_info    TEXT,
    state           TEXT    NOT NULL DEFAULT 'open'
                    CHECK (state IN ('open', 'closed', 'filtered', 'unknown')),
    first_seen      TEXT    NOT NULL DEFAULT (datetime('now', 'localtime')),
    last_seen       TEXT    NOT NULL DEFAULT (datetime('now', 'localtime')),
    last_checked_at TEXT,                               -- ครั้งล่าสุดที่ถูกสแกน "ครอบคลุม" (พบหรือไม่ก็ได้)
    last_scan_id    INTEGER REFERENCES recon_scans(id) ON DELETE SET NULL,
    is_new          INTEGER NOT NULL DEFAULT 1,   -- 1 = พบใหม่ในรอบสแกนล่าสุด, 0 = เคยเห็นมาก่อน
    UNIQUE(target, port, protocol)
);

CREATE INDEX IF NOT EXISTS idx_recon_assets_target ON recon_assets(target);
CREATE INDEX IF NOT EXISTS idx_recon_assets_state ON recon_assets(state);
CREATE INDEX IF NOT EXISTS idx_recon_assets_last_scan_id ON recon_assets(last_scan_id);

-- ----------------------------------------------------------
-- ตาราง recon_port_history  [ใหม่]
-- บันทึก "ผลการพบพอร์ต" แบบ append-only ทุกครั้งที่มีการสแกน
-- (ไม่ update ทับ) เพื่อให้ตรวจสอบย้อนหลัง / Delta Reporting ได้
-- ว่าพอร์ตไหนเปิด/ปิด/filtered ในแต่ละรอบสแกนจริง ๆ
--
-- recon_assets = สถานะล่าสุด (1 แถวต่อพอร์ต)
-- recon_port_history = ประวัติทุกรอบสแกน (หลายแถวต่อพอร์ต)
-- ----------------------------------------------------------
CREATE TABLE IF NOT EXISTS recon_port_history (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    scan_id         INTEGER NOT NULL REFERENCES recon_scans(id) ON DELETE CASCADE,
    target          TEXT    NOT NULL,
    port            INTEGER NOT NULL,
    protocol        TEXT    NOT NULL DEFAULT 'tcp',
    service         TEXT,
    version_info    TEXT,
    state           TEXT    NOT NULL DEFAULT 'open'
                    CHECK (state IN ('open', 'closed', 'filtered')),
    observed_at     TEXT    NOT NULL DEFAULT (datetime('now', 'localtime'))
);

CREATE INDEX IF NOT EXISTS idx_recon_port_history_scan_id ON recon_port_history(scan_id);
CREATE INDEX IF NOT EXISTS idx_recon_port_history_target_port
    ON recon_port_history(target, port, protocol);

-- ----------------------------------------------------------
-- ตาราง web_recon_results  [ใหม่]
-- เก็บผลลัพธ์จาก Gobuster (directory/file brute-force) และ
-- Nikto (web vulnerability scan) ต่อเป้าหมาย/URL หนึ่ง ๆ
--
-- scan_id เป็นความสัมพันธ์แบบ optional: ใช้เชื่อมกับรอบสแกน
-- เครือข่าย/recon_scans เดียวกันได้ถ้าต้องการจัดกลุ่ม session
-- (NULL ได้ถ้า web recon รันแยกอิสระจาก recon_scans)
-- ----------------------------------------------------------
CREATE TABLE IF NOT EXISTS web_recon_results (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    target          TEXT    NOT NULL,
    url             TEXT    NOT NULL,
    tool            TEXT    NOT NULL
                    CHECK (tool IN ('gobuster', 'nikto')),
    status          TEXT    NOT NULL DEFAULT 'completed'
                    CHECK (status IN ('running', 'completed', 'failed')),
    findings_count  INTEGER NOT NULL DEFAULT 0,
    summary         TEXT,                               -- สรุปผลแบบย่อ (human-readable)
    report_path     TEXT,                                -- path ของรายงานฉบับเต็ม (raw output/log)
    started_at      TEXT,
    finished_at     TEXT,
    error_message   TEXT,                                -- ข้อความ error กรณี status = 'failed'
    scan_id         INTEGER REFERENCES recon_scans(id) ON DELETE SET NULL
);

CREATE INDEX IF NOT EXISTS idx_web_recon_results_target ON web_recon_results(target);
CREATE INDEX IF NOT EXISTS idx_web_recon_results_tool ON web_recon_results(tool);
CREATE INDEX IF NOT EXISTS idx_web_recon_results_started_at ON web_recon_results(started_at);
CREATE INDEX IF NOT EXISTS idx_web_recon_results_scan_id ON web_recon_results(scan_id);
