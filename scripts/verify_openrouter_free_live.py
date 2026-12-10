#!/usr/bin/env python3
"""Live acceptance for OpenRouter zero-priced models. Never prints credentials."""
from __future__ import annotations

import json
import os
import sys
import time
from decimal import Decimal, InvalidOperation
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import Request, urlopen


BASE = "https://openrouter.ai/api/v1"
TIMEOUT = 35


def request_json(method: str, path: str, key: str, payload=None):
    body = None if payload is None else json.dumps(payload).encode("utf-8")
    headers = {
        "Authorization": f"Bearer {key}",
        "Accept": "application/json",
        "User-Agent": "ContentStudio-FreeProvider-Acceptance/1.0",
    }
    if body is not None:
        headers["Content-Type"] = "application/json"
    req = Request(BASE + path, data=body, headers=headers, method=method)
    try:
        with urlopen(req, timeout=TIMEOUT) as response:
            raw = response.read().decode("utf-8")
            return json.loads(raw), dict(response.headers.items())
    except HTTPError as exc:
        # Never include request headers or the key in the diagnostic.
        detail = ""
        try:
            parsed = json.loads(exc.read().decode("utf-8"))
            detail = str((parsed.get("error") or {}).get("message") or "")[:240]
        except Exception:
            pass
        raise RuntimeError(f"OpenRouter HTTP {exc.code}: {detail or exc.reason}") from None
    except (URLError, TimeoutError, OSError) as exc:
        raise RuntimeError(f"OpenRouter network failure: {type(exc).__name__}") from None


def zero_price(value) -> bool:
    try:
        return Decimal(str(value)) == Decimal("0")
    except (InvalidOperation, TypeError, ValueError):
        return False


def is_zero_cost_tool_model(item: dict) -> bool:
    """Only accept explicitly free chat models that advertise tool calling."""
    if not isinstance(item, dict):
        return False
    model_id = str(item.get("id") or "").strip().lower()
    supported = item.get("supported_parameters")
    if not isinstance(supported, list):
        return False
    parameters = {str(value).strip().lower() for value in supported}
    pricing = item.get("pricing") or {}
    return (
        model_id.endswith(":free")
        and "tools" in parameters
        and zero_price(pricing.get("prompt"))
        and zero_price(pricing.get("completion"))
    )


def extract_generation_id(response: dict, headers: dict) -> str:
    # OpenRouter may return an OpenAI-compatible chatcmpl ID in the body.
    # The X-Generation-Id response header is the authoritative billing lookup ID.
    for name, value in headers.items():
        if str(name).lower() == "x-generation-id" and str(value).strip():
            return str(value).strip()
    body_id = str(response.get("id") or "").strip()
    return body_id if body_id.startswith("gen-") else ""


def extract_answer_text(content) -> str:
    if isinstance(content, str):
        return content.strip()
    if isinstance(content, list):
        parts = [
            str(part.get("text") or "").strip()
            for part in content
            if isinstance(part, dict) and part.get("type") in ("text", "output_text")
        ]
        return " ".join(part for part in parts if part).strip()
    return ""


def main() -> int:
    key = os.environ.get("OPENROUTER_API_KEY", "").strip()
    if not key:
        raise RuntimeError("Secret OPENROUTER_API_KEY belum dikonfigurasi.")

    auth, _ = request_json("GET", "/auth/key", key)
    key_data = auth.get("data") if isinstance(auth, dict) else None
    if not isinstance(key_data, dict):
        raise RuntimeError("OpenRouter tidak mengembalikan status key yang valid.")

    models_payload, _ = request_json("GET", "/models", key)
    raw_models = models_payload.get("data") if isinstance(models_payload, dict) else None
    if not isinstance(raw_models, list):
        raise RuntimeError("Katalog model OpenRouter tidak valid.")

    candidates = []
    for item in raw_models:
        if not isinstance(item, dict):
            continue
        model_id = str(item.get("id") or "")
        pricing = item.get("pricing") or {}
        if is_zero_cost_tool_model(item):
            candidates.append({
                "id": model_id,
                "name": str(item.get("name") or model_id),
                "prompt_price": str(pricing.get("prompt")),
                "completion_price": str(pricing.get("completion")),
                "supported_parameters": sorted({
                    str(value).strip().lower()
                    for value in item.get("supported_parameters", [])
                }),
            })
    candidates.sort(key=lambda item: item["id"])
    candidates = candidates[:3]
    if not candidates:
        raise RuntimeError("Tidak ada model :free dengan harga input/output nol dan dukungan tools pada katalog live.")

    # A zero paid-spend budget is not proof that a zero-priced :free model
    # cannot run. OpenRouter permits free variants without a credit purchase;
    # the actual completion request is authoritative and will surface any
    # real account/key restriction (for example, HTTP 402). Never try a paid
    # model as a fallback when this request fails.

    ids = [item["id"] for item in candidates]
    response, headers = request_json("POST", "/chat/completions", key, {
        "model": ids[0],
        "models": ids,
        "messages": [
            {"role": "system", "content": "Reply with the exact token requested."},
            {"role": "user", "content": "Reply exactly: CONTENTSTUDIO_FREE_PROVIDER_OK"},
        ],
        "max_tokens": 256,
        "temperature": 0,
        "usage": {"include": True},
    })
    choices = response.get("choices") if isinstance(response, dict) else None
    if not choices or not isinstance(choices[0], dict):
        raise RuntimeError("Provider live tidak mengembalikan completion.")
    message = choices[0].get("message") or {}
    answer = extract_answer_text(message.get("content"))
    selected_model = str(response.get("model") or "").strip()
    if selected_model not in ids or not selected_model.lower().endswith(":free"):
        raise RuntimeError(
            "Provider memilih model di luar rantai kandidat :free yang telah diverifikasi."
        )
    generation_id = extract_generation_id(response, headers)
    if not generation_id:
        raise RuntimeError("ID generation tidak tersedia; biaya aktual tidak dapat diverifikasi.")

    usage = response.get("usage") or {}
    if not isinstance(usage, dict) or int(usage.get("total_tokens") or 0) <= 0:
        raise RuntimeError("Usage token tidak tersedia untuk audit request live.")

    response_cost = usage.get("cost")
    cost_source = "completion_usage"
    generation = None
    gen_data = None
    if response_cost is None:
        last_generation_error = ""
        generation_data_keys = []
        # The completion response normally includes actual billed usage.cost.
        # Query generation stats only when that direct cost field is absent.
        for attempt in range(30):
            try:
                generation, _ = request_json("GET", "/generation?" + urlencode({"id": generation_id}), key)
                data = generation.get("data") if isinstance(generation, dict) else None
                if isinstance(data, dict):
                    generation_data_keys = sorted(str(name) for name in data.keys())
                    if data.get("total_cost") is not None:
                        gen_data = data
                        break
            except RuntimeError as exc:
                generation = None
                last_generation_error = str(exc)[:240]
            if attempt < 29:
                time.sleep(2)
        if gen_data is None or gen_data.get("total_cost") is None:
            detail = f"; last_api_error={last_generation_error}" if last_generation_error else ""
            keys = f"; response_data_keys={generation_data_keys}" if generation_data_keys else ""
            raise RuntimeError(
                "Biaya aktual tidak tersedia pada completion usage maupun generation stats; "
                f"acceptance tidak boleh dianggap lulus{detail}{keys}."
            )
        response_cost = gen_data.get("total_cost")
        cost_source = "generation_stats"

    if not zero_price(response_cost):
        raise RuntimeError(
            f"Biaya aktual request bukan nol ({response_cost}); model/provider tidak memenuhi zero-cost."
        )

    if not answer:
        finish_reason = str(choices[0].get("finish_reason") or "unknown")
        selected_model = str(response.get("model") or gen_data.get("model") or "unknown")
        reasoning_present = bool(message.get("reasoning") or message.get("reasoning_details"))
        tool_calls_present = bool(message.get("tool_calls"))
        raise RuntimeError(
            "Provider live tidak mengembalikan teks jawaban "
            f"(model={selected_model}, finish_reason={finish_reason}, "
            f"reasoning_present={reasoning_present}, tool_calls_present={tool_calls_present}, "
            f"total_tokens={int(usage.get('total_tokens') or 0)})."
        )

    after, _ = request_json("GET", "/auth/key", key)
    after_data = after.get("data") if isinstance(after, dict) else {}
    report = {
        "status": "PASS",
        "provider": "openrouter",
        "selected_model": selected_model,
        "candidate_fallback_chain": ids,
        "catalog_candidates": candidates,
        "generation_id": generation_id,
        "generation_cost_usd": str(response_cost),
        "cost_evidence_source": cost_source,
        "input_tokens": int(usage.get("prompt_tokens") or 0),
        "output_tokens": int(usage.get("completion_tokens") or 0),
        "total_tokens": int(usage.get("total_tokens") or 0),
        "answer_non_empty": True,
        "key_quota_before": {
            "usage": key_data.get("usage"),
            "limit": key_data.get("limit"),
            "limit_remaining": key_data.get("limit_remaining"),
            "is_free_tier": key_data.get("is_free_tier"),
            "rate_limit": key_data.get("rate_limit"),
        },
        "key_quota_after": {
            "usage": after_data.get("usage") if isinstance(after_data, dict) else None,
            "limit": after_data.get("limit") if isinstance(after_data, dict) else None,
            "limit_remaining": after_data.get("limit_remaining") if isinstance(after_data, dict) else None,
            "is_free_tier": after_data.get("is_free_tier") if isinstance(after_data, dict) else None,
            "rate_limit": after_data.get("rate_limit") if isinstance(after_data, dict) else None,
        },
        "fallback_candidates_advertised": len(ids),
        "note": "Model failover candidates were supplied to the provider. This run records the chosen model; it does not claim a failover occurred unless the selected model differs from the first candidate.",
        "fallback_used": bool(response.get("model") and response.get("model") != ids[0]),
    }
    print(json.dumps(report, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except Exception as exc:
        print(json.dumps({"status": "FAIL", "error": str(exc)}, indent=2), file=sys.stderr)
        raise SystemExit(1)
