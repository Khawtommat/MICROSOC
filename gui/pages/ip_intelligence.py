"""
pages/ip_intelligence.py — ควบคุม IP_Intel.sh

Argument จริง: -d -o --limit --check --no-reputation --telegram
ห้ามแสดง API Key/Bot Token บนหน้าจอหรือ log เด็ดขาด (ไฟล์นี้ไม่อ่านค่า
secret ใดๆ เลย — ปล่อยให้ตัว bash script โหลด env file ของมันเอง)
"""
from __future__ import annotations

import os
import tkinter as tk
from tkinter import ttk, messagebox

from .. import db, theme, validators
from ..process_runner import ProcessRunner
from ..widgets import LogConsole, StatusBadge, make_treeview


class IPIntelligencePage(ttk.Frame):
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
        ttk.Label(header, text="IP Intelligence", style="Title.TLabel").grid(
            row=0, column=0, sticky="w")
        ttk.Label(header, text="IP_Intel.sh — RDAP/GeoIP + AbuseIPDB reputation + risk scoring",
                  style="Muted.TLabel").grid(row=1, column=0, sticky="w")

        form = ttk.Frame(self, style="Card.TFrame", padding=16)
        form.grid(row=1, column=0, sticky="ew", pady=(0, 14))
        for i in range(4):
            form.columnconfigure(i, weight=1)

        ttk.Label(form, text="Limit (--limit, จำนวน IP ล่าสุดจาก ips_logs)",
                  style="Card.TLabel").grid(row=0, column=0, sticky="w")
        self.limit_var = tk.StringVar(value="20")
        ttk.Entry(form, textvariable=self.limit_var, width=10).grid(row=1, column=0, sticky="w")

        ttk.Label(form, text="Check single IP manually (--check)", style="Card.TLabel").grid(
            row=0, column=1, sticky="w")
        self.check_ip_var = tk.StringVar()
        ttk.Entry(form, textvariable=self.check_ip_var).grid(
            row=1, column=1, columnspan=2, sticky="ew")

        toggles = ttk.Frame(form, style="Card.TFrame")
        toggles.grid(row=2, column=0, columnspan=4, sticky="w", pady=(14, 0))
        self.reputation_var = tk.BooleanVar(value=True)
        ttk.Checkbutton(toggles, text="Enable AbuseIPDB Reputation Lookup",
                         variable=self.reputation_var, style="Card.TCheckbutton").pack(
            side="left", padx=(0, 16))
        self.telegram_var = tk.BooleanVar(value=False)
        ttk.Checkbutton(toggles, text="Send Telegram alert for high-risk IPs (--telegram)",
                         variable=self.telegram_var, style="Card.TCheckbutton").pack(
            side="left", padx=(0, 16))

        btns = ttk.Frame(form, style="Card.TFrame")
        btns.grid(row=3, column=0, columnspan=4, sticky="w", pady=(14, 0))
        self.start_btn = ttk.Button(btns, text="▶ Start Investigation", style="Accent.TButton",
                                     command=self._start)
        self.start_btn.pack(side="left", padx=(0, 8))
        self.stop_btn = ttk.Button(btns, text="■ Stop", style="Danger.TButton",
                                    command=self._stop, state="disabled")
        self.stop_btn.pack(side="left")
        self.status_badge = StatusBadge(btns, text="Idle", status="idle", framestyle="Card.TFrame")
        self.status_badge.pack(side="left", padx=16)

        # ---- results ----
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
        self.console = LogConsole(console_card, height=16)
        self.console.grid(row=1, column=0, sticky="nsew")

        right = ttk.Frame(results, style="Card.TFrame", padding=14)
        right.grid(row=0, column=1, sticky="nsew")
        right.columnconfigure(0, weight=1)
        right.rowconfigure(1, weight=1)
        right.rowconfigure(3, weight=1)

        ttk.Label(right, text="Investigated IPs", style="CardHeading.TLabel").grid(
            row=0, column=0, sticky="w", pady=(0, 8))
        frame, self.ip_tree = make_treeview(
            right, columns=("ip", "country", "org", "risk", "status"),
            headings={"ip": "IP", "country": "Country", "org": "ASN Org",
                      "risk": "Risk", "status": "Status"},
            widths={"ip": 100, "country": 70, "org": 130, "risk": 70, "status": 70}, height=10,
        )
        frame.grid(row=1, column=0, sticky="nsew")
        self.ip_tree.bind("<<TreeviewSelect>>", self._on_select_ip)

        ttk.Label(right, text="Details", style="CardHeading.TLabel").grid(
            row=2, column=0, sticky="w", pady=(10, 4))
        self.detail_text = tk.Text(right, height=10, bg=theme.BG_INPUT, fg=theme.TEXT_PRIMARY,
                                    relief="flat", wrap="word", font=(theme.FONT_MONO, 9),
                                    state="disabled", padx=8, pady=6)
        self.detail_text.grid(row=3, column=0, sticky="nsew")

        self._refresh_table()

    # ------------------------------------------------------------------
    def _start(self) -> None:
        if self.runner.is_running:
            messagebox.showinfo("กำลังทำงาน", "มีการตรวจสอบ IP กำลังรันอยู่แล้ว")
            return
        limit = self.limit_var.get().strip()
        check_ip = self.check_ip_var.get().strip()

        if not validators.is_non_negative_int(limit):
            messagebox.showerror("Input ไม่ถูกต้อง", "--limit ต้องเป็นตัวเลข")
            return
        if check_ip and not validators.is_valid_ip(check_ip):
            messagebox.showerror("Input ไม่ถูกต้อง", "--check ต้องเป็น IP ที่ถูกต้อง")
            return

        script = self.ctx.script_path("IP_Intel.sh")
        if not os.path.isfile(script):
            messagebox.showerror("ไม่พบ Script", f"ไม่พบ {script}")
            return

        argv = [script, "-d", self.ctx.db_path,
                "-o", self.ctx.output_path(self.ctx.cfg.get(
                    "ip_investigation_file", "ip_investigation.html")),
                "--limit", limit]
        if check_ip:
            argv += ["--check", check_ip]
        if not self.reputation_var.get():
            argv.append("--no-reputation")
        if self.telegram_var.get():
            argv.append("--telegram")

        self.console.clear()
        self.console.append(f"$ {' '.join(argv)}", "info")
        self.status_badge.set_status("running", "Investigating")
        self.start_btn.configure(state="disabled")
        self.stop_btn.configure(state="normal")
        self.app.set_global_status("Running: IP Intelligence", "running")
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
            self.app.set_global_status("IP Intel: Success", "ok")
        else:
            self.console.append(f"เสร็จสิ้นด้วย error: exit code {exit_code}", "error")
            self.status_badge.set_status("error", f"Failed (exit={exit_code})")
            self.app.set_global_status("IP Intel: Failed", "error")
        self._reset_buttons()
        self._refresh_table()

    def _reset_buttons(self) -> None:
        self.start_btn.configure(state="normal")
        self.stop_btn.configure(state="disabled")

    def _refresh_table(self) -> None:
        for row in self.ip_tree.get_children():
            self.ip_tree.delete(row)
        rows = db.get_all_investigated_ips(self.ctx.db_path, limit=200)
        if not rows:
            self.ip_tree.insert("", "end", values=("No Data", "", "", "", ""))
            return
        for r in rows:
            risk = r["risk_level"] if "risk_level" in r.keys() and r["risk_level"] else "—"
            self.ip_tree.insert("", "end", values=(
                r["ip"], r["country"] or "—", r["as_org"] or "—", risk, r["status"]))

    def _on_select_ip(self, _event) -> None:
        sel = self.ip_tree.selection()
        if not sel:
            return
        values = self.ip_tree.item(sel[0], "values")
        ip = values[0]
        if ip == "No Data":
            return
        intel = db.get_ip_intelligence(self.ctx.db_path, ip)
        risk = db.get_ip_risk_latest(self.ctx.db_path, ip)
        reputation = db.get_ip_reputation(self.ctx.db_path, ip)

        lines = [f"IP: {ip}"]
        if intel:
            lines += [
                f"Country: {intel['country'] or '—'}  Region: {intel['region'] or '—'}  City: {intel['city'] or '—'}",
                f"ASN: {intel['asn'] or '—'}  Org: {intel['as_org'] or '—'}",
                f"Network Range: {intel['network_range'] or '—'}",
                f"RDAP Org: {intel['rdap_org'] or '—'}",
                f"Abuse Contact: {intel['abuse_contact'] or '—'}",
                f"Source: {intel['source'] or '—'}   Status: {intel['status']}",
                f"Fetched At: {intel['fetched_at']}",
            ]
        else:
            lines.append("ไม่มีข้อมูล RDAP/GeoIP (No Data)")

        lines.append("")
        if risk:
            lines += [
                f"Risk Score: {risk['risk_score']} ({risk['risk_level']})",
                f"Assessed At: {risk['assessed_at']}",
                f"Based on {risk['based_on_events']} events, reputation data: "
                f"{'yes' if risk['based_on_reputation'] else 'no'}",
                f"Reasons: {risk['reasons_json']}",
            ]
        else:
            lines.append("ไม่มี Risk Assessment (No Data)")

        lines.append("")
        if reputation:
            for rep in reputation:
                lines.append(
                    f"[{rep['provider']}] score={rep['abuse_score']} "
                    f"reports={rep['reports_count']} status={rep['status']} "
                    f"fetched={rep['fetched_at']}"
                )
        else:
            lines.append("ไม่มีข้อมูล Reputation (No Data)")

        self.detail_text.configure(state="normal")
        self.detail_text.delete("1.0", "end")
        self.detail_text.insert("1.0", "\n".join(lines))
        self.detail_text.configure(state="disabled")

    def on_show(self) -> None:
        self._refresh_table()
