"""
HockeyCardIndex — main application entry point.

Layout:
  ┌────────────────────────────────────────────┐
  │  WebcamPanel (left)  │  ReviewForm (right) │
  ├────────────────────────────────────────────┤
  │         InventoryPanel (bottom)            │
  └────────────────────────────────────────────┘

Keyboard shortcuts (active when focus is NOT in a text field):
  Space  → capture frame from webcam
  Enter  → save current form (also wired per-field in form.py)
  Escape → clear form
"""

import threading
import tkinter as tk
from tkinter import messagebox

import config
from database import init_db
from extraction import ExtractionPipeline
from form import ReviewForm
from inventory import InventoryPanel
from webcam import WebcamPanel
from card_api import get_default_client


class HockeyCardApp(tk.Tk):
    def __init__(self):
        super().__init__()
        init_db()

        self.title("Hockey Card Index")
        self.configure(bg=config.BG)
        self.minsize(980, 720)
        self.protocol("WM_DELETE_WINDOW", self._on_close)

        self._extraction = ExtractionPipeline()
        self._card_api   = get_default_client()

        self._build_ui()
        self._bind_keys()
        self._show_api_status()

    # ------------------------------------------------------------------
    # UI layout
    # ------------------------------------------------------------------

    def _build_ui(self):
        # Top area: webcam (left) + form (right)
        top = tk.Frame(self, bg=config.BG)
        top.pack(fill=tk.X, padx=8, pady=(8, 4))

        self._webcam = WebcamPanel(top, on_capture=self._on_capture)
        self._webcam.pack(side=tk.LEFT, fill=tk.Y)

        sep = tk.Frame(top, bg=config.BORDER, width=1)
        sep.pack(side=tk.LEFT, fill=tk.Y, padx=6)

        self._form = ReviewForm(top, on_save=self._on_save)
        self._form.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)

        divider = tk.Frame(self, bg=config.BORDER, height=1)
        divider.pack(fill=tk.X, padx=8)

        # Bottom area: inventory
        self._inventory = InventoryPanel(self)
        self._inventory.pack(fill=tk.BOTH, expand=True, padx=8, pady=(4, 8))

    # ------------------------------------------------------------------
    # Keyboard shortcuts
    # ------------------------------------------------------------------

    def _bind_keys(self):
        self.bind("<space>",  self._kb_capture)
        self.bind("<Return>", self._kb_save)
        self.bind("<Escape>", self._kb_clear)

    def _is_text_widget_focused(self) -> bool:
        w = self.focus_get()
        return isinstance(w, (tk.Entry, tk.Text))

    def _kb_capture(self, event) -> str | None:
        if self._is_text_widget_focused():
            return None   # let the space be typed normally
        self._webcam.capture()
        return "break"

    def _kb_save(self, event) -> str | None:
        # Let form.py handle Return inside its own entries (it's already bound)
        # This catches Enter when no form field is focused
        if self._is_text_widget_focused():
            return None
        self._form.save()
        return "break"

    def _kb_clear(self, event) -> str | None:
        self._form.clear()
        return "break"

    # ------------------------------------------------------------------
    # Cross-panel callbacks
    # ------------------------------------------------------------------

    def _on_capture(self, image_path: str):
        """Called by WebcamPanel after a successful frame save."""
        self._form.set_image_path(image_path)
        self._form.set_thumbnail(image_path)

        if self._extraction.is_available():
            self._form.start_extracting_animation()
            t = threading.Thread(
                target=self._run_extraction,
                args=(image_path,),
                daemon=True,
            )
            t.start()
        else:
            self._form.set_status(
                "No API key — fill fields manually\n"
                "(set ANTHROPIC_API_KEY to enable auto-extraction)",
                config.WARNING,
            )
            self._form._player_e.focus_set()

    def _run_extraction(self, image_path: str):
        """Worker thread: call Claude Vision, post results back to Tk."""
        fields, raw = self._extraction.extract(image_path)
        self.after(0, self._on_extraction_complete, fields, raw)

    def _on_extraction_complete(self, fields: dict, raw: str | None):
        """Tk thread: populate form with extracted fields."""
        if any(v for v in fields.values()):
            self._form.set_status("Review fields — press Enter to save",
                                  config.SUCCESS)
        else:
            self._form.set_status("Extraction returned no data — fill manually",
                                  config.WARNING)
        self._form.populate(fields)

    def _on_save(self):
        """Called by ReviewForm after a successful DB insert."""
        self._inventory.refresh()

    # ------------------------------------------------------------------
    # Startup / shutdown
    # ------------------------------------------------------------------

    def _show_api_status(self):
        if config.API_KEY_AVAILABLE:
            print("[app] Claude Vision API key detected — auto-extraction enabled")
        else:
            print("[app] No ANTHROPIC_API_KEY found — running in manual-entry mode")
            print("[app] Set the key in your environment or in a .env file to enable auto-extraction")

    def _on_close(self):
        self._webcam.stop_camera()
        self.destroy()


def main():
    app = HockeyCardApp()
    app.mainloop()


if __name__ == "__main__":
    main()
