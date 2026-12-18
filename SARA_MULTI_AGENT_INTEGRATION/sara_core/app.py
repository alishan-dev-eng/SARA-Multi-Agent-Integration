import os
import shutil
import math
import re
import threading
import webbrowser
import urllib.request
from urllib.parse import quote_plus
import subprocess
import datetime
import json
import queue
import tempfile
import time
import asyncio
import tkinter as tk
from tkinter import ttk, messagebox
from pathlib import Path
from html.parser import HTMLParser

try:
    from dotenv import load_dotenv
    load_dotenv()
except Exception:
    pass

# Load .env before importing the database layer so connection overrides apply.
import database

try:
    import pyttsx3
except Exception:
    pyttsx3 = None

try:
    import speech_recognition as sr
except Exception:
    sr = None

try:
    import edge_tts
    import pygame
except Exception:
    edge_tts = None
    pygame = None

try:
    from openai import OpenAI
except Exception:
    OpenAI = None

APP_TITLE = "S.A.R.A. — Personal Desktop Assistant"

try:
    from multi_agent import MultiAgentTeam
except Exception:
    MultiAgentTeam = None

class SearchResultParser(HTMLParser):
    def __init__(self):
        super().__init__()
        self.results = []
        self.current = None
        self.capture = None

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        classes = attrs.get("class", "")
        if tag == "a" and "result__a" in classes:
            self.current = {"title": "", "url": attrs.get("href", ""), "snippet": ""}
            self.capture = "title"
        elif self.current and "result__snippet" in classes:
            self.capture = "snippet"

    def handle_data(self, data):
        if self.capture and self.current:
            self.current[self.capture] += data + " "

    def handle_endtag(self, tag):
        if tag == "a" and self.capture == "title":
            self.capture = None
        elif self.current and self.capture == "snippet" and tag in {"div", "span"}:
            self.current["snippet"] = self.current["snippet"].strip()
            if self.current["title"].strip():
                self.results.append(self.current)
            self.current = None
            self.capture = None

class SARA:
    def __init__(self, root):
        self.root = root
        self.root.title(APP_TITLE)
        self.root.geometry("900x650")
        self.root.minsize(760, 540)
        self.root.configure(bg="#07111f")
        self.engine = None
        self.voice_enabled = tk.BooleanVar(value=True)
        self.status = tk.StringVar(value="SYSTEM ONLINE • READY")
        self.speech_queue = queue.Queue()
        self.wake_stop = threading.Event()
        self.wake_thread = None
        self.wake_active = False
        self.request_in_progress = False
        self.mic_lock = threading.Lock()
        self.manual_voice_active = threading.Event()
        self.processing_done = threading.Event()
        self.processing_done.set()
        self.mic_device_index = self._preferred_microphone()
        configured_mic = os.getenv("JARVIS_MIC_DEVICE_INDEX", "auto").strip().lower()
        if configured_mic not in {"", "auto", "default", "none"}:
            try:
                self.mic_device_index = int(configured_mic)
            except ValueError:
                pass
        self.stt_language = os.getenv("JARVIS_STT_LANGUAGE", "en-PK").strip() or "en-PK"
        self.voice_backend = "Windows voice"
        self.voice_name = "system default"
        self._closing = False
        self.learned_commands_path = Path(__file__).with_name("learned_commands.json")
        self.pending_learned_command = None
        self._setup_voice()
        threading.Thread(target=self._speech_worker, daemon=True).start()
        self._build_ui()
        self.root.protocol("WM_DELETE_WINDOW", self.close_app)
        self.add_message("SARA", "Good evening, Sir. Hands-free mode will start automatically. Say Hey SARA, then give your command.")
        self.root.after(1400, self._auto_start_wake_word)

    @staticmethod
    def _preferred_microphone():
        """Prefer the built-in Realtek microphone when it is available."""
        if sr is None:
            return None
        try:
            names = sr.Microphone.list_microphone_names()
        except Exception:
            return None
        ranked = []
        for index, name in enumerate(names):
            label = (name or "").lower()
            score = 0
            if "microphone array" in label:
                score += 4
            if "realtek" in label:
                score += 3
            if "microphone" in label:
                score += 1
            if score:
                ranked.append((score, index))
        # Prefer the lowest index when Windows exposes duplicate aliases.
        return max(ranked, key=lambda item: (item[0], -item[1]))[1] if ranked else None

    def _setup_voice(self):
        # Edge Neural voices sound more natural, but need internet access.
        if edge_tts is not None and pygame is not None:
            self.voice_backend = "Microsoft Neural (online)"
            self.voice_name = os.getenv("JARVIS_TTS_VOICE", "en-US-AriaNeural")
            return
        if pyttsx3 is not None:
            # Initialize SAPI in the dedicated speech worker thread, not the Tk UI thread.
            self.voice_backend = "Windows installed voice (fallback)"
        else:
            self.voice_backend = "Not installed"

    def _speech_worker(self):
        while True:
            text = self.speech_queue.get()
            if text is None:
                self.speech_queue.task_done()
                break
            try:
                if edge_tts is not None and pygame is not None:
                    try:
                        self._speak_neural(text)
                    except Exception:
                        # Keep spoken responses available if the online neural voice fails.
                        self._speak_system(text)
                else:
                    self._speak_system(text)
            except Exception as exc:
                try:
                    self.root.after(0, lambda e=str(exc): self.status.set("VOICE ERROR • CHECK SETTINGS"))
                except tk.TclError:
                    pass
            finally:
                self.speech_queue.task_done()

    def _speak_system(self, text):
        if pyttsx3 is None:
            raise RuntimeError("No speech output engine is installed.")
        self.voice_backend = "Windows installed voice (fallback)"
        if self.engine is None:
            self.engine = pyttsx3.init()
            self.engine.setProperty("rate", 178)
            voices = self.engine.getProperty("voices")
            for voice in voices:
                if any(tag in (voice.name or "").lower()
                       for tag in ("zira", "hazel", "susan", "female", "aria", "jenny")):
                    self.engine.setProperty("voice", voice.id)
                    self.voice_name = voice.name
                    break
        self.engine.say(text)
        self.engine.runAndWait()

    def _speak_neural(self, text):
        async def create_audio(path):
            voice = os.getenv("JARVIS_TTS_VOICE", "en-US-AriaNeural")
            communicate = edge_tts.Communicate(text, voice)
            await communicate.save(path)
        temp_path = None
        try:
            with tempfile.NamedTemporaryFile(suffix=".mp3", delete=False) as temp:
                temp_path = temp.name
            asyncio.run(create_audio(temp_path))
            if not pygame.mixer.get_init():
                pygame.mixer.init()
            pygame.mixer.music.load(temp_path)
            pygame.mixer.music.play()
            while pygame.mixer.music.get_busy():
                time.sleep(0.1)
        finally:
            if temp_path:
                try:
                    pygame.mixer.music.unload()
                except Exception:
                    pass
                try:
                    os.remove(temp_path)
                except OSError:
                    pass

    def speak(self, text):
        if not text or self._closing:
            return
        # Tk variables are read on the UI thread, not from worker threads.
        try:
            self.root.after(0, lambda message=text: self._queue_speech(message))
        except tk.TclError:
            pass

    def _speak_and_wait(self, text, timeout=30):
        """Queue speech on the Tk thread and wait until the speech queue is empty."""
        queued = threading.Event()

        def enqueue():
            try:
                if not self._closing:
                    self._queue_speech(text)
            finally:
                queued.set()

        try:
            self.root.after(0, enqueue)
        except tk.TclError:
            return
        if queued.wait(timeout=5):
            # Queue.join also waits for an item already being spoken.
            self.speech_queue.join()

    def _queue_speech(self, text):
        if not self._closing and self.voice_enabled.get():
            self.speech_queue.put(text)

    def close_app(self):
        if self._closing:
            return
        self._closing = True
        self.wake_stop.set()
        self.speech_queue.put(None)
        self.root.destroy()


    def _build_ui(self):
        """Futuristic HUD dashboard with a permanently visible message composer."""
        self.root.title("S.A.R.A. | Personal AI Companion")
        screen_w = self.root.winfo_screenwidth()
        screen_h = self.root.winfo_screenheight()
        window_w = min(1450, max(1080, screen_w - 50))
        window_h = min(810, max(700, screen_h - 100))
        self.root.geometry(f"{window_w}x{window_h}")
        self.root.minsize(min(1080, screen_w - 40), min(700, screen_h - 80))
        # Start maximized on Windows so the HUD and fixed chat composer use the full display.
        if os.name == "nt":
            try:
                self.root.state("zoomed")
            except tk.TclError:
                pass

        self.bg = "#050b16"
        self.panel = "#081426"
        self.panel2 = "#0b1c30"
        self.panel3 = "#0d2239"
        self.line = "#174761"
        self.cyan = "#54dcff"
        self.mint = "#63f2cf"
        self.muted = "#789ab4"
        self.white = "#eaf7ff"
        self.root.configure(bg=self.bg)

        # Main top strip
        top = tk.Frame(self.root, bg="#071322", height=70,
                       highlightthickness=1, highlightbackground=self.line)
        top.pack(fill="x")
        top.pack_propagate(False)

        brand = tk.Frame(top, bg="#071322")
        brand.pack(side="left", padx=22, pady=9)
        tk.Label(brand, text="◈", bg="#071322", fg=self.cyan,
                 font=("Segoe UI Symbol", 29, "bold")).pack(side="left", padx=(0, 11))
        title_box = tk.Frame(brand, bg="#071322")
        title_box.pack(side="left")
        tk.Label(title_box, text="S.A.R.A.", bg="#071322", fg=self.white,
                 font=("Segoe UI", 21, "bold")).pack(anchor="w")
        tk.Label(title_box, text="PERSONAL AI COMPANION  /  NEURAL INTERFACE",
                 bg="#071322", fg=self.muted,
                 font=("Consolas", 8, "bold")).pack(anchor="w")

        top_right = tk.Frame(top, bg="#071322")
        top_right.pack(side="right", padx=18)
        self.ai_status_var = tk.StringVar(value="LOCAL AI • CHECKING")
        self.ai_status_label = tk.Label(top_right, textvariable=self.ai_status_var,
                 bg="#071322", fg=self.mint, font=("Consolas", 9, "bold"))
        self.ai_status_label.pack(side="left", padx=(0, 15))
        self.clock_label = tk.Label(top_right, text="--:--:--",
                 bg="#071322", fg=self.cyan, font=("Consolas", 12, "bold"))
        self.clock_label.pack(side="left", padx=(0, 12))
        tk.Button(top_right, text="START / CHECK AI", command=self.start_ollama,
                  bg="#10364c", fg=self.cyan, activebackground="#15516c",
                  activeforeground="white", relief="flat", bd=0,
                  padx=13, pady=9, font=("Segoe UI", 8, "bold"),
                  cursor="hand2").pack(side="left")

        # Thin system telemetry strip
        telemetry = tk.Frame(self.root, bg="#06101d", height=30,
                             highlightthickness=1, highlightbackground="#102f45")
        telemetry.pack(fill="x")
        telemetry.pack_propagate(False)
        tk.Label(telemetry, text="● NEURAL CORE", bg="#06101d", fg=self.mint,
                 font=("Consolas", 8, "bold")).pack(side="left", padx=18)
        tk.Label(telemetry, text="LOCAL PROCESSING  |  VOICE INPUT  |  COMMAND MEMORY",
                 bg="#06101d", fg=self.muted,
                 font=("Consolas", 8)).pack(side="left", padx=18)
        tk.Label(telemetry, text="SECURE DESKTOP SESSION",
                 bg="#06101d", fg=self.cyan,
                 font=("Consolas", 8, "bold")).pack(side="right", padx=18)

        body = tk.Frame(self.root, bg=self.bg)
        body.pack(fill="both", expand=True, padx=13, pady=12)

        # Right chat pane is created first, so it always reserves its width.
        right = tk.Frame(body, bg=self.panel, width=465,
                         highlightthickness=1, highlightbackground=self.line)
        right.pack(side="right", fill="both", padx=(10, 0))
        right.pack_propagate(False)

        chat_head = tk.Frame(right, bg=self.panel2, height=48)
        chat_head.pack(side="top", fill="x")
        chat_head.pack_propagate(False)
        tk.Label(chat_head, text="◈  LIVE COMMUNICATION", bg=self.panel2,
                 fg=self.cyan, font=("Segoe UI", 9, "bold")).pack(side="left", padx=14)
        tk.Label(chat_head, text="CHAT CHANNEL 01", bg=self.panel2,
                 fg=self.muted, font=("Consolas", 8, "bold")).pack(side="right", padx=13)

        # Fixed composer at the bottom; it cannot be pushed off-screen by chat history.
        dock = tk.Frame(right, bg="#08182a", padx=12, pady=10,
                        highlightthickness=1, highlightbackground="#153d55")
        dock.pack(side="bottom", fill="x", padx=10, pady=(0, 10))
        compose_label = tk.Label(dock, text="MESSAGE / COMMAND INPUT",
                 bg="#08182a", fg=self.cyan,
                 font=("Consolas", 8, "bold"))
        compose_label.pack(anchor="w", pady=(0, 7))

        input_row = tk.Frame(dock, bg="#08182a")
        input_row.pack(fill="x")
        self.entry = tk.Entry(input_row, bg="#040d19", fg=self.white,
                              insertbackground=self.cyan, relief="flat",
                              highlightthickness=1, highlightbackground="#1d536d",
                              highlightcolor=self.cyan, font=("Segoe UI", 11))
        self.entry.pack(side="left", fill="x", expand=True, ipady=12, padx=(0, 7))
        self.entry.bind("<Return>", lambda event: self.send())
        self._action_button(input_row, "SEND  ➤", self.send, primary=True).pack(
            side="right", ipadx=7, ipady=3)

        controls = tk.Frame(dock, bg="#08182a")
        controls.pack(fill="x", pady=(8, 0))
        self._action_button(controls, "🎙 VOICE INPUT", self.listen).pack(
            side="left", fill="x", expand=True, padx=(0, 4))
        self.wake_button = self._action_button(controls, "◉ HANDS-FREE", self.toggle_wake_word)
        self.wake_button.pack(side="left", fill="x", expand=True, padx=4)
        tk.Checkbutton(controls, text="Speak", variable=self.voice_enabled,
                       bg="#08182a", fg=self.muted, selectcolor="#040d19",
                       activebackground="#08182a", activeforeground=self.white,
                       font=("Segoe UI", 8)).pack(side="left", padx=5)
        tk.Button(controls, text="⚙", command=self.show_voice_settings,
                  bg="#103047", fg=self.cyan, activebackground="#15516c",
                  relief="flat", bd=0, padx=10, pady=7,
                  font=("Segoe UI", 10, "bold"), cursor="hand2").pack(side="right")

        teach_hint = tk.Frame(right, bg="#0a2032", padx=11, pady=8,
                              highlightthickness=1, highlightbackground="#17435b")
        teach_hint.pack(side="bottom", fill="x", padx=10, pady=(0, 8))
        tk.Label(teach_hint, text="✦ TEACH SARA BY TYPING NATURALLY",
                 bg="#0a2032", fg=self.mint,
                 font=("Consolas", 8, "bold")).pack(anchor="w")
        tk.Label(teach_hint,
                 text='Example: Jab main study mode bolun to Notepad kholo  •  Then type: haan',
                 bg="#0a2032", fg=self.muted, justify="left", wraplength=410,
                 font=("Segoe UI", 8)).pack(anchor="w", pady=(3, 0))

        chat_wrap = tk.Frame(right, bg=self.panel, padx=10, pady=10)
        chat_wrap.pack(side="top", fill="both", expand=True)
        self.chat = tk.Text(chat_wrap, bg="#040d19", fg=self.white,
                            insertbackground=self.cyan, font=("Segoe UI", 10),
                            wrap="word", relief="flat", padx=13, pady=13,
                            spacing1=4, spacing3=8, selectbackground="#174c67",
                            state="disabled")
        chat_scroll = tk.Scrollbar(chat_wrap, command=self.chat.yview,
                                   bg=self.panel2, troughcolor="#040d19")
        self.chat.configure(yscrollcommand=chat_scroll.set)
        self.chat.pack(side="left", fill="both", expand=True)
        chat_scroll.pack(side="right", fill="y")
        self.chat.tag_config("name", foreground=self.cyan,
                             font=("Consolas", 9, "bold"))
        self.chat.tag_config("user", foreground=self.mint,
                             font=("Consolas", 9, "bold"))
        self.chat.tag_config("body", foreground=self.white,
                             font=("Segoe UI", 10))

        # Left HUD display
        left = tk.Frame(body, bg=self.panel,
                        highlightthickness=1, highlightbackground=self.line)
        left.pack(side="left", fill="both", expand=True)
        left_head = tk.Frame(left, bg=self.panel2, height=48)
        left_head.pack(side="top", fill="x")
        left_head.pack_propagate(False)
        tk.Label(left_head, text="◈  S.A.R.A. NEURAL CONTROL SYSTEM",
                 bg=self.panel2, fg=self.cyan,
                 font=("Segoe UI", 9, "bold")).pack(side="left", padx=15)
        self.dashboard_view_button = tk.Button(
            left_head, text="SHOW AGENT OFFICE", command=lambda: self._show_dashboard_view("office"),
            bg="#10364c", fg=self.cyan, activebackground="#15516c",
            activeforeground="white", relief="flat", bd=0, padx=10, pady=6,
            font=("Consolas", 8, "bold"), cursor="hand2")
        self.dashboard_view_button.pack(side="right", padx=12)
        tk.Label(left_head, text="HUD / AGENT WORKSPACE",
                 bg=self.panel2, fg=self.muted,
                 font=("Consolas", 8, "bold")).pack(side="right", padx=12)

        lower = tk.Frame(left, bg=self.panel, padx=13, pady=10)
        lower.pack(side="bottom", fill="x")
        tk.Label(lower, text="SYSTEM MODULES", bg=self.panel, fg=self.muted,
                 font=("Consolas", 8, "bold")).pack(anchor="w", pady=(0, 7))
        modules = tk.Frame(lower, bg=self.panel)
        modules.pack(fill="x", pady=(0, 10))
        module_data = [
            ("01  LOCAL BRAIN", "QWEN / OLLAMA", self.cyan),
            ("02  VOICE ENGINE", "MIC + SPEECH", self.mint),
            ("03  COMMAND MEMORY", "SAVED LOCALLY", "#a4c3ff"),
        ]
        for name, value, accent in module_data:
            card = tk.Frame(modules, bg="#07182a", highlightthickness=1,
                            highlightbackground="#153b52", padx=10, pady=8)
            card.pack(side="left", fill="x", expand=True, padx=(0, 7))
            tk.Label(card, text=name, bg="#07182a", fg=accent,
                     font=("Consolas", 8, "bold")).pack(anchor="w")
            tk.Label(card, text=value, bg="#07182a", fg=self.muted,
                     font=("Consolas", 8)).pack(anchor="w", pady=(4, 0))

        tk.Label(lower, text="QUICK LAUNCH", bg=self.panel, fg=self.muted,
                 font=("Consolas", 8, "bold")).pack(anchor="w", pady=(0, 7))
        quick_row = tk.Frame(lower, bg=self.panel)
        quick_row.pack(fill="x")
        for label, command in [("NOTEPAD", "open notepad"), ("CALCULATOR", "open calculator"),
                               ("YOUTUBE", "open youtube"), ("EXPLORER", "open file explorer")]:
            self._action_button(quick_row, label,
                lambda c=command: self.run_quick(c)).pack(
                    side="left", fill="x", expand=True, padx=(0, 7))

        # Dashboard workspace: keep the original animated HUD and add the supplied
        # office-style agent workspace as a switchable visual view.
        self.visual_host = tk.Frame(left, bg=self.panel)
        self.visual_host.pack(side="top", fill="both", expand=True, padx=10, pady=10)

        self.reactor = tk.Canvas(self.visual_host, bg="#050f1d", height=430,
                                 highlightthickness=0)
        self.reactor.pack(fill="both", expand=True)
        self._pulse = 0
        self._draw_reactor()

        self.agent_office_frame = tk.Frame(self.visual_host, bg="#050f1d",
                                           highlightthickness=1,
                                           highlightbackground=self.line)
        office_title = tk.Label(self.agent_office_frame,
            text="MUNDER DIFFLIN  /  AGENT OFFICE WORKSPACE",
            bg="#07182a", fg=self.cyan, font=("Consolas", 10, "bold"), pady=9)
        office_title.pack(fill="x")
        office_image_path = Path(__file__).with_name("assets") / "agent_office_dashboard.png"
        try:
            self.agent_office_image = tk.PhotoImage(file=str(office_image_path))
            image_holder = tk.Label(self.agent_office_frame, image=self.agent_office_image,
                                    bg="#050f1d", bd=0)
            image_holder.pack(expand=True, padx=8, pady=8)
        except tk.TclError as exc:
            self.agent_office_image = None
            tk.Label(self.agent_office_frame,
                text="Agent office visual could not be loaded. Check assets/agent_office_dashboard.png",
                bg="#050f1d", fg="#ff9eaa", font=("Segoe UI", 10),
                wraplength=600).pack(expand=True, padx=20, pady=20)
        tk.Label(self.agent_office_frame,
            text="VISUAL WORKSPACE PREVIEW  •  LIVE AGENT STATUS CONNECTS AFTER ORCHESTRATOR SETUP",
            bg="#07182a", fg=self.muted, font=("Consolas", 8, "bold"), pady=8).pack(fill="x")
        self._dashboard_view = "hud"
        self.root.after(300, self._refresh_dashboard_clock)
        self.root.after(900, self.check_ollama_status)
        self.root.after(100, lambda: self.entry.focus_set())

    def _show_dashboard_view(self, view):
        """Switch between SARA's animated HUD and the agent-office visual."""
        if view == "office":
            self.reactor.pack_forget()
            self.agent_office_frame.pack(fill="both", expand=True)
            self.dashboard_view_button.configure(
                text="SHOW NEURAL HUD", command=lambda: self._show_dashboard_view("hud"))
            self._dashboard_view = "office"
        else:
            self.agent_office_frame.pack_forget()
            self.reactor.pack(fill="both", expand=True)
            self.dashboard_view_button.configure(
                text="SHOW AGENT OFFICE", command=lambda: self._show_dashboard_view("office"))
            self._dashboard_view = "hud"

    def _ollama_probe(self):
        """Return (online, model_available, details) for the configured local Ollama."""
        host = os.getenv("OLLAMA_HOST", "http://localhost:11434").strip().rstrip("/")
        model = os.getenv("OLLAMA_MODEL", "qwen2.5:1.5b").strip()
        request = urllib.request.Request(host + "/api/tags", method="GET")
        with urllib.request.urlopen(request, timeout=3) as response:
            data = json.loads(response.read().decode("utf-8"))
        names = [str(item.get("name", "")) for item in data.get("models", [])]
        available = any(name == model or name.startswith(model + "-") for name in names)
        return True, available, ", ".join(names) if names else "No models installed"

    def check_ollama_status(self):
        """Check the Ollama service in the background and update the HUD indicator."""
        def worker():
            model = os.getenv("OLLAMA_MODEL", "qwen2.5:1.5b").strip()
            try:
                online, model_ok, details = self._ollama_probe()
                if model_ok:
                    label, color = "LOCAL AI • READY", self.mint
                    note = "Local Ollama is online and the configured model is available."
                else:
                    label, color = "AI SERVER ONLINE • MODEL MISSING", "#ffc66d"
                    note = (f"Ollama server chal raha hai, lekin {model} model nahi mila. "
                            f"Command Prompt mein: ollama pull {model}")
            except Exception as exc:
                label, color = "LOCAL AI • OFFLINE", "#ff8e9b"
                note = ("Ollama server se connection nahi ho raha. Header mein START / CHECK AI "
                        "dabao. Agar Ollama installed nahi hai to pehle Ollama install karo. "
                        f"Details: {exc}")
            def update():
                if self._closing:
                    return
                self.ai_status_var.set(label)
                self.ai_status_label.configure(fg=color)
            try:
                self.root.after(0, update)
            except tk.TclError:
                pass
        threading.Thread(target=worker, daemon=True).start()

    def start_ollama(self):
        """Start the local Ollama server if it is not already running."""
        try:
            self._ollama_probe()
            self.add_message("SARA", "Local Ollama server pehle se online hai. Main model status refresh kar rahi hoon.")
            self.check_ollama_status()
            return
        except Exception:
            pass
        executable = shutil.which("ollama")
        if not executable:
            local_app_data = os.getenv("LOCALAPPDATA", "")
            candidates = [
                Path(local_app_data) / "Programs" / "Ollama" / "ollama.exe" if local_app_data else None,
                Path(os.getenv("ProgramFiles", "C:/Program Files")) / "Ollama" / "ollama.exe",
            ]
            for candidate in candidates:
                if candidate and candidate.is_file():
                    executable = str(candidate)
                    break
        if not executable:
            self.add_message("SARA", "Ollama command nahi mili. Pehle Ollama Windows app install/open karo, phir START / CHECK AI dabao. Official installer: https://ollama.com/download/windows")
            self.ai_status_var.set("OLLAMA APP NOT FOUND")
            self.ai_status_label.configure(fg="#ff8e9b")
            return
        try:
            flags = getattr(subprocess, "CREATE_NO_WINDOW", 0)
            subprocess.Popen([executable, "serve"], stdout=subprocess.DEVNULL,
                             stderr=subprocess.DEVNULL, creationflags=flags)
            self.status.set("STARTING LOCAL AI • PLEASE WAIT")
            self.add_message("SARA", "Ollama server start karne ki request bhej di hai. Main connection check karungi.")
            self.root.after(2200, self.check_ollama_status)
        except Exception as exc:
            self.add_message("SARA", "Ollama start nahi ho saka: " + str(exc))
            self.ai_status_var.set("AI START FAILED")
            self.ai_status_label.configure(fg="#ff8e9b")

    def _refresh_dashboard_clock(self):
        """Refresh the header clock without requiring extra packages."""
        try:
            if hasattr(self, "clock_label") and self.clock_label.winfo_exists():
                self.clock_label.configure(text=datetime.datetime.now().strftime("%I:%M:%S %p"))
                self.root.after(1000, self._refresh_dashboard_clock)
        except tk.TclError:
            pass

    def _side_button(self, parent, text, command, active=False, compact=False):
        bg = "#10324a" if active else "#081629"
        fg = self.cyan if active else "#a9c0d2"
        btn = tk.Button(parent, text=text, command=command, anchor="w",
                        bg=bg, fg=fg, activebackground="#123d59",
                        activeforeground=self.cyan, relief="flat", bd=0,
                        padx=17, pady=8 if compact else 11,
                        font=("Segoe UI", 9, "bold" if active else "normal"),
                        cursor="hand2")
        btn.pack(fill="x", padx=10, pady=2)
        return btn

    def _action_button(self, parent, text, command, primary=False):
        return tk.Button(parent, text=text, command=command,
                         bg="#087fa8" if primary else "#12334b",
                         fg="#ffffff" if primary else self.cyan,
                         activebackground="#0b9bc9", activeforeground="white",
                         relief="flat", bd=0, padx=15, pady=10,
                         font=("Segoe UI", 9, "bold"), cursor="hand2")

    def _clear_placeholder(self, event):
        # The message box is intentionally blank and focus-ready.
        return

    def run_quick(self, command):
        self.entry.delete(0, "end")
        self.entry.insert(0, command)
        self.send()

    def _draw_reactor(self):
        """Animate a cyan technical HUD with a scanning neural core."""
        c = self.reactor
        c.delete("all")
        try:
            width = max(c.winfo_width(), 520)
            height = max(c.winfo_height(), 330)
        except tk.TclError:
            width, height = 520, 360

        # Blueprint grid
        for x in range(20, width, 34):
            c.create_line(x, 0, x, height, fill="#0a2033", width=1)
        for y in range(18, height, 30):
            c.create_line(0, y, width, y, fill="#0a2033", width=1)

        # Frame corners and telemetry panel dividers
        corner = 22
        for x1, y1, dx, dy in [(12, 12, 1, 1), (width-12, 12, -1, 1),
                               (12, height-12, 1, -1), (width-12, height-12, -1, -1)]:
            c.create_line(x1, y1, x1 + dx*corner, y1, fill="#2b9fbe", width=2)
            c.create_line(x1, y1, x1, y1 + dy*corner, fill="#2b9fbe", width=2)

        cx, cy = int(width * 0.53), int(height * 0.48)
        radius = max(94, min(156, int(min(width * 0.25, height * 0.40))))
        pulse = self._pulse

        # Side information panels
        left_x = 34
        c.create_text(left_x, 42, text="PROCESSOR STATUS", anchor="w",
                      fill="#58ddff", font=("Consolas", 9, "bold"))
        c.create_text(left_x, 64, text="NEURAL CORE / ACTIVE", anchor="w",
                      fill="#81a9c4", font=("Consolas", 8))
        c.create_line(left_x, 76, left_x+145, 76, fill="#174761")
        c.create_text(left_x, 100, text="MEMORY", anchor="w",
                      fill="#58ddff", font=("Consolas", 8, "bold"))
        c.create_text(left_x, 119, text="LOCAL COMMAND STORE", anchor="w",
                      fill="#81a9c4", font=("Consolas", 7))
        c.create_text(left_x, 150, text="VOICE CHANNEL", anchor="w",
                      fill="#58ddff", font=("Consolas", 8, "bold"))
        c.create_text(left_x, 169, text="MIC / SPEECH INPUT", anchor="w",
                      fill="#81a9c4", font=("Consolas", 7))

        # Main concentric scanning rings
        for r, color, thickness in [
            (radius + 30, "#123b53", 1),
            (radius + 14, "#17617c", 1),
            (radius, "#1a7896", 2),
            (radius - 20, "#14506c", 1),
            (radius - 48, "#1c7896", 1),
            (radius - 66, "#226a82", 1),
        ]:
            c.create_oval(cx-r, cy-r, cx+r, cy+r, outline=color, width=thickness)
        c.create_oval(cx-19, cy-19, cx+19, cy+19,
                      outline="#4cdefe", width=2)
        c.create_oval(cx-7, cy-7, cx+7, cy+7,
                      fill="#8af2ff", outline="")

        # Rotating segmented radar arcs
        c.create_arc(cx-radius-14, cy-radius-14, cx+radius+14, cy+radius+14,
                     start=(pulse * 3) % 360, extent=76, style="arc",
                     outline="#4cdfff", width=3)
        c.create_arc(cx-radius-14, cy-radius-14, cx+radius+14, cy+radius+14,
                     start=(180 + pulse * 2) % 360, extent=48, style="arc",
                     outline="#55efca", width=3)
        c.create_arc(cx-radius+18, cy-radius+18, cx+radius-18, cy+radius-18,
                     start=(-pulse * 4) % 360, extent=105, style="arc",
                     outline="#257d9a", width=2)

        # Rotating nodes and connecting vectors
        node_points = []
        for index in range(8):
            angle = math.radians(index * 45 + pulse * 2)
            rr = radius + 5 if index % 2 == 0 else radius - 8
            nx = cx + math.cos(angle) * rr
            ny = cy + math.sin(angle) * rr
            node_points.append((nx, ny))
        for index, point in enumerate(node_points):
            nx, ny = point
            nxt = node_points[(index + 2) % len(node_points)]
            c.create_line(nx, ny, nxt[0], nxt[1], fill="#123d55", width=1)
            c.create_line(cx, cy, nx, ny, fill="#164b65", width=1)
            node_color = "#63f2cf" if index % 2 else "#54dcff"
            c.create_oval(nx-4, ny-4, nx+4, ny+4,
                          fill=node_color, outline="#b4f7ff", width=1)

        # Radar sweep line
        sweep_angle = math.radians((pulse * 5) % 360)
        sx = cx + math.cos(sweep_angle) * (radius + 20)
        sy = cy + math.sin(sweep_angle) * (radius + 20)
        c.create_line(cx, cy, sx, sy, fill="#3aaecb", width=1, dash=(5, 4))

        # Core title and data readouts
        c.create_text(cx, cy-36, text="S.A.R.A.", fill="#e8faff",
                      font=("Segoe UI", 17, "bold"))
        c.create_text(cx, cy-10, text="NEURAL CORE", fill="#55ddff",
                      font=("Consolas", 8, "bold"))
        c.create_text(cx, cy+34, text="SYSTEM READY", fill="#63f2cf",
                      font=("Consolas", 8, "bold"))

        # Right-side pulse bars
        bar_x = width - 120
        c.create_text(bar_x, 42, text="SIGNAL ANALYSIS", anchor="w",
                      fill="#58ddff", font=("Consolas", 9, "bold"))
        c.create_text(bar_x, 64, text="AUDIO / DATA", anchor="w",
                      fill="#81a9c4", font=("Consolas", 8))
        for i in range(16):
            h = 5 + ((i * 7 + pulse * 3) % 22)
            x = bar_x + (i % 8) * 10
            y = 105 + (i // 8) * 17
            c.create_line(x, y-h/2, x, y+h/2,
                          fill="#4bd9f6" if i % 3 else "#61edc9", width=3)
        c.create_line(bar_x, 145, width-28, 145, fill="#174761")
        c.create_text(bar_x, 169, text="LINK", anchor="w",
                      fill="#58ddff", font=("Consolas", 8, "bold"))
        c.create_text(bar_x, 188, text="LOCAL / SECURE", anchor="w",
                      fill="#81a9c4", font=("Consolas", 7))

        # Lower technical waveform and status strip
        wave_y = height - 56
        c.create_line(30, wave_y, width-30, wave_y, fill="#153d54")
        for i in range(76):
            x = 34 + i * max(3, (width-72)//76)
            h = 3 + abs(((i * 5 + pulse * 2) % 23) - 11)
            c.create_line(x, wave_y-h, x, wave_y+h,
                          fill="#37bddd" if i % 4 else "#5cebc8", width=2)
        c.create_text(width//2, height-20,
                      text="S.A.R.A.   //   SYSTEM MONITOR   //   COMMAND INTERFACE ACTIVE",
                      fill="#5f91aa", font=("Consolas", 8, "bold"))

        self._pulse += 1
        self.root.after(100, self._draw_reactor)

    def add_message(self, who, message):
        self.chat.configure(state="normal")
        tag = "user" if who == "YOU" else "name"
        self.chat.insert("end", who + "\n", tag)
        self.chat.insert("end", message + "\n\n", "body")
        self.chat.see("end")
        self.chat.configure(state="disabled")

    def send(self):
        text = self.entry.get().strip()
        if not text:
            return
        if self.request_in_progress:
            self.status.set("PLEASE WAIT • PROCESSING PREVIOUS REQUEST")
            return
        self.request_in_progress = True
        self.entry.delete(0, "end")
        self.add_message("YOU", text)
        self.processing_done.clear()
        threading.Thread(target=self._handle_and_reply, args=(text,), daemon=True).start()

    
    def _load_learned_commands(self):
        try:
            data = json.loads(self.learned_commands_path.read_text(encoding="utf-8"))
            return data if isinstance(data, list) else []
        except (OSError, json.JSONDecodeError):
            return []

    def _save_learned_commands(self, commands):
        self.learned_commands_path.write_text(
            json.dumps(commands, ensure_ascii=False, indent=2), encoding="utf-8"
        )

    def _parse_teach_request(self, text):
        # Natural chat teaching: no special "teach command:" prefix required.
        patterns = [
            r"^teach command\s*:\s*when i say [\"']?(.+?)[\"']?\s*,?\s*(?:do|then)\s+(.+)$",
            r"^when i say [\"']?(.+?)[\"']?\s*,\s*(open .+|notepad kholo|calculator kholo|paint kholo|file explorer kholo|youtube kholo|google kholo|gmail kholo|github kholo)$",
            r"^sara,?\s+learn this command\s*:\s*when i say [\"']?(.+?)[\"']?\s*,?\s*(?:do|then)\s+(.+)$",
            r"^when i say [\"']?(.+?)[\"']?\s*,?\s*(?:you\s+)?(?:should\s+)?(?:do|then)\s+(.+)$",
            r"^when i say [\"']?(.+?)[\"']?\s+(?:you should|you have to)\s+(.+)$",
            r"^jab main [\"']?(.+?)[\"']?\s+(?:kahun|bolun|boloon|bolo)\s*(?:to|tu|par)?\s+(.+)$",
            r"^jab bhi main [\"']?(.+?)[\"']?\s+(?:kahun|bolun|boloon|bolo)\s*(?:to|tu|par)?\s+(.+)$",
            r"^[\"']?(.+?)[\"']?\s+ka matlab\s+(.+)$",
            r"^remember this command\s*:\s*[\"']?(.+?)[\"']?\s*=\s*(.+)$",
            r"^[\"']?(.+?)[\"']?\s*=>\s*(.+)$",
            r"^[\"']?(.+?)[\"']?\s*=\s*(.+)$",
        ]
        cleaned = text.strip()
        for pattern in patterns:
            match = re.match(pattern, cleaned, flags=re.IGNORECASE)
            if match:
                trigger, action = match.group(1).strip(), match.group(2).strip()
                trigger = trigger.strip(" .,!?'\"")
                action = action.strip(" .,!?\"'")
                if trigger and action and len(trigger) <= 80 and len(action) <= 100:
                    return trigger, action
        return None

    @staticmethod
    def _safe_learned_action(action):
        normalized = re.sub(r"\s+", " ", action.lower().strip())
        allowed = {
            "open notepad", "notepad kholo", "notepad open karo",
            "open calculator", "open calc", "open paint",
            "open file explorer", "open explorer", "open youtube",
            "open google", "open gmail", "open github",
        }
        return normalized in allowed

    def _handle_and_reply(self, text):
        # Database storage is best-effort: a SQL Server outage must not kill chat.
        try:
            database.save_conversation("user", text)
        except Exception:
            pass

        q = text.lower().strip()

        if q in {"confirm teach", "confirm", "haan", "han", "jee", "yes", "yes save", "save it", "ok save", "haan save karo", "han save karo"} and self.pending_learned_command:
            trigger, action = self.pending_learned_command
            commands = self._load_learned_commands()
            commands = [item for item in commands if item.get("trigger", "").lower() != trigger.lower()]
            commands.append({"trigger": trigger, "action": action})
            try:
                self._save_learned_commands(commands)
                reply = f"Done! Maine '{trigger}' command seekh li hai. Ab yeh phrase kahoge to '{action}' run karungi."
                self.pending_learned_command = None
            except OSError as exc:
                reply = "Command save nahi ho saki: " + str(exc)
        elif q in {"cancel teach", "cancel", "nahi", "no"} and self.pending_learned_command:
            self.pending_learned_command = None
            reply = "Theek hai, command save nahi ki."
        else:
            teach_request = self._parse_teach_request(text)
            if teach_request:
                trigger, action = teach_request
                if self._safe_learned_action(action):
                    self.pending_learned_command = (trigger, action)
                    reply = (f"Main yeh command seekh sakti hoon: jab tum '{trigger}' kahoongi to '{action}' karungi. "
                             "Save karne ke liye 'confirm teach' likho, warna 'cancel teach'.")
                else:
                    reply = ("Abhi main sirf safe built-in actions seekh sakti hoon: open Notepad, Calculator, "
                             "Paint, File Explorer, YouTube, Google, Gmail ya GitHub. Pehle in mein se action do.")
            else:
                learned_reply = None
                for item in self._load_learned_commands():
                    trigger = str(item.get("trigger", "")).strip().lower()
                    if trigger and q == trigger:
                        action = str(item.get("action", ""))
                        if self._safe_learned_action(action):
                            learned_reply = self.handle_command(action)
                            if learned_reply is None:
                                learned_reply = "Mujhe is saved command ka action samajh nahi aaya."
                        else:
                            learned_reply = "Yeh saved action safety check pass nahi kar saka, is liye run nahi kiya."
                        break
                if learned_reply is not None:
                    reply = learned_reply
                else:
                    reply = None

        memory_triggers = [
            "remember that ", "remember this ", "yaad rakhna ",
            "yaad rakh lo ", "is baat ko yaad rakhna "
        ]
        memory_text = None
        for trigger in memory_triggers:
            if q.startswith(trigger):
                memory_text = text[len(trigger):].strip()
                break

        if reply is not None:
            pass
        elif memory_text:
            try:
                database.save_memory("Personal", memory_text)
                reply = "Certainly, Sir. I will remember that: " + memory_text
            except Exception as exc:
                reply = ("Sir, I understood what you want me to remember, but I could not "
                         "save it to the memory database. Please check SQL Server. Details: "
                         + str(exc))
        elif any(phrase in q for phrase in [
            "what do you remember", "mere bare mein kya yaad",
            "mere baare mein kya yaad", "meri memories", "yaad hai tumhein"
        ]):
            try:
                memories = database.get_memories(20)
                if memories:
                    reply = "Here is what I remember, Sir:\n" + "\n".join(
                        f"- [{item[0]}] {item[1]}" for item in memories
                    )
                else:
                    reply = "I don't have any saved memories yet, Sir."
            except Exception as exc:
                reply = "Sir, I cannot access saved memories right now. Please check SQL Server. Details: " + str(exc)
        else:
            try:
                team_task = None
                team_prefixes = ("team:", "agents:", "team mode:", "sara team:")
                for prefix in team_prefixes:
                    if q.startswith(prefix):
                        team_task = text[len(prefix):].strip()
                        break
                if team_task is None and q in {"use your team", "use agents", "team mode", "agent team"}:
                    team_task = "Explain your agent team and ask me what task to assign."
                if team_task is not None and MultiAgentTeam is not None:
                    reply = MultiAgentTeam().run(team_task)
                else:
                    reply = self.handle_command(text)
                    if reply is None:
                        reply = self.ask_ai(text)
            except Exception as exc:
                reply = "I hit an unexpected error while processing that request: " + str(exc)

        try:
            database.save_conversation("assistant", reply)
        except Exception:
            pass

        def finish_reply():
            try:
                if not self._closing:
                    self.add_message("SARA", reply)
                    self.status.set("SYSTEM ONLINE • READY")
                    self._queue_speech(reply)
            finally:
                self.request_in_progress = False
                self.processing_done.set()

        try:
            self.root.after(0, finish_reply)
        except tk.TclError:
            self.request_in_progress = False
            self.processing_done.set()


    def _web_search(self, query, max_results=4):
        """Fetch short public search snippets. Internet access is required."""
        url = "https://html.duckduckgo.com/html/?q=" + quote_plus(query)
        request = urllib.request.Request(
            url, headers={"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) SARA/5.0"}
        )
        with urllib.request.urlopen(request, timeout=12) as response:
            html_text = response.read().decode("utf-8", errors="replace")
        parser = SearchResultParser()
        parser.feed(html_text)
        results = parser.results[:max_results]
        if not results:
            return "Search page se results read nahi ho sake. Main browser mein search khol rahi hoon."
        lines = [f"Online search results for: {query}"]
        for i, result in enumerate(results, 1):
            lines.append(f"{i}. {result.get('title', '').strip()}")
            snippet = result.get("snippet", "").strip()
            if snippet:
                lines.append(f"   {snippet}")
            link = result.get("url", "").strip()
            if link:
                lines.append(f"   {link}")
        return "\\n".join(lines)

    def handle_command(self, text):
        q = text.lower().strip()
        q = re.sub(r"^(?:hey\s+)?SARA[\s,]+", "", q, flags=re.IGNORECASE).strip()

        # Internet search/news is handled before the local model so it can use fresh results.
        web_prefixes = [
            "search the web for ", "search online for ", "web search ",
            "internet par search ", "online search ", "google search "
        ]
        search_query = None
        for prefix in web_prefixes:
            if q.startswith(prefix):
                search_query = text[len(prefix):].strip()
                break
        if search_query:
            try:
                return self._web_search(search_query)
            except Exception as exc:
                webbrowser.open("https://www.google.com/search?q=" + quote_plus(search_query))
                return "Internet search fetch nahi ho saka, browser mein search khol di hai. Error: " + str(exc)

        news_phrases = [
            "latest news", "today's news", "news today", "aaj ki news",
            "aj ki news", "latest pakistan news", "latest world news",
            "tell me today's news", "what happened today", "aaj kya hua"
        ]
        if any(phrase in q for phrase in news_phrases):
            topic = "latest news today"
            if "pakistan" in q or "aaj" in q or "aj " in q or "kya hua" in q:
                topic = "Pakistan latest news today"
            if "world" in q:
                topic = "world latest news today"
            try:
                return self._web_search(topic)
            except Exception as exc:
                webbrowser.open("https://www.google.com/search?q=" + quote_plus(topic))
                return "News fetch nahi ho saka; browser search khol di hai. " + str(exc)

        # Roman Urdu and casual command aliases.
        aliases = {
            "calculator kholo": "open calculator", "calc kholo": "open calculator",
            "paint kholo": "open paint", "explorer kholo": "open file explorer",
            "files kholo": "open file explorer", "youtube kholo": "open youtube",
            "google kholo": "open google", "gmail kholo": "open gmail",
            "notepad kholo": "open notepad", "notepad khol do": "open notepad",
            "calculator khol do": "open calculator", "paint khol do": "open paint",
            "youtube khol do": "open youtube", "google khol do": "open google",
            "browser kholo": "open google", "browser khol do": "open google",
        }
        q = aliases.get(q, q)

        # Understand combined requests such as: "open YouTube and play a song".
        # YouTube search opens the matching results; the user chooses playback.
        combined_youtube = re.match(
            r"^(?:please\s+)?(?:open\s+)?youtube\s+(?:and\s+)?(?:play|search(?:\s+for)?)\s+(.+)$",
            q, flags=re.IGNORECASE
        )
        if combined_youtube:
            song = combined_youtube.group(1).strip(" .,!?'\"")
            if song in {"a song", "some song", "any song", "song", "music", "some music", "a music"}:
                song = "popular songs"
            webbrowser.open("https://www.youtube.com/results?search_query=" + quote_plus(song))
            return "I found " + song + " on YouTube. Choose a result and it will start playing."

        # YouTube music search. YouTube requires the user to choose/play a result;
        # this avoids pretending that a song has started automatically.
        play_patterns = [
            r"^(?:please\s+)?play\s+(?:the\s+)?(?:song\s+)?(.+?)(?:\s+on\s+youtube)?$",
            r"^(?:youtube\s+)?(?:par|per\s+)?play\s+(?:the\s+)?(?:song\s+)?(.+)$",
            r"^youtube\s+(?:open\s+and\s+)?play\s+(.+)$",
        ]
        if any(word in q for word in ["play ", "youtube par play", "youtube per play"]):
            song = ""
            for pattern in play_patterns:
                match = re.match(pattern, q, flags=re.IGNORECASE)
                if match:
                    song = match.group(1).strip(" .,!?'\"")
                    break
            if song in {"a song", "some song", "any song", "music", "song", "some music"}:
                song = "popular songs"
            if song:
                webbrowser.open("https://www.youtube.com/results?search_query=" + quote_plus(song))
                return "I found " + song + " on YouTube. Choose a result and it will start playing."

        # Open Notepad and place requested text in a new text file.
        # This is more reliable than simulated keystrokes and supports Unicode.
        write_patterns = [
            r"^(?:please\s+)?(?:write|type)\s+(.+?)\s+(?:in|into)\s+notepad$",
            r"^(?:please\s+)?open\s+notepad\s+and\s+(?:write|type)\s+(.+)$",
            r"^notepad\s+(?:mein|me)\s+(?:likho|likh do|likhna)\s+(.+)$",
            r"^(?:notepad\s+)?(?:mein|me)\s+(?:likho|likh do)\s+(.+)$",
            r"^write\s+(.+?)\s+on\s+notepad$",
        ]
        content = ""
        for pattern in write_patterns:
            match = re.match(pattern, text.strip(), flags=re.IGNORECASE)
            if match:
                content = match.group(1).strip()
                break
        if content:
            try:
                with tempfile.NamedTemporaryFile(
                    mode="w", encoding="utf-8", suffix=".txt",
                    prefix="SARA_Note_", delete=False
                ) as note:
                    note.write(content)
                    note_path = note.name
                subprocess.Popen(["notepad.exe", note_path])
                return "Certainly, Sir. I have opened Notepad with your text."
            except Exception as e:
                return "I could not write in Notepad: " + str(e)

        if any(x in q for x in ["hello", "hi sara", "hey sara", "salam"]):
            return "Hello! I am online and ready."
        if "time" in q:
            return "The time is " + datetime.datetime.now().strftime("%I:%M %p") + "."
        if "date" in q or "today" in q:
            return "Today is " + datetime.datetime.now().strftime("%A, %d %B %Y") + "."

        if q in {"open notepad", "notepad kholo", "notepad open karo"}:
            try:
                subprocess.Popen(["notepad.exe"])
                return "Certainly, Sir. Opening Notepad."
            except Exception as e:
                return "I could not open Notepad: " + str(e)

        if "open" in q or q.startswith("kholo ") or q.endswith(" open karo"):
            target = q.replace("open", "", 1).strip() if "open" in q else q.replace("kholo", "").replace("open karo", "").strip()
            apps = {
                "notepad": ["notepad.exe"],
                "calculator": ["calc.exe"],
                "calc": ["calc.exe"],
                "paint": ["mspaint.exe"],
                "command prompt": ["cmd.exe"],
                "cmd": ["cmd.exe"],
                "file explorer": ["explorer.exe"],
                "explorer": ["explorer.exe"],
            }
            if target in apps:
                try:
                    subprocess.Popen(apps[target])
                    return "Opening " + target + "."
                except Exception as e:
                    return "I could not open " + target + ": " + str(e)
            sites = {
                "youtube": "https://www.youtube.com",
                "google": "https://www.google.com",
                "gmail": "https://mail.google.com",
                "github": "https://github.com",
            }
            if target in sites:
                webbrowser.open(sites[target])
                return "Opening " + target + " in your browser."
            if target.startswith("http://") or target.startswith("https://"):
                webbrowser.open(target)
                return "Opening the website."
            if "." in target and " " not in target:
                webbrowser.open("https://" + target)
                return "Opening " + target + " in your browser."
            return "I can open Notepad, Calculator, Paint, File Explorer, Command Prompt, YouTube, Google, Gmail and GitHub."
        if q.startswith("search ") or q.startswith("google "):
            query = text.split(" ", 1)[1].strip()
            if query:
                webbrowser.open("https://www.google.com/search?q=" + quote_plus(query))
                return "Searching the web for " + query + "."
        if "who are you" in q:
            return "I am SARA, your personal desktop assistant."
        if "help" in q or "what can you do" in q:
            return ("I can open apps and websites, search/play songs on YouTube, write text in Notepad, "
                    "tell the time/date, search the internet for fresh information, and chat using my local AI brain.")
        if "shutdown" in q or "restart" in q or "delete" in q:
            return "For safety, I will not perform shutdown, restart or delete actions in this version."
        return None

    def _build_ai_context(self, current_text):
        """Build a compact, relevant context from SQL memory and recent chat."""
        sections = []
        try:
            memories = database.get_memories(8)
            if memories:
                sections.append("SAVED USER MEMORIES:\n" + "\n".join(
                    f"- {row[1]}" for row in reversed(memories)
                ))
        except Exception:
            pass

        try:
            recent = list(database.get_recent_conversations(12))
            recent.reverse()
            # The current user message was stored just before ask_ai; avoid duplication.
            if recent and str(recent[-1][0]).lower() == "user" and recent[-1][1] == current_text:
                recent.pop()
            transcript = []
            for role, message in recent[-10:]:
                role = str(role).lower()
                if role in {"user", "assistant"} and message:
                    speaker = "User" if role == "user" else "SARA"
                    transcript.append(f"{speaker}: {message}")
            if transcript:
                sections.append("RECENT CONVERSATION (oldest to newest):\n" + "\n".join(transcript))
        except Exception:
            pass

        if not sections:
            return "No saved memories or previous conversation context is available."
        return "\n\n".join(sections)

    def ask_ai(self, text):
        provider = os.getenv("AI_PROVIDER", "ollama").strip().lower()
        context = self._build_ai_context(text)
        system_prompt = (
            "You are SARA, the user's personal desktop companion. Talk like a real, "
            "friendly person having a relaxed two-way conversation, not like a customer "
            "support bot or a formal report. Be warm, attentive, natural and emotionally "
            "aware. Usually answer in 1-3 short sentences, but explain more when asked. "
            "Do not start every reply with 'Certainly, Sir' or repeat the user's question. "
            "Use 'Sir' occasionally, not in every message. Reply in the same language "
            "and style the user uses. For Roman Urdu, use simple Roman Urdu in Latin "
            "letters. Ask one natural follow-up only when it genuinely helps. Remember "
            "the recent conversation and saved memories when relevant, but never invent "
            "personal facts. Do not pretend to have performed an action: desktop actions "
            "are handled by the command system.\n\n" + context
        )

        if provider == "ollama":
            host = os.getenv("OLLAMA_HOST", "http://localhost:11434").strip().rstrip("/")
            model = os.getenv("OLLAMA_MODEL", "qwen2.5:1.5b").strip()
            payload = {
                "model": model,
                "stream": False,
                "messages": [
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": text}
                ],
                "options": {
                    "temperature": 0.78,
                    "top_p": 0.90,
                    "repeat_penalty": 1.10,
                    "num_ctx": 4096,
                    "num_predict": 220
                }
            }
            try:
                request = urllib.request.Request(
                    host + "/api/chat", data=json.dumps(payload).encode("utf-8"),
                    headers={"Content-Type": "application/json"}, method="POST"
                )
                with urllib.request.urlopen(request, timeout=90) as response:
                    result = json.loads(response.read().decode("utf-8"))
                return result.get("message", {}).get("content", "").strip() or "I could not generate a response."
            except Exception as exc:
                detail = str(exc)
                if "WinError 10061" in detail or "actively refused" in detail.lower():
                    return ("Local AI abhi offline hai, Sir. Header mein START / CHECK AI button dabao "
                            "taake Ollama server start ho. Agar model missing ho to Command Prompt mein "
                            "ollama pull " + model + " chalao. Details: " + detail)
                return ("Local Ollama se connection nahi ho saka. Server aur model " + model +
                        " check karo. Details: " + detail)

        if provider == "openai":
            key = os.getenv("OPENAI_API_KEY", "").strip()
            if not key or OpenAI is None:
                return "OpenAI mode is selected, but OPENAI_API_KEY is missing. Set AI_PROVIDER=ollama to use local AI."
            try:
                client = OpenAI(api_key=key)
                response = client.responses.create(
                    model=os.getenv("OPENAI_MODEL", "gpt-4.1-mini"),
                    instructions=system_prompt,
                    input=text
                )
                return response.output_text.strip() or "I could not generate a response."
            except Exception as exc:
                return "The OpenAI service could not respond. Details: " + str(exc)

        return "Unknown AI_PROVIDER. Set AI_PROVIDER=ollama or AI_PROVIDER=openai in the .env file."

    def _recognizer(self):
        if sr is None:
            self.root.after(0, lambda: messagebox.showerror("Microphone unavailable", "SpeechRecognition is not installed. Run install.bat again."))
            return None
        recognizer = sr.Recognizer()
        # Adaptive thresholds help with laptop fan noise and different speaking volumes.
        recognizer.dynamic_energy_threshold = True
        recognizer.energy_threshold = 260
        recognizer.dynamic_energy_adjustment_damping = 0.12
        recognizer.dynamic_energy_ratio = 1.45
        recognizer.pause_threshold = 0.75
        recognizer.phrase_threshold = 0.25
        recognizer.non_speaking_duration = 0.45
        return recognizer

    def _recognize_audio(self, recognizer, audio):
        """Try Pakistani English first, then US English if the first pass misses speech."""
        languages = [self.stt_language]
        if self.stt_language.lower() != "en-us":
            languages.append("en-US")
        last_error = None
        for language in languages:
            try:
                return recognizer.recognize_google(audio, language=language)
            except sr.UnknownValueError as exc:
                last_error = exc
            except sr.RequestError:
                raise
        if last_error:
            raise last_error
        raise sr.UnknownValueError()

    def listen(self):
        """Manual voice capture; temporarily pauses hands-free microphone capture."""
        if self.request_in_progress:
            self.status.set("PLEASE WAIT • SARA IS PROCESSING")
            return
        recognizer = self._recognizer()
        if recognizer is None:
            return

        self.manual_voice_active.set()
        self.status.set("LISTENING • SPEAK NOW")

        def worker():
            try:
                with self.mic_lock:
                    with sr.Microphone(device_index=self.mic_device_index) as source:
                        recognizer.adjust_for_ambient_noise(source, duration=0.7)
                        audio = recognizer.listen(source, timeout=8, phrase_time_limit=18)
                heard = self._recognize_audio(recognizer, audio)
                self.processing_done.clear()
                self.root.after(0, lambda: self._submit_recognized(heard))
            except sr.WaitTimeoutError:
                self.root.after(0, lambda: self.add_message(
                    "SARA", "Sorry, Sir. I couldn't hear you. Please press VOICE and try again."
                ))
            except sr.UnknownValueError:
                self.root.after(0, lambda: self.add_message(
                    "SARA", "I heard you, Sir, but couldn't understand the words. Please speak a little more clearly."
                ))
            except sr.RequestError as exc:
                msg = f"Online speech recognition failed: {exc}. Please check your internet connection."
                self.root.after(0, lambda m=msg: self.add_message("SARA", m))
            except Exception as exc:
                msg = f"Microphone / speech error: {type(exc).__name__}: {exc}"
                self.root.after(0, lambda m=msg: self.add_message("SARA", m))
            finally:
                self.manual_voice_active.clear()
                try:
                    self.root.after(0, lambda: self.status.set(
                        "ALWAYS LISTENING • SAY HEY SARA" if self.wake_active else "SYSTEM ONLINE • READY"
                    ))
                except tk.TclError:
                    pass

        threading.Thread(target=worker, daemon=True).start()

    def _submit_recognized(self, heard):
        self.entry.delete(0, "end")
        self.entry.insert(0, heard)
        self.send()

    def _auto_start_wake_word(self):
        # Speak the startup greeting first, then enable the microphone.
        if not self.root.winfo_exists() or self.wake_active or self._closing:
            return
        queued = threading.Event()

        def queue_greeting():
            if not self._closing:
                hour = datetime.datetime.now().hour
                greeting = "Good morning" if hour < 12 else ("Good afternoon" if hour < 18 else "Good evening")
                self._queue_speech(f"{greeting}, Sir. SARA is online and ready. How can I help you?")
            queued.set()

        self.root.after(0, queue_greeting)

        def start_listener_after_greeting():
            queued.wait(timeout=5)
            if queued.is_set():
                # join() now waits for the greeting because it was queued first.
                self.speech_queue.join()
            if not self._closing:
                try:
                    self.root.after(0, lambda: self.toggle_wake_word(silent=True))
                except tk.TclError:
                    pass

        threading.Thread(target=start_listener_after_greeting, daemon=True).start()

    def toggle_wake_word(self, silent=False):
        if self.wake_active:
            self.wake_stop.set()
            self.wake_active = False
            self.wake_button.configure(text="◉  HANDS-FREE: OFF", bg="#12334b")
            self.status.set("WAKE WORD OFF • READY")
            if not silent:
                self.add_message("SARA", "Hands-free wake-word listening is now off.")
            return
        if sr is None:
            messagebox.showerror("Microphone unavailable", "SpeechRecognition is not installed. Run install.bat again.")
            return
        self.wake_stop.clear()
        self.wake_active = True
        self.wake_button.configure(text="◉  HANDS-FREE: ON", bg="#12634f")
        self.status.set("ALWAYS LISTENING • SAY HEY SARA")
        if not silent:
            self.add_message("SARA", "Hands-free mode is active. Say 'Hey SARA' followed by your command. Click Voice System to pause listening.")
        self.wake_thread = threading.Thread(target=self._wake_word_loop, daemon=True)
        self.wake_thread.start()

    def _wake_word_loop(self):
        recognizer = self._recognizer()
        if recognizer is None:
            return
        # Calibrate the selected laptop microphone once before hands-free listening.
        try:
            self.root.after(0, lambda: self.status.set("CALIBRATING MICROPHONE • PLEASE WAIT"))
            with self.mic_lock:
                with sr.Microphone(device_index=self.mic_device_index) as source:
                    recognizer.adjust_for_ambient_noise(source, duration=0.9)
        except Exception:
            pass
        self.root.after(0, lambda: self.status.set("ALWAYS LISTENING • SAY HEY SARA"))
        while not self.wake_stop.is_set():
            try:
                # Do not reopen the mic until the previous answer and its speech are finished.
                if self.manual_voice_active.is_set():
                    time.sleep(0.12)
                    continue
                if not self.processing_done.wait(timeout=0.2):
                    continue
                if self.manual_voice_active.is_set():
                    continue
                self.speech_queue.join()
                if self.wake_stop.is_set():
                    break
                with self.mic_lock:
                    if (self.wake_stop.is_set() or not self.processing_done.is_set()
                            or self.manual_voice_active.is_set()):
                        continue
                    with sr.Microphone(device_index=self.mic_device_index) as source:
                        audio = recognizer.listen(source, timeout=1.8, phrase_time_limit=15)
                phrase = self._recognize_audio(recognizer, audio).lower().strip()
                wake_match = re.search(r"\b(?:sara|sarah|saira)\b", phrase, flags=re.IGNORECASE)
                if not wake_match:
                    continue
                command = re.sub(r".*?\bsara\b", "", phrase, count=1).strip(" ,.!?")
                self.root.after(0, lambda p=phrase: self.add_message("YOU • WAKE WORD", p))
                if command:
                    self.processing_done.clear()
                    self.root.after(0, lambda c=command: self._submit_recognized(c))
                else:
                    self.root.after(0, lambda: self.status.set("SARA AWAKE • LISTENING FOR COMMAND"))
                    self._speak_and_wait("Yes, Sir? I am listening.")
                    if self.wake_stop.is_set():
                        continue
                    try:
                        with self.mic_lock:
                            with sr.Microphone(device_index=self.mic_device_index) as source:
                                audio = recognizer.listen(source, timeout=8, phrase_time_limit=15)
                        command = self._recognize_audio(recognizer, audio)
                        self.processing_done.clear()
                        self.root.after(0, lambda c=command: self._submit_recognized(c))
                    except sr.WaitTimeoutError:
                        self._speak_and_wait("Sorry, Sir. I couldn't hear you. Please say that again.")
                    except sr.UnknownValueError:
                        self._speak_and_wait("Sorry, Sir. I couldn't understand that. Please repeat.")
            except sr.WaitTimeoutError:
                continue
            except sr.UnknownValueError:
                continue
            except sr.RequestError:
                self.root.after(0, lambda: self.status.set("SPEECH SERVICE OFFLINE • RETRYING"))
                time.sleep(2)
            except Exception:
                if not self.wake_stop.is_set():
                    self.root.after(0, lambda: self.status.set("MICROPHONE ISSUE • CHECK DEVICE"))
                    time.sleep(1)
        try:
            self.root.after(0, lambda: self.status.set("SYSTEM ONLINE • READY"))
        except tk.TclError:
            pass

    def _wake_stopped_by_voice(self):
        self.wake_active = False
        self.wake_button.configure(text="◉  HANDS-FREE: OFF", bg="#12334b")
        self.add_message("SARA", "Wake-word listening has been turned off.")

    def show_voice_settings(self):
        win = tk.Toplevel(self.root)
        win.title("SARA Voice & Microphone Settings")
        win.geometry("560x330")
        win.configure(bg="#07111f")
        win.resizable(False, False)

        tk.Label(win, text="VOICE & MICROPHONE", bg="#07111f", fg="#42d9ff",
                 font=("Segoe UI", 15, "bold")).pack(anchor="w", padx=22, pady=(20, 8))
        tk.Label(win, text=f"Speech output: {self.voice_backend}  |  Voice: {self.voice_name}",
                 bg="#07111f", fg="#eaf7ff", font=("Segoe UI", 9)).pack(anchor="w", padx=22, pady=4)

        tk.Label(win, text=f"Active input index: {self.mic_device_index if self.mic_device_index is not None else 'Windows default'}",
                 bg="#07111f", fg="#7794ad", font=("Segoe UI", 9)).pack(anchor="w", padx=22, pady=(4, 0))

        tk.Label(win, text="Select microphone input:", bg="#07111f", fg="#a9c0d2",
                 font=("Segoe UI", 10, "bold")).pack(anchor="w", padx=22, pady=(18, 6))

        choices = ["System default"]
        names = []
        try:
            if sr is not None:
                names = sr.Microphone.list_microphone_names()
                choices += [f"{i}: {name}" for i, name in enumerate(names)]
        except Exception as exc:
            tk.Label(win, text=f"Could not list microphones: {type(exc).__name__}: {exc}",
                     bg="#07111f", fg="#ff9b9b", wraplength=510,
                     font=("Segoe UI", 9)).pack(anchor="w", padx=22, pady=4)

        current = "System default"
        if self.mic_device_index is not None and self.mic_device_index < len(names):
            current = f"{self.mic_device_index}: {names[self.mic_device_index]}"

        selected = tk.StringVar(value=current)
        combo = ttk.Combobox(win, textvariable=selected, values=choices,
                             state="readonly", width=65)
        combo.pack(anchor="w", padx=22, pady=4)

        def save_choice():
            value = selected.get()
            if value == "System default":
                self.mic_device_index = None
            else:
                try:
                    self.mic_device_index = int(value.split(":", 1)[0])
                except Exception:
                    self.mic_device_index = None
            self.status.set("MICROPHONE SELECTED • READY")
            messagebox.showinfo("SARA", "Microphone selected for this session. Click VOICE to test it.", parent=win)
            win.destroy()

        def refresh_list():
            nonlocal names
            try:
                names = sr.Microphone.list_microphone_names() if sr is not None else []
                new_values = ["System default"] + [f"{i}: {name}" for i, name in enumerate(names)]
                combo.configure(values=new_values)
                combo.current(0)
                selected.set("System default")
            except Exception as exc:
                messagebox.showerror("Microphone list error", f"{type(exc).__name__}: {exc}", parent=win)

        row = tk.Frame(win, bg="#07111f")
        row.pack(anchor="w", padx=22, pady=14)
        tk.Button(row, text="SAVE MICROPHONE", command=save_choice,
                  bg="#087fa8", fg="white", relief="flat", padx=14, pady=8).pack(side="left")
        tk.Button(row, text="REFRESH DEVICES", command=refresh_list,
                  bg="#12334b", fg="#42d9ff", relief="flat", padx=14, pady=8).pack(side="left", padx=10)

        tk.Label(win, text="Note: Voice recognition in this version requires internet (Google Speech Recognition).\n"
                           "AI chat uses local Ollama by default. Keep Ollama running with the configured model.",
                 bg="#07111f", fg="#7794ad", justify="left",
                 font=("Segoe UI", 9)).pack(anchor="w", padx=22, pady=(8, 0))

if __name__ == "__main__":
    root = tk.Tk()
    app = SARA(root)
    root.mainloop()
