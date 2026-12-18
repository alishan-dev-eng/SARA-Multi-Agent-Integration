SARA AI — PERSONAL WINDOWS DESKTOP ASSISTANT
PHASE 1: IDENTITY + LOCAL AI FOUNDATION

This is an upgrade of the supplied JARVIS project, not a rewrite. The existing Tkinter interface, desktop command handlers, voice pipeline, Ollama integration, and SQL memory layer are preserved.

WHAT CHANGED IN THIS PHASE
- Product identity and visible interface labels changed to SARA.
- Wake phrase changed to Hey SARA.
- Local AI system prompt now defines SARA as a friendly, natural desktop companion.
- Existing Ollama model default remains qwen2.5:1.5b.
- Existing legacy JARVIS_ environment variable names are retained for compatibility with the current .env file.

INSTALL / RUN
1. Keep your original project folder as a backup.
2. Extract this ZIP into a NEW folder.
3. Run install.bat once.
4. Ensure Ollama is running and `ollama list` shows qwen2.5:1.5b.
5. Run run.bat.
6. Test typed chat first, then test microphone and say: Hey SARA.

IMPORTANT
- Your private .env file is deliberately NOT included. Copy your existing .env into this new folder yourself if you need its settings. Never share it; it may contain API keys.
- .venv is deliberately NOT included. install.bat creates a fresh environment on your PC.
- Local AI chat works through Ollama. Speech recognition currently uses Google's online service; Edge Neural TTS requires internet. Full offline voice recognition is a later phase.
- SARA does not have consciousness or human feelings. This project aims to create a helpful, life-like digital companion experience through personality, memory, voice, and proactive features added in later phases.
- Existing database name and SQL Server settings are unchanged. SQL Server remains optional for basic chat.

NEXT PHASES
1. Improve natural voice and mixed Roman Urdu/English recognition.
2. Expand safe PC automation and multi-step task handling.
3. Improve long-term memory and reminders.
4. Build the Stonic-inspired futuristic interface and animated avatar.
5. Add offline fallback capabilities and test the integrated system.


PHASE 3: This package includes the redesigned three-column SARA dashboard. See SARA_PHASE3_NOTES.txt.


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
