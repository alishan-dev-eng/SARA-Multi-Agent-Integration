"""MCP bridge exposing safe SARA capabilities to Munder Difflin agents.
Only local Ollama chat and status are exposed. No shell/PC actions are provided.
"""
from __future__ import annotations
import os
import urllib.request
import urllib.error
from pathlib import Path

try:
    from dotenv import load_dotenv
    root = Path(os.environ.get("SARA_ROOT", Path(__file__).resolve().parents[1] / "sara_core"))
    load_dotenv(root / ".env")
except Exception:
    root = Path(os.environ.get("SARA_ROOT", Path(__file__).resolve().parents[1] / "sara_core"))

from mcp.server.fastmcp import FastMCP

mcp = FastMCP("SARA Local Assistant")


def _ollama_config():
    host = os.getenv("OLLAMA_HOST", "http://127.0.0.1:11434").strip().rstrip("/")
    model = os.getenv("OLLAMA_MODEL", "qwen2.5:1.5b").strip()
    return host, model


@mcp.tool()
def get_sara_status() -> str:
    """Check whether SARA's local Ollama model endpoint is reachable."""
    host, model = _ollama_config()
    req = urllib.request.Request(host + "/api/tags", method="GET")
    try:
        with urllib.request.urlopen(req, timeout=5) as response:
            return f"SARA bridge online. Ollama reachable at {host}. Configured model: {model}. HTTP {response.status}."
    except Exception as exc:
        return f"SARA bridge is running, but Ollama is not reachable at {host}: {type(exc).__name__}: {exc}"


@mcp.tool()
def ask_sara(question: str) -> str:
    """Ask SARA's configured local Ollama model a question. Does not execute actions."""
    question = (question or "").strip()
    if not question:
        return "Please provide a question."
    if len(question) > 12000:
        return "Question is too long; limit is 12000 characters."
    host, model = _ollama_config()
    import json
    payload = json.dumps({
        "model": model,
        "stream": False,
        "messages": [
            {"role": "system", "content": "You are SARA, a helpful local assistant. Be concise, accurate, and honest. Never claim you performed actions. Reply in the user's language."},
            {"role": "user", "content": question}
        ],
        "options": {"temperature": 0.4, "num_ctx": 4096, "num_predict": 500}
    })
    req = urllib.request.Request(host + "/api/chat", data=payload.encode("utf-8"), headers={"Content-Type":"application/json"}, method="POST")
    try:
        import json
        with urllib.request.urlopen(req, timeout=120) as response:
            data = json.loads(response.read().decode("utf-8"))
        return data.get("message", {}).get("content", "").strip() or "SARA returned an empty response."
    except urllib.error.URLError as exc:
        return f"Could not reach Ollama at {host}. Start Ollama and check the model {model}. Details: {exc}"
    except Exception as exc:
        return f"SARA request failed: {type(exc).__name__}: {exc}"


if __name__ == "__main__":
    mcp.run(transport="stdio")
