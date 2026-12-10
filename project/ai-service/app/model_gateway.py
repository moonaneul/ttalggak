"""Provider boundary. External approval is internal metadata, never a request field."""
from dataclasses import dataclass
from hashlib import sha256
from hmac import compare_digest
import json
import re
from time import monotonic
from typing import Protocol
from urllib.error import URLError
from urllib.request import Request

from pipeline import OPENER


@dataclass(frozen=True)
class ApprovedInput:
    purpose: str
    sensitivity: str
    local_allowed: bool
    external_allowed: bool
    synthetic: bool = False
    digest: str = ""


@dataclass(frozen=True)
class ModelResult:
    output: dict
    model_id: str
    elapsed_ms: int
    usage: dict
    cost_usd: float | None = None


class JsonProvider(Protocol):
    def generate(self, payload, schema, instructions, *, timeout: float) -> ModelResult: ...


class RouteDenied(ValueError):
    pass


class ProviderUnavailable(RuntimeError):
    pass


def canonical(value):
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode()


SENSITIVE = re.compile(
    r"(?:password|비밀번호|api[_ -]?key|access[_ -]?token|authorization|주민등록번호)\s*[:=]"
    r"|\b[\w.+-]+@[\w.-]+\.[a-z]{2,}\b|\b01[016789][- ]?\d{3,4}[- ]?\d{4}\b",
    re.IGNORECASE,
)


def model_route(approval, payload, route):
    if approval.sensitivity == "RESTRICTED":
        raise RouteDenied("AI processing denied")
    if route == "local" and approval.local_allowed:
        return "local"
    if (route != "external" or not approval.external_allowed or not approval.synthetic or
            approval.sensitivity != "PUBLIC" or approval.purpose != "SYNTHETIC_TECH_GUIDANCE"):
        raise RouteDenied("External processing denied")
    if (set(payload) != {"question", "references"} or not isinstance(payload["question"], str) or
            not isinstance(payload["references"], list) or not 1 <= len(payload["references"]) <= 5):
        raise RouteDenied("External field allowlist failed")
    for ref in payload["references"]:
        if (not isinstance(ref, dict) or set(ref) != {"id", "text"} or
                not all(isinstance(value, str) and value.strip() for value in ref.values())):
            raise RouteDenied("External reference shape failed")
    raw = canonical(payload)
    if (len(raw) > 4096 or SENSITIVE.search(raw.decode()) or
            not compare_digest(sha256(raw).hexdigest(), approval.digest)):
        raise RouteDenied("External payload approval mismatch")
    return "external"


V3_LOCAL = ApprovedInput("TEAM_V3", "CONFIDENTIAL", True, False)


class OpenAIJsonProvider:
    """An optional adapter. Its endpoint is fixed and no web tools are requested."""
    endpoint = "https://api.openai.com/v1/chat/completions"

    def __init__(self, token, model_id, *, opener=OPENER):
        if not token or not model_id:
            raise ValueError("External credentials and model must be configured independently")
        self.token = token
        self.model_id = model_id
        self.opener = opener

    def generate(self, payload, schema, instructions, *, timeout):
        started = monotonic()
        request = Request(self.endpoint, data=canonical({
            "model": self.model_id, "store": False, "max_completion_tokens": 600,
            "messages": [{"role": "system", "content": instructions},
                         {"role": "user", "content": canonical(payload).decode()}],
            "response_format": {"type": "json_schema", "json_schema": {
                "name": "analysis", "strict": True, "schema": schema}},
        }), headers={"Authorization": "Bearer " + self.token, "Content-Type": "application/json"})
        try:
            with self.opener.open(request, timeout=timeout) as response:
                data = json.loads(response.read(65_537))
            choice, = data["choices"]
            if choice["finish_reason"] != "stop":
                raise ValueError
            output = json.loads(choice["message"]["content"])
            if not isinstance(output, dict):
                raise ValueError
        except (URLError, OSError, ValueError, TypeError, KeyError):
            raise ProviderUnavailable("External provider could not return a valid result") from None
        usage = {key: value for key, value in data.get("usage", {}).items()
                 if key in {"prompt_tokens", "completion_tokens"} and type(value) is int and value >= 0}
        return ModelResult(output, str(data.get("model", self.model_id)), round((monotonic() - started) * 1000), usage)


EXTERNAL_GUIDE_SCHEMA = {
    "type": "object", "properties": {
        "guidance": {"type": "string"},
        "refs": {"type": "array", "items": {"type": "string"}},
    }, "required": ["guidance", "refs"], "additionalProperties": False,
}


def synthetic_guidance(approval, payload, provider: JsonProvider, *, timeout=15):
    model_route(approval, payload, "external")
    result = provider.generate(payload, EXTERNAL_GUIDE_SCHEMA,
                               "Use only the supplied synthetic technical references. Return their exact IDs.",
                               timeout=timeout)
    output = result.output
    allowed = {item["id"] for item in payload["references"]}
    refs = output.get("refs")
    if (set(output) != {"guidance", "refs"} or not isinstance(output["guidance"], str) or
            not 1 <= len(output["guidance"].strip()) <= 1200 or not isinstance(refs, list) or
            not refs or any(not isinstance(ref, str) or ref not in allowed for ref in refs) or
            len(refs) != len(set(refs)) or SENSITIVE.search(output["guidance"])):
        raise ProviderUnavailable("External response failed evidence validation")
    return result
