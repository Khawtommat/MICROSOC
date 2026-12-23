"""
pages/network_recon.py — ควบคุม Smart_Recon.sh

เรียกเสมอด้วย: TARGET --non-interactive [--deep] --web=<skip|gobuster|nikto|both>
               --db=<path> [--gentle] [--low-impact]
"""
from __future__ import annotations

import os
import tkinter as tk
from tkinter import ttk, messagebox

from .. import db, theme, validators
from ..process_runner import ProcessRunner
from ..widgets import LogConsole, StatusBadge, make_treeview

WEB_CHOICES = [
    ("Skip", "skip"),
    ("Gobuster", "gobuster"),
    ("Nikto", "nikto"),
    ("Both", "both"),
]


class NetworkReconPage(ttk.Frame):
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
        ttk.Label(header, text="Network Reconnaissance", style="Title.TLabel").grid(
            row=0, column=0, sticky="w")
        ttk.Label(header, text="Smart_Recon.sh — Nmap port scan + optional Gobuster / Nikto",
                  style="Muted.TLabel").grid(row=1, column=0, sticky="w")

        form = ttk.Frame(self, style="Card.TFrame", padding=16)
        form.grid(row=1, column=0, sticky="ew", pady=(0, 14))
        for i in range(4):
            form.columnconfigure(i, weight=1)

        ttk.Label(form, text="Target IP or Domain *", style="Card.TLabel").grid(
            row=0, column=0, sticky="w")
        self.target_var = tk.StringVar()
        ttk.Entry(form, textvariable=self.target_var).grid(
            row=1, column=0, columnspan=4, sticky="ew")

        scan_frame = ttk.Frame(form, style="Card.TFrame")
        scan_frame.grid(row=2, column=0, columnspan=2, sticky="w", pady=(14, 0))
        ttk.Label(scan_frame, text="Scan Type", style="Card.TLabel").pack(anchor="w")
        self.scan_type_var = tk.StringVar(value="fast")
        ttk.Radiobutton(scan_frame, text="Fast Scan", value="fast", variable=self.scan_type_var,
                         style="Card.TRadiobutton").pack(anchor="w")
        ttk.Radiobutton(scan_frame, text="Deep Scan (--deep)", value="deep",
                         variable=self.scan_type_var, style="Card.TRadiobutton").pack(anchor="w")

        web_frame = ttk.Frame(form, style="Card.TFrame")
        web_frame.grid(row=2, column=2, columnspan=2, sticky="w", pady=(14, 0))
        ttk.Label(web_frame, text="Web Recon Tool (--web)", style="Card.TLabel").pack(anchor="w")
        self.web_var = tk.StringVar(value="skip")
        for label, value in WEB_CHOICES:
            ttk.Radiobutton(web_frame, text=label, value=value, variable=self.web_var,
                             style="Card.TRadiobutton").pack(anchor="w")

        toggles = ttk.Frame(form, style="Card.TFrame")
        toggles.grid(row=3, column=0, columnspan=4, sticky="w", pady=(14, 0))
        self.gentle_var = tk.BooleanVar(value=False)
        ttk.Checkbutton(toggles, text="Gentle mode (--gentle)", variable=self.gentle_var,
                         style="Card.TCheckbutton").pack(side="left", padx=(0, 16))
        self.low_impact_var = tk.BooleanVar(value=False)
        ttk.Checkbutton(toggles, text="Low-impact mode (--low-impact)",
                         variable=self.low_impact_var, style="Card.TCheckbutton").pack(
            side="left", padx=(0, 16))

        self.confirm_var = tk.BooleanVar(value=False)
        ttk.Checkbutton(
            form, text="ฉันได้รับอนุญาตให้สแกน Target นี้ (authorized target only)",
            variable=self.confirm_var, style="Card.TCheckbutton",
        ).grid(row=4, column=0, columnspan=4, sticky="w", pady=(10, 0))

        btns = ttk.Frame(form, style="Card.TFrame")
        btns.grid(row=5, column=0, columnspan=4, sticky="w", pady=(14, 0))
        self.start_btn = ttk.Button(btns, text="▶ Start Scan", style="Accent.TButton",
                                     command=self._start)
        self.start_btn.pack(side="left", padx=(0, 8))
        self.stop_btn = ttk.Button(btns, text="■ Stop", style="Danger.TButton",
                                    command=self._stop, state="disabled")
        self.stop_btn.pack(side="left")
        self.status_badge = StatusBadge(btns, text="Idle", status="idle", framestyle="Card.TFrame")
        self.status_badge.pack(side="left", padx=16)

        self.progress = ttk.Progressbar(form, mode="indeterminate")
        self.progress.grid(row=6, column=0, columnspan=4, sticky="ew", pady=(10, 0))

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
        ttk.Label(table_card, text="Ports / Services (current state)", style="CardHeading.TLabel").grid(
            row=0, column=0, sticky="w", pady=(0, 8))
        frame, self.port_tree = make_treeview(
            table_card, columns=("port", "proto", "service", "state"),
            headings={"port": "Port", "proto": "Proto", "service": "Service", "state": "State"},
            widths={"port": 60, "proto": 50, "service": 110, "state": 70}, height=18,
        )
        frame.grid(row=1, column=0, sticky="nsew")

    # ------------------------------------------------------------------
    def _start(self) -> None:
        if self.runner.is_running:
            messagebox.showinfo("กำลังทำงาน", "มีการสแกนกำลังรันอยู่แล้ว")
            return
        target = self.target_var.get().strip()
        if not validators.is_valid_target(target):
            messagebox.showerror("Input ไม่ถูกต้อง",
                                  "Target ต้องเป็น IP/CIDR หรือ domain ที่ถูกต้อง")
            return
        if not self.confirm_var.get():
            messagebox.showwarning("ต้องยืนยันก่อน",
                                    "กรุณายืนยันว่าคุณได้รับอนุญาตให้สแกน Target นี้")
            return
        script = self.ctx.script_path("Smart_Recon.sh")
        if not os.path.isfile(script):
            messagebox.showerror("ไม่พบ Script", f"ไม่พบ {script}")
            return

        argv = [script, target, "--non-interactive", f"--web={self.web_var.get()}",
                f"--db={self.ctx.db_path}"]
        if self.scan_type_var.get() == "deep":
            argv.append("--deep")
        if self.gentle_var.get():
            argv.append("--gentle")
        if self.low_impact_var.get():
            argv.append("--low-impact")

        self._current_target = target
        self.console.clear()
        self.console.append(f"$ {' '.join(argv)}", "info")
        self.status_badge.set_status("running", "Scanning")
        self.start_btn.configure(state="disabled")
        self.stop_btn.configure(state="normal")
        self.progress.start(12)
        self.app.set_global_status("Running: Smart Recon", "running")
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
            self.app.set_global_status("Smart Recon: Success", "ok")
        else:
            self.console.append(f"เสร็จสิ้นด้วย error: exit code {exit_code}", "error")
            self.status_badge.set_status("error", f"Failed (exit={exit_code})")
            self.app.set_global_status("Smart Recon: Failed", "error")
        self._reset_buttons()
        self._refresh_table()

    def _reset_buttons(self) -> None:
        self.start_btn.configure(state="normal")
        self.stop_btn.configure(state="disabled")
        self.progress.stop()

    def _refresh_table(self) -> None:
        for row in self.port_tree.get_children():
            self.port_tree.delete(row)
        target = getattr(self, "_current_target", None) or self.target_var.get().strip()
        rows = db.get_recon_assets(self.ctx.db_path, target=target or None)
        if not rows:
            self.port_tree.insert("", "end", values=("No Data", "", "", ""))
            return
        for r in rows:
            self.port_tree.insert("", "end", values=(r["port"], r["protocol"],
                                                       r["service"] or "—", r["state"]))

    def on_show(self) -> None:
        self._refresh_table()
