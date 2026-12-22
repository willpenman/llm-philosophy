"""Normalize the archive for the viewer: one index plus one JSON file per response.

The viewer never has to know a provider's payload format. Every response is exported, cut-off ones and refusals
included, with a status that says so. Format: docs/viewer_export.md.
"""

from __future__ import annotations

from collections import Counter
from datetime import datetime
import hashlib
import json
from pathlib import Path
import re
from typing import Any

from src.costs import TokenBreakdown, compute_cost_breakdown
from src.models import adapter_for_record, all_models, display_names, release_date, served_by_api
from src.providers import tinker
from src.providers.base import ProviderAdapter
from src.puzzles import load_all_puzzles
from src.storage import condition_key, is_complete_record

SCHEMA_VERSION = 1

MAKERS: dict[str, str] = {
    "anthropic": "Anthropic",
    "deepseek": "DeepSeek AI",
    "gemini": "Google",
    "kimi": "Moonshot AI",
    "meta": "Meta",
    "openai": "OpenAI",
    "qwen": "Qwen",
    "thinkingmachines": "Thinking Machines",
    "xai": "xAI",
}

# Every archived model from these makers has public weights (checked on Hugging Face 2026-12-22). Some make closed
# models too (e.g. Qwen's Max line), so check before archiving a new one and make this per-model if needed.
OPEN_WEIGHTS_MAKERS = {"deepseek", "kimi", "meta", "qwen", "thinkingmachines"}

# Hosts recorded as adapter names; OpenRouter and Tinker record a display name already.
HOST_NAMES = {**MAKERS, "fireworks": "Fireworks"}

# Finish reason (lowercased) -> status. An unlisted one stops the export, so that someone decides what it means.
STATUSES: dict[str | None, str] = {
    "stop": "complete",
    "end_turn": "complete",
    "completed": "complete",
    None: "complete",  # the first Gemini records, stored before the finish reason was kept
    "length": "length_limit",
    "max_tokens": "length_limit",
    "refusal": "blocked",
    "content_filter": "blocked",
    "recitation": "blocked",
    "safety": "blocked",
    "prohibited_content": "blocked",
    "blocklist": "blocked",
}


def _status(record: dict[str, Any], adapter: ProviderAdapter, *, by_maker: bool, host: str) -> dict[str, Any]:
    """How the response ended. A model that declines in its own words is "complete": only the text shows that."""
    payload = record["response"]
    reason = adapter.finish_reason(payload)
    status: dict[str, Any] = {"kind": "", "finish_reason": reason, "stopped_by": None, "detail": None}
    if not is_complete_record(record):
        amended = record.get("amended") or {}
        detail = record["derived"].get("error") or amended.get("reason")
        return status | {"kind": "cut_off", "detail": detail}

    key = reason.lower() if reason else None
    if key == "incomplete":  # OpenAI says why in a separate field
        key = (payload.get("incomplete_details") or {}).get("reason")
        key = "length" if key == "max_output_tokens" else key
    if key not in STATUSES:
        raise ValueError(f"Unknown finish reason {reason!r} in run {record['run_id']}: add it to STATUSES")
    status["kind"] = STATUSES[key]

    if status["kind"] == "blocked":
        status["stopped_by"] = "maker" if by_maker else "host"
        details = payload.get("stop_details") or {}
        status["detail"] = details.get("category") or key
    elif status["kind"] == "length_limit":
        limit = adapter.request_max_tokens(record["request"])
        used = _tokens(adapter, payload)["output"]
        # A host can stop short of the limit it accepted (DeepInfra: 65,536 of 943,718 for Inkling 2 Mini)
        early = limit is not None and used is not None and used < 0.95 * limit
        status["stopped_by"] = "host" if early else "request_limit"
        if early:
            status["detail"] = f"{host} stopped at {used:,} output tokens; we asked for up to {limit:,}"
    return status


def _tokens(adapter: ProviderAdapter, payload: dict[str, Any]) -> dict[str, int | None]:
    """Token counts on one footing: `output` includes thinking, whoever the provider is."""
    usage = adapter.usage(payload) or TokenBreakdown(None, None, None)
    output = usage.output_tokens
    if adapter.name == "gemini" and output is not None:  # Google counts thinking separately
        output += usage.reasoning_tokens or 0
    return {"input": usage.input_tokens, "output": output, "thinking": usage.reasoning_tokens}


def _cost(record: dict[str, Any], adapter: ProviderAdapter, tokens: dict[str, int | None]) -> float | None:
    """USD at the list price stored with the run."""
    schedule = record["derived"].get("price_schedule") or adapter.price_schedule(record["model"])
    if schedule is None:
        return None
    breakdown = compute_cost_breakdown(
        TokenBreakdown(tokens["input"], tokens["thinking"], tokens["output"]), schedule, output_includes_reasoning=True
    )
    return round(breakdown.total_cost, 6) if breakdown is not None else None


def _inference(record: dict[str, Any], adapter: ProviderAdapter) -> dict[str, Any]:
    served = record["derived"].get("served_by") or {}
    raw_host = served.get("host") or adapter.name
    host = HOST_NAMES.get(raw_host, raw_host)
    pinned = served.get("pinned") or []
    endpoint = pinned[0] if len(pinned) == 1 else None
    precision = re.search(r"/((?:nv|mx)?(?:fp|int)\d+)$", endpoint or "")
    return {
        "host": host,
        "by_maker": host == MAKERS[record["provider"]],
        "via": {"openrouter": "OpenRouter", "tinker": "Tinker"}.get(adapter.name),
        "endpoint": endpoint,
        "precision": precision.group(1) if precision else None,
    }


def _settings(record: dict[str, Any], adapter: ProviderAdapter) -> dict[str, Any]:
    request = record["request"]
    config = request.get("config") or request  # Gemini nests its settings
    reasoning = request.get("reasoning") or {}
    thinking = request.get("thinking") or {}
    effort = (
        reasoning.get("effort")
        or request.get("reasoning_effort")
        or (request.get("output_config") or {}).get("effort")
        or (config.get("thinking_config") or {}).get("thinking_level")
    )
    return {
        "label": record["special_settings"],
        "effort": effort.lower() if effort else None,  # null: not set, so the provider's default (or on/off only)
        "thinking_budget": thinking.get("budget_tokens"),
        "max_output_tokens": adapter.request_max_tokens(request),
        "temperature": config.get("temperature"),  # null: the provider's default
        "top_p": config.get("top_p"),
        "top_k": config.get("top_k"),
    }


def _is_base_model(model: str) -> bool:
    spec = tinker.MODELS.get(model)
    return spec is not None and not spec.is_chat


def normalize(record: dict[str, Any], *, puzzle_titles: dict[str, str]) -> dict[str, Any]:
    """One stored response record -> the viewer's format."""
    provider, model, payload = record["provider"], record["model"], record["response"]
    api = served_by_api(record)
    adapter = adapter_for_record(provider, api)
    if adapter is None:
        raise ValueError(f"No adapter reads run {record['run_id']} ({provider}/{model})")
    timing = record["derived"].get("timing") or {}
    started, ended = timing.get("request_started_at"), timing.get("request_completed_at")
    seconds = (
        round((datetime.fromisoformat(ended) - datetime.fromisoformat(started)).total_seconds(), 1)
        if started and ended
        else None
    )
    system, user = adapter.input_text(record["request"])
    thinking = adapter.thinking(payload)
    answer = adapter.output_text(payload).strip()
    tokens = _tokens(adapter, payload)
    inference = _inference(record, adapter)
    return {
        "run_id": record["run_id"],
        "puzzle": {
            "name": record["puzzle_name"],
            "title": puzzle_titles.get(record["puzzle_name"], record["puzzle_name"]),
            "version": record["puzzle_version"],
        },
        "model": {
            "id": model,
            "name": display_names(provider, model, api)[0],
            "maker": MAKERS[provider],
            "release_date": release_date(provider, model),
            "open_weights": provider in OPEN_WEIGHTS_MAKERS,
            "kind": "base" if _is_base_model(model) else "chat",
        },
        "inference": inference,
        "condition_id": hashlib.sha256(condition_key(record).encode()).hexdigest()[:12],
        "k": record["k"],
        "status": _status(record, adapter, by_maker=inference["by_maker"], host=inference["host"]),
        "settings": _settings(record, adapter),
        "created_at": record["created_at"],
        "seconds": seconds,
        "tokens": tokens,
        "list_cost_usd": _cost(record, adapter, tokens),
        "amended": record.get("amended"),
        "input": {
            "system": system,
            "user": user,
            "rendered": record["derived"].get("rendered_prompt"),
        },
        "thinking": {"form": thinking.form, "words": len(thinking.text.split()), "text": thinking.text},
        "answer": {"words": len(answer.split()), "text": answer},
    }


def _index_entry(response: dict[str, Any]) -> dict[str, Any]:
    """A response without its long texts."""
    entry = {key: value for key, value in response.items() if key != "input"}
    entry["puzzle"] = {key: response["puzzle"][key] for key in ("name", "version")}
    entry["model"] = response["model"]["id"]
    for part in ("thinking", "answer"):
        entry[part] = {key: value for key, value in response[part].items() if key != "text"}
    return entry


def export(responses_dir: Path, out_dir: Path, *, source: dict[str, Any]) -> dict[str, Any]:
    """Write index.json and responses/<run_id>.json under `out_dir`; returns the index."""
    puzzles = list(load_all_puzzles())
    titles = {puzzle.name: puzzle.title or puzzle.name for puzzle in puzzles}
    responses = [
        normalize(json.loads(line), puzzle_titles=titles)
        for path in sorted(responses_dir.glob("*/*/responses.jsonl"))
        for line in path.read_text(encoding="utf-8").split("\n")
        if line.strip()
    ]
    responses.sort(key=lambda response: response["created_at"])
    totals = Counter(response["condition_id"] for response in responses if response["k"] is not None)

    files_dir = out_dir / "responses"
    files_dir.mkdir(parents=True, exist_ok=True)
    for stale in files_dir.glob("*.json"):
        stale.unlink()
    for response in responses:
        response["k_total"] = totals[response["condition_id"]]
        _write(files_dir / f"{response['run_id']}.json", response)

    models: dict[str, dict[str, Any]] = {}
    catalog = {spec.model: spec for spec in all_models(include_unreachable=True)}
    for response in responses:
        model = response["model"]
        spec = catalog.get(model["id"])
        models[model["id"]] = model | {
            "reachable": spec is not None and not spec.unreachable,
            "shutdown_date": spec.shutdown_date if spec is not None else None,
        }
    index = {
        "schema_version": SCHEMA_VERSION,
        "source": source,
        "puzzles": [
            {"name": p.name, "title": titles[p.name], "version": p.version, "text": p.text, "metadata": p.metadata}
            for p in puzzles
        ],
        "models": sorted(models.values(), key=lambda model: (model["maker"], model["release_date"] or "", model["id"])),
        "responses": [_index_entry(response) for response in responses],
    }
    _write(out_dir / "index.json", index)
    return index


def _write(path: Path, value: dict[str, Any]) -> None:
    path.write_text(json.dumps(value, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
