#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
import shutil
from pathlib import Path


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--config", required=True, type=Path)
    parser.add_argument("--token-file", required=True, type=Path)
    parser.add_argument("--agent", required=True, type=Path)
    parser.add_argument("--port", required=True, type=int)
    parser.add_argument("--model-registry", type=Path)
    args = parser.parse_args()

    config = json.loads(args.config.read_text(encoding="utf-8-sig"))
    tools = config.setdefault("tools", {})
    for tool_name in (
        "append_file", "edit_file", "find_skills", "install_skill", "list_dir",
        "load_image", "message", "read_file", "send_file", "send_tts", "spawn",
        "spawn_status", "subagent", "web_fetch", "write_file",
    ):
        tools.setdefault(tool_name, {})["enabled"] = False
    tools.setdefault("web", {})["enabled"] = False
    tools.setdefault("cron", {})["enabled"] = False
    tools.setdefault("cron", {})["allow_command"] = False
    tools.setdefault("exec", {})["enabled"] = False
    tools.setdefault("exec", {})["allow_remote"] = False
    tools.setdefault("skills", {})["enabled"] = False
    mcp = tools.setdefault("mcp", {})
    mcp["enabled"] = True
    servers = mcp.setdefault("servers", {})
    servers["desktop"] = {
        "enabled": True,
        "deferred": False,
        "type": "http",
        "url": f"http://host.docker.internal:{args.port}/mcp",
        "headers": {
            "X-Desktop-Bridge-Token": args.token_file.read_text(encoding="ascii").strip()
        },
    }

    if args.model_registry:
        registry = json.loads(args.model_registry.read_text(encoding="utf-8-sig"))
        local_models = [
            item
            for item in registry.get("models", [])
            if item.get("provider") == "openai-compatible-local"
            and item.get("id") in {"A1-Smart", "A1-Balanced", "A1-Fast"}
        ]
        if not local_models:
            raise ValueError("AI_NEW registry has no openai-compatible-local models")

        names = {item["id"] for item in local_models}
        configured = {
            item.get("model_name"): item
            for item in config.setdefault("model_list", [])
            if item.get("model_name") not in names
        }
        fallbacks = {
            "A1-Smart": ["A1-Balanced", "A1-Fast"],
            "A1-Balanced": ["A1-Fast"],
        }
        for item in local_models:
            entry = {
                "model_name": item["id"],
                "provider": "vllm",
                "model": item["model"],
                "api_base": item["base_url"],
                "request_timeout": 45,
                "enabled": item["id"] != "A1-Smart",
                "extra_body": {"tool_choice": "none"},
            }
            if item["id"] in fallbacks:
                entry["fallbacks"] = fallbacks[item["id"]]
            configured[item["id"]] = entry
        configured["Codex-API"] = {
            "model_name": "Codex-API",
            "provider": "openai",
            "model": "gpt-5.3-codex",
            "api_base": "https://api.openai.com/v1",
            "api_keys": [],
            "request_timeout": 180,
        }
        config["model_list"] = list(configured.values())
        defaults = config.setdefault("agents", {}).setdefault("defaults", {})
        defaults["model_name"] = "A1-Balanced"
        # The current local VLLM routes advertise a 4096-token total window.
        # Keep enough room for the desktop tool schemas and OSKVM agent prompt.
        defaults["max_tokens"] = 256
        defaults["max_tool_iterations"] = 20
    shutil.copy2(args.config, args.config.with_suffix(".json.bak"))
    args.config.write_text(json.dumps(config, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    workspace = args.config.parent / "workspace"
    workspace.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(args.agent, workspace / "AGENT.md")
    print('Configured MCP server "desktop", AI_NEW local models, and AGENT.md.')
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
