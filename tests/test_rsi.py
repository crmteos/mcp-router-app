import importlib.util
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

MODULE = Path(__file__).resolve().parents[1] / "rsi" / "verify_result.py"
spec = importlib.util.spec_from_file_location("rsi_verifier", MODULE)
verifier = importlib.util.module_from_spec(spec)
spec.loader.exec_module(verifier)
AGENT_MODULE = Path(__file__).resolve().parents[1] / "agent.py"
agent_spec = importlib.util.spec_from_file_location("rsi_agent", AGENT_MODULE)
agent = importlib.util.module_from_spec(agent_spec)
agent_spec.loader.exec_module(agent)


class RSIVerifierTests(unittest.TestCase):
    def test_accepts_pass_with_evidence_and_checks(self):
        result = verifier.verify({"result": "PASS", "evidence": "pytest output", "checks": ["test passed"]})
        self.assertEqual(result["verdict"], "ACCEPTED_RESULT")

    def test_rejects_pass_without_checks(self):
        result = verifier.verify({"result": "PASS", "evidence": "claim only"})
        self.assertEqual(result["verdict"], "REJECT")

    def test_infrastructure_error_is_not_pass_or_fail(self):
        result = verifier.verify({"result": "ERROR", "evidence": "sandbox runtime unavailable"})
        self.assertEqual(result["result"], "ERROR")
        self.assertNotEqual(result["verdict"], "PASS")

    def test_rejects_empty_evidence_and_unknown_verdict(self):
        self.assertEqual(verifier.verify({"result": "PASS", "evidence": "", "checks": ["x"]})["verdict"], "REJECT")
        self.assertEqual(verifier.verify({"result": "DONE", "evidence": "x"})["verdict"], "REJECT")

    def test_agent_cannot_self_assert_host_verified_experiment(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            (root / "sandbox/runs").mkdir(parents=True)
            (root / "sandbox/runs/candidate-result.json").write_text(json.dumps({
                "independent_verdict": "PENDING", "candidate_output": {"result": "PASS"}
            }), encoding="utf-8")
            with patch.object(agent, "ROOT", root):
                with self.assertRaises(ValueError):
                    agent.safe_path("memory/verified_lessons.jsonl")
                with self.assertRaises(ValueError):
                    agent.safe_path("sandbox/runs/candidate-result.json")


if __name__ == "__main__":
    unittest.main()
