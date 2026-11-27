import json
import tomllib

import mcpshare


def test_codex_tool_policies_round_trip(tmp_path):
    path = tmp_path / "config.toml"
    path.write_text(
        '[mcp_servers.argent]\ncommand = "argent"\n[mcp_servers.argent.tools.tap]\napproval_mode = "approve"\n'
    )
    servers = mcpshare.read_codex(path)
    assert servers["argent"]["tools"] == {"tap": {"approval_mode": "approve"}}
    mcpshare.write_codex(path, servers)
    assert tomllib.loads(path.read_text())["mcp_servers"]["argent"]["tools"]["tap"] == {"approval_mode": "approve"}


def test_target_overrides_and_pull_round_trip(tmp_path):
    source = tmp_path / "master"
    codex = tmp_path / "codex"
    claude = tmp_path / "claude"
    codex.mkdir()
    claude.mkdir()
    cfg = {
        "source": str(source),
        "init-source": ["codex", "claude"],
        "targets": {"codex": {"path": str(codex)}, "claude": {"path": str(claude)}},
    }
    master = {
        "mcpServers": {
            "rootly": {
                "url": "https://example.com",
                "x-mcpshare": {
                    "codex": {"bearer_token_env_var": "ROOTLY_API_TOKEN"},
                    "claude": {"headers": {"Authorization": "Bearer ${ROOTLY_API_TOKEN}"}},
                },
            }
        }
    }
    mcpshare.save_master(str(source), master)
    assert mcpshare.distribute(cfg, master) == []
    c = tomllib.loads((codex / "config.toml").read_text())["mcp_servers"]["rootly"]
    a = json.loads((claude / ".claude.json").read_text())["mcpServers"]["rootly"]
    assert c == {"url": "https://example.com", "bearer_token_env_var": "ROOTLY_API_TOKEN"}
    assert a == {
        "type": "http",
        "url": "https://example.com",
        "headers": {"Authorization": "Bearer ${ROOTLY_API_TOKEN}"},
    }
    assert mcpshare.collect(cfg, interactive=False) == master


def test_empty_values_and_home_paths(tmp_path, monkeypatch):
    monkeypatch.setenv("HOME", str(tmp_path))
    assert mcpshare._configs_equal({"command": "x"}, {"command": "x", "args": [], "env": {}})
    assert mcpshare.resolve_target_path("codex", "~/.codex") == tmp_path / ".codex/config.toml"
    assert mcpshare.disabled_file_path("~/.config/mcpshare") == tmp_path / ".config/mcpshare/mcp.disabled.yaml"


def test_target_override_removes_shared_field_and_hides_metadata(tmp_path):
    source = tmp_path / "source"
    target = tmp_path / "codex"
    config = {"source": str(source), "targets": {"codex": {"path": str(target)}}}
    master = {"mcpServers": {"test": {"command": "echo", "args": ["shared"], "x-mcpshare": {"codex": {"args": None}}}}}
    assert mcpshare.distribute(config, master) == []
    result = tomllib.loads((target / "config.toml").read_text())["mcp_servers"]["test"]
    assert result == {"command": "echo"}


def test_disabling_codex_does_not_disable_claude(tmp_path):
    source = tmp_path / "source"
    config = {
        "source": str(source),
        "targets": {"codex": {"path": str(tmp_path / "codex")}, "claude": {"path": str(tmp_path / "claude")}},
    }
    master = {"mcpServers": {"test": {"command": "echo"}}}
    mcpshare.save_disabled(str(source), {"codex": ["test"]})
    assert mcpshare.distribute(config, master) == []
    assert tomllib.loads((tmp_path / "codex/config.toml").read_text())["mcp_servers"]["test"]["enabled"] is False
    assert "test" in json.loads((tmp_path / "claude/.claude.json").read_text())["mcpServers"]


def test_noninteractive_pull_retains_override_when_target_has_literal_secret(tmp_path):
    source = tmp_path / "source"
    target = tmp_path / "claude"
    target.mkdir()
    config = {"source": str(source), "init-source": ["claude"], "targets": {"claude": {"path": str(target)}}}
    master = {
        "mcpServers": {
            "remote": {
                "url": "https://example.com",
                "x-mcpshare": {"claude": {"headers": {"Authorization": "Bearer ${TOKEN}"}}},
            }
        }
    }
    mcpshare.save_master(str(source), master)
    (target / ".claude.json").write_text(
        json.dumps(
            {
                "mcpServers": {
                    "remote": {
                        "type": "http",
                        "url": "https://example.com",
                        "headers": {"Authorization": "Bearer literal-secret"},
                    }
                }
            }
        )
    )
    assert mcpshare.collect(config, interactive=False) == master
