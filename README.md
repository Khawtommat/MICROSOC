# MICROSOC GUI

Desktop GUI (Tkinter) สำหรับควบคุมระบบ MICROSOC (Micro Security Operations
Center) โดยไม่ต้องพิมพ์คำสั่งใน Terminal — Python เป็นแค่ชั้น GUI/orchestration
ส่วน **backend ยังเป็น Bash scripts เดิมทั้งหมด** (`Log_Sentinel.sh`,
`Smart_Recon.sh`, `IP_Intel.sh`, `Micro_SOC_Report.sh`) เรียกผ่าน
`subprocess.Popen()` ตรงๆ ไม่มีการเขียน logic ตรวจจับ/สแกนใหม่เลย

## 1. โครงสร้างไฟล์ที่ส่งมอบ

```
microsoc_gui.py            <- entry point, รันไฟล์นี้
gui/
  app.py                   <- application shell (หน้าต่างหลัก, sidebar, page switching)
  theme.py                 <- dark cybersecurity theme (ttk style)
  config.py                <- โหลด/บันทึกค่า Project Directory, DB Path (~/.microsoc_gui_config.json)
  process_runner.py        <- รัน bash script แบบ background thread + queue, ไม่ใช้ shell=True
  db.py                    <- อ่าน microsoc.db แบบ read-only เท่านั้น (ไม่ DROP/DELETE/UPDATE)
  dependency_check.py      <- ตรวจ tool/scripts/telegram.env/ip_intel.env (ไม่อ่านค่า secret)
  validators.py             <- ตรวจสอบ input (IP/target/ตัวเลข) ก่อนเรียก subprocess
  widgets.py                <- StatCard, StatusBadge, LogConsole, Treeview helper
  sidebar.py                <- แถบเมนูซ้าย 6 หน้า
  pages/
    overview.py              <- หน้า Overview + ปุ่ม "Run Full MICROSOC"
    log_analysis.py           <- หน้าควบคุม Log_Sentinel.sh
    network_recon.py          <- หน้าควบคุม Smart_Recon.sh
    ip_intelligence.py        <- หน้าควบคุม IP_Intel.sh
    reports.py                <- หน้าควบคุม Micro_SOC_Report.sh + export
    settings.py                <- Path, dependency check, config check, version
requirements.txt            <- ไม่มี third-party package (stdlib ล้วน)
README.md                   <- ไฟล์นี้
```

วาง `microsoc_gui.py` และโฟลเดอร์ `gui/` ไว้ **ในโฟลเดอร์เดียวกับ**
`MICROSOC.sh`, `Log_Sentinel.sh`, `Smart_Recon.sh`, `Micro_SOC_Report.sh`,
`IP_Intel.sh`, `microsoc.db`, `schema.sql`, `schema_ip_intel.sql`,
`telegram.env`, `ip_intel.env` (หรือภายหลังค่อยไปตั้ง Project Directory
ใหม่ในหน้า Settings ก็ได้)

## 2. วิธีติดตั้ง

```bash
# Kali / Debian / Ubuntu
sudo apt install python3 python3-tk bash sqlite3 nmap
# optional:
sudo apt install gobuster nikto curl iptables
```

ไม่ต้อง `pip install` อะไรเลย (ดู requirements.txt) — ใช้แต่ Python
standard library

## 3. วิธีเปิดโปรแกรม

```bash
cd /path/to/microsoc-project     # โฟลเดอร์ที่มี MICROSOC.sh ฯลฯ
python3 microsoc_gui.py
```

**ห้ามเปิดด้วย `sudo` เป็นค่าเริ่มต้น** — ถ้าเปิดด้วย root โปรแกรมจะเตือน
ทันที สิทธิ์ root จำเป็นเฉพาะตอนเปิด **Auto-Ban (-b) แบบไม่ใช่ Dry-run**
ในหน้า Log Analysis เท่านั้น (ถ้าจะใช้งานจริง ให้ปิดโปรแกรมแล้วเปิดใหม่
ด้วย `sudo python3 microsoc_gui.py`)

## 4. หน้าจอทั้ง 6 ส่วน

| หน้า | ควบคุม script | หมายเหตุ |
|---|---|---|
| Overview | — (อ่าน DB อย่างเดียว) + ปุ่ม Run Full MICROSOC | รันทุก stage ตามลำดับเดียวกับ `MICROSOC.sh` |
| Log Analysis | `Log_Sentinel.sh` | `-f -t -w -d -A -b -n -L -o` ตามจริง |
| Network Recon | `Smart_Recon.sh` | เรียกด้วย `--non-interactive` เสมอ |
| IP Intelligence | `IP_Intel.sh` | `-d -o --limit --check --no-reputation --telegram` |
| Reports & Dashboard | `Micro_SOC_Report.sh` | `-d -o -e -x --telegram` |
| Settings | — | Path, dependency, telegram/abuseipdb config check, version |

### ตั้งเวลาการดึง Log

ในหน้า **Settings → Log Collection Schedule** เลือกได้ 3 แบบ: **Manual**
(อัปโหลด/เลือกไฟล์เองเหมือนเดิม), **Every day — 00:00**, หรือ **Every 7
days — Sunday 00:00**. สองแบบอัตโนมัติจะเพิ่มเฉพาะรายการ cron ที่ GUI เป็น
เจ้าของ และเรียก `microsoc_remote/microsoc_cron.sh` ซึ่งดึง SSH log ตาม
`targets.conf` จากนั้นวิเคราะห์แบบ Dry-run โดย Auto-Ban ปิดอยู่เสมอ. การกลับ
ไปเลือก Manual จะลบเฉพาะรายการ cron ของ GUI โดยไม่แตะ cron อื่นของผู้ใช้.

### Run Full MICROSOC (หน้า Overview)

รันตามลำดับ **Log_Sentinel.sh → Smart_Recon.sh → IP_Intel.sh (optional)
→ Micro_SOC_Report.sh** เหมือน `MICROSOC.sh` เดิมทุกประการ (เรียกแต่ละ
script เองแทนการเรียก `MICROSOC.sh` ตรงๆ เพราะตัวนั้นเป็น interactive
wrapper ที่ถาม stdin — การเรียกแยกทำให้ non-interactive ได้เต็มที่และยัง
คุมลำดับ/เงื่อนไขเดียวกันทุกอย่าง) สถานะรวมคำนวณตามกติกาเดิม:

- **SUCCESS** — ทุก stage หลัก exit 0 (และ Log_Sentinel ไม่ exit=2)
- **PARTIAL** — Micro_SOC_Report.sh (stage สร้าง dashboard.html) สำเร็จ
  แต่ stage ก่อนหน้ามีปัญหา (รวมถึง Log_Sentinel exit=2 = บันทึก DB ไม่สำเร็จ)
- **FAILED** — Micro_SOC_Report.sh เอง error

IP_Intel.sh เป็น optional stage แยกสถานะ ไม่กระทบ SUCCESS/PARTIAL/FAILED
ของ 3 stage หลัก ตรงตามพฤติกรรมเดิมของ launcher

## 5. มาตรการความปลอดภัยที่ยังคงไว้

- Auto-Ban (`-b`) และการเปิด Auto-Ban จริง (ไม่ใช่ Dry-run) **ปิดเป็นค่า
  เริ่มต้นเสมอ** — Dry-run (`-n`) **เปิดเป็นค่าเริ่มต้นเสมอ**
- เปิด Auto-Ban จริง (ปิด Dry-run) ต้อง**พิมพ์ "YES" ยืนยัน**ในกล่องโต้ตอบ
  ก่อนเริ่ม และต้องตรวจสิทธิ์ root ก่อนเสมอ (ไม่งั้น Log_Sentinel.sh เองจะ
  fail อยู่ดี แต่ GUI เช็คให้ก่อนเพื่อไม่ให้ผู้ใช้เสียเวลา)
- เรียก subprocess ด้วย **argument list เท่านั้น ไม่มี `shell=True`**
  ที่ไหนในโค้ดเลย (ดู `process_runner.py`)
- ไม่มีการอ่าน/แสดง `TELEGRAM_BOT_TOKEN`, `TELEGRAM_CHAT_ID`,
  `ABUSEIPDB_API_KEY` บนหน้าจอหรือ log ใดๆ — ตรวจสอบได้แค่ "ตั้งค่าไว้
  หรือยัง" (true/false) ในหน้า Settings เท่านั้น ค่าจริงถูกโหลดโดยตัว
  bash script เองจาก `telegram.env` / `ip_intel.env` ตามพฤติกรรมเดิม
- ก่อนเริ่ม scan/analysis ทุกครั้ง ผู้ใช้ต้องติ๊กยืนยันว่าได้รับอนุญาตให้
  ตรวจสอบ target/log นั้นจริง
- ทุก input (log path, target, threshold, window, limit, IP) ถูก validate
  ก่อนประกอบ argument list เสมอ (`validators.py`)
- `db.py` เป็น read-only connection (`mode=ro`) ไม่มีคำสั่งเขียน/ลบข้อมูล
  ใดๆ ในโค้ด GUI เลย — การเขียน DB ทั้งหมดทำโดยตัว bash script เท่านั้น
- ตารางใด query ไม่พบ (DB ใหม่/ยังไม่มีข้อมูล) จะแสดง **"No Data"**
  ไม่มีการสร้างข้อมูลตัวอย่างมาแสดงแทนเด็ดขาด

## 6. ไฟล์เดิมที่ถูกแก้ไข — **ไม่มีเลย**

`MICROSOC.sh`, `Log_Sentinel.sh`, `Smart_Recon.sh`, `Micro_SOC_Report.sh`,
`IP_Intel.sh`, `schema.sql`, `schema_ip_intel.sql` **ไม่ถูกแก้ไขแม้แต่
บรรทัดเดียว** — ทั้งหมดนี้เป็นไฟล์ใหม่ (`microsoc_gui.py` + โฟลเดอร์
`gui/`) ที่เรียกใช้ไฟล์เดิมผ่าน `subprocess` เท่านั้น ตามข้อกำหนดของ
โปรเจกต์ที่ห้ามเขียน backend ใหม่หรือลบ/เปลี่ยนไฟล์เดิม

## 7. ผลการทดสอบจริง (ทดสอบบน Linux container ที่จำลองสภาพแวดล้อม Kali)

ทดสอบด้วย headless X server (`Xvfb` + `xvfb-run`) และ project directory
จำลองที่คัดลอก script จริงทั้ง 5 ไฟล์มาวางพร้อม `microsoc.db` ที่สร้างจาก
`schema.sql` + `schema_ip_intel.sql` จริง:

1. ✅ สร้าง `MicrosocApp` และสลับทั้ง 6 หน้าได้โดยไม่มี exception
   (`overview`, `log_analysis`, `network_recon`, `ip_intelligence`,
   `reports`, `settings`)
2. ✅ `db.py` อ่านสถิติ/ตาราง/known IP/known target ได้ถูกต้องจาก DB จริง
   และคืนค่า `None`/`[]` (ไม่ crash) เมื่อ DB ไม่มีอยู่จริง
3. ✅ `ProcessRunner` เรียก `Log_Sentinel.sh -f sample_auth.log -t 5 -w 600
   -d microsoc.db -o report.txt -n` จริงผ่าน argument list (ไม่ใช้
   `shell=True`), stream stdout แบบ real-time ได้ถูกต้อง, คืน exit
   code = 0, และข้อมูลถูกบันทึกลง `ips_logs` จริง (ตรวจด้วย `sqlite3`
   โดยตรงหลังรันเสร็จ)
4. ✅ เรียก `Smart_Recon.sh 127.0.0.1 --non-interactive --web=skip
   --db=microsoc.db` จริง (มี `nmap` ติดตั้ง) — สแกนสำเร็จ, exit code 0,
   บันทึกลง `recon_scans`/`recon_assets` จริง
5. ✅ เรียก `Micro_SOC_Report.sh -d microsoc.db -o dashboard.html -e csv
   -x exports` จริง — สร้าง `dashboard.html` และไฟล์ CSV export จริงสำเร็จ
6. ✅ `IP_Intel.sh -h` และ `Smart_Recon.sh --help` แสดง usage ตรงกับที่
   GUI ใช้ประกอบ argument (ยืนยัน argument names ตรงกับ source code จริง
   ก่อนเขียน GUI)
7. ✅ ทดสอบกรณี DB/ไฟล์ไม่มีอยู่จริง (`get_overview_stats` กับ path ที่
   ไม่มีไฟล์) — คืนค่า `None` ทุก field แทนการ crash หรือสร้างข้อมูลหลอก

**ข้อจำกัดของการทดสอบรอบนี้:** รันในสภาพแวดล้อม container ที่ไม่ใช่ Kali
Linux จริง และไม่มี GUI แบบ interactive ให้คลิกเองจริงๆ (ทดสอบผ่าน script
อัตโนมัติที่เรียก method เดียวกับที่ปุ่มใน GUI เรียก) — แนะนำให้ทดสอบคลิก
ปุ่มจริงบนเครื่อง Kali Desktop อีกครั้งก่อนใช้งานจริง โดยเฉพาะ caseที่ต้อง
ใช้สิทธิ์ root (Auto-Ban จริง) และ `gobuster`/`nikto` ที่ไม่ได้ติดตั้งใน
container ทดสอบนี้

## 8. ข้อควรรู้เพิ่มเติม

- หน้าต่าง GUI ปรับขนาดได้ (resizable), ขนาดต่ำสุด 1024×650
- ปิดโปรแกรมระหว่างมี process กำลังรันอยู่ จะมีกล่องยืนยันก่อนเสมอ (และ
  จะพยายาม terminate process ให้ก่อนปิดจริง)
- ค่าตั้งค่า Project Directory / Database Path ที่บันทึกในหน้า Settings
  เก็บไว้ที่ `~/.microsoc_gui_config.json` (ไม่มี secret ใดๆ อยู่ในไฟล์นี้)
