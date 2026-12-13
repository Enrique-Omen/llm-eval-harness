"""LLM providers. A provider is anything with `complete(system, user) -> Response`."""
import hashlib
import json
import os
import time
from dataclasses import asdict, dataclass
from pathlib import Path

import httpx


@dataclass
class Response:
    text: str
    latency_ms: float
    input_tokens: int | None = None
    output_tokens: int | None = None


def _post(url, headers, body):
    start = time.perf_counter()
    r = httpx.post(url, headers=headers, json=body, timeout=60)
    r.raise_for_status()
    return r.json(), (time.perf_counter() - start) * 1000


class Anthropic:
    def __init__(self, model):
        self.model, self.key = model, os.environ["ANTHROPIC_API_KEY"]

    def complete(self, system, user):
        data, ms = _post(
            "https://api.anthropic.com/v1/messages",
            {"x-api-key": self.key, "anthropic-version": "2023-06-01"},
            {"model": self.model, "max_tokens": 1024, "temperature": 0, "system": system,
             "messages": [{"role": "user", "content": user}]},
        )
        usage = data.get("usage", {})
        return Response(data["content"][0]["text"], ms, usage.get("input_tokens"), usage.get("output_tokens"))


class Gemini:
    def __init__(self, model):
        self.model, self.key = model, os.environ["GEMINI_API_KEY"]

    def complete(self, system, user):
        data, ms = _post(
            f"https://generativelanguage.googleapis.com/v1beta/models/{self.model}:generateContent",
            {"x-goog-api-key": self.key},
            {"systemInstruction": {"parts": [{"text": system}]},
             "contents": [{"role": "user", "parts": [{"text": user}]}],
             "generationConfig": {"temperature": 0}},
        )
        usage = data.get("usageMetadata", {})
        text = data["candidates"][0]["content"]["parts"][0]["text"]
        return Response(text, ms, usage.get("promptTokenCount"), usage.get("candidatesTokenCount"))


class OpenAI:
    def __init__(self, model):
        self.model, self.key = model, os.environ["OPENAI_API_KEY"]

    def complete(self, system, user):
        data, ms = _post(
            "https://api.openai.com/v1/chat/completions",
            {"authorization": f"Bearer {self.key}"},
            # no temperature: OpenAI reasoning models reject anything but the default
            {"model": self.model,
             "messages": [{"role": "system", "content": system}, {"role": "user", "content": user}]},
        )
        usage = data.get("usage", {})
        text = data["choices"][0]["message"]["content"] or ""
        return Response(text, ms, usage.get("prompt_tokens"), usage.get("completion_tokens"))


def call_key(system, user):
    return hashlib.sha256(f"{system}\n---\n{user}".encode()).hexdigest()[:16]


class Replay:
    """Serves recorded responses, keyed by hash of (system, user). A changed prompt misses on purpose."""

    def __init__(self, path):
        self.data = json.loads(Path(path).read_text())

    def complete(self, system, user):
        entry = self.data.get(call_key(system, user))
        if entry is None:
            raise KeyError("no recorded response for this prompt; re-record with --record")
        return Response(**entry["response"])


class Recorder:
    """Wraps a real provider and writes every call to a cassette."""

    def __init__(self, inner, path):
        self.inner, self.path, self.data = inner, Path(path), {}

    def complete(self, system, user):
        r = self.inner.complete(system, user)
        self.data[call_key(system, user)] = {"input": user[:80], "response": asdict(r)}
        return r

    def save(self):
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.path.write_text(json.dumps(self.data, indent=2, ensure_ascii=False) + "\n")


REAL = {"anthropic": Anthropic, "gemini": Gemini, "openai": OpenAI}
