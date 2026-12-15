"""LLM-as-a-Judge scorer returning validated Pydantic JudgeVerdict objects."""

from __future__ import annotations

import json
import os
import re
from collections.abc import Callable

import httpx

from patchguard.config import JudgeConfig
from patchguard.judge.prompts import build_judge_messages
from patchguard.schemas import JudgeVerdict, TaskSpec

_JSON_BLOCK_RE = re.compile(r"```(?:json)?\s*\n(.*?)```", re.DOTALL | re.IGNORECASE)

ChatCompleter = Callable[[list[dict[str, str]]], str]


def _extract_json_object(raw_text: str) -> str:
    text = raw_text.strip()
    match = _JSON_BLOCK_RE.search(text)
    if match:
        text = match.group(1).strip()
    start = text.find("{")
    end = text.rfind("}")
    if start != -1 and end != -1 and end > start:
        return text[start : end + 1]
    return text


class JudgeScorer:
    """Scores passing diffs using a structured LLM-as-a-Judge rubric."""

    def __init__(
        self,
        config: JudgeConfig | None = None,
        completer: ChatCompleter | None = None,
    ) -> None:
        self.config = config or JudgeConfig()
        self._completer = completer

    def _default_complete(self, messages: list[dict[str, str]]) -> str:
        provider = self.config.provider.lower()
        if provider == "anthropic":
            api_key = os.getenv("ANTHROPIC_API_KEY", "")
            if not api_key:
                raise RuntimeError("ANTHROPIC_API_KEY is required to run Anthropic judge")
            base_url = (self.config.base_url or "https://api.anthropic.com").rstrip("/")
            system_msg = "\n".join(m["content"] for m in messages if m["role"] == "system")
            user_msgs = [m for m in messages if m["role"] != "system"]
            resp = httpx.post(
                f"{base_url}/v1/messages",
                headers={
                    "x-api-key": api_key,
                    "anthropic-version": "2023-06-01",
                    "content-type": "application/json",
                },
                json={
                    "model": self.config.model,
                    "max_tokens": self.config.max_tokens,
                    "temperature": self.config.temperature,
                    "system": system_msg,
                    "messages": user_msgs,
                },
                timeout=self.config.timeout_seconds,
            )
            resp.raise_for_status()
            data = resp.json()
            return "".join(block.get("text", "") for block in data.get("content", []))

        api_key = os.getenv("OPENAI_API_KEY", "")
        base_url = (
            self.config.base_url or os.getenv("OPENAI_BASE_URL") or "https://api.openai.com/v1"
        ).rstrip("/")
        if not api_key and "openai.com" in base_url:
            raise RuntimeError("OPENAI_API_KEY is required to run OpenAI judge")
        headers = {"Content-Type": "application/json"}
        if api_key:
            headers["Authorization"] = f"Bearer {api_key}"

        payload: dict = {
            "model": self.config.model,
            "messages": messages,
            "temperature": self.config.temperature,
            "max_tokens": self.config.max_tokens,
            "response_format": {"type": "json_object"},
        }
        resp = httpx.post(
            f"{base_url}/chat/completions",
            headers=headers,
            json=payload,
            timeout=self.config.timeout_seconds,
        )
        resp.raise_for_status()
        data = resp.json()
        return data["choices"][0]["message"]["content"]

    def score(self, task: TaskSpec, buggy_source: str, candidate_diff: str) -> JudgeVerdict:
        """Invoke the judge model and strictly validate output with JudgeVerdict."""
        messages = build_judge_messages(task, buggy_source, candidate_diff)
        fn = self._completer or self._default_complete
        raw = fn(messages)
        json_str = _extract_json_object(raw)
        parsed = json.loads(json_str)
        return JudgeVerdict.model_validate(parsed)
