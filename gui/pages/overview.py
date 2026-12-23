"""
pages/overview.py — หน้าแรก: สถิติภาพรวม + ปุ่ม 'Run Full MICROSOC'

Run Full MICROSOC รันตามลำดับ: Log_Sentinel.sh -> Smart_Recon.sh ->
IP_Intel.sh (optional) -> Micro_SOC_Report.sh เหมือน MICROSOC.sh เดิม
โดยเรียกทีละ script ผ่าน subprocess (ไม่เรียก MICROSOC.sh ตรงๆ เพราะตัวนั้น
เป็น interactive wrapper ที่ถาม stdin — GUI เรียกแต่ละ stage เองแทน
เพื่อคุม non-interactive ได้เต็มที่ และยังคง "ลำดับ"/เงื่อนไข PARTIAL/
FAILED เดียวกับ MICROSOC.sh ทุกประการ)
"""
from __future__ import annotations

import os
import threading
import tkinter as tk
import webbrowser
from tkinter import ttk, filedialog, messagebox

from .. import db, theme, validators, scheduler
from ..dependency_check import check_scripts, check_tools
from ..process_runner import ProcessRunner
from ..widgets import StatCard, StatusBadge, LogConsole, make_treeview, section_heading


class OverviewPage(ttk.Frame):
    def __init__(self, parent, ctx, app):
        super().__init__(parent)
        self.ctx = ctx
        self.app = app
        self.runner = ProcessRunner()
        self._sequence_stop = False
        self._build()

    # ------------------------------------------------------------------
    def _build(self) -> None:
        self.columnconfigure(0, weight=1)
        self.rowconfigure(4, weight=1)

        header = ttk.Frame(self)
        header.grid(row=0, column=0, sticky="ew", pady=(0, 14))
        header.columnconfigure(0, weight=1)
        ttk.Label(header, text="Security Dashboard", style="Title.TLabel").grid(row=0, column=0, sticky="w")
        self.dashboard_subtitle = ttk.Label(
            header, text="Wazuh-style security operations overview", style="Muted.TLabel")
        self.dashboard_subtitle.grid(row=1, column=0, sticky="w", pady=(3, 0))
        btn_row = ttk.Frame(header)
        btn_row.grid(row=0, column=1, sticky="e")
        ttk.Button(btn_row, text="⟳ Refresh", command=self.refresh).pack(side="left", padx=4)
        self.run_all_btn = ttk.Button(btn_row, text="▶ Run Full MICROSOC",
                                       style="Accent.TButton", command=self._start_run_all)
        self.run_all_btn.pack(side="left", padx=4)
        self.stop_all_btn = ttk.Button(btn_row, text="■ Stop", style="Danger.TButton",
                                        command=self._stop_run_all, state="disabled")
        self.stop_all_btn.pack(side="left", padx=4)

        # ---- stat cards ----
        cards = ttk.Frame(self)
        cards.grid(row=1, column=0, sticky="ew", pady=(0, 14))
        for i in range(5):
            cards.columnconfigure(i, weight=1)
        self.card_events = StatCard(cards, "SECURITY EVENTS", accent=theme.CYAN)
        self.card_ips = StatCard(cards, "IPs DETECTED", accent=theme.BLUE)
        self.card_banned = StatCard(cards, "IPs BANNED", accent=theme.RED)
        self.card_ports = StatCard(cards, "OPEN PORTS", accent=theme.GREEN)
        self.card_targets = StatCard(cards, "TARGETS SCANNED", accent=theme.YELLOW)
        for i, c in enumerate([self.card_events, self.card_ips, self.card_banned,
                                self.card_ports, self.card_targets]):
            c.grid(row=0, column=i, sticky="nsew", padx=(0 if i == 0 else 8, 0))

        # ---- middle: recent scans + module status ----
        mid = ttk.Frame(self)
        mid.grid(row=2, column=0, sticky="nsew", pady=(0, 14))
        mid.columnconfigure(0, weight=2)
        mid.columnconfigure(1, weight=1)

        scans_card = ttk.Frame(mid, style="Card.TFrame", padding=14)
        scans_card.grid(row=0, column=0, sticky="nsew", padx=(0, 8))
        scans_card.columnconfigure(0, weight=1)
        ttk.Label(scans_card, text="Security Monitoring — Recent Scans", style="CardHeading.TLabel").grid(
            row=0, column=0, sticky="w", pady=(0, 8))
        frame, self.scan_tree = make_treeview(
            scans_card,
            columns=("target", "type", "status", "ports", "when"),
            headings={"target": "Target", "type": "Type", "status": "Status",
                      "ports": "New/Total Ports", "when": "Scanned At"},
            widths={"target": 140, "type": 70, "status": 80, "ports": 110, "when": 150},
            height=8,
        )
        frame.grid(row=1, column=0, sticky="nsew")
        scans_card.rowconfigure(1, weight=1)

        status_card = ttk.Frame(mid, style="Card.TFrame", padding=14)
        status_card.grid(row=0, column=1, sticky="nsew")
        status_card.columnconfigure(0, weight=1)
        ttk.Label(status_card, text="Security Services", style="CardHeading.TLabel").grid(
            row=0, column=0, sticky="w", pady=(0, 10))
        self.badge_log = self._module_row(status_card, 1, "Log Sentinel")
        self.badge_recon = self._module_row(status_card, 2, "Smart Recon")
        self.badge_ipintel = self._module_row(status_card, 3, "IP Intelligence")
        ttk.Separator(status_card).grid(row=4, column=0, sticky="ew", pady=10)
        ttk.Label(status_card, text="Dependencies", style="CardHeading.TLabel").grid(
            row=5, column=0, sticky="w", pady=(0, 6))
        self.dep_label = ttk.Label(status_card, text="Checking...", style="CardMuted.TLabel",
                                    wraplength=260, justify="left")
        self.dep_label.grid(row=6, column=0, sticky="w")

        # ---- run-all config card ----
        run_card = ttk.Frame(self, style="Card.TFrame", padding=14)
        run_card.grid(row=3, column=0, sticky="ew", pady=(0, 14))
        for i in range(6):
            run_card.columnconfigure(i, weight=1)
        ttk.Label(run_card, text="Run Full MICROSOC — Parameters", style="CardHeading.TLabel").grid(
            row=0, column=0, columnspan=6, sticky="w", pady=(0, 10))

        ttk.Label(run_card, text="Log file:", style="Card.TLabel").grid(row=1, column=0, sticky="w")
        self.log_file_var = tk.StringVar()
        ttk.Entry(run_card, textvariable=self.log_file_var).grid(
            row=1, column=1, columnspan=3, sticky="ew", padx=6)
        ttk.Button(run_card, text="Browse…", command=self._browse_log).grid(row=1, column=4, sticky="w")

        ttk.Label(run_card, text="Recon target:", style="Card.TLabel").grid(
            row=2, column=0, sticky="w", pady=(8, 0))
        self.target_var = tk.StringVar()
        ttk.Entry(run_card, textvariable=self.target_var).grid(
            row=2, column=1, columnspan=3, sticky="ew", padx=6, pady=(8, 0))

        self.include_ipintel = tk.BooleanVar(value=True)
        ttk.Checkbutton(run_card, text="Include IP Intelligence (optional stage)",
                         variable=self.include_ipintel, style="Card.TCheckbutton").grid(
            row=2, column=4, sticky="w", pady=(8, 0))

        self.confirm_var = tk.BooleanVar(value=False)
        ttk.Checkbutton(
            run_card,
            text="ฉันได้รับอนุญาตให้ตรวจสอบ Log file และ Target นี้ (authorized)",
            variable=self.confirm_var, style="Card.TCheckbutton",
        ).grid(row=3, column=0, columnspan=6, sticky="w", pady=(8, 0))

        # ---- console + sequence progress ----
        console_card = ttk.Frame(self, style="Card.TFrame", padding=14)
        console_card.grid(row=4, column=0, sticky="nsew")
        console_card.columnconfigure(0, weight=1)
        console_card.rowconfigure(2, weight=1)
        top = ttk.Frame(console_card, style="Card.TFrame")
        top.grid(row=0, column=0, sticky="ew")
        top.columnconfigure(1, weight=1)
        ttk.Label(top, text="Execution Log", style="CardHeading.TLabel").grid(row=0, column=0, sticky="w")
        self.stage_label = ttk.Label(top, text="Stage: —", style="CardMuted.TLabel")
        self.stage_label.grid(row=0, column=2, sticky="e")
        self.progress = ttk.Progressbar(console_card, mode="determinate", maximum=4, value=0)
        self.progress.grid(row=1, column=0, sticky="ew", pady=8)
        self.console = LogConsole(console_card, height=10)
        self.console.grid(row=2, column=0, sticky="nsew")

        self.refresh()
        self._check_deps_async()

    def _module_row(self, parent, row, label):
        ttk.Label(parent, text=label, style="Card.TLabel").grid(row=row, column=0, sticky="w", pady=3)
        badge = StatusBadge(parent, text="No Data", status="idle", framestyle="Card.TFrame")
        badge.grid(row=row, column=1, sticky="e", pady=3)
        parent.columnconfigure(1, weight=1)
        return badge

    # ------------------------------------------------------------------
    def on_show(self) -> None:
        self.refresh()

    def refresh(self) -> None:
        stats = db.get_overview_stats(self.ctx.db_path)
        self.card_events.set_value(stats["total_events"])
        self.card_ips.set_value(stats["unique_ips_detected"])
        self.card_banned.set_value(stats["banned_ips"])
        self.card_ports.set_value(stats["open_ports"])
        self.card_targets.set_value(stats["targets_scanned"])

        for row in self.scan_tree.get_children():
            self.scan_tree.delete(row)
        scans = db.get_recent_scans(self.ctx.db_path, limit=12)
        if not scans:
            self.scan_tree.insert("", "end", values=("No Data", "", "", "", ""))
        else:
            for s in scans:
                ports = f"{s['new_ports_count']}/{s['total_ports']}"
                when = s["finished_at"] or s["scanned_at"] or "—"
                self.scan_tree.insert("", "end", values=(
                    s["target"], s["scan_type"], s["status"], ports, when))

        last_run = db.get_module_last_run(self.ctx.db_path)
        self._set_module_badge(self.badge_log, last_run["log_sentinel"])
        self._set_module_badge(self.badge_recon, last_run["smart_recon"])
        self._set_module_badge(self.badge_ipintel, last_run["ip_intel"])
        mode = scheduler.configured_mode()
        self.dashboard_subtitle.configure(
            text="Wazuh-style security operations overview  •  Log collection: "
                 + scheduler.next_run_hint(mode))

    def _set_module_badge(self, badge: StatusBadge, when) -> None:
        if when:
            badge.set_status("ok", when)
        else:
            badge.set_status("idle", "No Data")

    def _check_deps_async(self) -> None:
        def work():
            tools = check_tools()
            scripts = check_scripts(self.ctx.project_dir)
            missing_req = [t.name for t in tools if t.required and not t.found]
            missing_scripts = [s.name for s in scripts if s.required and not s.found]
            if missing_req or missing_scripts:
                text = "Missing: " + ", ".join(missing_req + missing_scripts)
                color = theme.RED
            else:
                text = "ครบถ้วน: required tools และ scripts ทั้งหมดพร้อมใช้งาน"
                color = theme.GREEN
            self.after(0, lambda: self.dep_label.configure(text=text, foreground=color))
        threading.Thread(target=work, daemon=True).start()

    def _browse_log(self) -> None:
        path = filedialog.askopenfilename(title="เลือกไฟล์ Log",
                                           filetypes=[("Log/Text/Gzip", "*.log *.txt *.gz"),
                                                      ("All files", "*.*")])
        if path:
            self.log_file_var.set(path)

    # ------------------------------------------------------------------
    # Run Full MICROSOC sequence
    # ------------------------------------------------------------------
    def _start_run_all(self) -> None:
        if self.runner.is_running:
            messagebox.showinfo("กำลังทำงาน", "มี stage กำลังรันอยู่แล้ว")
            return
        log_file = self.log_file_var.get().strip()
        target = self.target_var.get().strip()

        if not log_file or not os.path.isfile(log_file):
            messagebox.showerror("Input ไม่ถูกต้อง", "กรุณาเลือกไฟล์ Log ที่มีอยู่จริงก่อน")
            return
        if not validators.is_valid_target(target):
            messagebox.showerror("Input ไม่ถูกต้อง",
                                  "Target ไม่ถูกต้อง — ต้องเป็น IP/CIDR หรือ domain ที่ถูกต้อง")
            return
        if not self.confirm_var.get():
            messagebox.showwarning("ต้องยืนยันก่อน",
                                    "กรุณายืนยันว่าคุณได้รับอนุญาตให้ตรวจสอบ Target/Log นี้ก่อนเริ่ม")
            return

        missing = [name for name in
                   ("MICROSOC.sh", "Log_Sentinel.sh", "Smart_Recon.sh", "Micro_SOC_Report.sh")
                   if not os.path.isfile(self.ctx.script_path(name))]
        if missing:
            messagebox.showerror("ไม่พบ Script", f"ไม่พบไฟล์: {', '.join(missing)}")
            return

        self._sequence_stop = False
        self.console.clear()
        self.progress.configure(value=0)
        self.run_all_btn.configure(state="disabled")
        self.stop_all_btn.configure(state="normal")
        self.app.set_global_status("Running: Full MICROSOC", "running")

        self._stages = [
            ("Log_Sentinel.sh", [self.ctx.script_path("Log_Sentinel.sh"),
                                  "-f", log_file, "-t", "5", "-w", "600",
                                  "-d", self.ctx.db_path, "-n"]),
            ("Smart_Recon.sh", [self.ctx.script_path("Smart_Recon.sh"), target,
                                 "--non-interactive", "--web=skip",
                                 "--db=" + self.ctx.db_path]),
        ]
        if self.include_ipintel.get() and os.path.isfile(self.ctx.script_path("IP_Intel.sh")):
            self._stages.append(
                ("IP_Intel.sh", [self.ctx.script_path("IP_Intel.sh"),
                                  "-d", self.ctx.db_path,
                                  "-o", self.ctx.output_path("ip_investigation.html")])
            )
        self._stages.append(
            ("Micro_SOC_Report.sh", [self.ctx.script_path("Micro_SOC_Report.sh"),
                                      "-d", self.ctx.db_path,
                                      "-o", self.ctx.output_path(self.ctx.cfg.get(
                                          "dashboard_file", "dashboard.html"))])
        )
        self.progress.configure(maximum=len(self._stages))
        self._stage_results = {}
        self._run_next_stage(0)

    def _run_next_stage(self, idx: int) -> None:
        if self._sequence_stop or idx >= len(self._stages):
            self._finish_run_all()
            return
        name, argv = self._stages[idx]
        self._current_idx = idx
        self.stage_label.configure(text=f"Stage: {name} ({idx + 1}/{len(self._stages)})")
        self.console.append(f"\n===== [{idx + 1}/{len(self._stages)}] {name} =====", "info")
        try:
            self.runner.start(argv, cwd=self.ctx.project_dir)
        except (RuntimeError, ValueError) as exc:
            self.console.append(f"[ERROR] {exc}", "error")
            self._finish_run_all()
            return
        self._poll_runner(name)

    def _poll_runner(self, stage_name: str) -> None:
        drained_any = False
        while True:
            try:
                ev = self.runner.events.get_nowait()
            except Exception:
                break
            drained_any = True
            if ev.kind == "line":
                self.console.append(ev.text, "stderr" if ev.stream == "stderr" else "stdout")
            elif ev.kind == "error":
                self.console.append(f"[ERROR] {ev.error}", "error")
            elif ev.kind == "done":
                self._stage_results[stage_name] = ev.exit_code
                tag = "success" if ev.exit_code == 0 else "error"
                self.console.append(f"[{stage_name}] exit code = {ev.exit_code}", tag)
                self.progress.configure(value=self._current_idx + 1)
                self.after(200, lambda: self._run_next_stage(self._current_idx + 1))
                return
        self.after(150, lambda: self._poll_runner(stage_name))

    def _finish_run_all(self) -> None:
        self.run_all_btn.configure(state="normal")
        self.stop_all_btn.configure(state="disabled")
        self.stage_label.configure(text="Stage: Done")

        log_exit = self._stage_results.get("Log_Sentinel.sh")
        recon_exit = self._stage_results.get("Smart_Recon.sh")
        report_exit = self._stage_results.get("Micro_SOC_Report.sh")

        if self._sequence_stop:
            overall = "STOPPED"
        elif report_exit is None:
            overall = "STOPPED"
        elif report_exit != 0:
            overall = "FAILED"
        elif (log_exit not in (0, 2)) or (recon_exit not in (0, None) and recon_exit != 0):
            overall = "PARTIAL"
        elif log_exit == 2:
            overall = "PARTIAL"
        else:
            overall = "SUCCESS"

        status_map = {"SUCCESS": "ok", "PARTIAL": "warning", "FAILED": "error", "STOPPED": "idle"}
        self.console.append(f"\n>>> สถานะรวม: {overall} <<<",
                             "success" if overall == "SUCCESS" else "error" if overall == "FAILED" else "stderr")
        self.app.set_global_status(f"Run complete: {overall}", status_map.get(overall, "idle"))
        self.refresh()

        if overall == "SUCCESS":
            dash = self.ctx.output_path(self.ctx.cfg.get("dashboard_file", "dashboard.html"))
            if os.path.isfile(dash) and messagebox.askyesno(
                    "เสร็จสิ้น", "Run Full MICROSOC สำเร็จ — เปิด Dashboard ตอนนี้เลยหรือไม่?"):
                webbrowser.open(f"file://{dash}")

    def _stop_run_all(self) -> None:
        self._sequence_stop = True
        self.runner.stop()
        self.console.append("[*] กำลังหยุดลำดับ Run Full MICROSOC ...", "stderr")
