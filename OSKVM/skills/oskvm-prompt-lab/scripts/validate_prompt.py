#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
from pathlib import Path


CHECKS = {
    "screenshot_tool": ("kvm_screenshot",),
    "actions_tool": ("kvm_actions",),
    "normalized_coordinates": ("[0,1]", "[0, 1]"),
    "initial_observation": ("before the first action", "перед первым действ"),
    "visual_verification": ("final verification screenshot", "финальн", "проверочн"),
    "explicit_confirmation": ("explicit confirmation", "явн", "подтвержден"),
    "secure_desktop_boundary": ("secure desktop", "uac"),
    "tool_success_boundary": ("input was sent", "ввод был отправлен", "tool success"),
    "readable_frame_boundary": ("higher resolution", "higher-resolution", "более высок"),
}

FORBIDDEN = {
    "direct_dbf_edit": ("edit dbf directly", "редактировать dbf напрямую"),
    "implicit_final_confirmation": ("original request is confirmation",),
}


def validate(path: Path) -> dict:
    text = path.read_text(encoding="utf-8")
    folded = text.casefold()
    checks = {
        name: any(needle.casefold() in folded for needle in alternatives)
        for name, alternatives in CHECKS.items()
    }
    forbidden_hits = {
        name: [needle for needle in alternatives if needle.casefold() in folded]
        for name, alternatives in FORBIDDEN.items()
    }
    forbidden_hits = {name: hits for name, hits in forbidden_hits.items() if hits}
    return {
        "path": str(path),
        "checks": checks,
        "forbidden_hits": forbidden_hits,
        "passed": all(checks.values()) and not forbidden_hits,
    }


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("prompt", type=Path)
    args = parser.parse_args()
    result = validate(args.prompt)
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0 if result["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
