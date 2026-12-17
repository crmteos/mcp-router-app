"""OpenAI-compatible HTTP bridge for the routing coder chat UI."""
import json
import os
import secrets
import time
from http.server import BaseHTTPRequestHandler

BRIDGE_KEY = os.environ.get("CODER_CHAT_KEY", "")
MODEL_ID = os.environ.get("CODER_CHAT_MODEL", "litellm-routing-coder")
MAX_BODY = 1_000_000


def authorize(headers):
    expected = os.environ.get("CODER_CHAT_KEY", BRIDGE_KEY)
    if not expected:
        return False
    token = headers.get("Authorization", "").removeprefix("Bearer ").strip()
    return secrets.compare_digest(token, expected)


def message_text(messages):
    return "\n".join(str(m.get("content", "")) for m in messages
                      if isinstance(m, dict) and m.get("role") in {"user", "assistant"})


def openai_response(content, model=MODEL_ID, usage=None):
    return {"id": "chatcmpl-" + secrets.token_hex(12), "object": "chat.completion",
            "created": int(time.time()), "model": model,
            "choices": [{"index": 0, "message": {"role": "assistant", "content": content}, "finish_reason": "stop"}],
            "usage": usage or {"prompt_tokens": 0, "completion_tokens": 0, "total_tokens": 0}}


def handle_chat(payload, responder):
    if not isinstance(payload, dict) or not isinstance(payload.get("messages"), list):
        raise ValueError("messages must be an array")
    prompt = message_text(payload["messages"])
    answer = responder(prompt)
    return openai_response(answer, payload.get("model") or MODEL_ID)


class OpenAICompatMixin:
    def _json(self, status, payload):
        data = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(data)

    def _error(self, status, message, code=None):
        return self._json(status, {"error": {"message": message, "type": "invalid_request_error", "code": code}})

    def _authorized(self):
        return authorize(self.headers)

    def _read_payload(self):
        try:
            length = int(self.headers.get("Content-Length", "0"))
        except ValueError:
            raise ValueError("invalid content length")
        if length < 1 or length > MAX_BODY:
            raise ValueError("request body missing or too large")
        return json.loads(self.rfile.read(length))

    def do_GET(self):
        if self.path == "/v1/models":
            if not self._authorized():
                return self._error(401, "A valid coder chat API key is required", "invalid_api_key")
            return self._json(200, {"object": "list", "data": [{"id": MODEL_ID, "object": "model", "created": int(time.time()), "owned_by": "mcp-router-app"}]})
        return super().do_GET()

    def do_POST(self):
        if self.path != "/v1/chat/completions":
            return super().do_POST()
        if not self._authorized():
            return self._error(401, "A valid coder chat API key is required", "invalid_api_key")
        try:
            payload = self._read_payload()
            if payload.get("stream"):
                answer = self.server.chat_responder(message_text(payload.get("messages", [])))
                chunks = [answer[i:i+96] for i in range(0, len(answer), 96)] or [""]
                self.send_response(200)
                self.send_header("Content-Type", "text/event-stream; charset=utf-8")
                self.send_header("Cache-Control", "no-cache")
                self.send_header("Connection", "keep-alive")
                self.end_headers()
                rid = "chatcmpl-" + secrets.token_hex(12)
                for chunk in chunks:
                    event = {"id": rid, "object": "chat.completion.chunk", "created": int(time.time()),
                             "model": payload.get("model") or MODEL_ID,
                             "choices": [{"index": 0, "delta": {"content": chunk}, "finish_reason": None}]}
                    self.wfile.write(b"data: " + json.dumps(event, ensure_ascii=False).encode() + b"\n\n")
                    self.wfile.flush()
                self.wfile.write(b"data: [DONE]\n\n")
                self.wfile.flush()
                return
            response = handle_chat(payload, self.server.chat_responder)
            return self._json(200, response)
        except ValueError as exc:
            return self._error(400, str(exc))
        except Exception as exc:
            return self._error(502, "coder agent request failed: " + type(exc).__name__)
