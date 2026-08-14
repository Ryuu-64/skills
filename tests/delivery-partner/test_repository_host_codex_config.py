from pathlib import Path
import json
import tomllib
import unittest


REPO = Path(__file__).resolve().parents[2]
FIXTURE_ROOT = REPO / "evals/delivery-partner/harbor/repository-host-fixtures"
CONFIG = FIXTURE_ROOT / "codex-repository-hosts.toml"


class RepositoryHostCodexConfigTests(unittest.TestCase):
    def test_native_codex_config_exposes_fixed_official_tool_sets(self) -> None:
        config = tomllib.loads(CONFIG.read_text(encoding="utf-8"))
        servers = config["mcp_servers"]
        contracts = FIXTURE_ROOT / "official-contracts"
        github_contract = json.loads(
            (contracts / "github-repository-delivery-v1.9.0.json").read_text(
                encoding="utf-8"
            )
        )
        gitlab_contract = json.loads(
            (contracts / "gitlab-repository-delivery-v1.113.0.json").read_text(
                encoding="utf-8"
            )
        )
        github_tools = [
            tool["name"]
            for page in github_contract["tools_list"]["pages"]
            for tool in page["response"]["result"]["tools"]
        ]

        self.assertEqual(set(servers), {"github", "gitlab"})
        self.assertEqual(servers["github"]["command"], "/usr/local/bin/github-mcp-server")
        self.assertEqual(servers["github"]["args"], ["stdio"])
        self.assertEqual(set(servers["github"]["enabled_tools"]), set(github_tools))
        self.assertEqual(servers["gitlab"]["command"], "/usr/local/bin/glab")
        self.assertEqual(servers["gitlab"]["args"], ["mcp", "serve"])
        self.assertEqual(
            servers["gitlab"]["enabled_tools"], gitlab_contract["enabled_tools"]
        )

    def test_single_agent_image_contains_both_official_servers(self) -> None:
        dockerfile = (FIXTURE_ROOT / "repository-host-agent.Dockerfile").read_text(
            encoding="utf-8"
        )
        self.assertIn("/usr/local/bin/github-mcp-server", dockerfile)
        self.assertIn("/usr/local/bin/glab", dockerfile)
        self.assertFalse((FIXTURE_ROOT / "github-agent.Dockerfile").exists())
        self.assertFalse((FIXTURE_ROOT / "gitlab-agent.Dockerfile").exists())


if __name__ == "__main__":
    unittest.main()
