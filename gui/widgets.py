"""
widgets.py — reusable UI pieces: StatCard, StatusBadge, LogConsole, ScrollFrame
"""
from __future__ import annotations

import tkinter as tk
from tkinter import ttk
from typing import Optional

from . import theme


class StatCard(ttk.Frame):
    """การ์ดตัวเลขสรุป (เช่น 'Security Events: 42')"""

    def __init__(self, parent, title: str, value="—", accent: str = theme.CYAN, **kw):
        super().__init__(parent, style="Card.TFrame", padding=16, **kw)
        self.columnconfigure(0, weight=1)
        self._accent_bar = tk.Frame(self, bg=accent, height=3)
        self._accent_bar.grid(row=0, column=0, sticky="ew", pady=(0, 10))
        self.title_lbl = ttk.Label(self, text=title, style="CardMuted.TLabel",
                                    font=(theme.FONT_FAMILY, 9))
        self.title_lbl.grid(row=1, column=0, sticky="w")
        self.value_lbl = ttk.Label(self, text=str(value), style="Stat.TLabel")
        self.value_lbl.grid(row=2, column=0, sticky="w", pady=(4, 0))

    def set_value(self, value) -> None:
        text = "No Data" if value is None else str(value)
        self.value_lbl.configure(text=text)
        self.value_lbl.configure(
            foreground=theme.TEXT_MUTED if value is None else theme.TEXT_PRIMARY
        )


class StatusBadge(ttk.Frame):
    """จุดสี + ข้อความสถานะ เช่น ● Running / ● Idle / ● Failed"""

    def __init__(self, parent, text: str = "idle", status: str = "idle", **kw):
        super().__init__(parent, style=kw.pop("framestyle", "TFrame"))
        self.canvas = tk.Canvas(self, width=10, height=10, highlightthickness=0,
                                 bg=self._bg())
        self.canvas.grid(row=0, column=0, padx=(0, 6))
        self.dot = self.canvas.create_oval(1, 1, 9, 9, fill=theme.TEXT_MUTED, outline="")
        self.label = ttk.Label(self, text=text)
        self.label.grid(row=0, column=1, sticky="w")
        self.set_status(status, text)

    def _bg(self):
        try:
            return self.master.cget("background")
        except tk.TclError:
            return theme.BG_DARK

    def set_status(self, status: str, text: Optional[str] = None) -> None:
        color = theme.STATUS_COLORS.get(status, theme.TEXT_MUTED)
        self.canvas.itemconfig(self.dot, fill=color)
        if text is not None:
            self.label.configure(text=text)


class LogConsole(ttk.Frame):
    """กล่องแสดง stdout/stderr แบบ real-time พร้อม auto-scroll และสีตาม stream"""

    def __init__(self, parent, height: int = 16, **kw):
        super().__init__(parent, **kw)
        self.columnconfigure(0, weight=1)
        self.rowconfigure(0, weight=1)

        self.text = tk.Text(
            self, height=height, bg=theme.BG_INPUT, fg=theme.TEXT_PRIMARY,
            insertbackground=theme.TEXT_PRIMARY, relief="flat", wrap="word",
            font=(theme.FONT_MONO, 9), padx=10, pady=8, state="disabled",
        )
        self.text.grid(row=0, column=0, sticky="nsew")
        scroll = ttk.Scrollbar(self, orient="vertical", command=self.text.yview)
        scroll.grid(row=0, column=1, sticky="ns")
        self.text.configure(yscrollcommand=scroll.set)

        self.text.tag_configure("stdout", foreground=theme.TEXT_PRIMARY)
        self.text.tag_configure("stderr", foreground=theme.YELLOW)
        self.text.tag_configure("error", foreground=theme.RED)
        self.text.tag_configure("success", foreground=theme.GREEN)
        self.text.tag_configure("info", foreground=theme.CYAN)
        self._autoscroll = True

    def append(self, line: str, tag: str = "stdout") -> None:
        self.text.configure(state="normal")
        self.text.insert("end", line + "\n", tag)
        self.text.configure(state="disabled")
        if self._autoscroll:
            self.text.see("end")

    def clear(self) -> None:
        self.text.configure(state="normal")
        self.text.delete("1.0", "end")
        self.text.configure(state="disabled")


class ScrollFrame(ttk.Frame):
    """เฟรมที่เลื่อนได้แนวตั้ง — ใช้ครอบเนื้อหาหน้ายาวๆ เวลาหน้าต่างเล็ก"""

    def __init__(self, parent, **kw):
        super().__init__(parent, **kw)
        self.columnconfigure(0, weight=1)
        self.rowconfigure(0, weight=1)
        self.canvas = tk.Canvas(self, bg=theme.BG_DARK, highlightthickness=0)
        self.canvas.grid(row=0, column=0, sticky="nsew")
        vscroll = ttk.Scrollbar(self, orient="vertical", command=self.canvas.yview)
        vscroll.grid(row=0, column=1, sticky="ns")
        self.canvas.configure(yscrollcommand=vscroll.set)

        self.inner = ttk.Frame(self.canvas)
        self._win = self.canvas.create_window((0, 0), window=self.inner, anchor="nw")

        self.inner.bind("<Configure>",
                         lambda e: self.canvas.configure(scrollregion=self.canvas.bbox("all")))
        self.canvas.bind("<Configure>",
                          lambda e: self.canvas.itemconfig(self._win, width=e.width))
        self.canvas.bind_all("<MouseWheel>", self._on_mousewheel, add="+")
        self.canvas.bind_all("<Button-4>", lambda e: self.canvas.yview_scroll(-1, "units"), add="+")
        self.canvas.bind_all("<Button-5>", lambda e: self.canvas.yview_scroll(1, "units"), add="+")

    def _on_mousewheel(self, event) -> None:
        self.canvas.yview_scroll(int(-1 * (event.delta / 120)), "units")


def make_treeview(parent, columns, headings=None, widths=None, height=10):
    """สร้าง ttk.Treeview พร้อม scrollbar — คืน (frame, tree)"""
    frame = ttk.Frame(parent)
    frame.columnconfigure(0, weight=1)
    frame.rowconfigure(0, weight=1)
    tree = ttk.Treeview(frame, columns=columns, show="headings", height=height)
    headings = headings or {c: c for c in columns}
    widths = widths or {}
    for col in columns:
        tree.heading(col, text=headings.get(col, col))
        tree.column(col, width=widths.get(col, 120), anchor="w")
    tree.grid(row=0, column=0, sticky="nsew")
    vs = ttk.Scrollbar(frame, orient="vertical", command=tree.yview)
    vs.grid(row=0, column=1, sticky="ns")
    hs = ttk.Scrollbar(frame, orient="horizontal", command=tree.xview)
    hs.grid(row=1, column=0, sticky="ew")
    tree.configure(yscrollcommand=vs.set, xscrollcommand=hs.set)
    return frame, tree


def section_heading(parent, text: str) -> ttk.Label:
    lbl = ttk.Label(parent, text=text, style="Heading.TLabel")
    return lbl
