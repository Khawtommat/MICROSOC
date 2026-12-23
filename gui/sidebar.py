"""
sidebar.py — แถบเมนูด้านซ้ายสำหรับสลับหน้า 6 หน้า
"""
from __future__ import annotations

import tkinter as tk
from tkinter import ttk

from . import theme

PAGES = [
    ("overview", "🛰  Overview"),
    ("log_analysis", "📜  Log Analysis"),
    ("network_recon", "🌐  Network Recon"),
    ("ip_intelligence", "🔍  IP Intelligence"),
    ("reports", "📊  Reports & Dashboard"),
    ("settings", "⚙   Settings"),
]


class Sidebar(ttk.Frame):
    def __init__(self, parent, on_select):
        super().__init__(parent, style="Sidebar.TFrame", padding=(0, 16))
        self.on_select = on_select
        self.buttons = {}
        self.active = None

        brand = ttk.Frame(self, style="Sidebar.TFrame")
        brand.pack(fill="x", padx=16, pady=(0, 4))
        ttk.Label(brand, text="MICROSOC", style="Brand.TLabel").pack(anchor="w")
        ttk.Label(brand, text="Micro Security Operations Center",
                  style="Panel.TLabel", font=(theme.FONT_FAMILY, 8),
                  foreground=theme.TEXT_MUTED).pack(anchor="w")

        sep = tk.Frame(self, bg=theme.BORDER, height=1)
        sep.pack(fill="x", padx=16, pady=12)

        for key, label in PAGES:
            btn = ttk.Button(
                self, text=label, style="Sidebar.TButton",
                command=lambda k=key: self._select(k),
            )
            btn.pack(fill="x", padx=8, pady=1)
            self.buttons[key] = btn

        tk.Frame(self, bg=theme.BG_PANEL).pack(fill="both", expand=True)

        sep2 = tk.Frame(self, bg=theme.BORDER, height=1)
        sep2.pack(fill="x", padx=16, pady=8)
        self.status_label = ttk.Label(self, text="● Idle", style="Panel.TLabel",
                                       foreground=theme.TEXT_MUTED)
        self.status_label.pack(anchor="w", padx=16, pady=(0, 12))

    def _select(self, key: str) -> None:
        self.set_active(key)
        self.on_select(key)

    def set_active(self, key: str) -> None:
        if self.active is not None and self.active in self.buttons:
            self.buttons[self.active].configure(style="Sidebar.TButton")
        self.buttons[key].configure(style="SidebarActive.TButton")
        self.active = key

    def set_global_status(self, text: str, color: str = theme.TEXT_MUTED) -> None:
        self.status_label.configure(text=text, foreground=color)
