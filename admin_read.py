"""Host-side LiteLLM Admin API read-only client; never mounted into the agent container."""
import argparse
import json
import os
import urllib.parse
import urllib.request

BASE = os.environ.get("LITELLM_BASE_URL", "http://127.0.0.1:4000").rstrip("/")
KEY = os.environ.get("LITELLM_READONLY_KEY", "")


def read(path, method="GET", payload=None):
    if not KEY:
        raise RuntimeError("Set LITELLM_READONLY_KEY; do not use the master key")
    data = None if payload is None else json.dumps(payload).encode()
    req = urllib.request.Request(BASE + path, data=data,
        headers={"Authorization": "Bearer " + KEY, "Accept": "application/json",
                 **({"Content-Type": "application/json"} if data is not None else {})}, method=method)
    with urllib.request.urlopen(req, timeout=20) as response:
        obj = json.loads(response.read(1_000_001))
    return redact(obj)


def redact(obj):
    if isinstance(obj, dict):
        return {k: "[REDACTED]" if k.lower() in {"key", "api_key", "token", "secret", "authorization"}
                else redact(v) for k, v in obj.items()}
    if isinstance(obj, list):
        return [redact(v) for v in obj]
    return obj


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("action", choices=["models", "spend", "keys"])
    parser.add_argument("--limit", type=int, default=50)
    parser.add_argument("--offset", type=int, default=0)
    args = parser.parse_args()
    if args.action == "models":
        result = read("/model/info")
    elif args.action == "spend":
        if not 1 <= args.limit <= 100 or args.offset < 0:
            parser.error("spend pagination range is invalid")
        query = urllib.parse.urlencode({"limit": args.limit, "offset": args.offset})
        result = read("/spend/logs?" + query)
    else:
        result = read("/key/list", "POST", {})
    print(json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
