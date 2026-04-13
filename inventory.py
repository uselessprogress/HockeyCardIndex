"""
InventoryPanel — bottom panel showing all captured cards.

Features:
- Real-time search filtering
- Sortable column headers (click to toggle asc/desc)
- Delete with confirmation
- Export to CSV via file dialog
"""

import tkinter as tk
from tkinter import filedialog, messagebox, ttk

import config
from database import delete_card, export_csv, fetch_cards

COLUMNS = [
    ("id",          "#",         45,  tk.CENTER),
    ("player",      "Player",   170,  tk.W),
    ("card_number", "Card #",    75,  tk.CENTER),
    ("season",      "Season",    80,  tk.CENTER),
    ("brand",       "Brand/Set", 150, tk.W),
    ("team",        "Team",     130,  tk.W),
    ("condition",   "Condition", 120, tk.W),
    ("added_on",    "Added",    110,  tk.CENTER),
]


class InventoryPanel(tk.Frame):
    """Bottom panel: searchable, sortable card inventory table."""

    def __init__(self, master, **kwargs):
        super().__init__(master, bg=config.BG2, **kwargs)
        self._sort_col = "added_on"
        self._sort_dir = "DESC"
        self._build_ui()
        self.refresh()

    # ------------------------------------------------------------------
    # UI construction
    # ------------------------------------------------------------------

    def _build_ui(self):
        # Header row
        header = tk.Frame(self, bg=config.BG2)
        header.pack(fill=tk.X, padx=10, pady=(8, 4))

        tk.Label(header, text="INVENTORY", bg=config.BG2, fg=config.ACCENT,
                 font=("Helvetica", 10, "bold")).pack(side=tk.LEFT)

        self._count_var = tk.StringVar(value="")
        tk.Label(header, textvariable=self._count_var,
                 bg=config.BG2, fg=config.MUTED,
                 font=("Helvetica", 9)).pack(side=tk.LEFT, padx=12)

        tk.Button(header, text="Export CSV",
                  bg=config.BG3, fg=config.TEXT,
                  font=("Helvetica", 9), relief=tk.FLAT,
                  padx=8, pady=2, cursor="hand2",
                  command=self._export_csv_dialog).pack(side=tk.RIGHT, padx=(4, 0))

        tk.Button(header, text="Delete",
                  bg=config.DANGER, fg="#ffffff",
                  font=("Helvetica", 9), relief=tk.FLAT,
                  padx=8, pady=2, cursor="hand2",
                  command=self._delete_selected).pack(side=tk.RIGHT, padx=(4, 0))

        # Search box
        search_row = tk.Frame(self, bg=config.BG2)
        search_row.pack(fill=tk.X, padx=10, pady=(0, 4))

        tk.Label(search_row, text="Search:", bg=config.BG2, fg=config.MUTED,
                 font=("Helvetica", 9)).pack(side=tk.LEFT)

        self._search_var = tk.StringVar()
        self._search_var.trace_add("write", lambda *_: self.refresh())
        tk.Entry(search_row, textvariable=self._search_var,
                 bg=config.ENTRY_BG, fg=config.TEXT,
                 insertbackground=config.TEXT,
                 relief=tk.FLAT, font=("Helvetica", 10),
                 highlightthickness=1,
                 highlightbackground=config.BORDER,
                 highlightcolor=config.ACCENT,
                 width=30).pack(side=tk.LEFT, padx=6)

        # Treeview
        self._style = ttk.Style()
        self._style.theme_use("default")
        self._style.configure("Inventory.Treeview",
                               background=config.BG3,
                               foreground=config.TEXT,
                               fieldbackground=config.BG3,
                               rowheight=24,
                               font=("Helvetica", 9))
        self._style.configure("Inventory.Treeview.Heading",
                               background=config.BG2,
                               foreground=config.ACCENT,
                               font=("Helvetica", 9, "bold"),
                               relief=tk.FLAT)
        self._style.map("Inventory.Treeview",
                        background=[("selected", config.ACCENT)],
                        foreground=[("selected", config.BG)])
        self._style.map("Inventory.Treeview.Heading",
                        background=[("active", config.BG3)])

        frame = tk.Frame(self, bg=config.BG2)
        frame.pack(fill=tk.BOTH, expand=True, padx=10, pady=(0, 8))

        col_ids = [c[0] for c in COLUMNS]
        self._tree = ttk.Treeview(frame, columns=col_ids, show="headings",
                                   style="Inventory.Treeview",
                                   selectmode="browse")

        for col_id, label, width, anchor in COLUMNS:
            self._tree.heading(col_id, text=label,
                               command=lambda c=col_id: self._sort(c))
            self._tree.column(col_id, width=width, minwidth=40, anchor=anchor)

        vsb = ttk.Scrollbar(frame, orient=tk.VERTICAL, command=self._tree.yview)
        self._tree.configure(yscrollcommand=vsb.set)

        self._tree.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        vsb.pack(side=tk.RIGHT, fill=tk.Y)

        # Alternating row colours
        self._tree.tag_configure("odd",  background=config.BG3)
        self._tree.tag_configure("even", background=config.BG2)

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------

    def refresh(self, search: str | None = None) -> None:
        if search is None:
            search = self._search_var.get()
        rows = fetch_cards(search=search,
                           sort_col=self._sort_col,
                           sort_dir=self._sort_dir)
        self._tree.delete(*self._tree.get_children())
        for i, row in enumerate(rows):
            tag = "even" if i % 2 == 0 else "odd"
            values = (
                row.get("id", ""),
                row.get("player", ""),
                row.get("card_number", ""),
                row.get("season", ""),
                row.get("brand", ""),
                row.get("team", ""),
                row.get("condition", ""),
                (row.get("added_on") or "")[:10],  # date only
            )
            self._tree.insert("", tk.END, values=values, tags=(tag,))

        self._count_var.set(f"{len(rows)} card{'s' if len(rows) != 1 else ''}")

    # ------------------------------------------------------------------
    # Actions
    # ------------------------------------------------------------------

    def _delete_selected(self) -> None:
        sel = self._tree.selection()
        if not sel:
            return
        values = self._tree.item(sel[0], "values")
        card_id = values[0]
        player  = values[1]
        if not messagebox.askyesno("Confirm Delete",
                                   f"Delete card #{card_id} — {player}?",
                                   parent=self):
            return
        delete_card(int(card_id))
        self.refresh()

    def _export_csv_dialog(self) -> None:
        path = filedialog.asksaveasfilename(
            parent=self,
            defaultextension=".csv",
            filetypes=[("CSV files", "*.csv"), ("All files", "*")],
            title="Export Inventory to CSV",
        )
        if not path:
            return
        count = export_csv(path, search=self._search_var.get())
        messagebox.showinfo("Export Complete",
                            f"Exported {count} card{'s' if count != 1 else ''} to:\n{path}",
                            parent=self)

    # ------------------------------------------------------------------
    # Column sorting
    # ------------------------------------------------------------------

    def _sort(self, col: str) -> None:
        if self._sort_col == col:
            self._sort_dir = "ASC" if self._sort_dir == "DESC" else "DESC"
        else:
            self._sort_col = col
            self._sort_dir = "ASC"
        self.refresh()
