import importlib.util
import json
import os
import unittest
from http.server import ThreadingHTTPServer
from threading import Thread
from unittest.mock import patch
from urllib.request import Request, urlopen
from urllib.error import HTTPError
from pathlib import Path

MODULE = Path(__file__).resolve().parents[1] / "openai_bridge.py"
spec = importlib.util.spec_from_file_location("openai_bridge_regression", MODULE)
bridge = importlib.util.module_from_spec(spec)
spec.loader.exec_module(bridge)
AGENT_MODULE = Path(__file__).resolve().parents[1] / "agent.py"
agent_spec = importlib.util.spec_from_file_location("chat_bridge_agent", AGENT_MODULE)
agent = importlib.util.module_from_spec(agent_spec)
agent_spec.loader.exec_module(agent)


class OpenAIChatIntegrationTests(unittest.TestCase):
    def setUp(self):
        self.server = ThreadingHTTPServer(("127.0.0.1", 0), agent.AgentHandler)
        self.server.chat_responder = lambda prompt: "coder reply: " + prompt
        self.thread = Thread(target=self.server.serve_forever, daemon=True)
        self.thread.start()
        self.base = f"http://127.0.0.1:{self.server.server_port}"
        self.key = "test-chat-key-only"
        self.patch = patch.dict(os.environ, {"CODER_CHAT_KEY": self.key})
        self.patch.start()

    def tearDown(self):
        self.patch.stop()
        self.server.shutdown()
        self.server.server_close()
        self.thread.join(timeout=2)

    def test_root_is_informative_and_health_works(self):
        with urlopen(self.base + "/", timeout=3) as response:
            page = json.load(response)
        self.assertEqual(page["service"], "LiteLLM Routing Coder")
        with urlopen(self.base + "/health", timeout=3) as response:
            self.assertEqual(json.load(response)["status"], "ok")

    def test_models_list_requires_key_and_publishes_chat_alias(self):
        request = Request(self.base + "/v1/models", headers={"Authorization": "Bearer " + self.key})
        with urlopen(request, timeout=3) as response:
            data = json.load(response)
        self.assertEqual(data["object"], "list")
        self.assertEqual(data["data"][0]["id"], bridge.MODEL_ID)
        with self.assertRaises(HTTPError) as caught:
            urlopen(self.base + "/v1/models", timeout=3)
        self.assertEqual(caught.exception.code, 401)

    def test_chat_completion_uses_openai_schema_and_returns_coder_response(self):
        payload = {"model": bridge.MODEL_ID,
                   "messages": [{"role": "user", "content": "hello"}]}
        req = Request(self.base + "/v1/chat/completions", data=json.dumps(payload).encode(),
                      headers={"Authorization": "Bearer " + self.key, "Content-Type": "application/json"},
                      method="POST")
        with urlopen(req, timeout=5) as response:
            result = json.load(response)
        self.assertEqual(result["object"], "chat.completion")
        self.assertEqual(result["model"], bridge.MODEL_ID)
        self.assertEqual(result["choices"][0]["message"]["content"], "coder reply: hello")


if __name__ == "__main__":
    unittest.main()
