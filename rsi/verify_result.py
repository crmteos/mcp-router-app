"""Independent verifier for experiment result artifacts."""
import json
from pathlib import Path

ALLOWED = {"PASS", "FAIL", "INCONCLUSIVE", "ERROR"}


def verify(payload):
    if not isinstance(payload, dict):
        return {"verdict": "REJECT", "reason": "result must be a JSON object"}
    status = payload.get("result")
    evidence = payload.get("evidence")
    if status not in ALLOWED:
        return {"verdict": "REJECT", "reason": "unknown result status"}
    if not isinstance(evidence, str) or not evidence.strip():
        return {"verdict": "REJECT", "reason": "evidence is required"}
    if status == "PASS" and not payload.get("checks"):
        return {"verdict": "REJECT", "reason": "PASS requires explicit checks"}
    return {"verdict": "ACCEPTED_RESULT", "result": status,
            "evidence": evidence[:2000], "checks": payload.get("checks", [])[:20]}


def main(path):
    try:
        data = json.loads(Path(path).read_text(encoding="utf-8-sig"))
    except Exception as exc:
        print(json.dumps({"verdict": "REJECT", "reason": type(exc).__name__}))
        raise SystemExit(2)
    result = verify(data)
    print(json.dumps(result, ensure_ascii=False))
    raise SystemExit(0 if result["verdict"] == "ACCEPTED_RESULT" else 2)


if __name__ == "__main__":
    import sys
    if len(sys.argv) != 2:
        raise SystemExit("usage: python rsi/verify_result.py <result.json>")
    main(sys.argv[1])
