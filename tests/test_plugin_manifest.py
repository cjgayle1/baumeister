"""The Claude Code plugin manifests, as the marketplace and the rule hold them.

The repository is the marketplace and its one plugin. Step 3's rule says the plugin's components
are `skills/baumeister/` and `agents/` and nothing else, so neither manifest names component
paths and no other component directory sits at the repository root (I13, P4 D14).
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Final, cast

import baumeister
from baumeister.reference import SKILL_DIR

REPO: Final = Path(__file__).resolve().parent.parent
MARKETPLACE: Final = REPO / ".claude-plugin" / "marketplace.json"
PLUGIN: Final = REPO / ".claude-plugin" / "plugin.json"
COMPONENT_KEYS: Final = frozenset({"skills", "agents", "commands", "hooks", "mcpServers"})


def marketplace() -> dict[str, object]:
    return json.loads(MARKETPLACE.read_text(encoding="utf-8"))


def plugin() -> dict[str, object]:
    return json.loads(PLUGIN.read_text(encoding="utf-8"))


def test_both_manifests_parse() -> None:
    assert marketplace()
    assert plugin()


def test_the_marketplace_lists_one_plugin_matching_the_manifest() -> None:
    plugins = cast(list[object], marketplace()["plugins"])
    assert len(plugins) == 1
    entry = cast(dict[str, object], plugins[0])
    assert entry["name"] == plugin()["name"] == "baumeister"
    assert entry["source"] == "./"


def test_the_plugin_version_tracks_the_package_version() -> None:
    assert plugin()["version"] == baumeister.__version__


def test_neither_manifest_names_component_paths() -> None:
    for key in COMPONENT_KEYS:
        assert key not in marketplace()
        assert key not in plugin()


def test_the_skill_the_plugin_carries_exists() -> None:
    assert (SKILL_DIR / "SKILL.md").is_file()


def test_no_other_component_directory_at_the_repository_root() -> None:
    assert not (REPO / "commands").exists()
    assert not (REPO / "hooks").exists()
    assert not (REPO / ".mcp.json").exists()
