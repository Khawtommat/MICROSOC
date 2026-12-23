"""
theme.py — Dark "cybersecurity SOC" color palette + ttk style setup.

ไม่มี dependency ภายนอก ใช้แค่ tkinter/ttk ที่มากับ Python เอง.
"""
import tkinter as tk
from tkinter import ttk

# ---- Palette -------------------------------------------------------------
BG_DARK = "#0a0e14"        # window background
BG_PANEL = "#0f1620"       # sidebar / card background
BG_PANEL_ALT = "#131c29"   # alt card background (hover / inputs)
BG_INPUT = "#0c1420"
BORDER = "#1e2b3c"
NAVY = "#13233a"
BLUE = "#2f7de1"
CYAN = "#22d3ee"
CYAN_DIM = "#0e7490"
GREEN = "#22c55e"
YELLOW = "#eab308"
RED = "#ef4444"
TEXT_PRIMARY = "#e6edf3"
TEXT_SECONDARY = "#8b9bb0"
TEXT_MUTED = "#5b6b80"

FONT_FAMILY = "Segoe UI" if tk.TkVersion >= 8.5 else "Helvetica"
FONT_MONO = "Consolas"

STATUS_COLORS = {
    "ok": GREEN,
    "success": GREEN,
    "running": CYAN,
    "warning": YELLOW,
    "partial": YELLOW,
    "error": RED,
    "failed": RED,
    "idle": TEXT_MUTED,
    "unknown": TEXT_MUTED,
}


def apply_theme(root: tk.Tk) -> None:
    """Apply the dark theme to the whole app via ttk.Style."""
    root.configure(bg=BG_DARK)
    style = ttk.Style(root)
    try:
        style.theme_use("clam")
    except tk.TclError:
        pass

    style.configure(".", background=BG_DARK, foreground=TEXT_PRIMARY,
                     fieldbackground=BG_INPUT, bordercolor=BORDER,
                     font=(FONT_FAMILY, 10))

    style.configure("TFrame", background=BG_DARK)
    style.configure("Panel.TFrame", background=BG_PANEL)
    style.configure("Card.TFrame", background=BG_PANEL_ALT, relief="flat")
    style.configure("Sidebar.TFrame", background=BG_PANEL)

    style.configure("TLabel", background=BG_DARK, foreground=TEXT_PRIMARY,
                     font=(FONT_FAMILY, 10))
    style.configure("Panel.TLabel", background=BG_PANEL, foreground=TEXT_PRIMARY)
    style.configure("Card.TLabel", background=BG_PANEL_ALT, foreground=TEXT_PRIMARY)
    style.configure("Muted.TLabel", background=BG_DARK, foreground=TEXT_SECONDARY)
    style.configure("CardMuted.TLabel", background=BG_PANEL_ALT, foreground=TEXT_SECONDARY)
    style.configure("Title.TLabel", background=BG_DARK, foreground=TEXT_PRIMARY,
                     font=(FONT_FAMILY, 18, "bold"))
    style.configure("Heading.TLabel", background=BG_DARK, foreground=CYAN,
                     font=(FONT_FAMILY, 13, "bold"))
    style.configure("CardHeading.TLabel", background=BG_PANEL_ALT, foreground=CYAN,
                     font=(FONT_FAMILY, 11, "bold"))
    style.configure("Stat.TLabel", background=BG_PANEL_ALT, foreground=TEXT_PRIMARY,
                     font=(FONT_FAMILY, 22, "bold"))
    style.configure("Brand.TLabel", background=BG_PANEL, foreground=CYAN,
                     font=(FONT_FAMILY, 14, "bold"))

    style.configure("TButton", background=NAVY, foreground=TEXT_PRIMARY,
                     borderwidth=0, focusthickness=0, padding=(12, 7),
                     font=(FONT_FAMILY, 10))
    style.map("TButton",
              background=[("active", BLUE), ("disabled", BORDER)],
              foreground=[("disabled", TEXT_MUTED)])

    style.configure("Accent.TButton", background=BLUE, foreground="#ffffff",
                     padding=(14, 9), font=(FONT_FAMILY, 10, "bold"))
    style.map("Accent.TButton", background=[("active", CYAN), ("disabled", BORDER)])

    style.configure("Danger.TButton", background="#3a1414", foreground=RED,
                     padding=(12, 7))
    style.map("Danger.TButton", background=[("active", RED), ("disabled", BORDER)],
              foreground=[("active", "#ffffff")])

    style.configure("Sidebar.TButton", background=BG_PANEL, foreground=TEXT_SECONDARY,
                     borderwidth=0, anchor="w", padding=(16, 10),
                     font=(FONT_FAMILY, 10))
    style.map("Sidebar.TButton",
              background=[("active", BG_PANEL_ALT)],
              foreground=[("active", TEXT_PRIMARY)])
    style.configure("SidebarActive.TButton", background=NAVY, foreground=CYAN,
                     borderwidth=0, anchor="w", padding=(16, 10),
                     font=(FONT_FAMILY, 10, "bold"))

    style.configure("TEntry", fieldbackground=BG_INPUT, foreground=TEXT_PRIMARY,
                     insertcolor=TEXT_PRIMARY, bordercolor=BORDER, padding=6)
    style.configure("TCombobox", fieldbackground=BG_INPUT, foreground=TEXT_PRIMARY,
                     background=BG_INPUT, padding=6)
    style.map("TCombobox", fieldbackground=[("readonly", BG_INPUT)],
              foreground=[("readonly", TEXT_PRIMARY)])
    style.configure("TCheckbutton", background=BG_DARK, foreground=TEXT_PRIMARY)
    style.map("TCheckbutton", background=[("active", BG_DARK)])
    style.configure("Card.TCheckbutton", background=BG_PANEL_ALT, foreground=TEXT_PRIMARY)
    style.map("Card.TCheckbutton", background=[("active", BG_PANEL_ALT)])
    style.configure("TRadiobutton", background=BG_DARK, foreground=TEXT_PRIMARY)
    style.configure("Card.TRadiobutton", background=BG_PANEL_ALT, foreground=TEXT_PRIMARY)

    style.configure("Horizontal.TProgressbar", troughcolor=BG_INPUT,
                     background=CYAN, bordercolor=BG_INPUT, lightcolor=CYAN,
                     darkcolor=CYAN)

    style.configure("Treeview", background=BG_PANEL_ALT, fieldbackground=BG_PANEL_ALT,
                     foreground=TEXT_PRIMARY, rowheight=24, bordercolor=BORDER,
                     font=(FONT_FAMILY, 9))
    style.configure("Treeview.Heading", background=NAVY, foreground=CYAN,
                     font=(FONT_FAMILY, 9, "bold"), relief="flat")
    style.map("Treeview", background=[("selected", BLUE)],
              foreground=[("selected", "#ffffff")])
    style.map("Treeview.Heading", background=[("active", NAVY)])

    style.configure("TNotebook", background=BG_DARK, borderwidth=0)
    style.configure("TNotebook.Tab", background=BG_PANEL, foreground=TEXT_SECONDARY,
                     padding=(14, 8))
    style.map("TNotebook.Tab", background=[("selected", BG_PANEL_ALT)],
              foreground=[("selected", CYAN)])

    style.configure("TSeparator", background=BORDER)
    style.configure("Vertical.TScrollbar", background=BG_PANEL, troughcolor=BG_DARK,
                     bordercolor=BG_DARK, arrowcolor=TEXT_SECONDARY)
    style.configure("Horizontal.TScrollbar", background=BG_PANEL, troughcolor=BG_DARK,
                     bordercolor=BG_DARK, arrowcolor=TEXT_SECONDARY)
