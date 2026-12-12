from __future__ import annotations

import hashlib
import json
import os
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any

SCHEMA_VERSION = "campaign-brief-v1"
MAX_BRIEF_CHARS = 18_000
PROMPTS_DIRECTORY = Path(__file__).resolve().parents[2] / "prompts"
PROMPT = (PROMPTS_DIRECTORY / "brief_strategy_normalizer.md").read_text(encoding="utf-8").strip()
SCHEMA: dict[str, Any] = json.loads(
    (PROMPTS_DIRECTORY / "brief_strategy.schema.json").read_text(encoding="utf-8")
)

PROPERTIES = SCHEMA["properties"]
MAX_SUMMARY_CHARS = PROPERTIES["summary"]["maxLength"]
MAX_RULE_CHARS = PROPERTIES["primary_metric"]["maxLength"]
MAX_EXCERPTS = PROPERTIES["source_excerpts"]["maxItems"]
MAX_EXCERPT_CHARS = PROPERTIES["source_excerpts"]["items"]["maxLength"]


def load_project_env(project_root: Path) -> None:
    """Load simple KEY=VALUE entries without overriding process environment."""
    env_file = project_root / ".env"
    if not env_file.is_file():
        return
    for line in env_file.read_text(encoding="utf-8").splitlines():
        stripped = line.strip()
        if not stripped or stripped.startswith("#") or "=" not in stripped:
            continue
        key, value = stripped.split("=", 1)
        key = key.strip()
        if key and key not in os.environ:
            os.environ[key] = value.strip().strip("\"'")


class OpenAIBriefNormalizer:
    """Extract stable campaign-brief rules using OpenAI strict Structured Outputs."""

    enabled = True

    def __init__(self, cache_path: Path, model: str, api_key: str, timeout: int = 45):
        self.cache_path, self.model, self.api_key, self.timeout = cache_path, model, api_key, timeout
        self.usage = {"provider": "OpenAI", "model": model, "calls": 0, "input_tokens": 0, "output_tokens": 0}
        self.cache = self._read_cache()
        self.last_http_status: int | None = None
        self.last_error: str | None = None

    def _read_cache(self) -> dict[str, Any]:
        try:
            return json.loads(self.cache_path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            return {}

    def _cache_key(self, campaign_id: str, brief: str) -> str:
        cache_context = json.dumps(
            {
                "model": self.model,
                "schema_version": SCHEMA_VERSION,
                "prompt": PROMPT,
                "schema": SCHEMA,
                "campaign_id": campaign_id,
                "brief": brief,
            },
            ensure_ascii=False,
            sort_keys=True,
        )
        return hashlib.sha256(cache_context.encode("utf-8")).hexdigest()

    def _write_cache(self) -> None:
        self.cache_path.parent.mkdir(parents=True, exist_ok=True)
        self.cache_path.write_text(
            json.dumps(self.cache, ensure_ascii=False, indent=2),
            encoding="utf-8",
            newline="\n",
        )

    def _validate(self, result: Any, campaign_id: str, brief: str) -> dict[str, Any]:
        if not isinstance(result, dict) or result.get("campaign_id") != campaign_id:
            raise ValueError("Structured response has wrong campaign_id or shape")
        if set(result) != set(SCHEMA["properties"]):
            raise ValueError("Structured response keys differ from the strict schema")
        if result["summary"] is not None and not isinstance(result["summary"], str):
            raise ValueError("Invalid summary type")
        for key, limit in (("summary", MAX_SUMMARY_CHARS), ("primary_metric", MAX_RULE_CHARS), ("qualifying_outcome", MAX_RULE_CHARS), ("deduplication_rule", MAX_RULE_CHARS), ("return_treatment", MAX_RULE_CHARS)):
            value = result[key]
            if value is not None and (not isinstance(value, str) or len(value) > limit):
                raise ValueError(f"Invalid string length/type for {key}")
        for key in ("ambiguities", "source_excerpts"):
            limit = MAX_EXCERPTS if key == "source_excerpts" else 8
            item_limit = MAX_EXCERPT_CHARS if key == "source_excerpts" else MAX_RULE_CHARS
            if not isinstance(result[key], list) or len(result[key]) > limit or any(not isinstance(item, str) or len(item) > item_limit for item in result[key]):
                raise ValueError(f"Invalid array length for {key}")
        if any(not isinstance(item, str) or len(item) > MAX_EXCERPT_CHARS or item not in brief for item in result["source_excerpts"]):
            raise ValueError("A source excerpt is not an exact bounded substring of the brief")
        if not isinstance(result["settlement_required"], bool) or not isinstance(result["status"], str) or result["status"] not in ("extracted", "needs_review"):
            raise ValueError("Invalid settlement/status field")
        if result["outcome_unit"] is not None and (not isinstance(result["outcome_unit"], str) or len(result["outcome_unit"]) > 80):
            raise ValueError("Invalid outcome unit")
        hours = result["attribution_window_hours"]
        if hours is not None and (isinstance(hours, bool) or not isinstance(hours, int) or not 1 <= hours <= 8760):
            raise ValueError("Invalid attribution window")
        return result

    def normalize(
        self,
        campaign_id: str,
        brief: str,
        *,
        use_cache: bool = True,
        cache_response: bool = True,
    ) -> dict[str, Any]:
        self.last_http_status = None
        self.last_error = None
        if len(brief) > MAX_BRIEF_CHARS:
            brief = brief[:MAX_BRIEF_CHARS]
        digest = self._cache_key(campaign_id, brief)
        if use_cache and digest in self.cache:
            cached = self.cache[digest]
            return self._validate(cached, campaign_id, brief)
        if use_cache:
            legacy_digest = hashlib.sha256(
                (self.model + "\0" + PROMPT + "\0" + campaign_id + "\0" + brief).encode("utf-8")
            ).hexdigest()
            if legacy_digest in self.cache:
                cached = self._validate(self.cache.pop(legacy_digest), campaign_id, brief)
                self.cache[digest] = cached
                if cache_response:
                    self._write_cache()
                return cached
        payload = {
            "model": self.model,
            "store": False,
            "instructions": PROMPT,
            "input": json.dumps({"campaign_id": campaign_id, "brief": brief}, ensure_ascii=False),
            "text": {"format": {"type": "json_schema", "name": "campaign_brief_strategy", "strict": True, "schema": SCHEMA}},
            "max_output_tokens": 1200,
        }
        request = urllib.request.Request("https://api.openai.com/v1/responses", data=json.dumps(payload).encode("utf-8"), headers={"Authorization": f"Bearer {self.api_key}", "Content-Type": "application/json"}, method="POST")
        try:
            with urllib.request.urlopen(request, timeout=self.timeout) as response:
                self.last_http_status = response.status
                response_payload = json.loads(response.read().decode("utf-8"))
        except urllib.error.HTTPError as exc:
            self.last_http_status = exc.code
            try:
                error_payload = json.loads(exc.read(8192).decode("utf-8"))
                error = error_payload.get("error", {})
                message = str(error.get("message", ""))[:400]
                error_code = error.get("code") or error.get("type")
                detail = f" {error_code}: {message}" if error_code or message else ""
            except (UnicodeDecodeError, json.JSONDecodeError, AttributeError):
                detail = ""
            self.last_error = f"HTTP {exc.code}{detail}"
            raise RuntimeError(self.last_error) from None
        except (urllib.error.URLError, TimeoutError, json.JSONDecodeError) as exc:
            if isinstance(exc, urllib.error.URLError):
                reason = exc.reason
                self.last_error = f"Network error: {type(reason).__name__}" if reason else "Network error"
            else:
                self.last_error = type(exc).__name__
            raise RuntimeError(f"OpenAI brief normalization failed ({self.last_error})") from None
        self.usage["calls"] += 1
        usage = response_payload.get("usage") or {}
        self.usage["input_tokens"] += int(usage.get("input_tokens", 0))
        self.usage["output_tokens"] += int(usage.get("output_tokens", 0))
        if response_payload.get("status") == "incomplete":
            raise RuntimeError("OpenAI returned an incomplete structured response")
        content = [part.get("text", "") for item in response_payload.get("output", []) if item.get("type") == "message" for part in item.get("content", []) if part.get("type") == "output_text"]
        if not content:
            raise RuntimeError("OpenAI returned no structured output text")
        try:
            normalized = self._validate(json.loads("".join(content)), campaign_id, brief)
        except (ValueError, json.JSONDecodeError) as exc:
            raise RuntimeError(f"OpenAI structured response rejected ({type(exc).__name__})") from None
        if cache_response:
            self.cache[digest] = normalized
            self._write_cache()
        return normalized
