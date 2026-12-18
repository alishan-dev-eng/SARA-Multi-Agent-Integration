SARA + MUNDER DIFFLIN — LOCAL MCP BRIDGE
========================================

WHAT THIS PACKAGE DOES
- Keeps the existing SARA V5 desktop app in sara_core/.
- Adds a local MCP server so Munder Difflin agents can call SARA's local Ollama brain.
- Exposes only two safe tools: get_sara_status and ask_sara.
- Does NOT expose arbitrary shell commands, shutdown/delete, or uncontrolled PC automation.

IMPORTANT INTEGRATION DIRECTION
This first bridge lets Munder Difflin agents CALL SARA. It does not claim that SARA can remotely
control Munder Difflin's private orchestrator API. No documented public control API was verified.
Munder Difflin remains its own desktop app; its MCP server configuration connects it to this bridge.

REQUIREMENTS
- Windows 10/11
- Python 3.11 or 3.12 (64-bit) for this bridge
- Ollama running locally and model qwen2.5:1.5b installed (or edit OLLAMA_MODEL)
- Munder Difflin installed separately

SETUP
1. Extract this folder somewhere stable, e.g. C:\SARA_MULTI_AGENT_INTEGRATION.
2. Run setup_bridge.bat once.
3. Ensure Ollama is running. In a terminal: ollama list
4. If you have a private SARA .env, copy it to sara_core\.env. Do not share it.
   Otherwise the bridge defaults to http://127.0.0.1:11434 and qwen2.5:1.5b.
5. Run check_bridge.bat. It should report whether Ollama is reachable.
6. In Munder Difflin, open the MCP server settings for an agent (or its MCP catalog/manual server
   configuration). Add a local stdio server using the exact Python executable and script paths shown
   in config\munder-difflin-mcp.example.json. Replace FULL\PATH\TO with the real extracted folder.
7. Restart that agent/session if Munder Difflin asks. Its tools should include ask_sara and get_sara_status.

PATH EXAMPLE
If extracted to C:\SARA_MULTI_AGENT_INTEGRATION, use:
command: C:\SARA_MULTI_AGENT_INTEGRATION\.venv\Scripts\python.exe
args: C:\SARA_MULTI_AGENT_INTEGRATION\mcp_bridge\sara_mcp_server.py
SARA_ROOT: C:\SARA_MULTI_AGENT_INTEGRATION\sara_core

EXISTING SARA APP
Open sara_core\run.bat to start the original SARA app. Its original requirements and setup scripts
are preserved. This bridge has its own small Python environment and does not alter SARA's dependencies.

SECURITY
- MCP tools only send text to local Ollama and check its status.
- No unrestricted command execution is exposed.
- Keep API keys and private .env files local; do not upload them or include them in ZIPs.
- Munder Difflin agents may still use their own configured tools. Review permissions before enabling them.

TEST STATUS
- Package structure and Python syntax can be checked before use.
- Actual Windows/Munder Difflin 0.5.10 registration and end-to-end tool invocation must be verified
  on your laptop because this environment cannot launch that Windows desktop app.

DASHBOARD VISUAL: In SARA, use the SHOW AGENT OFFICE button in the left dashboard header to display the supplied office-style workspace image. Use SHOW NEURAL HUD to return to the original animated HUD. This is currently a visual view; live agent positions/activity are not yet wired to Munder Difflin.
