"""
pages/settings.py — ตั้งค่า path, ตรวจ dependency, ตรวจสถานะ scripts/config

ไม่มีการอ่าน/แสดงค่า API key หรือ Telegram token ใดๆ ในหน้านี้ —
ตรวจสอบได้แค่ "ตั้งค่าไว้หรือยัง" (true/false) เท่านั้น
"""
from __future__ import annotations

import os
import platform
import threading
import tkinter as tk
from tkinter import ttk, filedialog, messagebox

from .. import theme, scheduler
from ..app import APP_VERSION
from ..dependency_check import (
    check_tools, check_scripts, check_telegram_config, check_abuseipdb_config, is_root,
)
from ..widgets import make_treeview


class SettingsPage(ttk.Frame):
    def __init__(self, parent, ctx, app):
        super().__init__(parent)
        self.ctx = ctx
        self.app = app
        self._build()

    def _build(self) -> None:
        self.columnconfigure(0, weight=1)
        self.rowconfigure(2, weight=1)

        header = ttk.Frame(self)
        header.grid(row=0, column=0, sticky="ew", pady=(0, 14))
        header.columnconfigure(0, weight=1)
        ttk.Label(header, text="Settings", style="Title.TLabel").grid(row=0, column=0, sticky="w")
        ttk.Button(header, text="⟳ Refresh System Status", command=self.refresh_all).grid(
            row=0, column=1, sticky="e")

        # ---- paths ----
        paths_card = ttk.Frame(self, style="Card.TFrame", padding=16)
        paths_card.grid(row=1, column=0, sticky="ew", pady=(0, 14))
        paths_card.columnconfigure(1, weight=1)

        ttk.Label(paths_card, text="Project Directory", style="CardHeading.TLabel").grid(
            row=0, column=0, columnspan=3, sticky="w", pady=(0, 8))
        self.project_dir_var = tk.StringVar(value=self.ctx.project_dir)
        ttk.Entry(paths_card, textvariable=self.project_dir_var).grid(
            row=1, column=0, columnspan=2, sticky="ew", padx=(0, 6))
        ttk.Button(paths_card, text="Browse…", command=self._browse_project_dir).grid(
            row=1, column=2, sticky="w")

        ttk.Label(paths_card, text="Database Path", style="CardHeading.TLabel").grid(
            row=2, column=0, columnspan=3, sticky="w", pady=(14, 8))
        self.db_file_var = tk.StringVar(value=self.ctx.cfg.get("db_file", "microsoc.db"))
        ttk.Entry(paths_card, textvariable=self.db_file_var).grid(
            row=3, column=0, columnspan=2, sticky="ew", padx=(0, 6))
        ttk.Button(paths_card, text="Browse…", command=self._browse_db_file).grid(
            row=3, column=2, sticky="w")
        ttk.Label(paths_card, text="(relative path จะถูกประกอบกับ Project Directory ด้านบน)",
                  style="CardMuted.TLabel").grid(row=4, column=0, columnspan=3, sticky="w", pady=(4, 0))

        ttk.Button(paths_card, text="💾 Save Settings", style="Accent.TButton",
                   command=self._save).grid(row=5, column=0, sticky="w", pady=(14, 0))

        self.root_warning = ttk.Label(paths_card, text="", style="CardMuted.TLabel",
                                       foreground=theme.YELLOW, wraplength=800, justify="left")
        self.root_warning.grid(row=6, column=0, columnspan=3, sticky="w", pady=(10, 0))
        if is_root():
            self.root_warning.configure(
                text="⚠ กำลังรัน GUI ด้วยสิทธิ์ root — ไม่แนะนำ ยกเว้นต้องการใช้ Auto-Ban จริง")

        # ---- scheduled log collection ----
        self.schedule_card = ttk.Frame(self, style="Card.TFrame", padding=16)
        self.schedule_card.grid(row=3, column=0, sticky="ew", pady=(14, 0))
        self.schedule_card.columnconfigure(1, weight=1)
        ttk.Label(self.schedule_card, text="Log Collection Schedule", style="CardHeading.TLabel").grid(
            row=0, column=0, columnspan=3, sticky="w")
        ttk.Label(self.schedule_card, text=(
            "ดึง SSH log จาก targets.conf ด้วย microsoc_remote แล้ววิเคราะห์แบบ Dry-run "
            "(Auto-Ban ปิดเสมอ)"), style="CardMuted.TLabel", wraplength=780,
        ).grid(row=1, column=0, columnspan=3, sticky="w", pady=(5, 10))
        ttk.Label(self.schedule_card, text="Mode", style="Card.TLabel").grid(row=2, column=0, sticky="w")
        self.schedule_labels = {
            "Manual — เลือก Log เอง (ค่าเดิม)": "manual",
            "Every day — 00:00": "daily",
            "Every 7 days — Sunday 00:00": "weekly",
        }
        self.schedule_var = tk.StringVar()
        self.schedule_combo = ttk.Combobox(self.schedule_card, textvariable=self.schedule_var,
                                            state="readonly", width=35,
                                            values=list(self.schedule_labels))
        self.schedule_combo.grid(row=2, column=1, sticky="w", padx=8)
        ttk.Button(self.schedule_card, text="Apply Schedule", style="Accent.TButton",
                   command=self._apply_schedule).grid(row=2, column=2, sticky="e")
        self.schedule_status = ttk.Label(self.schedule_card, text="Checking...", style="CardMuted.TLabel")
        self.schedule_status.grid(row=3, column=0, columnspan=3, sticky="w", pady=(10, 0))

        # ---- status area ----
        status = ttk.Frame(self)
        status.grid(row=2, column=0, sticky="nsew")
        status.columnconfigure(0, weight=1)
        status.columnconfigure(1, weight=1)
        status.rowconfigure(0, weight=1)
        status.rowconfigure(1, weight=1)

        tools_card = ttk.Frame(status, style="Card.TFrame", padding=14)
        tools_card.grid(row=0, column=0, sticky="nsew", padx=(0, 8), pady=(0, 8))
        tools_card.columnconfigure(0, weight=1)
        tools_card.rowconfigure(1, weight=1)
        ttk.Label(tools_card, text="Dependencies", style="CardHeading.TLabel").grid(
            row=0, column=0, sticky="w", pady=(0, 8))
        tframe, self.tool_tree = make_treeview(
            tools_card, columns=("name", "found", "required", "path"),
            headings={"name": "Tool", "found": "Found", "required": "Required", "path": "Path"},
            widths={"name": 90, "found": 60, "required": 70, "path": 220}, height=8,
        )
        tframe.grid(row=1, column=0, sticky="nsew")

        scripts_card = ttk.Frame(status, style="Card.TFrame", padding=14)
        scripts_card.grid(row=0, column=1, sticky="nsew", pady=(0, 8))
        scripts_card.columnconfigure(0, weight=1)
        scripts_card.rowconfigure(1, weight=1)
        ttk.Label(scripts_card, text="Bash Scripts", style="CardHeading.TLabel").grid(
            row=0, column=0, sticky="w", pady=(0, 8))
        sframe, self.script_tree = make_treeview(
            scripts_card, columns=("name", "found", "exec", "required"),
            headings={"name": "Script", "found": "Found", "exec": "Executable",
                      "required": "Required"},
            widths={"name": 160, "found": 60, "exec": 80, "required": 70}, height=8,
        )
        sframe.grid(row=1, column=0, sticky="nsew")

        config_card = ttk.Frame(status, style="Card.TFrame", padding=14)
        config_card.grid(row=1, column=0, sticky="nsew", padx=(0, 8))
        config_card.columnconfigure(0, weight=1)
        ttk.Label(config_card, text="Telegram Configuration", style="CardHeading.TLabel").grid(
            row=0, column=0, sticky="w", pady=(0, 6))
        self.telegram_label = ttk.Label(config_card, text="Checking...", style="CardMuted.TLabel",
                                         wraplength=380, justify="left")
        self.telegram_label.grid(row=1, column=0, sticky="w")
        ttk.Separator(config_card).grid(row=2, column=0, sticky="ew", pady=10)
        ttk.Label(config_card, text="AbuseIPDB Configuration", style="CardHeading.TLabel").grid(
            row=3, column=0, sticky="w", pady=(0, 6))
        self.abuseipdb_label = ttk.Label(config_card, text="Checking...", style="CardMuted.TLabel",
                                          wraplength=380, justify="left")
        self.abuseipdb_label.grid(row=4, column=0, sticky="w")

        version_card = ttk.Frame(status, style="Card.TFrame", padding=14)
        version_card.grid(row=1, column=1, sticky="nsew")
        version_card.columnconfigure(0, weight=1)
        ttk.Label(version_card, text="System Info", style="CardHeading.TLabel").grid(
            row=0, column=0, sticky="w", pady=(0, 6))
        info = (
            f"MICROSOC GUI version: {APP_VERSION}\n"
            f"Python: {platform.python_version()}\n"
            f"Platform: {platform.system()} {platform.release()}\n"
            f"Running as root: {'Yes' if is_root() else 'No'}"
        )
        ttk.Label(version_card, text=info, style="CardMuted.TLabel", justify="left").grid(
            row=1, column=0, sticky="w")

        self.refresh_all()

    # ------------------------------------------------------------------
    def _browse_project_dir(self) -> None:
        path = filedialog.askdirectory(title="เลือก Project Directory")
        if path:
            self.project_dir_var.set(path)

    def _browse_db_file(self) -> None:
        path = filedialog.askopenfilename(title="เลือกไฟล์ Database",
                                           filetypes=[("SQLite DB", "*.db"), ("All files", "*.*")])
        if path:
            self.db_file_var.set(path)

    def _save(self) -> None:
        project_dir = self.project_dir_var.get().strip()
        if not project_dir or not os.path.isdir(project_dir):
            messagebox.showerror("ไม่ถูกต้อง", "Project Directory ไม่มีอยู่จริง")
            return
        self.ctx.cfg["project_dir"] = project_dir
        self.ctx.cfg["db_file"] = self.db_file_var.get().strip() or "microsoc.db"
        self.ctx.save()
        messagebox.showinfo("บันทึกแล้ว", "บันทึกค่าตั้งค่าเรียบร้อย")
        self.refresh_all()

    def _set_schedule_controls(self) -> None:
        mode = scheduler.configured_mode()
        for label, value in self.schedule_labels.items():
            if value == mode:
                self.schedule_var.set(label)
                break
        else:
            self.schedule_var.set("Manual — เลือก Log เอง (ค่าเดิม)")
        color = theme.YELLOW if mode in ("unavailable", "custom") else theme.GREEN
        self.schedule_status.configure(text="สถานะ: " + scheduler.next_run_hint(mode), foreground=color)

    def _apply_schedule(self) -> None:
        mode = self.schedule_labels.get(self.schedule_var.get(), "manual")
        # Apply the project directory currently shown in the form.  Previously
        # this used ctx.project_dir, so choosing a new directory and clicking
        # Apply Schedule before Save Settings could install a job for the old
        # project by mistake.
        project_dir = self.project_dir_var.get().strip()
        if not project_dir or not os.path.isdir(project_dir):
            messagebox.showerror("ตั้งเวลาไม่สำเร็จ", "Project Directory ไม่มีอยู่จริง")
            return
        try:
            scheduler.apply_mode(project_dir, mode)
        except (OSError, RuntimeError, ValueError) as exc:
            messagebox.showerror("ตั้งเวลาไม่สำเร็จ", str(exc))
            return
        self.ctx.cfg["project_dir"] = project_dir
        self.ctx.cfg["db_file"] = self.db_file_var.get().strip() or "microsoc.db"
        self.ctx.cfg["log_collection_mode"] = mode
        self.ctx.save()
        self._set_schedule_controls()
        messagebox.showinfo("บันทึกแล้ว", "ตั้งค่าการดึง Log เรียบร้อย")

    def refresh_all(self) -> None:
        for row in self.tool_tree.get_children():
            self.tool_tree.delete(row)
        for row in self.script_tree.get_children():
            self.script_tree.delete(row)
        self.telegram_label.configure(text="Checking...")
        self.abuseipdb_label.configure(text="Checking...")
        self._set_schedule_controls()

        def work():
            tools = check_tools()
            scripts = check_scripts(self.ctx.project_dir)
            tg = check_telegram_config(self.ctx.project_dir)
            abuse = check_abuseipdb_config(self.ctx.project_dir)
            self.after(0, lambda: self._apply_results(tools, scripts, tg, abuse))

        threading.Thread(target=work, daemon=True).start()

    def _apply_results(self, tools, scripts, tg, abuse) -> None:
        for t in tools:
            self.tool_tree.insert("", "end", values=(
                t.name, "✓" if t.found else "✗", "Yes" if t.required else "No",
                t.path or (t.hint if not t.found else "—")))
        for s in scripts:
            self.script_tree.insert("", "end", values=(
                s.name, "✓" if s.found else "✗", "✓" if s.executable else "✗",
                "Yes" if s.required else "No"))

        if tg.keys_present and not tg.keys_missing:
            self.telegram_label.configure(
                text=f"✓ ตั้งค่าครบ (พบ: {', '.join(tg.keys_present)})\nไฟล์: {tg.file_path}",
                foreground=theme.GREEN)
        else:
            self.telegram_label.configure(
                text=f"✗ ยังไม่ครบ — ขาด: {', '.join(tg.keys_missing) or 'ทั้งหมด'}\n{tg.note}",
                foreground=theme.YELLOW)

        if abuse.keys_present and not abuse.keys_missing:
            self.abuseipdb_label.configure(
                text=f"✓ ตั้งค่าครบ (พบ: {', '.join(abuse.keys_present)})\nไฟล์: {abuse.file_path}",
                foreground=theme.GREEN)
        else:
            self.abuseipdb_label.configure(
                text=f"✗ ยังไม่ครบ — ขาด: {', '.join(abuse.keys_missing) or 'ทั้งหมด'}\n{abuse.note}",
                foreground=theme.YELLOW)

    def on_show(self) -> None:
        self.project_dir_var.set(self.ctx.project_dir)
        self.db_file_var.set(self.ctx.cfg.get("db_file", "microsoc.db"))
