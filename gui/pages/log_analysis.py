"""
pages/log_analysis.py — ควบคุม Log_Sentinel.sh

Argument ที่ใช้จริง: -f -t -w -d -A -b -n -L -o (ตรงกับ getopts ของสคริปต์)
ค่าเริ่มต้น: Threshold=5, Window=600, Auto-Ban=Disabled, Dry-run=Enabled
"""
from __future__ import annotations

import os
import tkinter as tk
from tkinter import ttk, filedialog, messagebox, simpledialog

from .. import db, theme, validators
from ..dependency_check import is_root
from ..process_runner import ProcessRunner
from ..widgets import LogConsole, StatusBadge, make_treeview


class LogAnalysisPage(ttk.Frame):
    def __init__(self, parent, ctx, app):
        super().__init__(parent)
        self.ctx = ctx
        self.app = app
        self.runner = ProcessRunner()
        self._build()

    def _build(self) -> None:
        self.columnconfigure(0, weight=1)
        self.rowconfigure(2, weight=1)

        header = ttk.Frame(self)
        header.grid(row=0, column=0, sticky="ew", pady=(0, 14))
        header.columnconfigure(0, weight=1)
        ttk.Label(header, text="Log Analysis", style="Title.TLabel").grid(row=0, column=0, sticky="w")
        ttk.Label(header, text="Log_Sentinel.sh — brute-force / failed-login detection + Auto-Ban",
                  style="Muted.TLabel").grid(row=1, column=0, sticky="w")

        form = ttk.Frame(self, style="Card.TFrame", padding=16)
        form.grid(row=1, column=0, sticky="ew", pady=(0, 14))
        for i in range(4):
            form.columnconfigure(i, weight=1)

        # Log file
        ttk.Label(form, text="Log File (-f) *", style="Card.TLabel").grid(row=0, column=0, sticky="w")
        self.log_file_var = tk.StringVar()
        ttk.Entry(form, textvariable=self.log_file_var).grid(
            row=1, column=0, columnspan=3, sticky="ew", padx=(0, 6))
        ttk.Button(form, text="Browse…", command=self._browse_log).grid(row=1, column=3, sticky="ew")

        # Allowlist
        ttk.Label(form, text="Allowlist File (-A)", style="Card.TLabel").grid(
            row=2, column=0, sticky="w", pady=(10, 0))
        self.allowlist_var = tk.StringVar()
        ttk.Entry(form, textvariable=self.allowlist_var).grid(
            row=3, column=0, columnspan=3, sticky="ew", padx=(0, 6))
        ttk.Button(form, text="Browse…", command=self._browse_allowlist).grid(
            row=3, column=3, sticky="ew")

        # Threshold / window
        ttk.Label(form, text="Threshold (-t)", style="Card.TLabel").grid(
            row=4, column=0, sticky="w", pady=(10, 0))
        self.threshold_var = tk.StringVar(value="5")
        ttk.Entry(form, textvariable=self.threshold_var, width=10).grid(
            row=5, column=0, sticky="w")

        ttk.Label(form, text="Time Window seconds (-w)", style="Card.TLabel").grid(
            row=4, column=1, sticky="w", pady=(10, 0))
        self.window_var = tk.StringVar(value="600")
        ttk.Entry(form, textvariable=self.window_var, width=10).grid(
            row=5, column=1, sticky="w")

        ttk.Label(form, text="Database (-d)", style="Card.TLabel").grid(
            row=4, column=2, sticky="w", pady=(10, 0))
        self.db_label = ttk.Label(form, text=self.ctx.db_path, style="CardMuted.TLabel")
        self.db_label.grid(row=5, column=2, columnspan=2, sticky="w")

        # toggles
        toggles = ttk.Frame(form, style="Card.TFrame")
        toggles.grid(row=6, column=0, columnspan=4, sticky="w", pady=(14, 0))
        self.low_impact_var = tk.BooleanVar(value=False)
        ttk.Checkbutton(toggles, text="Low-impact mode (-L)", variable=self.low_impact_var,
                         style="Card.TCheckbutton").pack(side="left", padx=(0, 16))
        self.dry_run_var = tk.BooleanVar(value=True)
        ttk.Checkbutton(toggles, text="Dry-run (-n)", variable=self.dry_run_var,
                         style="Card.TCheckbutton", command=self._on_toggle_dry_run).pack(
            side="left", padx=(0, 16))
        self.auto_ban_var = tk.BooleanVar(value=False)
        ttk.Checkbutton(toggles, text="Auto-Ban (-b)", variable=self.auto_ban_var,
                         style="Card.TCheckbutton", command=self._on_toggle_auto_ban).pack(
            side="left", padx=(0, 16))
        self.autoban_warning = ttk.Label(form, text="", style="CardMuted.TLabel",
                                          foreground=theme.YELLOW, wraplength=760, justify="left")
        self.autoban_warning.grid(row=7, column=0, columnspan=4, sticky="w", pady=(6, 0))

        btns = ttk.Frame(form, style="Card.TFrame")
        btns.grid(row=8, column=0, columnspan=4, sticky="w", pady=(14, 0))
        self.start_btn = ttk.Button(btns, text="▶ Start Analysis", style="Accent.TButton",
                                     command=self._start)
        self.start_btn.pack(side="left", padx=(0, 8))
        self.stop_btn = ttk.Button(btns, text="■ Stop", style="Danger.TButton",
                                    command=self._stop, state="disabled")
        self.stop_btn.pack(side="left")
        self.status_badge = StatusBadge(btns, text="Idle", status="idle", framestyle="Card.TFrame")
        self.status_badge.pack(side="left", padx=16)

        # ---- results area: console (left) + detected IP table (right) ----
        results = ttk.Frame(self)
        results.grid(row=2, column=0, sticky="nsew")
        results.columnconfigure(0, weight=2)
        results.columnconfigure(1, weight=1)
        results.rowconfigure(0, weight=1)

        console_card = ttk.Frame(results, style="Card.TFrame", padding=14)
        console_card.grid(row=0, column=0, sticky="nsew", padx=(0, 8))
        console_card.columnconfigure(0, weight=1)
        console_card.rowconfigure(1, weight=1)
        ttk.Label(console_card, text="Real-time Output", style="CardHeading.TLabel").grid(
            row=0, column=0, sticky="w", pady=(0, 8))
        self.console = LogConsole(console_card, height=18)
        self.console.grid(row=1, column=0, sticky="nsew")

        table_card = ttk.Frame(results, style="Card.TFrame", padding=14)
        table_card.grid(row=0, column=1, sticky="nsew")
        table_card.columnconfigure(0, weight=1)
        table_card.rowconfigure(1, weight=1)
        ttk.Label(table_card, text="Detected IPs (from DB)", style="CardHeading.TLabel").grid(
            row=0, column=0, sticky="w", pady=(0, 8))
        frame, self.ip_tree = make_treeview(
            table_card, columns=("ip", "count", "action", "when"),
            headings={"ip": "IP", "count": "Fails", "action": "Action", "when": "Detected At"},
            widths={"ip": 110, "count": 50, "action": 80, "when": 130}, height=18,
        )
        frame.grid(row=1, column=0, sticky="nsew")

        self._refresh_table()
        self._on_toggle_dry_run()

    # ------------------------------------------------------------------
    def _browse_log(self) -> None:
        path = filedialog.askopenfilename(
            title="เลือกไฟล์ Log",
            filetypes=[("Log/Text/Gzip", "*.log *.txt *.gz"), ("All files", "*.*")])
        if path:
            self.log_file_var.set(path)

    def _browse_allowlist(self) -> None:
        path = filedialog.askopenfilename(title="เลือกไฟล์ Allowlist",
                                           filetypes=[("Text", "*.txt"), ("All files", "*.*")])
        if path:
            self.allowlist_var.set(path)

    def _on_toggle_dry_run(self) -> None:
        self._update_autoban_warning()

    def _on_toggle_auto_ban(self) -> None:
        if self.auto_ban_var.get() and not self.dry_run_var.get():
            if not messagebox.askyesno(
                    "ยืนยันการเปิด Auto-Ban จริง",
                    "คุณกำลังเปิด Auto-Ban โดยปิด Dry-run — การทำแบบนี้จะสั่ง "
                    "iptables/ip6tables บล็อก IP จริงเมื่อเจอ IP ที่เข้าเกณฑ์\n\n"
                    "ต้องการดำเนินการต่อหรือไม่? (ยังต้องพิมพ์ยืนยันอีกครั้งตอนกด Start)"):
                self.auto_ban_var.set(False)
        self._update_autoban_warning()

    def _update_autoban_warning(self) -> None:
        if self.auto_ban_var.get() and not self.dry_run_var.get():
            root_note = "" if is_root() else " (คำเตือน: โปรแกรมนี้ไม่ได้รันด้วย root — การบล็อกจริงจะล้มเหลว)"
            self.autoban_warning.configure(
                text="⚠ Auto-Ban จริงเปิดอยู่ (ไม่มี Dry-run) จะมีการแก้ไข firewall จริง"
                     + root_note)
        elif self.auto_ban_var.get() and self.dry_run_var.get():
            self.autoban_warning.configure(
                text="Auto-Ban เปิดแต่ Dry-run ยังเปิดอยู่ — จะแสดงคำสั่งที่ 'จะ' รันเท่านั้น ไม่แก้ firewall จริง")
        else:
            self.autoban_warning.configure(text="")

    # ------------------------------------------------------------------
    def _start(self) -> None:
        if self.runner.is_running:
            messagebox.showinfo("กำลังทำงาน", "มีการวิเคราะห์ log กำลังรันอยู่แล้ว")
            return
        log_file = self.log_file_var.get().strip()
        threshold = self.threshold_var.get().strip()
        window = self.window_var.get().strip()
        allowlist = self.allowlist_var.get().strip()

        if not log_file or not os.path.isfile(log_file):
            messagebox.showerror("Input ไม่ถูกต้อง", "กรุณาเลือกไฟล์ Log ที่มีอยู่จริง")
            return
        if not validators.is_positive_int(threshold):
            messagebox.showerror("Input ไม่ถูกต้อง", "Threshold ต้องเป็นจำนวนเต็มบวก")
            return
        if not validators.is_positive_int(window):
            messagebox.showerror("Input ไม่ถูกต้อง", "Time Window ต้องเป็นจำนวนเต็มบวก (วินาที)")
            return
        if allowlist and not os.path.isfile(allowlist):
            messagebox.showerror("Input ไม่ถูกต้อง", "ไม่พบไฟล์ Allowlist ที่ระบุ")
            return

        auto_ban = self.auto_ban_var.get()
        dry_run = self.dry_run_var.get()

        if auto_ban and not dry_run:
            if not is_root():
                messagebox.showerror(
                    "ต้องใช้สิทธิ์ root",
                    "Auto-Ban (-b) แบบไม่ใช่ Dry-run ต้องรันด้วยสิทธิ์ root/sudo\n"
                    "กรุณาเปิดโปรแกรมใหม่ด้วย sudo หรือเปิด Dry-run ไว้ก่อน")
                return
            confirm = simpledialog.askstring(
                "ยืนยันการบล็อก IP จริง",
                "การดำเนินการนี้จะบล็อก IP จริงผ่าน iptables/ip6tables\n"
                "พิมพ์ YES (ตัวพิมพ์ใหญ่) เพื่อยืนยัน:",
            )
            if confirm != "YES":
                messagebox.showinfo("ยกเลิก", "ยกเลิกการบล็อก IP จริง เนื่องจากไม่ได้ยืนยัน")
                return

        script = self.ctx.script_path("Log_Sentinel.sh")
        if not os.path.isfile(script):
            messagebox.showerror("ไม่พบ Script", f"ไม่พบ {script}")
            return

        argv = [script, "-f", log_file, "-t", threshold, "-w", window,
                "-d", self.ctx.db_path,
                "-o", self.ctx.output_path("log-sentinel-report.txt")]
        if allowlist:
            argv += ["-A", allowlist]
        if auto_ban:
            argv.append("-b")
        if dry_run:
            argv.append("-n")
        if self.low_impact_var.get():
            argv.append("-L")

        self.console.clear()
        self.console.append(f"$ {' '.join(argv)}", "info")
        self.status_badge.set_status("running", "Running")
        self.start_btn.configure(state="disabled")
        self.stop_btn.configure(state="normal")
        self.app.set_global_status("Running: Log Sentinel", "running")
        try:
            self.runner.start(argv, cwd=self.ctx.project_dir)
        except (RuntimeError, ValueError) as exc:
            messagebox.showerror("เริ่มงานไม่สำเร็จ", str(exc))
            self._reset_buttons()
            return
        self._poll()

    def _stop(self) -> None:
        self.runner.stop()
        self.console.append("[*] กำลังหยุด process ...", "stderr")

    def _poll(self) -> None:
        while True:
            try:
                ev = self.runner.events.get_nowait()
            except Exception:
                break
            if ev.kind == "line":
                self.console.append(ev.text, "stderr" if ev.stream == "stderr" else "stdout")
            elif ev.kind == "error":
                self.console.append(f"[ERROR] {ev.error}", "error")
            elif ev.kind == "done":
                self._on_done(ev.exit_code)
                return
        self.after(150, self._poll)

    def _on_done(self, exit_code) -> None:
        if exit_code == 0:
            self.console.append("เสร็จสิ้น: exit code 0 (สำเร็จ)", "success")
            self.status_badge.set_status("ok", "Success")
            self.app.set_global_status("Log Sentinel: Success", "ok")
        elif exit_code == 2:
            self.console.append(
                "เสร็จสิ้น: exit code 2 — สแกนสำเร็จ แต่บันทึกผลลง Database ไม่สำเร็จ", "stderr")
            self.status_badge.set_status("warning", "Partial (DB save failed)")
            self.app.set_global_status("Log Sentinel: Partial", "warning")
        else:
            self.console.append(f"เสร็จสิ้นด้วย error: exit code {exit_code}", "error")
            self.status_badge.set_status("error", f"Failed (exit={exit_code})")
            self.app.set_global_status("Log Sentinel: Failed", "error")
        self._reset_buttons()
        self._refresh_table()

    def _reset_buttons(self) -> None:
        self.start_btn.configure(state="normal")
        self.stop_btn.configure(state="disabled")

    def _refresh_table(self) -> None:
        for row in self.ip_tree.get_children():
            self.ip_tree.delete(row)
        rows = db.get_ips_logs(self.ctx.db_path, limit=100)
        if not rows:
            self.ip_tree.insert("", "end", values=("No Data", "", "", ""))
            return
        for r in rows:
            self.ip_tree.insert("", "end", values=(r["ip"], r["fail_count"], r["action"], r["detected_at"]))

    def on_show(self) -> None:
        self.db_label.configure(text=self.ctx.db_path)
        self._refresh_table()
