#!/usr/bin/env bash
# ==========================================================
# fetch_remote_logs.sh — ดึงเฉพาะบรรทัด sshd ใหม่จาก server เป้าหมาย
# ผ่าน SSH (แบบ Pull) โดยใช้ "forced command" บนฝั่ง target เท่านั้น
# (ดู remote-reader/log-reader.sh + README_REMOTE.md สำหรับวิธีติดตั้งฝั่ง target)
#
# ไม่ติดตั้งอะไรบน MICROSOC เอง นอกจากสคริปต์นี้ — ไม่มี daemon ค้างรัน
# ไม่มีพอร์ตใหม่เปิด ใช้แค่ SSH client ที่มีอยู่แล้ว
#
# Output: พิมพ์ "NAME|SCAN_TARGET|CHUNK_FILE" ออก stdout ทีละบรรทัดต่อ
#         target ที่ "มีบรรทัดใหม่จริง" เท่านั้น (ให้ orchestrator อ่านต่อ)
#         ข้อความสถานะ/แจ้งเตือนอื่นๆ ทั้งหมดออก stderr
#
# วิธีใช้: ./fetch_remote_logs.sh [targets.conf]
# ==========================================================
set -uo pipefail

if [[ "${1:-}" == "-h" || "${1:-}" == "--help" ]]; then
    cat <<'EOF'
usage: ./fetch_remote_logs.sh [targets.conf]

ดึง SSH log ใหม่ตาม target ที่ระบุใน targets.conf แล้วพิมพ์
NAME|SCAN_TARGET|CHUNK_FILE สำหรับ target ที่มีข้อมูลใหม่.
EOF
    exit 0
fi

PROJECT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
TARGETS_FILE="${1:-$PROJECT_DIR/targets.conf}"
STATE_DIR="$PROJECT_DIR/.remote_state"
CHUNK_DIR="$PROJECT_DIR/remote_logs"
ROTATE_FALLBACK_LINES=5000   # ถ้าตรวจพบ log rotate บน target ให้ดึงย้อนหลังสูงสุดกี่บรรทัด

mkdir -p "$STATE_DIR" "$CHUNK_DIR"

if [ ! -f "$TARGETS_FILE" ]; then
    echo "[!] ไม่พบไฟล์ targets: $TARGETS_FILE" >&2
    exit 1
fi

SSH_OPTS=(-o BatchMode=yes -o ConnectTimeout=10 -o StrictHostKeyChecking=accept-new -o LogLevel=ERROR)

while IFS= read -r raw_line || [ -n "$raw_line" ]; do
    line="${raw_line%%#*}"
    # shellcheck disable=SC2086
    line=$(echo $line)   # trim ช่องว่างหัว-ท้าย
    [ -z "$line" ] && continue

    read -r NAME HOST PORT SSHUSER KEYFILE SCANTARGET <<< "$line"
    if [ -z "${NAME:-}" ] || [ -z "${HOST:-}" ] || [ -z "${PORT:-}" ] || \
       [ -z "${SSHUSER:-}" ] || [ -z "${KEYFILE:-}" ]; then
        echo "[!] บรรทัด targets.conf รูปแบบไม่ถูกต้อง (ต้องการ 5-6 คอลัมน์): $raw_line" >&2
        continue
    fi
    SCANTARGET="${SCANTARGET:-$HOST}"

    if [ ! -f "$KEYFILE" ]; then
        echo "[!] $NAME: ไม่พบ SSH key '$KEYFILE' — ข้าม target นี้" >&2
        continue
    fi

    REMOTE_COUNT=$(ssh -i "$KEYFILE" -p "$PORT" "${SSH_OPTS[@]}" "$SSHUSER@$HOST" wc 2>/dev/null)
    if [ -z "$REMOTE_COUNT" ] || ! [[ "$REMOTE_COUNT" =~ ^[0-9]+$ ]]; then
        echo "[!] $NAME: SSH เชื่อมต่อไม่สำเร็จ หรือ remote reader ตอบค่าไม่ถูกต้อง — ข้าม" >&2
        continue
    fi

    STATE_FILE="$STATE_DIR/${NAME}.lastline"
    LAST_LINE=0
    [ -f "$STATE_FILE" ] && LAST_LINE=$(cat "$STATE_FILE" 2>/dev/null || echo 0)
    [[ "$LAST_LINE" =~ ^[0-9]+$ ]] || LAST_LINE=0

    if [ "$REMOTE_COUNT" -lt "$LAST_LINE" ]; then
        START=$(( REMOTE_COUNT > ROTATE_FALLBACK_LINES ? REMOTE_COUNT - ROTATE_FALLBACK_LINES : 1 ))
        echo "[*] $NAME: ตรวจพบ log rotate บน target (remote=$REMOTE_COUNT < state=$LAST_LINE) — ดึงใหม่จากบรรทัดที่ $START" >&2
    else
        START=$(( LAST_LINE + 1 ))
    fi

    # บันทึก state ไว้ก่อนเสมอ แม้จะไม่มีบรรทัดใหม่ เพื่อไม่ให้รอบถัดไปดึงซ้ำ
    echo "$REMOTE_COUNT" > "$STATE_FILE"

    if [ "$START" -gt "$REMOTE_COUNT" ]; then
        echo "[*] $NAME: ไม่มีบรรทัดใหม่ตั้งแต่ครั้งก่อน (remote=$REMOTE_COUNT)" >&2
        continue
    fi

    # ชื่อไฟล์รวม line-range ไว้ด้วยเสมอ (ไม่ใช่แค่ timestamp) เพราะ timestamp
    # ละเอียดแค่ระดับวินาที — ถ้ารันถี่ๆ (เช่นตอนทดสอบ) สอง pull ในวินาที
    # เดียวกันจะได้ชื่อไฟล์ชนกันและไฟล์เก่าโดนทับ ทั้งที่ line range ไม่มีทางซ้ำ
    CHUNK_FILE="$CHUNK_DIR/${NAME}_$(date +%Y%m%d-%H%M%S)_L${START}-${REMOTE_COUNT}.log"
    if ! ssh -i "$KEYFILE" -p "$PORT" "${SSH_OPTS[@]}" "$SSHUSER@$HOST" "tail:$START" > "$CHUNK_FILE" 2>/dev/null; then
        echo "[!] $NAME: ดึง log chunk ไม่สำเร็จ — ข้าม" >&2
        rm -f "$CHUNK_FILE"
        continue
    fi

    LINES_FETCHED=$(wc -l < "$CHUNK_FILE" 2>/dev/null || echo 0)
    if [ "$LINES_FETCHED" -eq 0 ]; then
        echo "[*] $NAME: remote มีบรรทัดใหม่แต่ไม่มีบรรทัดที่เกี่ยวกับ sshd (fetched 0)" >&2
        rm -f "$CHUNK_FILE"
        continue
    fi

    echo "[OK] $NAME: ดึงมา $LINES_FETCHED บรรทัดใหม่ (remote line $START..$REMOTE_COUNT) -> $CHUNK_FILE" >&2
    echo "${NAME}|${SCANTARGET}|${CHUNK_FILE}"

done < "$TARGETS_FILE"
