#!/bin/bash
# log-reader.sh — forced-command script รันบน "target" server
# อนุญาตแค่ 2 การกระทำ: wc (นับบรรทัด) และ tail:<N> (ดึงบรรทัดใหม่จาก N เป็นต้นไป)
# อ่านได้แค่ไฟล์เดียวที่ระบุไว้ตายตัว (LOG) เท่านั้น ห้ามรับ path จาก client
set -euo pipefail
LOG="/var/log/auth.log"
case "${SSH_ORIGINAL_COMMAND:-}" in
    wc)
        wc -l < "$LOG" 2>/dev/null || echo 0
        ;;
    tail:*)
        N="${SSH_ORIGINAL_COMMAND#tail:}"
        case "$N" in ''|*[!0-9]*) echo "invalid line number" >&2; exit 1 ;; esac
        tail -n +"$N" "$LOG" 2>/dev/null | grep -i sshd || true
        ;;
    *)
        echo "command not allowed" >&2
        exit 1
        ;;
esac
