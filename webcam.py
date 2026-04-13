"""
WebcamPanel — live webcam feed with capture support.

- Auto-starts the camera on construction.
- Capture is triggered externally (e.g. spacebar in app.py) via capture().
- A brief green flash confirms each capture without any dialog.
- Frame updates are posted back to the Tk thread via after() to avoid
  race conditions that occur when writing to a Canvas from a worker thread.
"""

import os
import threading
import time
import tkinter as tk
from datetime import datetime

try:
    import cv2
    CV2_AVAILABLE = True
except ImportError:
    CV2_AVAILABLE = False

try:
    from PIL import Image, ImageTk
    PIL_AVAILABLE = True
except ImportError:
    PIL_AVAILABLE = False

import config

PREVIEW_W = 480
PREVIEW_H = 360
FLASH_MS  = 200   # green overlay duration in milliseconds


class WebcamPanel(tk.Frame):
    """Left panel: live webcam preview + capture button."""

    def __init__(self, master, on_capture=None, **kwargs):
        super().__init__(master, bg=config.BG2, **kwargs)
        self._on_capture_cb = on_capture   # callback(image_path: str)
        self._cap = None
        self._running = False
        self._current_frame = None
        self._frame_lock = threading.Lock()
        self._flash_active = False

        self._build_ui()
        # Auto-start camera after window is drawn
        self.after(100, self.start_camera)

    # ------------------------------------------------------------------
    # UI construction
    # ------------------------------------------------------------------

    def _build_ui(self):
        title = tk.Label(self, text="WEBCAM PREVIEW",
                         bg=config.BG2, fg=config.ACCENT,
                         font=("Helvetica", 10, "bold"))
        title.pack(pady=(8, 2))

        self._canvas = tk.Canvas(self, width=PREVIEW_W, height=PREVIEW_H,
                                 bg="#000000", highlightthickness=1,
                                 highlightbackground=config.BORDER)
        self._canvas.pack(padx=10, pady=4)

        self._status_var = tk.StringVar(value="Starting camera...")
        status = tk.Label(self, textvariable=self._status_var,
                          bg=config.BG2, fg=config.MUTED,
                          font=("Helvetica", 9))
        status.pack()

        ctrl = tk.Frame(self, bg=config.BG2)
        ctrl.pack(pady=6)

        # Camera index selector
        tk.Label(ctrl, text="Camera:", bg=config.BG2, fg=config.MUTED,
                 font=("Helvetica", 9)).pack(side=tk.LEFT, padx=(0, 4))
        self._cam_idx = tk.IntVar(value=0)
        for idx in (0, 1, 2):
            tk.Radiobutton(ctrl, text=str(idx), variable=self._cam_idx,
                           value=idx, bg=config.BG2, fg=config.TEXT,
                           selectcolor=config.BG3, activebackground=config.BG2,
                           font=("Helvetica", 9),
                           command=self._on_camera_change).pack(side=tk.LEFT)

        self._capture_btn = tk.Button(self, text="Capture  [Space]",
                                      bg=config.ACCENT, fg=config.BG,
                                      font=("Helvetica", 10, "bold"),
                                      relief=tk.FLAT, padx=12, pady=4,
                                      cursor="hand2",
                                      command=self.capture)
        self._capture_btn.pack(pady=(2, 8))

    # ------------------------------------------------------------------
    # Camera control
    # ------------------------------------------------------------------

    def start_camera(self, index: int | None = None):
        if index is None:
            index = self._cam_idx.get()
        self.stop_camera()

        if not CV2_AVAILABLE:
            self._status_var.set("OpenCV not installed")
            return
        if not PIL_AVAILABLE:
            self._status_var.set("Pillow not installed")
            return

        cap = cv2.VideoCapture(index)
        if not cap.isOpened():
            self._status_var.set(f"Camera {index} not available")
            return

        self._cap = cap
        self._running = True
        self._status_var.set(f"Camera {index} — ready")
        t = threading.Thread(target=self._feed_loop, daemon=True)
        t.start()

    def stop_camera(self):
        self._running = False
        if self._cap is not None:
            self._cap.release()
            self._cap = None

    def _on_camera_change(self):
        self.start_camera(self._cam_idx.get())

    # ------------------------------------------------------------------
    # Feed loop (worker thread)
    # ------------------------------------------------------------------

    def _feed_loop(self):
        while self._running and self._cap is not None:
            ret, frame = self._cap.read()
            if not ret:
                time.sleep(0.05)
                continue
            with self._frame_lock:
                self._current_frame = frame
            # Post update to Tk thread
            self.after(0, self._update_canvas, frame)
            time.sleep(1 / 30)

    def _update_canvas(self, frame):
        if not PIL_AVAILABLE or self._flash_active:
            return
        try:
            rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
            img = Image.fromarray(rgb).resize((PREVIEW_W, PREVIEW_H), Image.LANCZOS)
            photo = ImageTk.PhotoImage(img)
            self._canvas.create_image(0, 0, anchor=tk.NW, image=photo)
            self._canvas._photo = photo  # prevent GC
        except Exception:
            pass

    # ------------------------------------------------------------------
    # Capture
    # ------------------------------------------------------------------

    def capture(self) -> str | None:
        """Save the current frame to disk. Returns the file path or None."""
        with self._frame_lock:
            frame = self._current_frame

        if frame is None:
            self._status_var.set("No frame available — is camera running?")
            return None

        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S_%f")
        filename = f"card_{timestamp}.jpg"
        path = os.path.join(config.CAPTURES_DIR, filename)

        try:
            cv2.imwrite(path, frame, [cv2.IMWRITE_JPEG_QUALITY, 95])
        except Exception as exc:
            self._status_var.set(f"Save error: {exc}")
            return None

        self._status_var.set(f"Captured: {filename}")
        self._show_flash()

        if self._on_capture_cb:
            self._on_capture_cb(path)
        return path

    # ------------------------------------------------------------------
    # Green flash overlay
    # ------------------------------------------------------------------

    def _show_flash(self):
        self._flash_active = True
        self._canvas.create_rectangle(
            0, 0, PREVIEW_W, PREVIEW_H,
            fill=config.SUCCESS, stipple="gray50",
            tags="flash",
        )
        self.after(FLASH_MS, self._clear_flash)

    def _clear_flash(self):
        self._canvas.delete("flash")
        self._flash_active = False

    # ------------------------------------------------------------------
    # Cleanup
    # ------------------------------------------------------------------

    def destroy(self):
        self.stop_camera()
        super().destroy()
