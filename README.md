# MICROSOC — Micro Security Operations Center

MICROSOC เป็นเครื่องมือ SOC ขนาดเล็กสำหรับ Linux/Kali Linux ที่รวมการ
วิเคราะห์ authentication log, network reconnaissance, IP intelligence และ
รายงาน Security Dashboard ไว้ในโปรเจกต์เดียว ใช้ได้ทั้ง Bash scripts และ
Desktop GUI (Python/Tkinter)

> ใช้กับ log, IP, domain และ server ที่คุณได้รับอนุญาตให้ตรวจสอบเท่านั้น

## ความสามารถ

- ตรวจจับ failed-login / brute-force จาก SSH และ authentication log
- กำหนด threshold และ time window สำหรับการแจ้งเตือน
- Auto-Ban ผ่าน iptables/ip6tables พร้อม Dry-run และการยืนยันก่อนใช้งานจริง
- สแกน IP/domain ด้วย Nmap เพื่อบันทึกพอร์ตและ service ที่พบ
- เลือก fast scan, deep scan, gentle และ low-impact mode
- Web reconnaissance ด้วย Gobuster/Nikto (เลือกใช้ได้)
- วิเคราะห์ IP, risk score และ AbuseIPDB reputation (หากมี API key)
- สร้าง HTML dashboard และ export ข้อมูลเป็น CSV/JSON
- GUI แนว security dashboard สำหรับควบคุมทุก module
- ดึง SSH log จาก remote server แบบ Manual, ทุกวันเที่ยงคืน หรือทุก 7 วัน

## สถาปัตยกรรม

```text
Local log / Remote SSH server
              |
              v
       Log_Sentinel.sh -----> microsoc.db
              |                    |
              v                    v
       Smart_Recon.sh      Micro_SOC_Report.sh
              |                    |
              v                    v
        IP_Intel.sh      dashboard.html / CSV / JSON
              ^
              |
         MICROSOC GUI
```

GUI เรียก backend scripts ด้วย argument list โดยไม่ใช้ `shell=True` และอ่าน
ฐานข้อมูลเพื่อแสดงผลแบบ read-only การเขียนข้อมูลลง SQLite เป็นหน้าที่ของ
Bash scripts เท่านั้น

## Requirements

รองรับ Kali Linux, Debian และ Ubuntu เป็นหลัก

```bash
sudo apt update
sudo apt install -y python3 python3-tk bash sqlite3 nmap curl openssh-client
```

เครื่องมือเสริม:

```bash
sudo apt install -y gobuster nikto iptables cron
```

| เครื่องมือ | ใช้สำหรับ |
| --- | --- |
| `python3-tk` | Desktop GUI |
| `sqlite3` | ฐานข้อมูลผลลัพธ์ |
| `nmap` | Smart Recon |
| `curl` | Telegram และ API calls |
| `gobuster`, `nikto` | Web reconnaissance (optional) |
| `cron` | Auto Schedule |
| `openssh-client` | Remote log collection |

## เปิด GUI

```bash
cd /path/to/MICROSOC
python3 microsoc_gui.py
```

ไม่ควรเปิดด้วย `sudo` เป็นค่าเริ่มต้น สิทธิ์ root ต้องใช้เฉพาะตอนเปิด
Auto-Ban แบบไม่ใช่ Dry-run

## ฟังก์ชันใน GUI

### Security Dashboard

Dashboard แนว Wazuh-style แสดง security events, IP ที่ตรวจพบ/ถูกแบน,
พอร์ตเปิด, target ที่สแกน, recent scans และสถานะของแต่ละ module จาก
`microsoc.db` รวมถึงสถานะ Log Collection Schedule

ปุ่ม `Run Full MICROSOC` ทำงานตามลำดับ:

```text
Log_Sentinel.sh → Smart_Recon.sh → IP_Intel.sh (optional) → Micro_SOC_Report.sh
```

สถานะรวมมี `SUCCESS`, `PARTIAL` และ `FAILED`

### Log Analysis

เลือกไฟล์ `.log`, `.txt` หรือ `.gz` แล้วกำหนด:

- `Threshold`: จำนวนครั้งที่ login ล้มเหลว เช่น 5
- `Time Window`: ระยะเวลาวิเคราะห์ เช่น 600 วินาที
- `Allowlist`: IP ที่ต้องการยกเว้นจาก Auto-Ban
- `Dry-run`: ค่าเริ่มต้นที่ปลอดภัย ไม่แก้ firewall

ตัวอย่าง Terminal:

```bash
./Log_Sentinel.sh -f /var/log/auth.log -t 5 -w 600 -d microsoc.db -n
```

### Network Recon

ใช้ `Smart_Recon.sh` เพื่อสแกน IP, CIDR หรือ domain ที่ได้รับอนุญาต

- Fast scan สำหรับพอร์ตยอดนิยม
- Deep scan สำหรับ service/version ที่ละเอียดขึ้น
- Gentle mode เพื่อลดความเร็วและภาระของ target
- Low-impact mode เพื่อลด CPU/IO priority ของ process
- เลือกทำ Gobuster/Nikto หรือข้าม web recon

หาก Nmap เปิด raw socket ไม่ได้ใน container หรือ environment จำกัดสิทธิ์
โปรแกรมจะ fallback เป็น TCP connect scan อัตโนมัติ

### IP Intelligence

วิเคราะห์ IP ที่พบจาก log หรือระบุ IP เอง พร้อม risk score และข้อมูล
reputation จาก AbuseIPDB หากมี API key ผลลัพธ์จะออกเป็น
`ip_investigation.html`

### Reports & Dashboard

ใช้ `Micro_SOC_Report.sh` เพื่อสร้าง `dashboard.html` และ export เป็น
CSV หรือ JSON จากหน้า GUI ได้

### Settings และ Log Collection Schedule

ตั้ง Project Directory, Database path, ตรวจ dependency และเลือกวิธีนำ Log เข้า:

| โหมด | การทำงาน |
| --- | --- |
| `Manual` | เลือกไฟล์ log และวิเคราะห์เองแบบเดิม |
| `Every day — 00:00` | ดึง/วิเคราะห์ remote log ทุกเที่ยงคืน |
| `Every 7 days — Sunday 00:00` | ดึง/วิเคราะห์ทุกสัปดาห์ คืนวันอาทิตย์ |

กด `Apply Schedule` เพื่อจัดการเฉพาะ cron entry ของ MICROSOC โดยไม่แก้
cron job อื่นของผู้ใช้ งานอัตโนมัติใช้ Dry-run เสมอและไม่เปิด Auto-Ban

## Remote Log Collection

โฟลเดอร์ `microsoc_remote/` เป็นฟังก์ชันเสริม สำหรับดึง SSH log จาก server
อื่น หากใช้ Manual mode อย่างเดียวไม่จำเป็นต้องตั้งค่าส่วนนี้

แก้ `microsoc_remote/targets.conf` หนึ่งบรรทัดต่อหนึ่ง server:

```text
name host port ssh_user keyfile scan_target
web01 192.0.2.10 22 microsoc-reader /absolute/path/to/web01_pull_key 192.0.2.10
```

workflow อัตโนมัติ (`microsoc_remote/microsoc_cron.sh`) ทำดังนี้:

1. `fetch_remote_logs.sh` ดึงเฉพาะ SSH log ใหม่
2. `Log_Sentinel.sh` วิเคราะห์ข้อมูลที่ดึงมา
3. `Smart_Recon.sh` สแกน target
4. `Micro_SOC_Report.sh` สร้าง dashboard ใหม่

ทดสอบก่อนตั้ง schedule:

```bash
./microsoc_remote/fetch_remote_logs.sh
./microsoc_remote/microsoc_cron.sh
```

อ่านการติดตั้ง remote reader ได้ที่
[microsoc_remote/README_REMOTE.md](microsoc_remote/README_REMOTE.md)

## ตั้งค่า Telegram และ AbuseIPDB

สร้าง `telegram.env`:

```bash
TELEGRAM_BOT_TOKEN="your-bot-token"
TELEGRAM_CHAT_ID="your-chat-id"
```

สร้าง `ip_intel.env`:

```bash
ABUSEIPDB_API_KEY="your-api-key"
```

กำหนดสิทธิ์ไฟล์:

```bash
chmod 600 telegram.env ip_intel.env
```

ห้าม commit ไฟล์เหล่านี้ขึ้น GitHub

## โครงสร้างโปรเจกต์

```text
MICROSOC/
├── microsoc_gui.py                 # จุดเริ่มต้น GUI
├── gui/                            # Tkinter pages และ components
│   ├── pages/                      # Dashboard, Log, Recon, IP, Reports, Settings
│   ├── scheduler.py                # จัดการ cron schedule
│   ├── db.py                       # SQLite read-only สำหรับ GUI
│   └── process_runner.py           # รัน Bash scripts แบบ background
├── Log_Sentinel.sh                 # วิเคราะห์ authentication log
├── Smart_Recon.sh                  # Nmap และ web reconnaissance
├── IP_Intel.sh                     # IP intelligence
├── Micro_SOC_Report.sh             # HTML dashboard และ export
├── MICROSOC.sh                     # Interactive full workflow
├── schema.sql                      # Schema หลัก
├── schema_ip_intel.sql             # Schema IP intelligence
└── microsoc_remote/                # Remote SSH log collection (optional)
```

## GitHub และการเก็บ Secret

เพิ่มอย่างน้อยนี้ใน `.gitignore`:

```gitignore
__pycache__/
*.py[cod]
*.db
*.log
*.gz
exports/
remote_logs/
microsoc_remote/.remote_state/
microsoc_remote/cron.log
telegram.env
ip_intel.env
microsoc_remote/targets.conf
```

อย่าอัปโหลด API key, bot token, SSH private key, target IP จริง, log จริง,
database, export history หรือ Python cache ขึ้น GitHub

## การทดสอบ

ทดสอบแบบแยก environment แล้วครอบคลุม Python syntax/import, GUI pages ผ่าน
Xvfb, config/validator/SQLite/process runner, scheduler โดยไม่แก้ crontab จริง,
Log Sentinel แบบ Dry-run, CSV/JSON export, remote workflow แบบไม่มี target
และ Full workflow กับ localhost

ก่อนใช้งาน production ให้ทดสอบกับ target, SSH key และ API key ของ environment
จริงอีกครั้ง

## Security Notes

- ต้องได้รับอนุญาตก่อนตรวจ log หรือสแกน target เสมอ
- เริ่มด้วย Dry-run และ low-impact/gentle mode
- อย่าเปิด Auto-Ban อัตโนมัติ
- จำกัดสิทธิ์ SSH key สำหรับ remote reader ให้ต่ำที่สุด
- เก็บ secret ไว้นอก Git repository เสมอ

## License

เพิ่ม license ที่เหมาะสมก่อนเผยแพร่สู่สาธารณะ เช่น MIT หรือ GPL-3.0
