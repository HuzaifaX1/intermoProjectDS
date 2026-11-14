"""
Provider-agnostic LLM client with ZERO SDK dependencies (plain HTTPS via urllib).

  LLM_PROVIDER = anthropic | openai | ollama | offline      (auto-detected from API keys if unset)
  LLM_MODEL    = override the default model name
  ANTHROPIC_API_KEY / OPENAI_API_KEY / OLLAMA_HOST (default http://localhost:11434)

'offline' = no LLM: every copilot capability falls back to deterministic templates, so the whole
app is demoable without any key.  The UI always shows which mode is active.
"""
from __future__ import annotations
import json, os, urllib.request, urllib.error

DEFAULT_MODELS = {"anthropic": "claude-sonnet-5-5", "openai": "gpt-4o-mini", "ollama": "llama3.1"}


class LLMError(RuntimeError):
    pass


def _post(url: str, headers: dict, payload: dict, timeout: float = 60.0) -> dict:
    req = urllib.request.Request(url, data=json.dumps(payload).encode(), headers={"Content-Type": "application/json", **headers})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return json.loads(r.read().decode())
    except urllib.error.HTTPError as e:
        raise LLMError(f"HTTP {e.code}: {e.read().decode()[:300]}") from e
    except Exception as e:  # network, timeout...
        raise LLMError(str(e)) from e


class LLMClient:
    def __init__(self, provider: str | None = None, model: str | None = None):
        provider = (provider or os.getenv("LLM_PROVIDER") or "").lower()
        if not provider:
            provider = "anthropic" if os.getenv("ANTHROPIC_API_KEY") else "openai" if os.getenv("OPENAI_API_KEY") else "offline"
        self.provider = provider
        self.model = model or os.getenv("LLM_MODEL") or DEFAULT_MODELS.get(provider, "")

    @property
    def is_live(self) -> bool:
        return self.provider != "offline"

    @property
    def label(self) -> str:
        return f"{self.provider}:{self.model}" if self.is_live else "offline (template mode)"

    def complete(self, system: str, user: str, max_tokens: int = 900, temperature: float = 0.0) -> str:
        if not self.is_live:
            raise LLMError("offline mode: no LLM configured")
        key_var = {"anthropic": "ANTHROPIC_API_KEY", "openai": "OPENAI_API_KEY"}.get(self.provider)
        if key_var and not os.getenv(key_var):
            raise LLMError(f"{key_var} is not set")          # callers fall back to template mode
        if self.provider == "anthropic":
            out = _post("https://api.anthropic.com/v1/messages",
                        {"x-api-key": os.environ["ANTHROPIC_API_KEY"], "anthropic-version": "2023-06-01"},
                        {"model": self.model, "max_tokens": max_tokens, "temperature": temperature, "system": system,
                         "messages": [{"role": "user", "content": user}]})
            return "".join(b.get("text", "") for b in out.get("content", []))
        if self.provider == "openai":
            out = _post("https://api.openai.com/v1/chat/completions", {"Authorization": f"Bearer {os.environ['OPENAI_API_KEY']}"},
                        {"model": self.model, "max_tokens": max_tokens, "temperature": temperature,
                         "messages": [{"role": "system", "content": system}, {"role": "user", "content": user}]})
            return out["choices"][0]["message"]["content"]
        if self.provider == "ollama":
            host = os.getenv("OLLAMA_HOST", "http://localhost:11434")
            out = _post(f"{host}/api/chat", {}, {"model": self.model, "stream": False, "options": {"temperature": temperature},
                                                  "messages": [{"role": "system", "content": system}, {"role": "user", "content": user}]}, 120)
            return out["message"]["content"]
        raise LLMError(f"unknown provider {self.provider}")
