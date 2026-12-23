"""
pages/reports.py — ควบคุม Micro_SOC_Report.sh (สร้าง dashboard.html + export)
พร้อมหน้า Dashboard แบบ native ในตัว GUI เอง (ไม่ต้องเปิด browser)

Argument จริง: -d -o -e -x --telegram
"""
from __future__ import annotations

import datetime
import os
import tkinter as tk
import webbrowser
from tkinter import ttk, filedialog, messagebox

from .. import db, theme
from ..process_runner import ProcessRunner
from ..widgets import LogConsole, StatusBadge, StatCard, ScrollFrame, make_treeview

EXPORT_CHOICES = [("None", ""), ("CSV", "csv"), ("JSON", "json")]


class ReportsPage(ttk.Frame):
    def __init__(self, parent, ctx, app):
        super().__init__(parent)
        self.ctx = ctx
        self.app = app
        self.runner = ProcessRunner()
        self._history = []
        self._build()

    def _build(self) -> None:
        self.columnconfigure(0, weight=1)
        self.rowconfigure(2, weight=1)

        header = ttk.Frame(self)
        header.grid(row=0, column=0, sticky="ew", pady=(0, 14))
        ttk.Label(header, text="Reports & Dashboard", style="Title.TLabel").grid(
            row=0, column=0, sticky="w")
        ttk.Label(header, text="Micro_SOC_Report.sh — generate dashboard.html + export CSV/JSON",
                  style="Muted.TLabel").grid(row=1, column=0, sticky="w")

        form = ttk.Frame(self, style="Card.TFrame", padding=16)
        form.grid(row=1, column=0, sticky="ew", pady=(0, 14))
        for i in range(4):
            form.columnconfigure(i, weight=1)

        ttk.Label(form, text="Dashboard output file (-o)", style="Card.TLabel").grid(
            row=0, column=0, sticky="w")
        self.dashboard_var = tk.StringVar(value=self.ctx.cfg.get("dashboard_file", "dashboard.html"))
        ttk.Entry(form, textvariable=self.dashboard_var).grid(
            row=1, column=0, columnspan=2, sticky="ew", padx=(0, 6))

        ttk.Label(form, text="Export format (-e)", style="Card.TLabel").grid(
            row=0, column=2, sticky="w")
        self.export_var = tk.StringVar(value="")
        export_combo = ttk.Combobox(form, state="readonly",
                                     values=[label for label, _ in EXPORT_CHOICES])
        export_combo.current(0)
        export_combo.grid(row=1, column=2, sticky="ew")
        export_combo.bind("<<ComboboxSelected>>",
                           lambda e: self.export_var.set(
                               dict(EXPORT_CHOICES)[export_combo.get()]))

        ttk.Label(form, text="Export folder (-x)", style="Card.TLabel").grid(
            row=0, column=3, sticky="w")
        export_dir_frame = ttk.Frame(form, style="Card.TFrame")
        export_dir_frame.grid(row=1, column=3, sticky="ew")
        export_dir_frame.columnconfigure(0, weight=1)
        self.export_dir_var = tk.StringVar(value=self.ctx.cfg.get("export_dir", "exports"))
        ttk.Entry(export_dir_frame, textvariable=self.export_dir_var).grid(
            row=0, column=0, sticky="ew")
        ttk.Button(export_dir_frame, text="…", width=3, command=self._browse_export_dir).grid(
            row=0, column=1)

        self.telegram_var = tk.BooleanVar(value=False)
        ttk.Checkbutton(form, text="Send daily summary to Telegram (--telegram)",
                         variable=self.telegram_var, style="Card.TCheckbutton").grid(
            row=2, column=0, columnspan=4, sticky="w", pady=(12, 0))

        btns = ttk.Frame(form, style="Card.TFrame")
        btns.grid(row=3, column=0, columnspan=4, sticky="w", pady=(14, 0))
        self.gen_btn = ttk.Button(btns, text="▶ Generate Dashboard", style="Accent.TButton",
                                   command=self._generate)
        self.gen_btn.pack(side="left", padx=(0, 8))
        ttk.Button(btns, text="🌐 Open HTML Dashboard", command=self._open_dashboard).pack(
            side="left", padx=(0, 8))
        ttk.Button(btns, text="🔍 Open IP Investigation", command=self._open_ip_investigation).pack(
            side="left", padx=(0, 8))
        self.status_badge = StatusBadge(btns, text="Idle", status="idle", framestyle="Card.TFrame")
        self.status_badge.pack(side="left", padx=16)

        # ---- Notebook: "Run & History" (ของเดิม) + "Dashboard" (native, ใหม่) ----
        self.notebook = ttk.Notebook(self)
        self.notebook.grid(row=2, column=0, sticky="nsew")
        self.notebook.bind("<<NotebookTabChanged>>", self._on_tab_changed)

        run_tab = ttk.Frame(self.notebook)
        dash_tab = ttk.Frame(self.notebook)
        self.notebook.add(run_tab, text="▶ Run & History")
        self.notebook.add(dash_tab, text="📊 Dashboard (In-App)")

        self._build_run_tab(run_tab)
        self._build_dashboard_tab(dash_tab)

    # ------------------------------------------------------------------
    # Tab 1: Run & History (ของเดิม)
    # ------------------------------------------------------------------
    def _build_run_tab(self, parent) -> None:
        parent.columnconfigure(0, weight=2)
        parent.columnconfigure(1, weight=1)
        parent.rowconfigure(0, weight=1)

        console_card = ttk.Frame(parent, style="Card.TFrame", padding=14)
        console_card.grid(row=0, column=0, sticky="nsew", padx=(0, 8), pady=8)
        console_card.columnconfigure(0, weight=1)
        console_card.rowconfigure(1, weight=1)
        ttk.Label(console_card, text="Real-time Output", style="CardHeading.TLabel").grid(
            row=0, column=0, sticky="w", pady=(0, 8))
        self.console = LogConsole(console_card, height=16)
        self.console.grid(row=1, column=0, sticky="nsew")

        hist_card = ttk.Frame(parent, style="Card.TFrame", padding=14)
        hist_card.grid(row=0, column=1, sticky="nsew", pady=8)
        hist_card.columnconfigure(0, weight=1)
        hist_card.rowconfigure(1, weight=1)
        ttk.Label(hist_card, text="Generation History (this session)", style="CardHeading.TLabel").grid(
            row=0, column=0, sticky="w", pady=(0, 8))
        frame, self.hist_tree = make_treeview(
            hist_card, columns=("time", "status", "exit"),
            headings={"time": "Time", "status": "Status", "exit": "Exit Code"},
            widths={"time": 140, "status": 80, "exit": 70}, height=16,
        )
        frame.grid(row=1, column=0, sticky="nsew")

    # ------------------------------------------------------------------
    # Tab 2: Dashboard (In-App) — native Tkinter, อ่านจาก microsoc.db โดยตรง
    # ไม่ต้องเปิด browser และไม่ใช้ dependency เพิ่มเติมใดๆ
    # ------------------------------------------------------------------
    def _build_dashboard_tab(self, parent) -> None:
        parent.columnconfigure(0, weight=1)
        parent.rowconfigure(1, weight=1)

        top = ttk.Frame(parent)
        top.grid(row=0, column=0, sticky="ew", padx=4, pady=(8, 4))
        top.columnconfigure(0, weight=1)
        ttk.Label(top, text="สรุปภาพรวมจาก Database ปัจจุบัน (อัปเดตสดเมื่อกด Refresh — "
                             "ไม่ต้องสร้าง/เปิดไฟล์ dashboard.html)",
                  style="Muted.TLabel").grid(row=0, column=0, sticky="w")
        ttk.Button(top, text="⟳ Refresh Dashboard", command=self.refresh_dashboard).grid(
            row=0, column=1, sticky="e")

        scroll = ScrollFrame(parent)
        scroll.grid(row=1, column=0, sticky="nsew")
        body = scroll.inner
        body.columnconfigure(0, weight=1)

        # --- stat cards ---
        cards = ttk.Frame(body)
        cards.grid(row=0, column=0, sticky="ew", padx=4, pady=(4, 10))
        for i in range(5):
            cards.columnconfigure(i, weight=1)
        self.dash_card_events = StatCard(cards, "SECURITY EVENTS", accent=theme.CYAN)
        self.dash_card_ips = StatCard(cards, "IPs DETECTED", accent=theme.BLUE)
        self.dash_card_banned = StatCard(cards, "IPs BANNED", accent=theme.RED)
        self.dash_card_ports = StatCard(cards, "OPEN PORTS", accent=theme.GREEN)
        self.dash_card_targets = StatCard(cards, "TARGETS SCANNED", accent=theme.YELLOW)
        for i, c in enumerate([self.dash_card_events, self.dash_card_ips, self.dash_card_banned,
                                self.dash_card_ports, self.dash_card_targets]):
            c.grid(row=0, column=i, sticky="nsew", padx=(0 if i == 0 else 8, 0))

        # --- row: recent scans | detected IPs ---
        row1 = ttk.Frame(body)
        row1.grid(row=1, column=0, sticky="ew", padx=4, pady=(0, 10))
        row1.columnconfigure(0, weight=1)
        row1.columnconfigure(1, weight=1)

        scans_card = ttk.Frame(row1, style="Card.TFrame", padding=14)
        scans_card.grid(row=0, column=0, sticky="nsew", padx=(0, 8))
        scans_card.columnconfigure(0, weight=1)
        ttk.Label(scans_card, text="Recent Scans", style="CardHeading.TLabel").grid(
            row=0, column=0, sticky="w", pady=(0, 8))
        f, self.dash_scan_tree = make_treeview(
            scans_card, columns=("target", "type", "status", "ports", "when"),
            headings={"target": "Target", "type": "Type", "status": "Status",
                      "ports": "New/Total", "when": "Scanned At"},
            widths={"target": 120, "type": 60, "status": 70, "ports": 80, "when": 130}, height=8,
        )
        f.grid(row=1, column=0, sticky="nsew")

        ips_card = ttk.Frame(row1, style="Card.TFrame", padding=14)
        ips_card.grid(row=0, column=1, sticky="nsew")
        ips_card.columnconfigure(0, weight=1)
        ttk.Label(ips_card, text="Recently Detected IPs", style="CardHeading.TLabel").grid(
            row=0, column=0, sticky="w", pady=(0, 8))
        f, self.dash_ip_tree = make_treeview(
            ips_card, columns=("ip", "fails", "action", "when"),
            headings={"ip": "IP", "fails": "Fails", "action": "Action", "when": "Detected At"},
            widths={"ip": 110, "fails": 50, "action": 80, "when": 130}, height=8,
        )
        f.grid(row=1, column=0, sticky="nsew")

        # --- row: open ports | web recon results ---
        row2 = ttk.Frame(body)
        row2.grid(row=2, column=0, sticky="ew", padx=4, pady=(0, 10))
        row2.columnconfigure(0, weight=1)
        row2.columnconfigure(1, weight=1)

        ports_card = ttk.Frame(row2, style="Card.TFrame", padding=14)
        ports_card.grid(row=0, column=0, sticky="nsew", padx=(0, 8))
        ports_card.columnconfigure(0, weight=1)
        ttk.Label(ports_card, text="Open Ports (current state)", style="CardHeading.TLabel").grid(
            row=0, column=0, sticky="w", pady=(0, 8))
        f, self.dash_ports_tree = make_treeview(
            ports_card, columns=("target", "port", "service", "state"),
            headings={"target": "Target", "port": "Port", "service": "Service", "state": "State"},
            widths={"target": 110, "port": 60, "service": 100, "state": 70}, height=8,
        )
        f.grid(row=1, column=0, sticky="nsew")

        web_card = ttk.Frame(row2, style="Card.TFrame", padding=14)
        web_card.grid(row=0, column=1, sticky="nsew")
        web_card.columnconfigure(0, weight=1)
        ttk.Label(web_card, text="Web Recon Results (Gobuster / Nikto)", style="CardHeading.TLabel").grid(
            row=0, column=0, sticky="w", pady=(0, 8))
        f, self.dash_web_tree = make_treeview(
            web_card, columns=("target", "tool", "status", "findings", "when"),
            headings={"target": "Target", "tool": "Tool", "status": "Status",
                      "findings": "Findings", "when": "Finished At"},
            widths={"target": 110, "tool": 60, "status": 70, "findings": 60, "when": 130}, height=8,
        )
        f.grid(row=1, column=0, sticky="nsew")

        # --- row: IP risk summary ---
        row3 = ttk.Frame(body)
        row3.grid(row=3, column=0, sticky="ew", padx=4, pady=(0, 10))
        row3.columnconfigure(0, weight=1)
        risk_card = ttk.Frame(row3, style="Card.TFrame", padding=14)
        risk_card.grid(row=0, column=0, sticky="nsew")
        risk_card.columnconfigure(0, weight=1)
        ttk.Label(risk_card, text="IP Intelligence Summary", style="CardHeading.TLabel").grid(
            row=0, column=0, sticky="w", pady=(0, 8))
        f, self.dash_risk_tree = make_treeview(
            risk_card, columns=("ip", "country", "org", "risk", "status", "when"),
            headings={"ip": "IP", "country": "Country", "org": "ASN Org", "risk": "Risk",
                      "status": "Status", "when": "Fetched At"},
            widths={"ip": 110, "country": 70, "org": 150, "risk": 70, "status": 70, "when": 130},
            height=8,
        )
        f.grid(row=1, column=0, sticky="nsew")

    def _on_tab_changed(self, _event) -> None:
        if self.notebook.index(self.notebook.select()) == 1:
            self.refresh_dashboard()

    def refresh_dashboard(self) -> None:
        stats = db.get_overview_stats(self.ctx.db_path)
        self.dash_card_events.set_value(stats["total_events"])
        self.dash_card_ips.set_value(stats["unique_ips_detected"])
        self.dash_card_banned.set_value(stats["banned_ips"])
        self.dash_card_ports.set_value(stats["open_ports"])
        self.dash_card_targets.set_value(stats["targets_scanned"])

        self._fill_tree(self.dash_scan_tree, db.get_recent_scans(self.ctx.db_path, limit=15),
                         lambda s: (s["target"], s["scan_type"], s["status"],
                                    f"{s['new_ports_count']}/{s['total_ports']}",
                                    s["finished_at"] or s["scanned_at"] or "—"))

        self._fill_tree(self.dash_ip_tree, db.get_ips_logs(self.ctx.db_path, limit=15),
                         lambda r: (r["ip"], r["fail_count"], r["action"], r["detected_at"]))

        open_ports = [r for r in db.get_recon_assets(self.ctx.db_path, limit=200)
                      if r["state"] == "open"]
        self._fill_tree(self.dash_ports_tree, open_ports[:15],
                         lambda r: (r["target"], r["port"], r["service"] or "—", r["state"]))

        self._fill_tree(self.dash_web_tree, db.get_web_recon_results(self.ctx.db_path, limit=15),
                         lambda r: (r["target"], r["tool"], r["status"], r["findings_count"],
                                    r["finished_at"] or "—"))

        rows = db.get_all_investigated_ips(self.ctx.db_path, limit=15)
        self._fill_tree(self.dash_risk_tree, rows,
                         lambda r: (r["ip"], r["country"] or "—", r["as_org"] or "—",
                                    (r["risk_level"] if "risk_level" in r.keys() and r["risk_level"] else "—"),
                                    r["status"], r["fetched_at"]))

    @staticmethod
    def _fill_tree(tree, rows, row_fn) -> None:
        for item in tree.get_children():
            tree.delete(item)
        if not rows:
            tree.insert("", "end", values=("No Data",) + ("",) * (len(tree["columns"]) - 1))
            return
        for r in rows:
            tree.insert("", "end", values=row_fn(r))

    # ------------------------------------------------------------------
    def _browse_export_dir(self) -> None:
        path = filedialog.askdirectory(title="เลือกโฟลเดอร์ Export")
        if path:
            self.export_dir_var.set(path)

    def _open_dashboard(self) -> None:
        path = self.ctx.output_path(self.dashboard_var.get().strip() or "dashboard.html")
        if not os.path.isfile(path):
            messagebox.showinfo("ไม่พบไฟล์", f"ยังไม่มีไฟล์ {path} — กรุณา Generate Dashboard ก่อน")
            return
        webbrowser.open(f"file://{path}")

    def _open_ip_investigation(self) -> None:
        path = self.ctx.output_path(self.ctx.cfg.get("ip_investigation_file", "ip_investigation.html"))
        if not os.path.isfile(path):
            messagebox.showinfo("ไม่พบไฟล์", f"ยังไม่มีไฟล์ {path} — กรุณารัน IP Intelligence ก่อน")
            return
        webbrowser.open(f"file://{path}")

    def _generate(self) -> None:
        if self.runner.is_running:
            messagebox.showinfo("กำลังทำงาน", "มีการสร้างรายงานกำลังรันอยู่แล้ว")
            return
        script = self.ctx.script_path("Micro_SOC_Report.sh")
        if not os.path.isfile(script):
            messagebox.showerror("ไม่พบ Script", f"ไม่พบ {script}")
            return

        dashboard_file = self.dashboard_var.get().strip() or "dashboard.html"
        argv = [script, "-d", self.ctx.db_path, "-o", self.ctx.output_path(dashboard_file)]
        export_fmt = self.export_var.get()
        if export_fmt:
            argv += ["-e", export_fmt, "-x", self.ctx.output_path(self.export_dir_var.get().strip()
                                                                    or "exports")]
        if self.telegram_var.get():
            argv.append("--telegram")

        self.console.clear()
        self.console.append(f"$ {' '.join(argv)}", "info")
        self.status_badge.set_status("running", "Generating")
        self.gen_btn.configure(state="disabled")
        self.app.set_global_status("Running: Report/Dashboard", "running")
        try:
            self.runner.start(argv, cwd=self.ctx.project_dir)
        except (RuntimeError, ValueError) as exc:
            messagebox.showerror("เริ่มงานไม่สำเร็จ", str(exc))
            self.gen_btn.configure(state="normal")
            return
        self._poll()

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
        now = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        if exit_code == 0:
            self.console.append("เสร็จสิ้น: exit code 0 (สำเร็จ)", "success")
            self.status_badge.set_status("ok", "Success")
            status_text = "Success"
            self.app.set_global_status("Dashboard: Success", "ok")
        else:
            self.console.append(f"เสร็จสิ้นด้วย error: exit code {exit_code}", "error")
            self.status_badge.set_status("error", f"Failed (exit={exit_code})")
            status_text = "Failed"
            self.app.set_global_status("Dashboard: Failed", "error")
        self.hist_tree.insert("", 0, values=(now, status_text, exit_code))
        self.gen_btn.configure(state="normal")
        # ข้อมูลใน DB อาจเปลี่ยน (recon_scans/ips_logs ฯลฯ ไม่ได้เปลี่ยนจากสคริปต์นี้โดยตรง
        # แต่ถ้า tab Dashboard เปิดอยู่ ให้รีเฟรชให้สดอยู่เสมอ)
        if self.notebook.index(self.notebook.select()) == 1:
            self.refresh_dashboard()

    def on_show(self) -> None:
        if self.notebook.index(self.notebook.select()) == 1:
            self.refresh_dashboard()
