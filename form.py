"""
ReviewForm — right-panel form for reviewing and saving card details.

After a capture + extraction the form is populated with auto-detected fields.
Fields that were successfully extracted are tinted green so the user
immediately knows what needs correction. Tab order mirrors card-back reading
order. Enter on any field (or without focus) triggers save.
"""

import tkinter as tk
from tkinter import messagebox, ttk

try:
    from PIL import Image, ImageTk
    PIL_AVAILABLE = True
except ImportError:
    PIL_AVAILABLE = False

import config
from database import insert_card

CONDITIONS = [
    "Gem Mint (GM)",
    "Mint (M)",
    "Near Mint (NM)",
    "Near Mint-Mint (NM-MT)",
    "Excellent-Mint (EX-MT)",
    "Excellent (EX)",
    "Very Good-Excellent (VG-EX)",
    "Very Good (VG)",
    "Good (G)",
    "Poor (P)",
]

THUMB_W, THUMB_H = 160, 120


class ReviewForm(tk.Frame):
    """Right-panel form: thumbnail + status + editable fields + save/clear."""

    def __init__(self, master, on_save=None, **kwargs):
        super().__init__(master, bg=config.BG2, **kwargs)
        self._on_save_cb = on_save    # callback() after successful DB insert
        self._image_path: str | None = None
        self._thumb_photo = None

        self._build_ui()
        self.set_status("Waiting for capture...", config.MUTED)

    # ------------------------------------------------------------------
    # UI construction
    # ------------------------------------------------------------------

    def _build_ui(self):
        title = tk.Label(self, text="CARD DETAILS",
                         bg=config.BG2, fg=config.ACCENT,
                         font=("Helvetica", 10, "bold"))
        title.pack(pady=(8, 4))

        # -- Thumbnail + status row ----------------------------------------
        top = tk.Frame(self, bg=config.BG2)
        top.pack(fill=tk.X, padx=10, pady=4)

        self._thumb_canvas = tk.Canvas(top, width=THUMB_W, height=THUMB_H,
                                       bg="#000000", highlightthickness=1,
                                       highlightbackground=config.BORDER)
        self._thumb_canvas.pack(side=tk.LEFT)

        status_frame = tk.Frame(top, bg=config.BG2)
        status_frame.pack(side=tk.LEFT, fill=tk.BOTH, expand=True, padx=(10, 0))

        tk.Label(status_frame, text="Status", bg=config.BG2, fg=config.MUTED,
                 font=("Helvetica", 8)).pack(anchor=tk.W)
        self._status_var = tk.StringVar()
        self._status_label = tk.Label(status_frame, textvariable=self._status_var,
                                      bg=config.BG2, fg=config.MUTED,
                                      font=("Helvetica", 9, "bold"),
                                      wraplength=180, justify=tk.LEFT)
        self._status_label.pack(anchor=tk.W, pady=(2, 0))

        self._animated_dots = 0
        self._animating = False

        # -- Field grid -------------------------------------------------------
        grid = tk.Frame(self, bg=config.BG2)
        grid.pack(fill=tk.X, padx=10, pady=6)
        grid.columnconfigure(1, weight=1)

        def lbl(row, text):
            tk.Label(grid, text=text, bg=config.BG2, fg=config.MUTED,
                     font=("Helvetica", 9), anchor=tk.E).grid(
                row=row, column=0, sticky=tk.E, padx=(0, 6), pady=3)

        def entry(row):
            var = tk.StringVar()
            e = tk.Entry(grid, textvariable=var,
                         bg=config.ENTRY_BG, fg=config.TEXT,
                         insertbackground=config.TEXT,
                         relief=tk.FLAT, font=("Helvetica", 10),
                         highlightthickness=1,
                         highlightbackground=config.BORDER,
                         highlightcolor=config.ACCENT)
            e.grid(row=row, column=1, sticky=tk.EW, pady=3)
            return var, e

        lbl(0, "Player")
        self._player_var, self._player_e = entry(0)

        lbl(1, "Card #")
        self._cardnum_var, self._cardnum_e = entry(1)

        lbl(2, "Season")
        self._season_var, self._season_e = entry(2)

        lbl(3, "Brand / Set")
        self._brand_var, self._brand_e = entry(3)

        lbl(4, "Team")
        self._team_var, self._team_e = entry(4)

        lbl(5, "Condition")
        self._condition_var = tk.StringVar(value="Near Mint (NM)")
        cond_box = ttk.Combobox(grid, textvariable=self._condition_var,
                                values=CONDITIONS, state="readonly",
                                font=("Helvetica", 10))
        cond_box.grid(row=5, column=1, sticky=tk.EW, pady=3)
        self._cond_box = cond_box
        self._style_combobox()

        lbl(6, "Notes")
        self._notes_var = tk.StringVar()
        self._notes_e = tk.Entry(grid, textvariable=self._notes_var,
                                 bg=config.ENTRY_BG, fg=config.TEXT,
                                 insertbackground=config.TEXT,
                                 relief=tk.FLAT, font=("Helvetica", 10),
                                 highlightthickness=1,
                                 highlightbackground=config.BORDER,
                                 highlightcolor=config.ACCENT)
        self._notes_e.grid(row=6, column=1, sticky=tk.EW, pady=3)

        # Ordered list for tab / focus logic
        self._entries = [
            self._player_e, self._cardnum_e, self._season_e,
            self._brand_e, self._team_e, self._cond_box, self._notes_e,
        ]
        self._entry_vars = {
            self._player_e:  self._player_var,
            self._cardnum_e: self._cardnum_var,
            self._season_e:  self._season_var,
            self._brand_e:   self._brand_var,
            self._team_e:    self._team_var,
            self._notes_e:   self._notes_var,
        }
        # Bind Return on each entry: advance or save
        for i, widget in enumerate(self._entries):
            widget.bind("<Return>", lambda e, idx=i: self._on_return(idx))

        # -- Buttons ----------------------------------------------------------
        btn_row = tk.Frame(self, bg=config.BG2)
        btn_row.pack(pady=(4, 10))

        self._save_btn = tk.Button(btn_row, text="Save  [Enter]",
                                   bg=config.ACCENT, fg=config.BG,
                                   font=("Helvetica", 10, "bold"),
                                   relief=tk.FLAT, padx=14, pady=5,
                                   cursor="hand2",
                                   command=self.save)
        self._save_btn.pack(side=tk.LEFT, padx=6)

        self._clear_btn = tk.Button(btn_row, text="Clear  [Esc]",
                                    bg=config.BG3, fg=config.TEXT,
                                    font=("Helvetica", 10),
                                    relief=tk.FLAT, padx=14, pady=5,
                                    cursor="hand2",
                                    command=self.clear)
        self._clear_btn.pack(side=tk.LEFT, padx=6)

    def _style_combobox(self):
        style = ttk.Style()
        style.theme_use("default")
        style.configure("TCombobox",
                         fieldbackground=config.ENTRY_BG,
                         background=config.ENTRY_BG,
                         foreground=config.TEXT,
                         selectbackground=config.BG3,
                         selectforeground=config.TEXT,
                         arrowcolor=config.ACCENT)

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------

    def populate(self, fields: dict) -> None:
        """Fill entry widgets from extraction results. Green-tints filled fields."""
        mapping = {
            "player":      (self._player_var,  self._player_e),
            "card_number": (self._cardnum_var, self._cardnum_e),
            "season":      (self._season_var,  self._season_e),
            "brand":       (self._brand_var,   self._brand_e),
            "team":        (self._team_var,    self._team_e),
        }
        first_empty: tk.Widget | None = None
        for key, (var, widget) in mapping.items():
            val = fields.get(key, "")
            var.set(val or "")
            if val:
                widget.configure(bg=config.ENTRY_POPULATED)
            else:
                widget.configure(bg=config.ENTRY_BG)
                if first_empty is None:
                    first_empty = widget

        target = first_empty or self._player_e
        target.focus_set()

    def get_data(self) -> dict:
        return {
            "player":      self._player_var.get().strip(),
            "card_number": self._cardnum_var.get().strip(),
            "season":      self._season_var.get().strip(),
            "brand":       self._brand_var.get().strip(),
            "team":        self._team_var.get().strip(),
            "condition":   self._condition_var.get().strip(),
            "notes":       self._notes_var.get().strip(),
            "image_path":  self._image_path,
        }

    def set_image_path(self, path: str | None) -> None:
        self._image_path = path

    def set_thumbnail(self, image_path: str) -> None:
        if not PIL_AVAILABLE:
            return
        try:
            img = Image.open(image_path).resize((THUMB_W, THUMB_H), Image.LANCZOS)
            self._thumb_photo = ImageTk.PhotoImage(img)
            self._thumb_canvas.create_image(0, 0, anchor=tk.NW,
                                            image=self._thumb_photo)
        except Exception:
            pass

    def set_status(self, msg: str, color: str) -> None:
        self._stop_animation()
        self._status_var.set(msg)
        self._status_label.configure(fg=color)

    def start_extracting_animation(self) -> None:
        """Animated 'Extracting...' dots while waiting for the API."""
        self._animating = True
        self._animated_dots = 0
        self._status_label.configure(fg=config.ACCENT)
        self._tick_animation()

    def _tick_animation(self):
        if not self._animating:
            return
        dots = "." * (self._animated_dots % 4)
        self._status_var.set(f"Extracting with Claude Vision{dots}")
        self._animated_dots += 1
        self.after(400, self._tick_animation)

    def _stop_animation(self):
        self._animating = False

    def clear(self) -> None:
        for var in (self._player_var, self._cardnum_var, self._season_var,
                    self._brand_var, self._team_var, self._notes_var):
            var.set("")
        self._condition_var.set("Near Mint (NM)")
        self._image_path = None
        self._thumb_canvas.delete("all")
        self._thumb_photo = None
        for e in [self._player_e, self._cardnum_e, self._season_e,
                  self._brand_e, self._team_e, self._notes_e]:
            e.configure(bg=config.ENTRY_BG)
        self.set_status("Waiting for capture...", config.MUTED)
        self._player_e.focus_set()

    def save(self) -> None:
        data = self.get_data()
        if not data["player"]:
            messagebox.showwarning("Missing Field",
                                   "Player name is required before saving.",
                                   parent=self)
            self._player_e.focus_set()
            return

        row_id = insert_card(data)
        self.set_status(f"Saved! (ID #{row_id})", config.SUCCESS)

        if self._on_save_cb:
            self._on_save_cb()

        # Brief delay then clear for next card
        self.after(800, self.clear)

    # ------------------------------------------------------------------
    # Keyboard helpers
    # ------------------------------------------------------------------

    def _on_return(self, field_index: int) -> str:
        """Move to next empty field, or save if on the last field."""
        entries = self._entries
        # Look for next empty entry after the current one
        for widget in entries[field_index + 1:]:
            var = self._entry_vars.get(widget)
            val = var.get() if var else ""
            if not val:
                widget.focus_set()
                return "break"
        # All following fields are filled (or this is the last) → save
        self.save()
        return "break"
