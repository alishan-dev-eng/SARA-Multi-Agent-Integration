"""Lightweight SARA agent team. No tools are executed by agents; they only reason."""
import json
import os
import urllib.request
import urllib.error


class MultiAgentTeam:
    def __init__(self):
        self.provider = os.getenv("TEAM_PROVIDER", "ollama").strip().lower()

    def _post_json(self, url, payload, headers=None, timeout=120):
        req = urllib.request.Request(
            url, data=json.dumps(payload).encode("utf-8"),
            headers={"Content-Type": "application/json", **(headers or {})},
            method="POST"
        )
        with urllib.request.urlopen(req, timeout=timeout) as response:
            return json.loads(response.read().decode("utf-8"))

    def _ask(self, role, prompt):
        provider = self.provider
        if provider == "ollama":
            host = os.getenv("OLLAMA_HOST", "http://localhost:11434").strip().rstrip("/")
            model = os.getenv("OLLAMA_MODEL", "qwen2.5:1.5b").strip()
            data = self._post_json(host + "/api/chat", {
                "model": model, "stream": False,
                "messages": [
                    {"role": "system", "content": role},
                    {"role": "user", "content": prompt}
                ],
                "options": {"temperature": 0.45, "num_ctx": 4096, "num_predict": 350}
            })
            return data.get("message", {}).get("content", "").strip()

        if provider == "gemini":
            key = os.getenv("GEMINI_API_KEY", "").strip()
            model = os.getenv("GEMINI_MODEL", "gemini-2.0-flash").strip()
            if not key:
                raise RuntimeError("GEMINI_API_KEY missing in .env")
            url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent?key={key}"
            data = self._post_json(url, {
                "systemInstruction": {"parts": [{"text": role}]},
                "contents": [{"parts": [{"text": prompt}]}],
                "generationConfig": {"temperature": 0.45, "maxOutputTokens": 700}
            })
            return "".join(p.get("text", "") for p in data.get("candidates", [{}])[0].get("content", {}).get("parts", [])).strip()

        if provider in {"grok", "xai"}:
            key = os.getenv("XAI_API_KEY", "").strip()
            model = os.getenv("XAI_MODEL", "grok-3-mini").strip()
            base = os.getenv("XAI_BASE_URL", "https://api.x.ai/v1").strip().rstrip("/")
            if not key:
                raise RuntimeError("XAI_API_KEY missing in .env")
            data = self._post_json(base + "/chat/completions", {
                "model": model,
                "messages": [{"role": "system", "content": role}, {"role": "user", "content": prompt}],
                "temperature": 0.45, "max_tokens": 700
            }, {"Authorization": "Bearer " + key})
            return data.get("choices", [{}])[0].get("message", {}).get("content", "").strip()

        if provider == "openrouter":
            key = os.getenv("OPENROUTER_API_KEY", "").strip()
            model = os.getenv("OPENROUTER_MODEL", "").strip()
            if not key or not model:
                raise RuntimeError("Set OPENROUTER_API_KEY and OPENROUTER_MODEL in .env")
            data = self._post_json("https://openrouter.ai/api/v1/chat/completions", {
                "model": model,
                "messages": [{"role": "system", "content": role}, {"role": "user", "content": prompt}],
                "temperature": 0.45, "max_tokens": 700
            }, {"Authorization": "Bearer " + key, "HTTP-Referer": "http://localhost", "X-Title": "SARA Desktop"})
            return data.get("choices", [{}])[0].get("message", {}).get("content", "").strip()

        raise RuntimeError("Unknown TEAM_PROVIDER. Choose ollama, gemini, grok, or openrouter.")

    def run(self, task):
        if not task.strip():
            return "Team mode: apna task likho. Example: team: meri study routine plan karo"
        planner_role = "You are SARA's Planning Agent. Break the task into a small, practical plan. Do not claim actions were executed. Reply in the user's language, concise."
        specialist_role = "You are SARA's Specialist Agent. Complete the task based on the plan. Be accurate, practical, and honest about limitations. Do not claim you changed files or performed external actions. Reply in the user's language."
        reviewer_role = "You are SARA's Review Agent. Check the draft for mistakes, unsupported claims, missing steps, and clarity. Improve it and provide a final answer in the user's language. Do not mention internal agent debate unless useful."
        plan = self._ask(planner_role, "Task: " + task)
        draft = self._ask(specialist_role, "Task: " + task + "\n\nPlan from Planner Agent:\n" + plan)
        final = self._ask(reviewer_role, "Original task: " + task + "\n\nPlan:\n" + plan + "\n\nSpecialist draft:\n" + draft)
        return "TEAM WORKFLOW • " + self.provider.upper() + "\n\n" + final
