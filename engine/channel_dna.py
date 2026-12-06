#!/usr/bin/env python3
"""Extract channel style DNA through ContentStudio's free-only Agent Hub."""
from __future__ import annotations

import argparse
import json
import re
from typing import Any, Dict


def extract_channel_dna(raw: str, reference_text: str) -> Dict[str, Any]:
    text = str(raw or "").strip()
    text = re.sub(r"^\s*```(?:json)?\s*", "", text, flags=re.IGNORECASE)
    text = re.sub(r"\s*```\s*$", "", text)
    match = re.search(r"\{[\s\S]*\}", text)
    if not match:
        raise ValueError("Model tidak mengembalikan objek JSON.")
    data = json.loads(match.group(0))
    if not isinstance(data, dict):
        raise ValueError("DNA channel harus berupa objek JSON.")
    summary = str(data.get("style_summary") or "").strip()
    notes = str(data.get("reference_notes") or reference_text[:1000]).strip()
    try:
        duration = float(data.get("avg_scene_duration", 3.5))
    except (TypeError, ValueError):
        duration = 3.5
    duration = max(0.5, min(20.0, duration))
    traits = data.get("learned_traits") or []
    if not isinstance(traits, list):
        raise ValueError("learned_traits harus berupa array.")
    clean_traits = [str(item).strip()[:180] for item in traits if str(item).strip()][:12]
    if not summary:
        raise ValueError("style_summary hasil AI kosong.")
    return {
        "style_summary": summary[:500],
        "reference_notes": notes[:1000],
        "avg_scene_duration": duration,
        "learned_traits": clean_traits,
    }


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--channel-id", required=True)
    parser.add_argument("--prompt", required=True)
    parser.add_argument("--reference-text", required=True)
    args = parser.parse_args()
    try:
        from engine.llm_hub import run_agent_turn
        result = run_agent_turn(
            user_prompt=args.prompt,
            workspace="",
            session_id=f"channel-dna-{args.channel_id}",
            provider="auto",
            model=None,
            effort="low",
            mode="fast",
        )
        extracted = extract_channel_dna(str(result.get("reply") or ""), args.reference_text)
        print(json.dumps({
            "status": "ok",
            "dna": extracted,
            "provider": result.get("provider"),
            "model": result.get("model"),
        }, ensure_ascii=False))
        return 0
    except Exception as exc:
        print(json.dumps({"status": "error", "error": str(exc)[:500]}, ensure_ascii=False))
        return 0


if __name__ == "__main__":
    raise SystemExit(main())
