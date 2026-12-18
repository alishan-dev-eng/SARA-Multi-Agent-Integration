SARA — HUD V4.1 (UPDATED)
================================

This is a beginner-friendly package based on your existing Phase 3 SARA desktop project.
It preserves the existing Tkinter dashboard, Ollama chat, voice pipeline, desktop commands,
and optional SQL Server memory. It does not replace your original project.

DEFAULT AI SETUP
- Provider: Ollama (local; no paid API key required)
- Model: qwen2.5:1.5b (matches the model previously installed on your Dell Latitude 5420)
- Optional cloud provider: OpenAI can be configured later in .env
- Optional SQL Server memory: existing database.py is preserved; basic chat does not require SQL Server.

FIRST RUN
1. Install Python 3.12 (64-bit) if it is not already installed.
2. Install Ollama and confirm `ollama list` shows qwen2.5:1.5b.
3. Extract this ZIP into a NEW folder. Do not overwrite or delete Phase 3.
4. Double-click install.bat and wait for setup to finish. The launcher supports .venv and .venv312.
5. Open .env only if you need to change settings. The starter config already selects qwen2.5:1.5b.
6. Double-click run.bat. Test typed chat first, then microphone and voice.

IMPORTANT
- Your private .env file and API keys are not included. If you already have a working private .env,
  copy it into this folder after installation; never share it.
- The package has not been tested on your physical laptop, microphone, speakers, or Ollama service.
  Those checks must be done on your Windows machine.
- Speech recognition currently uses the existing Google SpeechRecognition path and needs internet.
- Microsoft Edge Neural TTS needs internet; Windows voice is the fallback.
- SQL Server is optional for basic chat. If it is unavailable, database-backed memory may not work.
- This version is intentionally simple. It does not yet include a separately trained ANN model,
  advanced emotion model, or Stonic-level autonomous agent. Those belong in the next upgrade stage.

NEXT UPGRADE
After the basic app launches reliably, we will improve voice recognition, conversational quality,
context memory, and safe PC automation, then add NLP/ANN features and visual polish in stages.


COMMAND LEARNING (NEW)
----------------------
You can teach SARA a shortcut from the chat box. Example:

teach command: when I say study mode, do open notepad

SARA will ask for confirmation. Type: confirm teach
To cancel, type: cancel teach

Roman Urdu form is also supported:
jab main calculator mode kahun to open calculator

Currently supported safe actions: open Notepad, Calculator, Paint, File Explorer,
YouTube, Google, Gmail and GitHub. SARA saves approved shortcuts in
learned_commands.json beside app.py, so they remain available after restart.

Safety: only these allowlisted actions can be learned in this version.
Shutdown, restart, delete, arbitrary terminal commands and scripts are blocked.


CHAT SE COMMAND SIKHANA (SPECIAL FORMAT KI ZAROORAT NAHI):
- "Jab main study mode bolun to Notepad kholo"
- "When I say work mode, open calculator"
- "study mode = open notepad"
SARA pehle confirmation maangegi. "haan" ya "yes" likh kar save karo.
Baad mein chat mein trigger phrase likho, SARA saved action chala degi.
Abhi sirf safe built-in actions supported hain: Notepad, Calculator, Paint,
File Explorer, YouTube, Google, Gmail aur GitHub. Arbitrary shell commands
ya destructive actions save/execute nahi hote.


V4 HUD INTERFACE + CHAT INPUT FIX:
- Chat ka message box aur SEND button right panel ke bottom par fixed hain.
- Message type karke Enter ya SEND dabao. Chat history alag scroll hoti hai.
- Interface cyan futuristic HUD/control-panel style mein redesign kiya gaya hai.
- Header ka START / CHECK AI button Ollama local server ko check/start karta hai.

OLLAMA CONNECTION ERROR (WINERROR 10061):
Is error ka matlab hai ke localhost:11434 par Ollama server sun nahi raha.
1. SARA ke header mein START / CHECK AI dabao.
2. Agar model missing ho, Command Prompt mein: ollama pull qwen2.5:1.5b
3. Phir SARA restart karke test karo.
Agar Ollama installed nahi hai: https://ollama.com/download/windows


V4.1 UPDATE
-----------
- The app opens maximized on Windows to use the full screen.
- run.bat detects either .venv or .venv312, so an existing Python 3.12 setup can be reused.
- The message input and SEND button remain fixed at the bottom of the chat panel.


SARA V5 ONLINE SEARCH
--------------------
Try messages:
- latest news today
- aaj ki news
- latest Pakistan news
- search the web for Python NLP
- search online for a topic

SARA attempts to fetch short search snippets using an internet connection.
If search results cannot be read, it opens a Google search page instead.
Online search needs internet and is not guaranteed if the provider blocks the request.
