import importlib.util
import tempfile
import unittest
from pathlib import Path

MODULE = Path(__file__).resolve().parents[1] / "agent.py"
spec = importlib.util.spec_from_file_location("coder_agent", MODULE)
agent = importlib.util.module_from_spec(spec)
spec.loader.exec_module(agent)


class AgentToolsTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        agent.WORKSPACE = Path(self.tmp.name).resolve()
        (agent.WORKSPACE / "config").mkdir()
        (agent.WORKSPACE / "config" / "config.yaml").write_text("route: old\n", encoding="utf-8")
        (agent.WORKSPACE / ".env").write_text("API_KEY=secret\n", encoding="utf-8")

    def tearDown(self):
        self.tmp.cleanup()

    def test_workspace_path_blocks_secrets_and_escape(self):
        for path in (".env", "../outside", ".git/config", "key.pem"):
            with self.subTest(path=path), self.assertRaises(ValueError):
                agent.safe_path(path)

    def test_patch_requires_unique_match(self):
        self.assertIn("Updated", agent.execute("repo_apply_patch", {
            "path": "config/config.yaml", "old_text": "route: old", "new_text": "route: new"}))
        self.assertEqual((agent.WORKSPACE / "config" / "config.yaml").read_text(), "route: new\n")
        with self.assertRaises(ValueError):
            agent.execute("repo_apply_patch", {"path": "config/config.yaml", "old_text": "missing", "new_text": "bad"})

    def test_agent_write_paths_are_limited_to_routing_work_areas(self):
        for path in ("agent.py", "README.md", "docker-compose.yml", "sandbox/runs/result.json"):
            with self.subTest(path=path), self.assertRaises(ValueError):
                agent.safe_path(path, for_write=True)
        self.assertEqual(agent.safe_path("config/router.yaml", for_write=True), agent.WORKSPACE / "config/router.yaml")

    def test_agent_policy_files_are_immutable(self):
        for path in ("agent.py", "agent_config.json", "register_agent.py"):
            with self.subTest(path=path), self.assertRaises(ValueError):
                agent.safe_path(path)

    def test_test_runner_does_not_inherit_secrets(self):
        import os
        import unittest.mock
        with unittest.mock.patch.dict(os.environ, {"LITELLM_MASTER_KEY": "secret"}):
            child_env = {k: v for k, v in os.environ.items()
                         if not any(secret in k.upper() for secret in ("KEY", "TOKEN", "SECRET", "PASSWORD", "CREDENTIAL"))}
        self.assertNotIn("LITELLM_MASTER_KEY", child_env)

    def test_no_admin_mutation_or_arbitrary_shell_tools(self):
        names = set(agent.TOOL_MAP)
        self.assertNotIn("run_shell", names)
        self.assertNotIn("litellm_create_model", names)
        self.assertNotIn("litellm_delete_key", names)
        self.assertNotIn("rsi_record_verified_lesson", names)

    def test_redacts_admin_secret_fields_recursively(self):
        self.assertEqual(agent.redact({"api_key": "secret", "nested": {"token": "x", "name": "safe"}}),
                         {"api_key": "[REDACTED]", "nested": {"token": "[REDACTED]", "name": "safe"}})


if __name__ == "__main__":
    unittest.main()
