import tkinter as tk
from tkinter import ttk
import threading
import time
import pyautogui
import traceback
import ctypes
import sys
import subprocess
from datetime import datetime, timedelta

try:
    import pystray
    from PIL import Image, ImageDraw
    TRAY_AVAILABLE = True
except ImportError:
    TRAY_AVAILABLE = False

IDLE_THRESHOLD_MS = 5000

IS_WIN   = sys.platform == 'win32'
IS_MAC   = sys.platform == 'darwin'
IS_LINUX = sys.platform.startswith('linux')

_FF = "Segoe UI" if IS_WIN else "Helvetica Neue" if IS_MAC else "DejaVu Sans"
VERSION = "1.0.0"

class ScreenAwakeApp:
    def __init__(self, root):
        self.root = root
        self.root.title(f"EZ Awake v{VERSION}")

        # --- State Variables ---
        self.program_state = "idle"
        self.is_running = False
        self.time_options = ["30 sec", "1 min", "5 min", "10 min", "15 min", "30 min", "60 min"]
        self.selected_time_str = tk.StringVar(value=self.time_options[0])
        self.selected_interval_seconds = 0
        self.countdown_seconds_remaining = 0
        self.worker_thread = None
        self.countdown_job_id = None
        self.pause_event = threading.Event()
        self.pause_event.set()
        self.session_start_time_monotonic = None
        self.total_running_time_job_id = None
        self.action_type_var = tk.StringVar(value="mouse")
        self.smart_idle_var = tk.BooleanVar(value=False)
        self.auto_stop_enabled_var = tk.BooleanVar(value=False)
        self.auto_stop_hour_var = tk.StringVar(value="17")
        self.auto_stop_min_var = tk.StringVar(value="30")
        self.auto_stop_time = None
        self.tray_icon = None
        self._caffeinate_proc = None

        # --- Colors ---
        self.C_BG     = "#1e1e2e"
        self.C_CARD   = "#27273a"
        self.C_LINE   = "#3b3b52"
        self.C_TEXT   = "#e2e8f0"
        self.C_DIM    = "#94a3b8"
        self.C_GREEN  = "#4ade80"
        self.C_YELLOW = "#fbbf24"
        self.C_RED    = "#f87171"
        self.C_DIS    = "#363650"

        self.root.configure(bg=self.C_BG)
        self.root.resizable(False, False)

        # ── Header ──────────────────────────────────────────────────────
        hdr = tk.Frame(self.root, bg=self.C_BG)
        hdr.pack(fill="x", padx=24, pady=(18, 8))

        self.status_canvas = tk.Canvas(hdr, width=10, height=10,
                                        bg=self.C_BG, highlightthickness=0)
        self.status_canvas.pack(side="left", padx=(0, 8), pady=3)
        self._dot = self.status_canvas.create_oval(0, 0, 10, 10, fill=self.C_DIM, outline="")

        tk.Label(hdr, text="EZ Awake", font=(_FF, 17, "bold"),
                 bg=self.C_BG, fg=self.C_TEXT).pack(side="left")

        self.status_label = tk.Label(hdr, text="Idle", font=(_FF, 9),
                                      bg=self.C_BG, fg=self.C_DIM)
        self.status_label.pack(side="right", pady=3)

        # ── Settings Card ────────────────────────────────────────────────
        sc = tk.Frame(self.root, bg=self.C_CARD,
                      highlightbackground=self.C_LINE, highlightthickness=1)
        sc.pack(fill="x", padx=20, pady=(0, 10))

        def _row(parent, label):
            r = tk.Frame(parent, bg=self.C_CARD)
            r.pack(fill="x", padx=16, pady=(10, 2))
            tk.Label(r, text=label, font=(_FF, 9), width=13, anchor="w",
                     bg=self.C_CARD, fg=self.C_DIM).pack(side="left")
            return r

        ir = _row(sc, "Move interval")
        _s = ttk.Style()
        _s.theme_use('clam')
        _s.configure("D.TCombobox", fieldbackground=self.C_LINE, background=self.C_LINE,
                     foreground=self.C_TEXT, selectbackground=self.C_LINE,
                     selectforeground=self.C_TEXT, borderwidth=0)
        _s.map("D.TCombobox", fieldbackground=[("readonly", self.C_LINE)],
               foreground=[("readonly", self.C_TEXT)])
        self.time_dropdown = ttk.Combobox(
            ir, textvariable=self.selected_time_str, values=self.time_options,
            state="readonly", style="D.TCombobox", width=9)
        self.time_dropdown.pack(side="right")

        ar = _row(sc, "Action type")
        self._btn_mouse = tk.Button(ar, text="Mouse", font=(_FF, 9, "bold"),
                                     bg=self.C_GREEN, fg="#111", relief="flat", bd=0,
                                     padx=10, pady=3, cursor="hand2",
                                     command=lambda: self._set_action("mouse"))
        self._btn_mouse.pack(side="left", padx=(0, 4))
        self._btn_key = tk.Button(ar, text="Key Press", font=(_FF, 9, "bold"),
                                   bg=self.C_DIS, fg=self.C_DIM, relief="flat", bd=0,
                                   padx=10, pady=3, cursor="hand2",
                                   command=lambda: self._set_action("keypress"))
        self._btn_key.pack(side="left")

        sr = _row(sc, "Smart idle")
        self._idle_cb = tk.Checkbutton(sr, variable=self.smart_idle_var,
                                        text="Pause when you're active",
                                        font=(_FF, 9), bg=self.C_CARD, fg=self.C_DIM,
                                        selectcolor=self.C_LINE, activebackground=self.C_CARD,
                                        activeforeground=self.C_TEXT, relief="flat",
                                        cursor="hand2")
        self._idle_cb.pack(side="left")

        tk.Frame(sc, bg=self.C_LINE, height=1).pack(fill="x", padx=16, pady=(10, 0))
        asr = tk.Frame(sc, bg=self.C_CARD)
        asr.pack(fill="x", padx=16, pady=(8, 12))
        self._auto_stop_cb = tk.Checkbutton(asr, variable=self.auto_stop_enabled_var,
                                             text="Stop at  ", font=(_FF, 9),
                                             bg=self.C_CARD, fg=self.C_DIM,
                                             selectcolor=self.C_LINE, activebackground=self.C_CARD,
                                             activeforeground=self.C_TEXT, relief="flat",
                                             cursor="hand2", command=self._toggle_stop_inputs)
        self._auto_stop_cb.pack(side="left")
        self._hour_entry = tk.Entry(asr, textvariable=self.auto_stop_hour_var, width=3,
                                     justify="center", bg=self.C_DIS, fg=self.C_DIM,
                                     insertbackground=self.C_TEXT, relief="flat",
                                     font=(_FF, 10, "bold"), state=tk.DISABLED,
                                     disabledbackground=self.C_DIS, disabledforeground=self.C_DIM)
        self._hour_entry.pack(side="left")
        tk.Label(asr, text=":", font=(_FF, 11, "bold"),
                 bg=self.C_CARD, fg=self.C_DIM).pack(side="left")
        self._min_entry = tk.Entry(asr, textvariable=self.auto_stop_min_var, width=3,
                                    justify="center", bg=self.C_DIS, fg=self.C_DIM,
                                    insertbackground=self.C_TEXT, relief="flat",
                                    font=(_FF, 10, "bold"), state=tk.DISABLED,
                                    disabledbackground=self.C_DIS, disabledforeground=self.C_DIM)
        self._min_entry.pack(side="left")
        tk.Label(asr, text=" (24h)", font=(_FF, 8),
                 bg=self.C_CARD, fg=self.C_LINE).pack(side="left", padx=(4, 0))

        # ── Status Card ─────────────────────────────────────────────────
        stc = tk.Frame(self.root, bg=self.C_CARD,
                       highlightbackground=self.C_LINE, highlightthickness=1)
        stc.pack(fill="x", padx=20, pady=(0, 10))
        self.countdown_label = tk.Label(stc, text="—",
                                         font=(_FF, 28, "bold"),
                                         bg=self.C_CARD, fg=self.C_TEXT)
        self.countdown_label.pack(pady=(12, 2))
        self.total_running_time_label = tk.Label(stc, text="00:00:00",
                                                  font=(_FF, 10),
                                                  bg=self.C_CARD, fg=self.C_DIM)
        self.total_running_time_label.pack(pady=(0, 12))

        # ── Buttons ─────────────────────────────────────────────────────
        brow = tk.Frame(self.root, bg=self.C_BG)
        brow.pack(pady=4)
        _B = dict(font=(_FF, 10, "bold"), relief="flat",
                  bd=0, cursor="hand2", padx=16, pady=7)
        self.start_button = tk.Button(brow, text="\u25b6  Start", command=self.start_action,
                                       bg="#22c55e", fg="#fff",
                                       activebackground="#16a34a", activeforeground="#fff", **_B)
        self.start_button.grid(row=0, column=0, padx=5)
        self.pause_resume_button = tk.Button(brow, text="\u23f8  Pause", command=self.pause_action,
                                              bg=self.C_DIS, fg=self.C_DIM,
                                              activebackground="#d97706", activeforeground="#fff",
                                              state=tk.DISABLED, **_B)
        self.pause_resume_button.grid(row=0, column=1, padx=5)
        self.stop_button = tk.Button(brow, text="\u23f9  Stop", command=self.stop_action,
                                      bg=self.C_DIS, fg=self.C_DIM,
                                      activebackground="#dc2626", activeforeground="#fff",
                                      state=tk.DISABLED, **_B)
        self.stop_button.grid(row=0, column=2, padx=5)

        # ── Footer ─────────────────────────────────────────────────────
        note = " · closes to tray" if TRAY_AVAILABLE else ""
        tk.Label(self.root, text=f"Keeping your screen alive{note}",
                 font=(_FF, 8), bg=self.C_BG, fg=self.C_LINE).pack(pady=(8, 10))

        if TRAY_AVAILABLE:
            self._setup_tray()

        self.root.protocol("WM_DELETE_WINDOW", self.on_closing)
        self.root.update_idletasks()
        _w  = self.root.winfo_reqwidth()
        _h  = self.root.winfo_reqheight()
        _sw = self.root.winfo_screenwidth()
        _sh = self.root.winfo_screenheight()
        self.root.geometry(f"{_w}x{_h}+{(_sw-_w)//2}+{(_sh-_h)//2}")
        self._update_ui_states()

    def _set_action(self, action_type):
        if self.program_state != "idle":
            return
        self.action_type_var.set(action_type)
        if action_type == "mouse":
            self._btn_mouse.config(bg=self.C_GREEN, fg="#111")
            self._btn_key.config(bg=self.C_DIS, fg=self.C_DIM)
        else:
            self._btn_mouse.config(bg=self.C_DIS, fg=self.C_DIM)
            self._btn_key.config(bg=self.C_GREEN, fg="#111")

    def _toggle_stop_inputs(self):
        on = self.auto_stop_enabled_var.get()
        s  = tk.NORMAL if on else tk.DISABLED
        bg = self.C_LINE if on else self.C_DIS
        fg = self.C_TEXT if on else self.C_DIM
        self._hour_entry.config(state=s, bg=bg, fg=fg,
                                 disabledbackground=self.C_DIS, disabledforeground=self.C_DIM)
        self._min_entry.config(state=s, bg=bg, fg=fg,
                                disabledbackground=self.C_DIS, disabledforeground=self.C_DIM)

    def _get_idle_duration_ms(self):
        if IS_WIN:
            class _LII(ctypes.Structure):
                _fields_ = [('cbSize', ctypes.c_uint), ('dwTime', ctypes.c_uint)]
            lii = _LII()
            lii.cbSize = ctypes.sizeof(lii)
            ctypes.windll.user32.GetLastInputInfo(ctypes.byref(lii))
            return ctypes.windll.kernel32.GetTickCount() - lii.dwTime
        elif IS_MAC:
            try:
                r = subprocess.run(['ioreg', '-c', 'IOHIDSystem'],
                                   capture_output=True, text=True, timeout=2)
                for line in r.stdout.splitlines():
                    if 'HIDIdleTime' in line:
                        ns = int(line.split('=')[-1].strip())
                        return ns // 1_000_000
            except Exception:
                pass
            return 0
        elif IS_LINUX:
            try:
                r = subprocess.run(['xprintidle'],
                                   capture_output=True, text=True, timeout=1)
                return int(r.stdout.strip())
            except Exception:
                pass
            return 0
        return 999999

    def _set_thread_execution_state(self, prevent_sleep: bool):
        if IS_WIN:
            ES_CONTINUOUS     = 0x80000000
            ES_SYSTEM_REQUIRED  = 0x00000001
            ES_DISPLAY_REQUIRED = 0x00000002
            if prevent_sleep:
                ctypes.windll.kernel32.SetThreadExecutionState(
                    ES_CONTINUOUS | ES_SYSTEM_REQUIRED | ES_DISPLAY_REQUIRED)
            else:
                ctypes.windll.kernel32.SetThreadExecutionState(ES_CONTINUOUS)
        elif IS_MAC:
            if prevent_sleep:
                if self._caffeinate_proc is None or self._caffeinate_proc.poll() is not None:
                    try:
                        self._caffeinate_proc = subprocess.Popen(
                            ['caffeinate', '-d', '-i'],
                            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
                    except FileNotFoundError:
                        pass
            else:
                if self._caffeinate_proc and self._caffeinate_proc.poll() is None:
                    self._caffeinate_proc.terminate()
                    self._caffeinate_proc = None

    def _make_tray_img(self, color="#94a3b8"):
        size = 64
        img  = Image.new('RGBA', (size, size), (0, 0, 0, 0))
        draw = ImageDraw.Draw(img)
        m = 6
        draw.ellipse([m, m, size - m, size - m], fill=color)
        return img

    def _setup_tray(self):
        try:
            menu = pystray.Menu(
                pystray.MenuItem("Show EZ Awake", self._show_window, default=True),
                pystray.Menu.SEPARATOR,
                pystray.MenuItem("Start", lambda i, it: self.root.after(0, self.start_action)),
                pystray.MenuItem("Stop",  lambda i, it: self.root.after(0, self.stop_action)),
                pystray.Menu.SEPARATOR,
                pystray.MenuItem("Quit", self._quit_app),
            )
            self.tray_icon = pystray.Icon("EZAwake", self._make_tray_img(), "EZ Awake", menu)
            self.tray_icon.run_detached()
        except Exception as e:
            print(f"System tray unavailable: {e}")
            self.tray_icon = None

    def _update_tray(self):
        if not self.tray_icon:
            return
        colors = {"running": "#4ade80", "paused": "#fbbf24", "idle": "#94a3b8"}
        titles = {"running": "EZ Awake - Active", "paused": "EZ Awake - Paused",
                  "idle": "EZ Awake - Idle"}
        self.tray_icon.icon  = self._make_tray_img(colors.get(self.program_state, "#94a3b8"))
        self.tray_icon.title = titles.get(self.program_state, "EZ Awake")

    def _show_window(self, icon=None, item=None):
        def _show():
            self.root.deiconify()
            self.root.state('normal')
            self.root.lift()
            self.root.focus_force()
        self.root.after(0, _show)

    def _quit_app(self, icon=None, item=None):
        if self.tray_icon:
            self.tray_icon.stop()
        self.root.after(0, self._force_quit)

    def _force_quit(self):
        if self.program_state != "idle":
            self.stop_action()
        if self._caffeinate_proc and self._caffeinate_proc.poll() is None:
            self._caffeinate_proc.terminate()
        self.root.destroy()

    def _update_ui_states(self):
        self._update_countdown_label_text()

        cbstate = tk.NORMAL if self.program_state == "idle" else tk.DISABLED
        self.time_dropdown.config(state="readonly" if self.program_state == "idle" else tk.DISABLED)
        self._btn_mouse.config(state=cbstate)
        self._btn_key.config(state=cbstate)
        self._idle_cb.config(state=cbstate)
        self._auto_stop_cb.config(state=cbstate)

        if self.program_state == "idle":
            self.status_canvas.itemconfig(self._dot, fill=self.C_DIM)
            self.status_label.config(text="Idle", fg=self.C_DIM)
            self.start_button.config(state=tk.NORMAL, bg="#22c55e", fg="#fff")
            self.pause_resume_button.config(text="\u23f8  Pause", command=self.pause_action,
                                             state=tk.DISABLED, bg=self.C_DIS, fg=self.C_DIM)
            self.stop_button.config(state=tk.DISABLED, bg=self.C_DIS, fg=self.C_DIM)
            self.total_running_time_label.config(text="00:00:00")
            if self.auto_stop_enabled_var.get():
                self._hour_entry.config(state=tk.NORMAL)
                self._min_entry.config(state=tk.NORMAL)
        elif self.program_state == "running":
            self.status_canvas.itemconfig(self._dot, fill=self.C_GREEN)
            self.status_label.config(text="Active", fg=self.C_GREEN)
            self.start_button.config(state=tk.DISABLED, bg=self.C_DIS, fg=self.C_DIM)
            self.pause_resume_button.config(text="\u23f8  Pause", command=self.pause_action,
                                             state=tk.NORMAL, bg="#f59e0b", fg="#fff")
            self.stop_button.config(state=tk.NORMAL, bg="#ef4444", fg="#fff")
            self._hour_entry.config(state=tk.DISABLED)
            self._min_entry.config(state=tk.DISABLED)
        elif self.program_state == "paused":
            self.status_canvas.itemconfig(self._dot, fill=self.C_YELLOW)
            self.status_label.config(text="Paused", fg=self.C_YELLOW)
            self.start_button.config(state=tk.DISABLED, bg=self.C_DIS, fg=self.C_DIM)
            self.pause_resume_button.config(text="\u25b6  Resume", command=self.resume_action,
                                             state=tk.NORMAL, bg="#22c55e", fg="#fff")
            self.stop_button.config(state=tk.NORMAL, bg="#ef4444", fg="#fff")
            self._hour_entry.config(state=tk.DISABLED)
            self._min_entry.config(state=tk.DISABLED)

    def get_interval_seconds(self):
        time_str = self.selected_time_str.get()
        parts = time_str.split(" ")
        value = int(parts[0])
        unit = parts[1].lower()
        return value if unit == "sec" else value * 60

    def _update_countdown_label_text(self):
        if self.program_state in ("running", "paused"):
            r = self.countdown_seconds_remaining
            if r > 0:
                mins, secs = divmod(r, 60)
                text = f"{r:02d}s" if self.selected_interval_seconds < 60 else f"{mins:02d}:{secs:02d}"
            elif r == 0 and self.program_state == "running":
                text = "Acting..."
            else:
                text = "\u2014"
            self.countdown_label.config(text=text)
        else:
            self.countdown_label.config(text="\u2014")

    def update_countdown_display(self):
        if self.countdown_job_id:
            self.root.after_cancel(self.countdown_job_id)
            self.countdown_job_id = None
        self._update_countdown_label_text()
        if self.program_state == "running":
            if self.countdown_seconds_remaining > 0:
                self.countdown_seconds_remaining -= 1
            self.countdown_job_id = self.root.after(1000, self.update_countdown_display)
        elif self.program_state == "paused":
            self.countdown_job_id = self.root.after(500, self.update_countdown_display)

    def _update_total_running_time_display(self):
        if self.total_running_time_job_id:
            self.root.after_cancel(self.total_running_time_job_id)
            self.total_running_time_job_id = None

        if self.program_state == "running" or self.program_state == "paused":
            if self.session_start_time_monotonic is not None:
                elapsed_seconds = int(time.monotonic() - self.session_start_time_monotonic)
                hours, remainder = divmod(elapsed_seconds, 3600)
                minutes, seconds = divmod(remainder, 60)
                self.total_running_time_label.config(text=f"{hours:02d}:{minutes:02d}:{seconds:02d}")
            self.total_running_time_job_id = self.root.after(1000, self._update_total_running_time_display)
        elif self.program_state == "idle":
            self.total_running_time_label.config(text="00:00:00")

    def start_action(self):
        if self.program_state != "idle":
            return

        if self.auto_stop_enabled_var.get():
            try:
                h = int(self.auto_stop_hour_var.get())
                m = int(self.auto_stop_min_var.get())
                if not (0 <= h <= 23 and 0 <= m <= 59):
                    raise ValueError
                now     = datetime.now()
                stop_dt = now.replace(hour=h, minute=m, second=0, microsecond=0)
                if stop_dt <= now:
                    stop_dt += timedelta(days=1)
                self.auto_stop_time = stop_dt
            except ValueError:
                self.status_label.config(text="Invalid stop time!", fg=self.C_RED)
                return
        else:
            self.auto_stop_time = None

        self.is_running   = True
        self.program_state = "running"
        self.pause_event.set()
        self.selected_interval_seconds    = self.get_interval_seconds()
        self.countdown_seconds_remaining  = self.selected_interval_seconds
        self.session_start_time_monotonic = time.monotonic()

        self._set_thread_execution_state(prevent_sleep=True)
        self._update_ui_states()
        self.update_countdown_display()
        self._update_total_running_time_display()
        self._update_tray()

        if self.worker_thread is None or not self.worker_thread.is_alive():
            self.worker_thread = threading.Thread(target=self.keep_awake_loop, daemon=True)
            self.worker_thread.start()

    def pause_action(self):
        if self.program_state == "running":
            self.program_state = "paused"
            self.pause_event.clear()
            self._update_ui_states()
            self._update_tray()

    def resume_action(self):
        if self.program_state == "paused":
            self.program_state = "running"
            self.pause_event.set()
            self._update_ui_states()
            self.update_countdown_display()
            self._update_tray()

    def stop_action(self):
        if self.program_state == "idle":
            return

        self.is_running    = False
        self.program_state = "idle"
        self.pause_event.set()
        self.auto_stop_time = None

        if self.countdown_job_id:
            self.root.after_cancel(self.countdown_job_id)
            self.countdown_job_id = None

        if self.total_running_time_job_id:
            self.root.after_cancel(self.total_running_time_job_id)
            self.total_running_time_job_id = None

        self.session_start_time_monotonic = None
        self._set_thread_execution_state(prevent_sleep=False)
        self._update_ui_states()
        self._update_tray()
        pyautogui.FAILSAFE = True

    def keep_awake_loop(self):
        print(f"[{time.ctime()}] WORKER: Thread started.")
        pyautogui.FAILSAFE = False
        try:
            while self.is_running:
                if self.program_state == "running":
                    self.countdown_seconds_remaining = self.selected_interval_seconds

                try:
                    if hasattr(self.root, 'winfo_exists') and self.root.winfo_exists():
                        self.root.after(0, self._update_countdown_label_text)
                except tk.TclError:
                    pass

                current_interval_elapsed_worker = 0
                while current_interval_elapsed_worker < self.selected_interval_seconds:
                    if not self.is_running:
                        return
                    self.pause_event.wait()
                    if not self.is_running:
                        return

                    if self.auto_stop_time and datetime.now() >= self.auto_stop_time:
                        print(f"[{time.ctime()}] WORKER: Auto-stop time reached.")
                        self.root.after(0, self.stop_action)
                        return

                    if self.smart_idle_var.get() and self._get_idle_duration_ms() < IDLE_THRESHOLD_MS:
                        if self.countdown_seconds_remaining < self.selected_interval_seconds:
                            self.countdown_seconds_remaining = min(
                                self.countdown_seconds_remaining + 1,
                                self.selected_interval_seconds)
                        time.sleep(1)
                        continue

                    time.sleep(1)
                    current_interval_elapsed_worker += 1

                if not self.is_running:
                    return

                self.pause_event.wait()
                if not self.is_running:
                    return

                if self.is_running and self.pause_event.is_set():
                    try:
                        action = self.action_type_var.get()
                        if action == "mouse":
                            ox, oy = pyautogui.position()
                            pyautogui.moveTo(ox + 50, oy + 50, duration=0.15)
                            time.sleep(0.1)
                            pyautogui.moveTo(ox, oy, duration=0.15)
                        else:
                            pyautogui.press('shift')
                        print(f"[{time.ctime()}] WORKER: Action '{action}' executed.")
                    except pyautogui.FailSafeException as fse:
                        print(f"[{time.ctime()}] WORKER: FailSafe: {fse}", flush=True)
                    except Exception as e_action:
                        print(f"[{time.ctime()}] WORKER: Action error: {e_action}", flush=True)
                        traceback.print_exc()

            print(f"[{time.ctime()}] WORKER: Loop ended normally.")

        except Exception as e_outer:
            print(f"[{time.ctime()}] WORKER: CRITICAL: {e_outer}", flush=True)
            traceback.print_exc()
        finally:
            pyautogui.FAILSAFE = True
            print(f"[{time.ctime()}] WORKER: Thread exiting.", flush=True)

    def on_closing(self):
        if TRAY_AVAILABLE and self.tray_icon:
            self.root.withdraw()
        else:
            self._force_quit()

if __name__ == "__main__":
    root = tk.Tk()
    app = ScreenAwakeApp(root)
    root.mainloop()