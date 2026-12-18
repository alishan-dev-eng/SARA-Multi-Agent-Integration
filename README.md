SARA is a hybrid AI desktop assistant designed to provide intelligent conversations and AI-powered workflows through local AI models, Multi-Agent Architecture, and Model Context Protocol (MCP).

The project integrates Ollama with an MCP bridge and Agent Office interface to connect SARA with external AI agent workflows.
- 🧠 Local AI Integration: Uses Ollama to run AI models locally.
- 🤖 Multi-Agent Architecture: Designed for Planner, Specialist, and Reviewer agent workflows.
- 🔗 MCP Integration: Connects SARA with external agent environments through Model Context Protocol.
- 💬 AI Conversations: Communicate with SARA through the ask_sara MCP tool.
- 📊 SARA Status Monitoring: Check assistant and Ollama connection status.
- 🖥️ Agent Office Integration: Provides access to Agent Office and Neural HUD interfaces.
- 🔒 Local AI Support: Supports running AI models on your own computer.
- Python 3.12
- Ollama
- Qwen 2.5 (1.5B)
- Model Context Protocol (MCP)
- Multi-Agent Architecture
- Munder Difflin Agent Office
- Windows 10/11
- Python 3.12
- Ollama
- Git
- Minimum 8 GB RAM recommended
- Internet connection for online AI services, if configured
```
git clone YOUR_GITHUB_REPOSITORY_URL
```
```
cd SARA_MULTI_AGENT_INTEGRATION
```
```
python -m venv .venv
```
```
.venv\Scripts\activate
```
Download Ollama:

https://ollama.com/download
```
ollama pull qwen2.5:1.5b
```
Make sure Ollama is running at:
```
http://localhost:11434
```
Configure the project to use:
```
AI_PROVIDER=ollama
OLLAMA_HOST=http://localhost:11434
```
Run:
```
check_bridge.bat
```
Expected result:
```
SARA bridge online.
Ollama reachable.
HTTP 200.
```
Configure the MCP client using the project's local Python executable:
```
.venv\Scripts\python.exe
```
Use the MCP server script:
```
mcp_bridge\sara_mcp_server.py
```
Refer to the project documentation for the exact MCP client configuration.
Tool	Purpose
get_sara_status	Check SARA and Ollama status
ask_sara	Send a question to SARA and receive an AI response
The project includes integration options for:
- SHOW AGENT OFFICE
- SHOW NEURAL HUD
These provide access to the associated agent interface and neural dashboard.
```
SARA_MULTI_AGENT_INTEGRATION/
│
├── .venv/
│
├── mcp_bridge/
│   └── sara_mcp_server.py
│
├── check_bridge.bat
│
└── README.md
```
Note: This is a simplified overview. Refer to the actual project directory for all files.
- Never upload API keys or passwords.
- Keep .env files private.
- Do not upload personal credentials.
- Use .gitignore for virtual environments and temporary files.
The goal of SARA is to develop a powerful personal AI assistant that combines local AI, intelligent agent collaboration, and desktop-based AI workflows.
Alishan Qamar

AI Student | Software Developer

Interested in Artificial Intelligence, NLP, Multi-Agent Systems, and Software Development.
⭐ If you find this project interesting, consider giving it a star!