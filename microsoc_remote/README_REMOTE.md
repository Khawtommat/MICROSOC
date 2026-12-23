# MICROSOC — Remote SSH-Log Collector (Pull Model)

ส่วนเสริมนี้ทำ 2 อย่างแบบอัตโนมัติทุก 6 ชม. (ผ่าน cron):

1. **ดึงเฉพาะบรรทัด `sshd` ใหม่** จาก `/var/log/auth.log` ของ server เป้าหมาย ผ่าน SSH
   (ไม่ใช่ Agent ที่ติดตั้งค้างรันบน target — เป็นแค่สคริปต์เล็กๆ ที่ MICROSOC
   เรียกผ่าน SSH ตอนไปดึงข้อมูลเท่านั้น ไม่มี daemon ค้าง ไม่มีพอร์ตใหม่เปิด)
2. **สแกนพอร์ตของแต่ละ target ใหม่** ด้วย `Smart_Recon.sh` เดิม (ส่วนนี้ทำจากฝั่ง
   MICROSOC อยู่แล้ว ไม่ต้องติดตั้งอะไรบน target เลย)

แล้วป้อนผลเข้า `Log_Sentinel.sh` / `Smart_Recon.sh` เดิมของคุณ ไม่มีการแก้ไข
สคริปต์เดิมแม้แต่บรรทัดเดียว จบด้วยการสร้าง `dashboard.html` ใหม่

## โครงสร้างไฟล์

```
microsoc_remote/
├── fetch_remote_logs.sh     ← สคริปต์ดึง log (รันฝั่ง MICROSOC)
├── microsoc_cron.sh          ← orchestrator ที่ cron จะเรียก
├── targets.conf               ← รายชื่อ server เป้าหมาย (คุณแก้เอง)
├── keys/                       ← เก็บ SSH private key ของแต่ละ target
├── remote_logs/                ← chunk log ที่ดึงมาได้ (สร้างอัตโนมัติ)
├── .remote_state/               ← ไฟล์ state ติดตามว่าดึงถึงบรรทัดไหนแล้ว (สร้างอัตโนมัติ)
└── remote-reader/
    └── log-reader.sh             ← ไฟล์ที่ต้องเอาไปวางบน server เป้าหมาย (ฝั่งเดียวที่ต้องติดตั้ง)
```

## ทำไมปลอดภัย (ออกแบบตามหลัก least-privilege)

- Key ที่ใช้ดึง log ถูกผูกกับ **forced command** ใน `authorized_keys` ของ target —
  ต่อให้ key หลุดไปอยู่ในมือคนร้าย ก็สั่งอะไรบน target ไม่ได้นอกจาก "นับบรรทัด"
  กับ "อ่านบรรทัด sshd ใหม่จาก `/var/log/auth.log`" เท่านั้น (ทดสอบแล้วว่าคำสั่ง
  อื่นถูกปฏิเสธจริง แม้จะพยายามรัน `cat /etc/shadow` ผ่าน key เดียวกัน)
- ไม่ต้องใช้สิทธิ์ root บน target — ใช้ user ธรรมดาที่อยู่ใน group `adm` ก็อ่าน
  `/var/log/auth.log` ได้แล้ว (ค่าเริ่มต้นของ Debian/Ubuntu/Kali คือ `root:adm 640`)
- ไม่มี daemon ใหม่ค้างรันบน target ไม่มีพอร์ตใหม่เปิด — ทำงานเฉพาะตอน MICROSOC
  SSH เข้ามาเท่านั้น
- ดึงเฉพาะส่วนที่เพิ่มใหม่ทุกครั้ง (ไม่ดึงไฟล์ทั้งหมดซ้ำ) และตรวจจับกรณี log
  rotate อัตโนมัติ

## ขั้นตอนติดตั้ง — ฝั่ง Server เป้าหมาย (target)

ทำครั้งเดียวต่อ 1 server ที่จะเฝ้าดู

```bash
# 1) สร้าง user เฉพาะกิจ ไม่มี shell, ไม่มีรหัสผ่าน, อยู่ใน group adm (อ่าน log ได้)
sudo useradd --system --no-create-home --shell /usr/sbin/nologin microsoc-reader
sudo usermod -aG adm microsoc-reader

# 2) วางสคริปต์ log-reader.sh (จากโฟลเดอร์ remote-reader/ ที่ได้รับ)
sudo cp log-reader.sh /usr/local/sbin/microsoc-log-reader.sh
sudo chmod 755 /usr/local/sbin/microsoc-log-reader.sh
sudo chown root:root /usr/local/sbin/microsoc-log-reader.sh

# ถ้าเป็น RHEL/CentOS/Alma ให้แก้บรรทัด LOG= ในไฟล์เป็น /var/log/secure ก่อน cp

# 3) เตรียม .ssh สำหรับ user นี้
sudo mkdir -p /etc/microsoc-reader-ssh
sudo touch /etc/microsoc-reader-ssh/authorized_keys
sudo chown -R microsoc-reader:microsoc-reader /etc/microsoc-reader-ssh
sudo chmod 700 /etc/microsoc-reader-ssh
sudo chmod 600 /etc/microsoc-reader-ssh/authorized_keys
```

เพิ่ม config ให้ sshd รู้จัก path นี้ (เพราะ user ไม่มี home directory):

```bash
sudo tee -a /etc/ssh/sshd_config.d/microsoc-reader.conf <<EOF
Match User microsoc-reader
    AuthorizedKeysFile /etc/microsoc-reader-ssh/authorized_keys
    PasswordAuthentication no
    X11Forwarding no
    AllowTcpForwarding no
    PermitTTY no
EOF
sudo systemctl restart ssh
```

## ขั้นตอนติดตั้ง — ฝั่ง MICROSOC

```bash
cd ~/microsoc
mkdir -p microsoc_remote/keys
cd microsoc_remote

# 1) สร้าง key เฉพาะของ target นี้ (ไม่ใส่ passphrase เพราะต้องรันอัตโนมัติผ่าน cron)
ssh-keygen -t ed25519 -f keys/<ชื่อ_target>_pull_key -N "" -C "microsoc-pull-<ชื่อ_target>"

# 2) เอา public key ไปใส่ authorized_keys บน target แบบ forced-command
#    (แก้ path ให้ตรงกับที่วาง log-reader.sh ไว้บน target จริง)
PUBKEY=$(cat keys/<ชื่อ_target>_pull_key.pub)
echo "command=\"/usr/local/sbin/microsoc-log-reader.sh\",no-pty,no-agent-forwarding,no-X11-forwarding,no-port-forwarding $PUBKEY"
# เอาบรรทัดที่ print ออกมานี้ไปแปะใน /etc/microsoc-reader-ssh/authorized_keys บน target (ขั้นตอนก่อนหน้า)

# 3) ทดสอบเชื่อมต่อ (ควรได้ตัวเลขจำนวนบรรทัดกลับมา ไม่ error)
ssh -i keys/<ชื่อ_target>_pull_key microsoc-reader@<IP_target> wc
```

แก้ไข `targets.conf` เพิ่ม 1 บรรทัดต่อ 1 target:

```
# name   host            port  ssh_user         keyfile                              scan_target(ไม่ใส่ก็ได้ ค่าเริ่มต้น = host)
web01    203.0.113.10    22    microsoc-reader   /home/USER/microsoc/microsoc_remote/keys/web01_pull_key
db01     203.0.113.20    22    microsoc-reader   /home/USER/microsoc/microsoc_remote/keys/db01_pull_key   203.0.113.20
```

ทดสอบด้วยมือก่อนตั้ง cron:

```bash
./fetch_remote_logs.sh            # ควรเห็น [OK] ต่อ target ที่มี log sshd ใหม่
./microsoc_cron.sh -i             # รันเต็มกระบวนการ 1 รอบ (รวม IP_Intel.sh)
```

เปิดแท็บ **Dashboard (In-App)** ใน `microsoc_gui.py` แล้วกด Refresh — ควรเห็นข้อมูลจาก
target ใหม่ขึ้นมา

## ตั้งให้รันอัตโนมัติทุก 6 ชม.

```bash
crontab -e
```

เพิ่มบรรทัด (แก้ path ให้ตรงกับเครื่องจริง):

```
0 */6 * * * /home/USER/microsoc/microsoc_remote/microsoc_cron.sh -i >> /home/USER/microsoc/microsoc_remote/cron.log 2>&1
```

## ข้อควรรู้ / ข้อจำกัด

- **Auto-Ban ยังปิดอยู่เสมอในเส้นทางอัตโนมัตินี้** (`microsoc_cron.sh` เรียก
  `Log_Sentinel.sh` โดยไม่ใส่ `-b`) — เป็นความตั้งใจ เพราะการแบนอัตโนมัติแบบไม่มี
  คนยืนยันมีความเสี่ยงสูง ถ้าต้องการเปิดจริงๆ ต้องแก้ `microsoc_cron.sh` เอง
  และควรทดสอบอย่างระมัดระวัง
- เหตุการณ์ brute-force ที่ "คาบเกี่ยว" ระหว่างรอบ pull สองรอบพอดี (เช่น เริ่ม
  ก่อนรอบตัด 2 นาที) อาจถูกนับแยกเป็นสองส่วน ทำให้ threshold ไม่ถึงในบางกรณี
  ขอบ — เป็นข้อจำกัดที่ยอมรับได้ของการ pull เป็นช่วงๆ (ไม่ใช่ real-time)
- ต้องเปิดให้ MICROSOC SSH ไปหา target ได้ (พอร์ต SSH เปิดและ firewall อนุญาต
  IP ของเครื่อง MICROSOC) — ถ้า target อยู่หลัง NAT/Firewall ที่ MICROSOC
  เข้าไม่ถึง ต้องใช้สถาปัตยกรรมแบบ Push (Agent) แทน ซึ่งไม่ได้อยู่ในส่วนเสริมนี้
- ทดสอบแล้วจริงในแซนด์บ็อกซ์: ดึง log ผ่าน SSH จริง (ไม่ซ้ำ ไม่ตกหล่น ตรวจจับ
  log rotate ได้) และป้อนเข้า `Log_Sentinel.sh`/`Smart_Recon.sh`/`IP_Intel.sh`/
  `Micro_SOC_Report.sh` จริงจนจบ ได้ผลลัพธ์ `SUCCESS` และข้อมูลขึ้นใน
  `microsoc.db` ถูกต้องครบทุกตาราง — แต่ยังไม่ได้ทดสอบข้าม server จริงสองเครื่อง
  คนละเครือข่าย แนะนำให้ลองกับ 1 target จริงก่อนปล่อยใช้งานทุกเครื่อง
