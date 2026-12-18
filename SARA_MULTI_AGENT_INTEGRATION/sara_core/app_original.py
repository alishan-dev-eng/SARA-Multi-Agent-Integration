import os
import database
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

try:
    from dotenv import load_dotenv
    load_dotenv()
except Exception:
    pass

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

APP_TITLE = "J.A.R.V.I.S. — Personal Desktop Assistant"

class Jarvis:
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
        self.speech_done = threading.Event()
        self.speech_done.set()
        self.wake_stop = threading.Event()
        self.wake_thread = None
        self.wake_active = False
        self.mic_device_index = None  # None means use the Windows default input
        self.voice_backend = "Windows voice"
        self.voice_name = "system default"
        self._setup_voice()
        threading.Thread(target=self._speech_worker, daemon=True).start()
        self._build_ui()
        self.root.protocol("WM_DELETE_WINDOW", self.close_app)
        self.add_message("JARVIS", "Good evening, Sir. Hands-free mode will start automatically. Say Hey Jarvis, then give your command.")
        self.root.after(1400, self._auto_start_wake_word)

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
            self.speech_done.clear()
            try:
                if edge_tts is not None and pygame is not None:
                    self._speak_neural(text)
                elif pyttsx3 is not None:
                    if self.engine is None:
                        self.engine = pyttsx3.init()
                        self.engine.setProperty("rate", 178)
                        voices = self.engine.getProperty("voices")
                        for voice in voices:
                            if any(tag in (voice.name or "").lower() for tag in ("zira", "hazel", "susan", "female", "aria", "jenny")):
                                self.engine.setProperty("voice", voice.id)
                                self.voice_name = voice.name
                                break
                    self.engine.say(text)
                    self.engine.runAndWait()
            except Exception as exc:
                self.root.after(0, lambda e=str(exc): self.status.set("VOICE ERROR • CHECK SETTINGS"))
            finally:
                self.speech_done.set()
                self.speech_queue.task_done()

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
        if self.voice_enabled.get() and text:
            self.speech_queue.put(text)

    def close_app(self):
        self.wake_stop.set()
        self.speech_queue.put(None)
        self.root.destroy()


    def _build_ui(self):
        self.root.geometry("1180x760")
        self.root.minsize(900, 620)
        self.root.configure(bg="#050b16")

        # Palette
        self.bg = "#050b16"
        self.panel = "#0b1728"
        self.panel2 = "#0e2035"
        self.line = "#183852"
        self.cyan = "#42d9ff"
        self.mint = "#5cf0c2"
        self.muted = "#7794ad"
        self.white = "#eaf7ff"

        # Top bar
        top = tk.Frame(self.root, bg="#081629", height=76,
                       highlightthickness=1, highlightbackground="#12334d")
        top.pack(fill="x")
        top.pack_propagate(False)
        brand = tk.Frame(top, bg="#081629")
        brand.pack(side="left", padx=25, pady=12)
        tk.Label(brand, text="◈", bg="#081629", fg=self.cyan,
                 font=("Segoe UI Symbol", 26, "bold")).pack(side="left", padx=(0,10))
        tk.Label(brand, text="J.A.R.V.I.S.", bg="#081629", fg=self.cyan,
                 font=("Segoe UI", 22, "bold")).pack(side="left")
        tk.Label(top, text="PERSONAL INTELLIGENCE SYSTEM", bg="#081629",
                 fg=self.muted, font=("Segoe UI", 9, "bold")).pack(side="left", padx=18, pady=(24,0))
        status_box = tk.Frame(top, bg="#081629")
        status_box.pack(side="right", padx=28)
        tk.Label(status_box, text="●", bg="#081629", fg=self.mint,
                 font=("Segoe UI", 11)).pack(side="left", padx=(0,8))
        tk.Label(status_box, textvariable=self.status, bg="#081629", fg=self.mint,
                 font=("Segoe UI", 9, "bold")).pack(side="left")

        # Main shell
        shell = tk.Frame(self.root, bg=self.bg)
        shell.pack(fill="both", expand=True, padx=18, pady=18)

        # Sidebar
        side = tk.Frame(shell, bg="#081629", width=205,
                        highlightthickness=1, highlightbackground=self.line)
        side.pack(side="left", fill="y", padx=(0,16))
        side.pack_propagate(False)
        tk.Label(side, text="CONTROL CENTER", bg="#081629", fg=self.muted,
                 font=("Segoe UI", 9, "bold")).pack(anchor="w", padx=18, pady=(24,15))
        self._side_button(side, "⌂   Dashboard", lambda: self.entry.focus_set(), active=True)
        self._side_button(side, "▣   PC Controls", lambda: self.add_message("JARVIS", "Use the quick actions or type commands such as 'open notepad'."))
        self._side_button(side, "◉   Voice System", self.toggle_wake_word)
        self._side_button(side, "⚙   Settings", self.show_voice_settings)
        tk.Frame(side, bg=self.line, height=1).pack(fill="x", padx=16, pady=22)
        tk.Label(side, text="QUICK LAUNCH", bg="#081629", fg=self.muted,
                 font=("Segoe UI", 9, "bold")).pack(anchor="w", padx=18, pady=(0,10))
        for label, command in [
            ("▸  Notepad", "open notepad"),
            ("▸  Calculator", "open calculator"),
            ("▸  YouTube", "open youtube"),
            ("▸  Google", "open google"),
            ("▸  File Explorer", "open file explorer"),
        ]:
            self._side_button(side, label, lambda c=command: self.run_quick(c), compact=True)
        spacer = tk.Frame(side, bg="#081629")
        spacer.pack(fill="both", expand=True)
        tk.Label(side, text="JARVIS CORE  •  V1.1", bg="#081629", fg="#45647c",
                 font=("Segoe UI", 8, "bold")).pack(anchor="w", padx=18, pady=18)

        # Workspace
        work = tk.Frame(shell, bg=self.bg)
        work.pack(side="left", fill="both", expand=True)

        welcome = tk.Frame(work, bg=self.bg)
        welcome.pack(fill="x", pady=(2,14))
        tk.Label(welcome, text="Good evening, Sir.", bg=self.bg, fg=self.white,
                 font=("Segoe UI", 21, "bold")).pack(anchor="w")
        tk.Label(welcome, text="Your personal assistant is standing by.", bg=self.bg,
                 fg=self.muted, font=("Segoe UI", 10)).pack(anchor="w", pady=(4,0))

        upper = tk.Frame(work, bg=self.bg)
        upper.pack(fill="both", expand=True)

        # Reactor panel
        reactor_panel = tk.Frame(upper, bg=self.panel, width=320,
                                 highlightthickness=1, highlightbackground=self.line)
        reactor_panel.pack(side="left", fill="y", padx=(0,14))
        reactor_panel.pack_propagate(False)
        tk.Label(reactor_panel, text="CORE REACTOR", bg=self.panel, fg=self.muted,
                 font=("Segoe UI", 9, "bold")).pack(pady=(20,2))
        self.reactor = tk.Canvas(reactor_panel, width=280, height=280,
                                 bg=self.panel, highlightthickness=0)
        self.reactor.pack(pady=(5,0))
        self._pulse = 0
        self._draw_reactor()
        tk.Label(reactor_panel, text="J.A.R.V.I.S. ONLINE", bg=self.panel,
                 fg=self.mint, font=("Segoe UI", 11, "bold")).pack(pady=(2,4))
        tk.Label(reactor_panel, text="ALL SYSTEMS NOMINAL", bg=self.panel,
                 fg=self.muted, font=("Segoe UI", 8)).pack()
        tk.Frame(reactor_panel, bg=self.line, height=1).pack(fill="x", padx=22, pady=18)
        tk.Label(reactor_panel, text="SYSTEM STATUS", bg=self.panel, fg=self.muted,
                 font=("Segoe UI", 8, "bold")).pack(anchor="w", padx=22)
        for name, value in [("VOICE ENGINE", "NEURAL / SYSTEM"), ("WAKE WORD", "OPTIONAL"), ("AI CONNECTOR", "OPTIONAL")]:
            line = tk.Frame(reactor_panel, bg=self.panel)
            line.pack(fill="x", padx=22, pady=7)
            tk.Label(line, text=name, bg=self.panel, fg="#b5c9d9",
                     font=("Segoe UI", 8)).pack(side="left")
            tk.Label(line, text=value, bg=self.panel, fg=self.mint,
                     font=("Segoe UI", 8, "bold")).pack(side="right")

        # Chat panel
        chat_panel = tk.Frame(upper, bg=self.panel,
                              highlightthickness=1, highlightbackground=self.line)
        chat_panel.pack(side="left", fill="both", expand=True)
        chat_head = tk.Frame(chat_panel, bg=self.panel2, height=48)
        chat_head.pack(fill="x")
        chat_head.pack_propagate(False)
        tk.Label(chat_head, text="◈   JARVIS COMMUNICATION CHANNEL", bg=self.panel2,
                 fg=self.cyan, font=("Segoe UI", 9, "bold")).pack(side="left", padx=16, pady=14)
        tk.Label(chat_head, text="ENCRYPTED • LOCAL UI", bg=self.panel2,
                 fg=self.muted, font=("Segoe UI", 8)).pack(side="right", padx=15)

        chat_wrap = tk.Frame(chat_panel, bg=self.panel, padx=14, pady=14)
        chat_wrap.pack(fill="both", expand=True)
        self.chat = tk.Text(chat_wrap, bg="#091526", fg=self.white, insertbackground="white",
                            font=("Segoe UI", 10), wrap="word", relief="flat",
                            padx=16, pady=14, spacing1=4, spacing3=8,
                            selectbackground="#15506c")
        self.chat.pack(fill="both", expand=True)
        self.chat.tag_config("name", foreground=self.cyan, font=("Segoe UI", 9, "bold"))
        self.chat.tag_config("user", foreground=self.mint, font=("Segoe UI", 9, "bold"))
        self.chat.tag_config("body", foreground=self.white, font=("Segoe UI", 10))
        self.chat.configure(state="disabled")

        # Input dock
        dock = tk.Frame(work, bg=self.panel, highlightthickness=1, highlightbackground=self.line)
        dock.pack(fill="x", pady=(14,0))
        self.entry = tk.Entry(dock, bg="#0a1a2c", fg=self.white, insertbackground=self.cyan,
                              relief="flat", font=("Segoe UI", 11))
        self.entry.pack(side="left", fill="x", expand=True, padx=(14,8), pady=12, ipady=10)
        self.entry.insert(0, "Type a command for JARVIS...")
        self.entry.bind("<FocusIn>", self._clear_placeholder)
        self.entry.bind("<Return>", lambda event: self.send())
        self._action_button(dock, "SEND  ➤", self.send, primary=True).pack(side="left", padx=5, pady=10)
        self._action_button(dock, "🎙  VOICE", self.listen).pack(side="left", padx=5, pady=10)
        self.wake_button = self._action_button(dock, "◉  HANDS-FREE: OFF", self.toggle_wake_word)
        self.wake_button.pack(side="left", padx=(5,12), pady=10)

        foot = tk.Frame(work, bg=self.bg)
        foot.pack(fill="x", pady=(10,0))
        tk.Checkbutton(foot, text="Voice responses enabled", variable=self.voice_enabled,
                       bg=self.bg, fg=self.muted, selectcolor=self.panel2,
                       activebackground=self.bg, activeforeground=self.white,
                       font=("Segoe UI", 9)).pack(side="left")
        tk.Label(foot, text="TIP: Try “open notepad” or “search space technology”",
                 bg=self.bg, fg="#57748c", font=("Segoe UI", 8)).pack(side="right")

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
        if self.entry.get() == "Type a command for JARVIS...":
            self.entry.delete(0, "end")

    def run_quick(self, command):
        self.entry.delete(0, "end")
        self.entry.insert(0, command)
        self.send()

    def _draw_reactor(self):
        c = self.reactor
        c.delete("all")
        cx, cy = 140, 140
        pulse = self._pulse % 18
        for r, color, width in [(112, "#12344c", 1), (98, "#1b5974", 2),
                                (78, "#1b7897", 1), (58, "#2bb6dc", 2)]:
            c.create_oval(cx-r-pulse/5, cy-r-pulse/5, cx+r+pulse/5, cy+r+pulse/5,
                          outline=color, width=width)
        c.create_oval(75, 75, 205, 205, fill="#0b2940", outline="#42d9ff", width=2)
        c.create_oval(91, 91, 189, 189, fill="#0d3e59", outline="#8cecff", width=2)
        c.create_oval(108, 108, 172, 172, fill="#1d9fc5", outline="#b5f6ff", width=2)
        c.create_oval(124, 124, 156, 156, fill="#d8fbff", outline="#ffffff", width=1)
        c.create_text(cx, 235, text="A I   C O R E", fill="#5d9ab7",
                      font=("Segoe UI", 8, "bold"))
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
        self.entry.delete(0, "end")
        self.add_message("YOU", text)
        threading.Thread(target=self._handle_and_reply, args=(text,), daemon=True).start()

    
    def _handle_and_reply(self, text):
        try:
            database.save_conversation("user", text)

            q = text.lower().strip()

            # Explicitly save a memory
            memory_triggers = [
                "remember that ",
                "remember this ",
                "yaad rakhna ",
                "yaad rakh lo ",
                "is baat ko yaad rakhna "
            ]

            memory_text = None

            for trigger in memory_triggers:
                if q.startswith(trigger):
                    memory_text = text[len(trigger):].strip()
                    break

            if memory_text:
                database.save_memory("Personal", memory_text)
                reply = "Certainly, Sir. I will remember that: " + memory_text

            # Recall saved memories
            elif any(phrase in q for phrase in [
                "what do you remember",
                "mere bare mein kya yaad",
                "mere baare mein kya yaad",
                "meri memories",
                "yaad hai tumhein"
            ]):
                memories = database.get_memories(20)

                if memories:
                    reply = "Here is what I remember, Sir:\n"
                    reply += "\n".join(
                        f"- {item[1]}" for item in memories
                    )
                else:
                    reply = "I don't have any saved memories yet, Sir."

            else:
                reply = self.handle_command(text)
                if reply is None:
                    reply = self.ask_ai(text)

            database.save_conversation("assistant", reply)

        except Exception as e:
            reply = "I encountered a database error: " + str(e)

        self.root.after(0, lambda: self.add_message("JARVIS", reply))
        self.root.after(0, lambda: self.status.set("SYSTEM ONLINE • READY"))
        self.speak(reply)


    def handle_command(self, text):
        q = text.lower().strip()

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
            if song and song not in {"music", "song"}:
                webbrowser.open("https://www.youtube.com/results?search_query=" + quote_plus(song))
                return "I have searched YouTube for " + song + ". Please select the song to start playback."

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
                    prefix="JARVIS_Note_", delete=False
                ) as note:
                    note.write(content)
                    note_path = note.name
                subprocess.Popen(["notepad.exe", note_path])
                return "Certainly, Sir. I have opened Notepad with your text."
            except Exception as e:
                return "I could not write in Notepad: " + str(e)

        if any(x in q for x in ["hello", "hi jarvis", "hey jarvis", "salam"]):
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
            return "I am JARVIS, your personal desktop assistant."
        if "help" in q or "what can you do" in q:
            return ("I can open apps and websites, search/play songs on YouTube, write text in Notepad, "
                    "tell the time/date, search Google and chat using my local AI brain.")
        if "shutdown" in q or "restart" in q or "delete" in q:
            return "For safety, I will not perform shutdown, restart or delete actions in this version."
        return None

    def ask_ai(self, text):
        provider = os.getenv("AI_PROVIDER", "ollama").strip().lower()

        if provider == "ollama":
            host = os.getenv("OLLAMA_HOST", "http://localhost:11434").strip().rstrip("/")
            model = os.getenv("OLLAMA_MODEL", "qwen2.5:1.5b").strip()
            payload = {
                "model": model,
                "stream": False,
                "messages": [
                    {
                        "role": "system",
                        "content": (
                            "You are JARVIS, a helpful Windows desktop assistant. "
                            "Be concise, friendly and practical. Reply in the same language as the user. "
                            "If the user writes Roman Urdu, reply in simple Roman Urdu, not Urdu script. "
                            "Never claim you opened apps, typed text, or performed computer actions; "
                            "the desktop command system handles those actions."
                        )
                    },
                    {"role": "user", "content": text}
                ],
                "options": {"temperature": 0.5}
            }
            try:
                request = urllib.request.Request(
                    host + "/api/chat",
                    data=json.dumps(payload).encode("utf-8"),
                    headers={"Content-Type": "application/json"},
                    method="POST"
                )
                with urllib.request.urlopen(request, timeout=90) as response:
                    result = json.loads(response.read().decode("utf-8"))
                return result.get("message", {}).get("content", "").strip() or "I could not generate a response."
            except Exception as e:
                return (
                    "I could not connect to local Ollama. Make sure Ollama is running and the model "
                    + model + " is installed. Details: " + str(e)
                )

        if provider == "openai":
            key = os.getenv("OPENAI_API_KEY", "").strip()
            if not key or OpenAI is None:
                return "OpenAI mode is selected, but OPENAI_API_KEY is missing. Set AI_PROVIDER=ollama to use free local AI."
            try:
                client = OpenAI(api_key=key)
                response = client.responses.create(
                    model=os.getenv("OPENAI_MODEL", "gpt-4.1-mini"),
                    instructions=(
                        "You are JARVIS, a helpful, concise Windows desktop assistant. "
                        "Reply in the same language as the user. Use Roman Urdu when the user uses Roman Urdu."
                    ),
                    input=text
                )
                return response.output_text.strip() or "I could not generate a response."
            except Exception as e:
                return "The OpenAI service could not respond. Details: " + str(e)

        return "Unknown AI_PROVIDER. Set AI_PROVIDER=ollama or AI_PROVIDER=openai in the .env file."

    def _recognizer(self):
        if sr is None:
            self.root.after(0, lambda: messagebox.showerror("Microphone unavailable", "SpeechRecognition is not installed. Run install.bat again."))
            return None
        return sr.Recognizer()

    def listen(self):
        recognizer = self._recognizer()
        if recognizer is None:
            return
        self.status.set("LISTENING • SPEAK NOW")
        def worker():
            try:
                with sr.Microphone(device_index=self.mic_device_index) as source:
                    recognizer.adjust_for_ambient_noise(source, duration=0.5)
                    audio = recognizer.listen(source, timeout=5, phrase_time_limit=8)
                heard = recognizer.recognize_google(audio)
                self.root.after(0, lambda: self._submit_recognized(heard))
            except sr.WaitTimeoutError:
                self.root.after(0, lambda: self.add_message("JARVIS", "I did not detect speech within 5 seconds. Click VOICE and speak after the LISTENING status appears."))
            except sr.UnknownValueError:
                self.root.after(0, lambda: self.add_message("JARVIS", "I heard audio, but could not understand the words. Try speaking slowly and clearly."))
            except sr.RequestError as exc:
                msg = f"Online speech recognition failed: {exc}. Check your internet connection."
                self.root.after(0, lambda m=msg: self.add_message("JARVIS", m))
            except Exception as exc:
                msg = f"Microphone / speech error: {type(exc).__name__}: {exc}"
                self.root.after(0, lambda m=msg: self.add_message("JARVIS", m))
            finally:
                self.root.after(0, lambda: self.status.set("SYSTEM ONLINE • READY"))
        threading.Thread(target=worker, daemon=True).start()

    def _submit_recognized(self, heard):
        self.entry.delete(0, "end")
        self.entry.insert(0, heard)
        self.send()

    def _auto_start_wake_word(self):
        # Start hands-free listening after the window is rendered.
        if self.root.winfo_exists() and not self.wake_active:
            self.toggle_wake_word(silent=True)

    def toggle_wake_word(self, silent=False):
        if self.wake_active:
            self.wake_stop.set()
            self.wake_active = False
            self.wake_button.configure(text="◉  HANDS-FREE: OFF", bg="#12334b")
            self.status.set("WAKE WORD OFF • READY")
            if not silent:
                self.add_message("JARVIS", "Hands-free wake-word listening is now off.")
            return
        if sr is None:
            messagebox.showerror("Microphone unavailable", "SpeechRecognition is not installed. Run install.bat again.")
            return
        self.wake_stop.clear()
        self.wake_active = True
        self.wake_button.configure(text="◉  HANDS-FREE: ON", bg="#12634f")
        self.status.set("ALWAYS LISTENING • SAY HEY JARVIS")
        if not silent:
            self.add_message("JARVIS", "Hands-free mode is active. Say 'Hey Jarvis' followed by your command. Click Voice System to pause listening.")
        self.wake_thread = threading.Thread(target=self._wake_word_loop, daemon=True)
        self.wake_thread.start()

    def _wake_word_loop(self):
        recognizer = sr.Recognizer()
        while not self.wake_stop.is_set():
            try:
                # Avoid recording while JARVIS is speaking.
                if not self.speech_done.wait(timeout=0.2):
                    continue
                with sr.Microphone(device_index=self.mic_device_index) as source:
                    audio = recognizer.listen(source, timeout=2, phrase_time_limit=5)
                phrase = recognizer.recognize_google(audio, language="en-US").lower().strip()
                if "jarvis" not in phrase:
                    continue
                command = re.sub(r".*?\bjarvis\b", "", phrase, count=1).strip(" ,.!?")
                self.root.after(0, lambda p=phrase: self.add_message("YOU • WAKE WORD", p))
                if command:
                    self.root.after(0, lambda c=command: self._submit_recognized(c))
                else:
                    self.root.after(0, lambda: self.status.set("JARVIS AWAKE • LISTENING FOR COMMAND"))
                    self.speak("Yes, Sir? I am listening.")
                    if not self.speech_done.wait(timeout=8) or self.wake_stop.is_set():
                        continue
                    with sr.Microphone(device_index=self.mic_device_index) as source:
                        recognizer.adjust_for_ambient_noise(source, duration=0.25)
                        audio = recognizer.listen(source, timeout=6, phrase_time_limit=9)
                    command = recognizer.recognize_google(audio, language="en-US")
                    self.root.after(0, lambda c=command: self._submit_recognized(c))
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
        self.root.after(0, lambda: self.status.set("SYSTEM ONLINE • READY"))

    def _wake_stopped_by_voice(self):
        self.wake_active = False
        self.wake_button.configure(text="◉  HANDS-FREE: OFF", bg="#12334b")
        self.add_message("JARVIS", "Wake-word listening has been turned off.")

    def show_voice_settings(self):
        win = tk.Toplevel(self.root)
        win.title("JARVIS Voice & Microphone Settings")
        win.geometry("560x330")
        win.configure(bg="#07111f")
        win.resizable(False, False)

        tk.Label(win, text="VOICE & MICROPHONE", bg="#07111f", fg="#42d9ff",
                 font=("Segoe UI", 15, "bold")).pack(anchor="w", padx=22, pady=(20, 8))
        tk.Label(win, text=f"Speech output: {self.voice_backend}  |  Voice: {self.voice_name}",
                 bg="#07111f", fg="#eaf7ff", font=("Segoe UI", 9)).pack(anchor="w", padx=22, pady=4)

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
            messagebox.showinfo("JARVIS", "Microphone selection saved. Click VOICE to test it.", parent=win)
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
    app = Jarvis(root)
    root.mainloop()