#!/usr/bin/env python3
"""
microsoc_gui.py — Entry point ของ MICROSOC Desktop GUI

ใช้งาน:
    python3 microsoc_gui.py

รันจากโฟลเดอร์โปรเจกต์เดิมที่มี MICROSOC.sh, Log_Sentinel.sh, Smart_Recon.sh,
Micro_SOC_Report.sh, IP_Intel.sh, microsoc.db อยู่แล้ว (หรือตั้ง Project
Directory ใหม่ได้ในหน้า Settings หลังเปิดโปรแกรม)

ห้ามรันด้วย sudo/root เป็นค่าเริ่มต้น — สิทธิ์ root จำเป็นเฉพาะตอนเปิดใช้
Auto-Ban (-b) แบบไม่ใช่ Dry-run ผ่านหน้า Log Analysis เท่านั้น ซึ่ง GUI
จะตรวจสอบและแจ้งเตือนให้เองตอนนั้น
"""
from __future__ import annotations

import sys
import tkinter as tk
from tkinter import messagebox


def main() -> int:
    try:
        from gui.app import run
    except ImportError as exc:
        print(f"[!] ไม่สามารถ import โมดูล GUI ได้: {exc}", file=sys.stderr)
        print("    ตรวจสอบว่ารัน python3 จากโฟลเดอร์เดียวกับไฟล์ microsoc_gui.py "
              "และมีโฟลเดอร์ gui/ อยู่ข้างๆ", file=sys.stderr)
        return 1

    try:
        run()
    except tk.TclError as exc:
        # มักเกิดตอนไม่มี display (เช่น รันผ่าน SSH แบบไม่มี X forwarding)
        print(f"[!] ไม่สามารถเปิดหน้าต่าง GUI ได้: {exc}", file=sys.stderr)
        print("    ตรวจสอบว่ามี X server / DISPLAY พร้อมใช้งาน "
              "(เช่น เปิดบน Kali Desktop โดยตรง หรือใช้ -X ตอน SSH)", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
