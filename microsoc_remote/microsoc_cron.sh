#!/usr/bin/env bash
# ==========================================================
# microsoc_cron.sh — orchestrator สำหรับรันอัตโนมัติผ่าน cron
# (เช่น ทุก 6 ชม.) ทำ 3 อย่างตามลำดับ:
#
#   1) ดึง SSH log ใหม่จากทุก target ใน targets.conf (fetch_remote_logs.sh)
#      แล้วรัน Log_Sentinel.sh บนแต่ละ chunk ที่ได้
#   2) รัน Smart_Recon.sh สแกนพอร์ตของแต่ละ target (ตรวจพอร์ตที่เพิ่งเปิดใหม่)
#   3) รัน Micro_SOC_Report.sh ครั้งเดียวตอนท้าย เพื่ออัปเดต dashboard.html
#      (IP_Intel.sh เป็น optional stage เปิด/ปิดได้ด้วย flag -i)
#
# ไม่แก้ไข Log_Sentinel.sh / Smart_Recon.sh / Micro_SOC_Report.sh เดิมเลย
# เรียกผ่าน argument list เดิมทุกตัว เหมือนที่ GUI เรียก
#
# วิธีใช้:
#   ./microsoc_cron.sh                    # รันปกติ (ไม่รวม IP_Intel.sh)
#   ./microsoc_cron.sh -i                 # รวม IP_Intel.sh ด้วย
#   ./microsoc_cron.sh -t targets_other.conf
#
# ตั้ง cron ทุก 6 ชม.:
#   0 */6 * * * /path/microsoc_cron.sh -i >> /path/microsoc_remote/cron.log 2>&1
# ==========================================================
set -uo pipefail

PROJECT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
MICROSOC_DIR="${MICROSOC_DIR:-$(cd "$PROJECT_DIR/.." && pwd)}"   # โฟลเดอร์ที่มี *.sh เดิม
TARGETS_FILE="$PROJECT_DIR/targets.conf"
DB_FILE="$MICROSOC_DIR/microsoc.db"
DASHBOARD_FILE="$MICROSOC_DIR/dashboard.html"
RUN_IP_INTEL=0
THRESHOLD=5
WINDOW_SECONDS=600

while getopts "t:d:o:w:T:ih" opt; do
    case "$opt" in
        t) TARGETS_FILE="$OPTARG" ;;
        d) DB_FILE="$OPTARG" ;;
        o) DASHBOARD_FILE="$OPTARG" ;;
        w) WINDOW_SECONDS="$OPTARG" ;;
        T) THRESHOLD="$OPTARG" ;;
        i) RUN_IP_INTEL=1 ;;
        h) echo "usage: $0 [-t targets.conf] [-d microsoc.db] [-o dashboard.html] [-T threshold] [-w window_sec] [-i]"; exit 0 ;;
        *) echo "unknown option" >&2; exit 1 ;;
    esac
done

LOG_SENTINEL="$MICROSOC_DIR/Log_Sentinel.sh"
SMART_RECON="$MICROSOC_DIR/Smart_Recon.sh"
IP_INTEL="$MICROSOC_DIR/IP_Intel.sh"
REPORT="$MICROSOC_DIR/Micro_SOC_Report.sh"
FETCH="$PROJECT_DIR/fetch_remote_logs.sh"

echo "=============================================================="
echo " microsoc_cron.sh เริ่มทำงาน: $(date '+%Y-%m-%d %H:%M:%S')"
echo "=============================================================="

for f in "$LOG_SENTINEL" "$SMART_RECON" "$REPORT" "$FETCH" "$TARGETS_FILE"; do
    if [ ! -f "$f" ]; then
        echo "[!] ไม่พบไฟล์ที่จำเป็น: $f — หยุดการทำงาน" >&2
        exit 1
    fi
done

SCAN_TARGETS_SEEN=()
SENTINEL_FAILED=0
RECON_FAILED=0

echo
echo "--- ขั้นตอน 1/3: ดึง SSH log จากทุก target + รัน Log_Sentinel.sh ---"
while IFS='|' read -r NAME SCANTARGET CHUNK_FILE; do
    [ -z "$NAME" ] && continue
    echo "[*] [$NAME] วิเคราะห์ log ที่ดึงมาใหม่: $CHUNK_FILE"
    if ! "$LOG_SENTINEL" -f "$CHUNK_FILE" -t "$THRESHOLD" -w "$WINDOW_SECONDS" \
            -d "$DB_FILE" -o "$MICROSOC_DIR/log-sentinel-report-${NAME}.txt" -n; then
        ec=$?
        if [ "$ec" -eq 2 ]; then
            echo "[!] [$NAME] Log_Sentinel.sh: สแกนสำเร็จแต่บันทึก DB ไม่สำเร็จ (exit=2)" >&2
        else
            echo "[!] [$NAME] Log_Sentinel.sh ล้มเหลว (exit=$ec)" >&2
            SENTINEL_FAILED=1
        fi
    fi
    SCAN_TARGETS_SEEN+=("$SCANTARGET")
done < <("$FETCH" "$TARGETS_FILE")

echo
echo "--- ขั้นตอน 2/3: สแกนพอร์ตของแต่ละ target ด้วย Smart_Recon.sh ---"
if [ "${#SCAN_TARGETS_SEEN[@]}" -eq 0 ]; then
    # ไม่มี target ไหนมี log ใหม่เลยรอบนี้ — ยังควรสแกนพอร์ตของทุก target ใน
    # targets.conf อยู่ดี (พอร์ตใหม่ไม่เกี่ยวกับว่ามี SSH log ใหม่หรือไม่)
    while IFS= read -r raw_line || [ -n "$raw_line" ]; do
        line="${raw_line%%#*}"; line=$(echo $line); [ -z "$line" ] && continue
        read -r _NAME _HOST _PORT _USER _KEY _SCAN <<< "$line"
        SCAN_TARGETS_SEEN+=("${_SCAN:-$_HOST}")
    done < "$TARGETS_FILE"
fi
for scan_target in $(printf '%s\n' "${SCAN_TARGETS_SEEN[@]}" | sort -u); do
    [ -z "$scan_target" ] && continue
    echo "[*] สแกนพอร์ต: $scan_target"
    if ! "$SMART_RECON" "$scan_target" --non-interactive --web=skip --db="$DB_FILE"; then
        echo "[!] Smart_Recon.sh ล้มเหลวสำหรับ $scan_target" >&2
        RECON_FAILED=1
    fi
done

if [ "$RUN_IP_INTEL" -eq 1 ] && [ -f "$IP_INTEL" ]; then
    echo
    echo "--- (optional) รัน IP_Intel.sh ---"
    "$IP_INTEL" -d "$DB_FILE" -o "$MICROSOC_DIR/ip_investigation.html" || \
        echo "[!] IP_Intel.sh ล้มเหลว (ไม่กระทบสถานะรวม เพราะเป็น optional stage)" >&2
fi

echo
echo "--- ขั้นตอน 3/3: สร้าง dashboard.html ---"
"$REPORT" -d "$DB_FILE" -o "$DASHBOARD_FILE"
REPORT_EXIT=$?

echo
if [ "$REPORT_EXIT" -ne 0 ]; then
    echo ">>> สถานะรวม: FAILED (Micro_SOC_Report.sh exit=$REPORT_EXIT) <<<"
    exit 1
elif [ "$SENTINEL_FAILED" -eq 1 ] || [ "$RECON_FAILED" -eq 1 ]; then
    echo ">>> สถานะรวม: PARTIAL (dashboard สร้างสำเร็จ แต่บาง stage ก่อนหน้ามีปัญหา — ดู log ด้านบน) <<<"
    exit 0
else
    echo ">>> สถานะรวม: SUCCESS <<<"
    exit 0
fi
