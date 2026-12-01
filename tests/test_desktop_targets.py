import json

import mcpshare


def test_native_desktop_targets(tmp_path):
    config = {
        "source": str(tmp_path),
        "targets": {
            "cursor": {"path": str(tmp_path / "cursor")},
            "claude-desktop": {"path": str(tmp_path / "claude")},
        },
    }
    mcpshare.save_disabled(str(tmp_path), {"*": ["disabled"]})
    for tool, target in config["targets"].items():
        path = mcpshare.resolve_target_path(tool, target["path"])
        path.parent.mkdir()
        path.write_text(json.dumps({"preferences": {"keep": True}}))

    master = {"mcpServers": {
        "local": {"command": "~/.local/bin/mcp-auth", "args": ["rootly"], "startup_timeout_sec": 120},
        "remote": {"url": "https://example.com/mcp"},
        "disabled": {"command": "unused"},
    }}
    assert mcpshare.distribute(config, master) == []
    for tool, target in config["targets"].items():
        payload = json.loads(mcpshare.resolve_target_path(tool, target["path"]).read_text())
        assert payload["preferences"] == {"keep": True}
        assert payload["mcpServers"]["local"] == {
            "command": str(mcpshare.Path.home() / ".local/bin/mcp-auth"),
            "args": ["rootly"],
        }
        assert "disabled" not in payload["mcpServers"]
        assert ("remote" in payload["mcpServers"]) == (tool == "cursor")


def test_sync_and_pull_keeps_a_portable_command(tmp_path):
    config = {
        "source": str(tmp_path),
        "init-source": ["cursor"],
        "targets": {"cursor": {"path": str(tmp_path / "cursor")}},
    }
    master = {"mcpServers": {"example": {"command": "~/.local/bin/mcp-auth"}}}
    mcpshare.save_master(str(tmp_path), master)
    assert mcpshare.distribute(config, master) == []
    assert mcpshare.collect(config, interactive=False) == master
