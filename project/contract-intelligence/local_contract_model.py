"""Independent llama.cpp-compatible local transport. Disabled unless explicitly configured.

No OpenAI/remote fallback, no shared AI settings, no automatic model installation.
The configured artifact hash is checked on disk by the synthetic trial launcher;
the compatible server's alias alone cannot attest the loaded weights.
"""
from __future__ import annotations

import http.client
import re
import time

import legal_kb as kb
from model_eval import strict_json
from draft_protocol_v2 import strict_schema_ok

MAX_REQUEST_BYTES = 32_000
MAX_RESPONSE_BYTES = 262_144


class LocalContractModel:
    def __init__(self, port, alias, token, artifact_sha256, timeout=120, capture_synthetic=False):
        kb.need(type(port) is int and 1024 <= port <= 65535 and port != 8097,
                "INVALID_INDEPENDENT_MODEL_PORT")
        kb.need(type(alias) is str and bool(re.fullmatch(r"[A-Za-z0-9_.:/-]{1,120}", alias)), "INVALID_MODEL_ALIAS")
        kb.need(type(token) is str and bool(re.fullmatch(r"[\x21-\x7e]{24,256}", token)), "MODEL_TOKEN_MISSING_OR_INVALID")
        kb.need(type(artifact_sha256) is str and bool(re.fullmatch(r"[0-9a-f]{64}", artifact_sha256)), "MODEL_ARTIFACT_SHA_REQUIRED")
        kb.need(type(timeout) is int and 1 <= timeout <= 180, "INVALID_MODEL_TIMEOUT")
        self.port, self.alias, self._token, self.artifact_sha256, self.timeout = port, alias, token, artifact_sha256, timeout
        self.attempts = []
        self.capture_synthetic = capture_synthetic is True

    def _request(self, method, path, body=None):
        # Direct fixed loopback socket: no proxies, redirects or arbitrary URLs.
        conn = http.client.HTTPConnection("127.0.0.1", self.port, timeout=self.timeout)
        try:
            headers = {"Authorization": "Bearer " + self._token, "Accept": "application/json"}
            if body is not None: headers["Content-Type"] = "application/json"
            conn.request(method, path, body, headers)
            resp = conn.getresponse()
            kb.need(resp.status == 200, "MODEL_HTTP_" + str(resp.status))
            raw = resp.read(MAX_RESPONSE_BYTES + 1)
            kb.need(0 < len(raw) <= MAX_RESPONSE_BYTES, "MODEL_RESPONSE_SIZE_LIMIT")
            try: return strict_json(raw)
            except (ValueError, UnicodeError): raise kb.Blocked("MODEL_RESPONSE_INVALID_JSON") from None
        except (OSError, http.client.HTTPException):
            raise kb.Blocked("MODEL_LOOPBACK_CONNECTION_FAILED") from None
        finally:
            conn.close()

    def preflight(self):
        models = self._request("GET", "/v1/models")
        kb.need(type(models) is dict and type(models.get("data")) is list
                and any(type(m) is dict and m.get("id") == self.alias for m in models["data"]), "MODEL_ALIAS_NOT_AVAILABLE")

    def generate(self, stage, payload, schema, instructions, max_tokens):
        # Qwen chat templates use system for the developer instruction layer.
        # Data is always the separate user message, never concatenated into instructions.
        kb.need(type(max_tokens) is int and 1 <= max_tokens <= 4096, "MODEL_OUTPUT_LIMIT")
        request = {"model": self.alias, "temperature": 0, "seed": 103, "max_tokens": max_tokens,
                   "stream": False, "chat_template_kwargs": {"enable_thinking": False}, "reasoning_effort": "none",
                   "response_format": {"type": "json_object", "schema": schema},
                   "messages": [{"role": "system", "content": instructions},
                                {"role": "user", "content": kb.canonical(payload).decode("utf-8")}]}
        body = kb.canonical(request)
        kb.need(len(body) <= MAX_REQUEST_BYTES, "MODEL_INPUT_TOO_LARGE_NO_TRUNCATION")
        log = {"stage": stage, "requestSha256": kb.content_hash(request), "requestBytes": len(body), "status": "ATTEMPTED"}
        self.attempts.append(log)
        start = time.monotonic()
        if self.capture_synthetic: print(f"[MODEL] {stage} started; request={len(body)} bytes", flush=True)
        try:
            response = self._request("POST", "/v1/chat/completions", body)
            if self.capture_synthetic: log["syntheticRawResponse"] = response
            kb.need(type(response) is dict and response.get("model") == self.alias, "MODEL_IDENTITY_MISMATCH")
            choices = response.get("choices")
            kb.need(type(choices) is list and len(choices) == 1 and type(choices[0]) is dict, "MODEL_INVALID_CHOICES")
            choice = choices[0]; msg = choice.get("message")
            kb.need(choice.get("finish_reason") == "stop" and type(msg) is dict and msg.get("role") == "assistant"
                    and not msg.get("refusal") and not msg.get("tool_calls") and type(msg.get("content")) is str,
                    "MODEL_INCOMPLETE_OR_REFUSED")
            content = msg["content"]
            log["responseSha256"] = kb.content_hash(content)
            try: result = strict_json(content)
            except (ValueError, UnicodeError): raise kb.Blocked("MODEL_OUTPUT_INVALID_JSON") from None
            kb.need(strict_schema_ok(result, schema), "MODEL_OUTPUT_SCHEMA_MISMATCH")
            usage = response.get("usage")
            if type(usage) is dict:
                log["usage"] = {k: usage[k] for k in ("prompt_tokens", "completion_tokens", "total_tokens")
                                if type(usage.get(k)) is int and usage[k] >= 0}
            log["status"] = "PARSED_SCHEMA_ONLY"
            return result
        except kb.Blocked as exc:
            log["status"] = str(exc)
            raise
        finally:
            log["elapsedSeconds"] = round(time.monotonic() - start, 3)
            if self.capture_synthetic: print(f"[MODEL] {stage} {log['status']}; {log['elapsedSeconds']} seconds", flush=True)
