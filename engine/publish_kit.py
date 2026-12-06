#!/usr/bin/env python3
"""Generate publish metadata through ContentStudio's free-only Agent Hub."""
from __future__ import annotations

import argparse
import json
import os
import re
import sys
from typing import Any, Dict


def extract_publish_kit(raw: str, fallback_title: str) -> Dict[str, str]:
    text = str(raw or "").strip()
    text = re.sub(r"^\s*```(?:json)?\s*", "", text, flags=re.IGNORECASE)
    text = re.sub(r"\s*```\s*$", "", text)
    match = re.search(r"\{[\s\S]*\}", text)
    if not match:
        raise ValueError("Model tidak mengembalikan objek JSON.")
    data = json.loads(match.group(0))
    if not isinstance(data, dict):
        raise ValueError("Publish kit harus berupa objek JSON.")
    title = str(data.get("title") or fallback_title).strip()
    description = str(data.get("description") or "").strip()
    tags_value = data.get("tags") or ""
    tags = " ".join(str(item).strip() for item in tags_value) if isinstance(tags_value, list) else str(tags_value).strip()
    if not title or not description:
        raise ValueError("Judul atau deskripsi hasil AI kosong.")
    title = title[:70].rstrip()
    if len(description) > 1200:
        description = description[:1197].rstrip() + "..."
    tags = " ".join(re.findall(r"#[\w-]+", tags, flags=re.UNICODE))[:500]
    return {"title": title, "description": description, "tags": tags}


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--workspace", required=True)
    parser.add_argument("--prompt", required=True)
    args = parser.parse_args()

    try:
        from engine.runtime import get_workspaces_dir
        root = os.path.realpath(get_workspaces_dir())
        workspace_path = os.path.realpath(os.path.join(root, args.workspace))
        if not workspace_path.startswith(root + os.sep) or not os.path.isdir(workspace_path):
            raise ValueError("Workspace tidak valid.")

        from engine.llm_hub import run_agent_turn
        result = run_agent_turn(
            user_prompt=args.prompt,
            workspace=args.workspace,
            provider="auto",
            model=None,
            effort="low",
            mode="fast",
        )
        reply = str(result.get("reply") or "").strip()
        kit = extract_publish_kit(reply, args.workspace)
        print(json.dumps({
            "status": "ok",
            "publish_kit": kit,
            "provider": result.get("provider"),
            "model": result.get("model"),
        }, ensure_ascii=False))
        return 0
    except Exception as exc:
        print(json.dumps({"status": "error", "error": str(exc)[:500]}, ensure_ascii=False))
        return 0


if __name__ == "__main__":
    raise SystemExit(main())
