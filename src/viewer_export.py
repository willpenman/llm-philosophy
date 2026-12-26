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

from baselines.prompts import BASELINE_PROMPTS, BASELINE_SYSTEM_PROMPT
from src.costs import TokenBreakdown, compute_cost_breakdown
from src.model_registry import load_registry
from src.models import ModelSpec, adapter_for, adapter_for_record, all_models, served_by_api
from src.providers.base import ProviderAdapter
from src.puzzles import Puzzle, load_all_puzzles
from src.storage import condition_key, is_complete_record

SCHEMA_VERSION = 1

# Hosts recorded as adapter names; OpenRouter and Tinker record a display name already.
HOST_NAMES = {
    "anthropic": "Anthropic",
    "fireworks": "Fireworks",
    "gemini": "Google",
    "openai": "OpenAI",
    "xai": "xAI",
}

# Stored twice in a row by an early Gemini bug (gemini-3-pro-preview, panopticon 0.3, 2026-01-16): 1,726 output
# tokens for 15,882 characters, in two identical halves. The archive keeps the payload as stored.
DOUBLED_ANSWERS = {"8ea84dc050d54858ae58a2debb88a5fa"}

# Finish reason (lowercased) -> status. An unlisted one stops the export, so that someone decides what it means.
STATUSES: dict[str | None, str] = {
    "stop": "complete",
    "end_turn": "complete",
    "completed": "complete",
    # 31 early Gemini records don't have one; each was checked and ends normally (2026-12-22). A newer record without one
    # is marked derived.completed = false, so it never gets here.
    None: "complete",
    "length": "length_limit",
    "max_tokens": "length_limit",
    "refusal": "blocked",
    "content_filter": "blocked",
    "recitation": "blocked",
    "safety": "blocked",
    "prohibited_content": "blocked",
    "blocklist": "blocked",
}


def _status_kind(record: dict[str, Any], adapter: ProviderAdapter) -> tuple[str, str | None]:
    """(status kind, finish reason as `STATUSES` spells it)."""
    if not is_complete_record(record):
        return "cut_off", None
    payload = record["response"]
    reason = adapter.finish_reason(payload)
    key = reason.lower() if reason else None
    if key == "incomplete":  # OpenAI says why in a separate field
        key = (payload.get("incomplete_details") or {}).get("reason")
        key = "length" if key == "max_output_tokens" else key
    if key not in STATUSES:
        raise ValueError(f"Unknown finish reason {reason!r} in run {record['run_id']}: add it to STATUSES")
    return STATUSES[key], key


def _status(
    record: dict[str, Any], adapter: ProviderAdapter, *, by_maker: bool, host: str, used: int | None, limit: int | None
) -> dict[str, Any]:
    """How the response ended. A model that declines in its own words is "complete": only the text shows that."""
    payload = record["response"]
    reason = adapter.finish_reason(payload)
    status: dict[str, Any] = {"kind": "", "finish_reason": reason, "stopped_by": None, "detail": None}
    status["kind"], key = _status_kind(record, adapter)
    if status["kind"] == "cut_off":
        amended = record.get("amended") or {}
        return status | {"detail": record["derived"].get("error") or amended.get("reason")}

    if status["kind"] == "blocked":
        status["stopped_by"] = "maker" if by_maker else "host"
        details = payload.get("stop_details") or {}
        status["detail"] = details.get("category") or key
    elif status["kind"] == "length_limit":
        # A host can stop short of the limit it accepted (DeepInfra: 65,536 of 943,718 for Inkling 2 Mini)
        early = limit is not None and used is not None and used < 0.95 * limit
        status["stopped_by"] = "host" if early else "request_limit"
        if early:
            status["detail"] = f"{host} stopped at {used:,} output tokens; we asked for up to {limit:,}"
    return status


def _tokens(adapter: ProviderAdapter, payload: dict[str, Any], *, thinking_form: str) -> dict[str, int | None]:
    """Token counts on one footing: output = thinking + answer, whoever the provider is."""
    usage = adapter.usage(payload) or TokenBreakdown(None, None, None)
    output = usage.output_tokens
    if adapter.name in ("gemini", "xai") and output is not None:  # Google and xAI count thinking separately
        output += usage.reasoning_tokens or 0
    thinking = usage.reasoning_tokens
    if thinking is None and output is not None and thinking_form == "none":
        thinking = 0
    if thinking is not None and output is not None and thinking > output:
        thinking = None  # some hosts estimate the reasoning count (DeepInfra's gpt-oss-120b); the billed output is right
    answer = output - thinking if output is not None and thinking is not None else None
    return {"input": usage.input_tokens, "thinking": thinking, "answer": answer, "output": output}


def _cost(
    record: dict[str, Any], adapter: ProviderAdapter, tokens: dict[str, int | None]
) -> dict[str, float | None] | None:
    """USD at the list price stored with the run, split like the tokens."""
    schedule = record["derived"].get("price_schedule") or adapter.price_schedule(record["model"])
    if schedule is None:
        return None
    breakdown = compute_cost_breakdown(
        TokenBreakdown(tokens["input"], tokens["thinking"], tokens["output"]), schedule, output_includes_reasoning=True
    )
    if breakdown is None:
        return None
    split = tokens["thinking"] is not None
    return {
        "input": round(breakdown.input_cost, 6),
        "thinking": round(breakdown.reasoning_cost, 6) if split else None,
        "answer": round(breakdown.output_cost, 6) if split else None,
        "total": round(breakdown.total_cost, 6),
        "input_per_million": schedule["input"],
        "output_per_million": schedule["output"],
    }


def _inference(record: dict[str, Any], adapter: ProviderAdapter, *, maker: str) -> dict[str, Any]:
    served = record["derived"].get("served_by") or {}
    raw_host = served.get("host") or adapter.name
    host = HOST_NAMES.get(raw_host, raw_host)
    pinned = served.get("pinned") or []
    endpoint = pinned[0] if len(pinned) == 1 else None
    precision = re.search(r"/((?:nv|mx)?(?:fp|int)\d+)$", endpoint or "")
    return {
        "host": host,
        "by_maker": host == maker,
        "via": {"openrouter": "OpenRouter", "tinker": "Tinker"}.get(adapter.name),
        "endpoint": endpoint,
        "precision": precision.group(1) if precision else None,
    }


def _settings(record: dict[str, Any], adapter: ProviderAdapter) -> dict[str, Any] | None:
    """None if unknown: baselines didn't store their request before 2026-12-25, and only OpenAI's payloads repeat it."""
    request = record.get("request")
    if request is None:
        if adapter.name != "openai":
            return None
        # Not temperature or top_p: the payload gives the defaults that applied, and baselines never set them
        request = {key: record["response"].get(key) for key in ("reasoning", "max_output_tokens")}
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
        "label": record.get("special_settings", "default"),  # baselines always run with the defaults
        "effort": effort.lower() if effort else None,  # null: not set, so the provider's default (or on/off only)
        "thinking_budget": thinking.get("budget_tokens"),
        "max_output_tokens": adapter.request_max_tokens(request),
        "temperature": config.get("temperature"),  # null: the provider's default
        "top_p": config.get("top_p"),
        "top_k": config.get("top_k"),
    }


def _thinking_block(text: str) -> dict[str, Any]:
    heading = re.match(r"\*\*([^*\n]+)\*\*\s*(?:\n\n|$)", text)
    if heading is None:
        return {"title": None, "text": text}
    return {"title": heading[1].strip(), "text": text[heading.end() :].strip()}


def _seconds(record: dict[str, Any], adapter: ProviderAdapter) -> float | None:
    timing = record["derived"].get("timing") or {}
    started, ended = timing.get("request_started_at"), timing.get("request_completed_at")
    if started and ended:
        return round((datetime.fromisoformat(ended) - datetime.fromisoformat(started)).total_seconds(), 1)
    payload = record["response"]
    if adapter.name == "openai" and payload.get("created_at") and payload.get("completed_at"):
        return round(float(payload["completed_at"] - payload["created_at"]), 1)  # OpenAI's own clock, whole seconds
    return None


def _run_fields(record: dict[str, Any], *, registry: dict[str, dict[str, Any]]) -> dict[str, Any]:
    """What a puzzle run and a baseline run have in common, which is all but what was asked."""
    provider, model, payload = record["provider"], record["model"], record["response"]
    adapter = adapter_for_record(provider, served_by_api(record))
    if adapter is None:
        raise ValueError(f"No adapter reads run {record['run_id']} ({provider}/{model})")
    if model not in registry:
        raise ValueError(f"{model} has responses but isn't in docs/model_registry.json")
    record = record | {"derived": record.get("derived") or {}}  # baselines before 2026-12-10 have none
    if "request" in record:
        system, user = adapter.input_text(record["request"])
    else:  # a baseline from before 2026-12-25
        system, user = BASELINE_SYSTEM_PROMPT, record["prompt_text"]
    thinking = adapter.thinking(payload)
    blocks = [_thinking_block(block) for block in thinking.blocks]
    answer = adapter.output_text(payload).strip()
    if record["run_id"] in DOUBLED_ANSWERS:
        answer = answer[: len(answer) // 2]
    tokens = _tokens(adapter, payload, thinking_form=thinking.form)
    inference = _inference(record, adapter, maker=registry[model]["maker"])
    settings = _settings(record, adapter)
    return {
        "inference": inference,
        "status": _status(
            record,
            adapter,
            by_maker=inference["by_maker"],
            host=inference["host"],
            used=tokens["output"],
            limit=settings["max_output_tokens"] if settings else None,
        ),
        "settings": settings,
        "created_at": record["created_at"],
        "seconds": _seconds(record, adapter),
        "tokens": tokens,
        "cost_usd": _cost(record, adapter, tokens),
        "amended": record.get("amended"),
        "input": {
            "system": system,
            "user": user,
            "rendered": record["derived"].get("rendered_prompt"),
        },
        "thinking": {
            "form": thinking.form,
            "words": sum(len(block["text"].split()) for block in blocks),
            "block_count": len(blocks),
            "empty_block_count": sum(not block["title"] and not block["text"] for block in blocks),
            "blocks": blocks,
        },
        "answer": {"words": len(answer.split()), "text": answer},
    }


def normalize(
    record: dict[str, Any], *, puzzles: dict[int, Puzzle], registry: dict[str, dict[str, Any]]
) -> dict[str, Any]:
    """One stored response record -> the viewer's format."""
    run = _run_fields(record, registry=registry)
    puzzle = puzzles.get(record["puzzle_id"])  # None if its file is gone
    puzzle_name = puzzle.name if puzzle else record["puzzle_name"]
    return {
        "run_id": record["run_id"],
        "puzzle": {
            "id": record["puzzle_id"],
            "name": puzzle_name,
            "title": (puzzle.title if puzzle else None) or puzzle_name,
            "version": record["puzzle_version"],
        },
        "model": {
            key: registry[record["model"]][key]
            for key in ("id", "name", "maker", "release_date", "open_weights", "kind")
        },
        "condition_id": hashlib.sha256(condition_key(record).encode()).hexdigest()[:12],
        "k": record["k"],
    } | run


def _index_entry(response: dict[str, Any]) -> dict[str, Any]:
    """A response without its long texts."""
    entry = {key: value for key, value in response.items() if key != "input"}
    entry["puzzle"] = {key: response["puzzle"][key] for key in ("id", "name", "version")}
    entry["model"] = response["model"]["id"]
    for part in ("thinking", "answer"):
        entry[part] = {key: value for key, value in response[part].items() if key not in ("text", "blocks")}
    return entry


def _model_entry(row: dict[str, Any], spec: ModelSpec | None, response_count: int) -> dict[str, Any]:
    """A registry row plus what our runner knows about the model."""
    schedule = adapter_for(spec.model).price_schedule(spec.model) if spec is not None else None
    return row | {
        "response_count": response_count,
        "supported": spec is not None,
        "callable": spec is not None and not spec.unreachable,
        "max_output_tokens": adapter_for(spec.model).max_output_tokens(spec.model) if spec is not None else None,
        "input_usd_per_million": schedule["input"] if schedule else None,
        "output_usd_per_million": schedule["output"] if schedule else None,
    }


def export(responses_dir: Path, out_dir: Path, *, source: dict[str, Any]) -> dict[str, Any]:
    """Write index.json and responses/<run_id>.json under `out_dir`; returns the index."""
    puzzles = list(load_all_puzzles())
    puzzles_by_id = {puzzle.id: puzzle for puzzle in puzzles}
    registry = {row["id"]: row for row in load_registry()}
    responses = [
        normalize(json.loads(line), puzzles=puzzles_by_id, registry=registry)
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

    catalog = {spec.model: spec for spec in all_models(include_unreachable=True)}
    counts = Counter(response["model"]["id"] for response in responses)
    index = {
        "schema_version": SCHEMA_VERSION,
        "source": source,
        "puzzles": [
            {
                "id": p.id,
                "name": p.name,
                "title": p.title or p.name,
                "version": p.version,
                "text": p.text,
                "domain": p.metadata.get("domain"),
                "tags": [tag for tag in p.metadata.get("tags", []) if tag],
            }  # not the notes: they're Will's working notes, including answers he's withholding
            for p in puzzles
        ],
        "models": [_model_entry(row, catalog.get(model_id), counts[model_id]) for model_id, row in registry.items()],
        "responses": [_index_entry(response) for response in responses],
    }
    _write(out_dir / "index.json", index)
    return index


def export_baselines(baselines_dir: Path, out_dir: Path) -> dict[str, Any]:
    """Write baselines.json: the ordinary questions, and every run in the same detail as a puzzle's; returns it."""
    registry = {row["id"]: row for row in load_registry()}
    records = [
        json.loads(line)
        for path in sorted(baselines_dir.glob("*/*/responses.jsonl"))
        for line in path.read_text(encoding="utf-8").split("\n")
        if line.strip()
    ]
    responses = [
        {"run_id": record["run_id"], "prompt": record["prompt_name"], "model": record["model"]}
        | _run_fields(record, registry=registry)
        for record in records
    ]
    responses.sort(key=lambda response: response["created_at"])
    prompts = [{"name": p.name, "category": p.category, "text": p.text} for p in BASELINE_PROMPTS]
    baselines = {"schema_version": SCHEMA_VERSION, "prompts": prompts, "responses": responses}
    _write(out_dir / "baselines.json", baselines)
    return baselines


def _write(path: Path, value: dict[str, Any]) -> None:
    path.write_text(json.dumps(value, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
