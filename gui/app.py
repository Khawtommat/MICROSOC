"""
app.py — Application shell: สร้างหน้าต่างหลัก, sidebar, และสลับหน้า 6 หน้า

AppContext เก็บ state ที่ใช้ร่วมกันทุกหน้า (project dir / db path / helper
ฟังก์ชันสำหรับหา path ของ script แต่ละตัว) — ไม่เก็บ secret ใดๆ
"""
from __future__ import annotations

import os
import tkinter as tk
from tkinter import ttk, messagebox
from dataclasses import dataclass, field

from . import theme, config as cfgmod
from .sidebar import Sidebar
from .dependency_check import is_root

APP_VERSION = "1.1.0"


@dataclass
class AppContext:
    root: tk.Tk
    cfg: dict
    on_config_changed: callable = field(default=None)

    @property
    def project_dir(self) -> str:
        return self.cfg.get("project_dir") or os.getcwd()

    @property
    def db_path(self) -> str:
        return cfgmod.resolve_path(self.project_dir, self.cfg.get("db_file", "microsoc.db"))

    def script_path(self, name: str) -> str:
        return os.path.join(self.project_dir, name)

    def output_path(self, relative_or_abs: str) -> str:
        return cfgmod.resolve_path(self.project_dir, relative_or_abs)

    def save(self) -> None:
        cfgmod.save_config(self.cfg)
        if self.on_config_changed:
            self.on_config_changed()


class MicrosocApp:
    def __init__(self, root: tk.Tk):
        self.root = root
        self.root.title(f"MICROSOC — Micro Security Operations Center v{APP_VERSION}")
        self.root.geometry("1280x800")
        self.root.minsize(1024, 650)
        theme.apply_theme(root)

        self.cfg = cfgmod.load_config()
        self.ctx = AppContext(root=root, cfg=self.cfg)

        self._warn_if_root()

        container = ttk.Frame(root)
        container.pack(fill="both", expand=True)
        container.columnconfigure(1, weight=1)
        container.rowconfigure(0, weight=1)

        self.sidebar = Sidebar(container, on_select=self.show_page)
        self.sidebar.grid(row=0, column=0, sticky="ns")

        self.page_host = ttk.Frame(container, padding=20)
        self.page_host.grid(row=0, column=1, sticky="nsew")
        self.page_host.columnconfigure(0, weight=1)
        self.page_host.rowconfigure(0, weight=1)

        self.pages = {}
        self._build_pages()
        self.current_page_key = None
        self.show_page("overview")

        self.root.protocol("WM_DELETE_WINDOW", self._on_close)

    # ------------------------------------------------------------------
    def _warn_if_root(self) -> None:
        if is_root():
            messagebox.showwarning(
                "คำเตือนด้านความปลอดภัย",
                "ตรวจพบว่า GUI นี้กำลังรันด้วยสิทธิ์ root\n\n"
                "โปรแกรมนี้ไม่ควรเปิดด้วย root เป็นค่าเริ่มต้น "
                "(ตามข้อกำหนดด้านความปลอดภัยของโปรเจกต์)\n"
                "แนะนำให้ปิดโปรแกรมนี้แล้วเปิดใหม่ด้วยสิทธิ์ผู้ใช้ทั่วไป "
                "สิทธิ์ root จะจำเป็นเฉพาะตอนเปิดใช้งาน Auto-Ban (-b) ผ่าน "
                "Log_Sentinel.sh เท่านั้น",
            )

    def _build_pages(self) -> None:
        # import lazily to avoid any import cycle and keep startup fast
        from .pages.overview import OverviewPage
        from .pages.log_analysis import LogAnalysisPage
        from .pages.network_recon import NetworkReconPage
        from .pages.ip_intelligence import IPIntelligencePage
        from .pages.reports import ReportsPage
        from .pages.settings import SettingsPage

        page_classes = {
            "overview": OverviewPage,
            "log_analysis": LogAnalysisPage,
            "network_recon": NetworkReconPage,
            "ip_intelligence": IPIntelligencePage,
            "reports": ReportsPage,
            "settings": SettingsPage,
        }
        for key, cls in page_classes.items():
            page = cls(self.page_host, self.ctx, app=self)
            page.grid(row=0, column=0, sticky="nsew")
            self.pages[key] = page

    def show_page(self, key: str) -> None:
        if key not in self.pages:
            return
        self.pages[key].tkraise()
        self.sidebar.set_active(key)
        self.current_page_key = key
        on_show = getattr(self.pages[key], "on_show", None)
        if callable(on_show):
            on_show()

    def set_global_status(self, text: str, status: str = "idle") -> None:
        self.sidebar.set_global_status(f"● {text}", theme.STATUS_COLORS.get(status, theme.TEXT_MUTED))

    # ------------------------------------------------------------------
    def _on_close(self) -> None:
        running_pages = [
            p for p in self.pages.values()
            if getattr(p, "runner", None) is not None and p.runner.is_running
        ]
        if running_pages:
            if not messagebox.askyesno(
                "ยืนยันการปิดโปรแกรม",
                "มี process กำลังทำงานอยู่ ปิดโปรแกรมตอนนี้จะหยุด process เหล่านั้น\n"
                "ต้องการปิดโปรแกรมเลยหรือไม่?",
            ):
                return
            for p in running_pages:
                try:
                    p.runner.stop()
                except Exception:
                    pass
        self.root.destroy()


def run() -> None:
    root = tk.Tk()
    MicrosocApp(root)
    root.mainloop()
