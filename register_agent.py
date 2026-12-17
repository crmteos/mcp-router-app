"""Register this A2A agent in LiteLLM. Defaults to a dry-run; writes require opt-in."""
import json
import os
import sys
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent
CONFIG = json.loads((ROOT / "agent_config.json").read_text(encoding="utf-8"))
BASE = os.environ.get("LITELLM_BASE_URL", "http://127.0.0.1:4000").rstrip("/")
KEY = os.environ.get("LITELLM_MASTER_KEY", "")
PORT = int(os.environ.get("AGENT_PORT", "4020"))
NAME = CONFIG["name"]
URL = os.environ.get("AGENT_PUBLIC_URL", f"http://host.docker.internal:{PORT}/a2a")


def request(path, method="GET", payload=None):
    if not KEY:
        raise RuntimeError("LITELLM_MASTER_KEY required for registration only")
    data = None if payload is None else json.dumps(payload).encode()
    req = urllib.request.Request(BASE + path, data=data,
        headers={"Authorization": "Bearer " + KEY, "Content-Type": "application/json"}, method=method)
    with urllib.request.urlopen(req, timeout=20) as res:
        return json.load(res)


def registration_payload():
    return {"agent_name": NAME, "enabled": True, "execution_mode": "both",
        "agent_card_params": {"protocolVersion": "1.0", "name": NAME,
            "description": "GitOps-focused LiteLLM routing coder with repository tools and isolated RSI experiments.",
            "url": URL, "version": "1.0.0", "capabilities": {"streaming": False},
            "defaultInputModes": ["text"], "defaultOutputModes": ["text"],
            "skills": [{"id": "repository-coding", "name": "Repository coding and tests", "tags": ["coding", "gitops", "tests"]},
                       {"id": "litellm-routing", "name": "LiteLLM routing", "tags": ["litellm", "routing"]},
                       {"id": "rsi-experiments", "name": "Isolated RSI experiments", "tags": ["rsi", "sandbox"]}]},
        "litellm_params": {"custom_llm_provider": "a2a", "api_base": URL}}


def main():
    agents = request("/v1/agents")
    rows = agents.get("data", agents.get("value", [])) if isinstance(agents, dict) else agents
    existing = next((item for item in rows if isinstance(item, dict) and (item.get("agent_name") or item.get("name")) == NAME), None)
    operation = "update" if existing else "create"
    payload = registration_payload()
    print(json.dumps({"operation": operation, "agent_name": NAME, "payload": payload}, ensure_ascii=False, indent=2))
    if "--apply" not in sys.argv:
        print("DRY RUN: no changes made. Human operator must explicitly authorize any Admin API write.")
        return
    if os.environ.get("CONFIRM_LITELLM_AGENT_WRITE") != "YES":
        raise SystemExit("Set CONFIRM_LITELLM_AGENT_WRITE=YES after reviewing the payload.")
    if existing:
        agent_id = existing.get("agent_id") or existing.get("id")
        if not agent_id:
            raise SystemExit("Existing agent has no ID; refusing blind mutation.")
        result = request("/v1/agents/" + str(agent_id), "PATCH", payload)
    else:
        result = request("/v1/agents", "POST", payload)
    print(json.dumps({"result": result}, ensure_ascii=False))


if __name__ == "__main__":
    main()
