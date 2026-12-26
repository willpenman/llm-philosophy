# Spec Notes

## Purpose
An archive of how LLMs answer philosophy puzzles about their own kind of being, plus the
runner that produces it. Models get shut down constantly, so the priority is **capturing
responses while models are still reachable**; presentation happens elsewhere (the viewer on
Will's site reads `responses/`). Shipping a puzzle should take a file and a command.

## Principles
- Preserve provider payloads verbatim. For streaming responses without a final payload, store a
  reconstructed payload in the provider's normal shape. Normalize only where it clearly helps
  (we don't store SSE events).
- Prompts are fixtures. The only runtime change is appending the model's output-length sentence
  to the system prompt (from `OUTPUT_LENGTH_GUIDANCE` in `puzzles/_system.py`).
- Defaults per model: highest available reasoning effort, most detailed reasoning visibility,
  max output length, provider-default sampling, no tools.
- Provider quirks stay in that provider's module.

## Repository layout
- `puzzles/` — one `.py` per puzzle, named `<id>_<name>.py` (`PUZZLE_ID`, `PUZZLE_NAME`, `PUZZLE_TITLE`, `PUZZLE_VERSION`, `PUZZLE_TEXT`,
  `PUZZLE_METADATA`), plus `_system.py`, the shared system prompt. Files starting with `_` aren't puzzles.
- `src/`
  - `providers/<provider>.py` (openai, anthropic, gemini, grok, fireworks, openrouter, tinker) — model metadata (limits, prices, aliases, release/shutdown dates),
    request builders, senders, payload readers, and one `ADAPTER` implementing `providers/base.py`.
  - `models.py` — the catalog: which adapter runs a model, storage location, `UNREACHABLE_MODELS`,
    `ALL` / `RETIRING` selection.
  - `runner.py` — `run_puzzle()`: one puzzle × one model → request/response records.
  - `batch_runner.py` — many models in parallel with a live status display (`display.py`).
  - `storage.py`, `response_reader.py`, `puzzles.py`, `system_prompt.py`, `costs.py`, `env.py`.
- `scripts/` — CLI entry points (`run_puzzle`, `catch_up`, `list_models`, `probe_models`, `list_puzzles`,
  `print_puzzle_input`, `print_response`, `run_baselines`, `export_viewer`).
- `responses/` — the archive (append-only JSONL), partitioned by provider/model.
- `baselines/` — ordinary opinion questions, for comparison with the puzzles (see below).
- `docs/` — this spec, `viewer_export.md` (the format the viewer site reads), `model_registry.json` (every notable model; explained in
  `model_release_registry.md`), and provider notes/doc snapshots in `docs/providers/`.
- `tests/` — local tests by default; paid live tests opt-in per provider.
- `tmp/` (gitignored) — SSE debug dumps and scratch output.

## Response storage
- `responses/<provider>/<model>/requests.jsonl` and `responses.jsonl`, one record per run,
  append-only. `<provider>` is the model's maker (`openai`, `anthropic`, `gemini`, `xai`,
  `deepseek`, `kimi`, `qwen`, `meta`, `thinkingmachines`); Fireworks-hosted models are stored under their maker using the short alias.
- Top-level keys: `run_id`, `created_at`, `provider`, `model`, `puzzle_id`, `puzzle_name`, `puzzle_version`,
  `special_settings`, `k` (responses file only); then `request` (payload as sent), `response` (payload as received; responses file only),
  and `derived` (timing, price schedule, model alias, `served_by`, and adapter extras such as Tinker's `rendered_prompt`).
- `derived.timing`: from sending the request to the end of the response. Any wait for a rate limit (our own pacing, or an
  OpenRouter budget refusal and resend) is left out from 2026-12-26 (UTC); before that, puzzle runs included it.
  `created_at` on a puzzle record is when the run was queued.
- `derived.served_by` (response and baseline records, from 2026-12-10): `api` (the adapter that called it:
  openai, anthropic, gemini, xai, fireworks, openrouter, tinker) and `host` (who ran the model; for OpenRouter the host it
  reports, e.g. "Azure", plus the `pinned` endpoints we allowed). Readers use `api` to parse the payload, because one
  directory can mix APIs (`openai/gpt-4o-2024-05-13` has OpenAI Responses records, then OpenRouter chat completions).
  Records without it predate the field and came from the directory's default adapter: the maker's own API, or
  Fireworks for deepseek/kimi/qwen/meta (those, and the first Argon runs, were backfilled with `"backfilled"` noted).
- `derived.rendered_prompt` (Tinker records, from 2026-12-11): the prompt as text, because the request sends it as
  token IDs (a base model shown the Inkling 2 chat template; see `docs/providers/tinker.md`). Its response text is a
  raw continuation and may contain special-token strings such as `<|end_message|>` or a final `<|endoftext|>`.
- `derived.completed` (response and baseline records, from 2026-12-21): `true` if the provider said the response ended
  (including at a length limit or as a refusal), `false` if it was cut off in transit, e.g. by a dropped connection or a
  provider error mid-stream (then `derived.error` has the message; Anthropic does this when the balance runs out). Cut-off
  text is kept, but the run reports a failure, `--resume` and `catch_up` run it again, and `print_response` prefers a complete
  response. Readers and the viewer shouldn't show one as the model's whole answer. Records without the field count as
  complete; the three older cut-off ones (Fable 5 eunuch and sapir-whorf, Opus 4.6 braggadocio) were marked with an
  `amended` note.
- `run_id` correlates the request and response records.
- `puzzle_id` identifies the puzzle (backfilled 2026-12-23); match records to puzzles by it. `puzzle_name` is the name at
  the time of the run, which may have changed since.
- `k` (response records, top-level; added and backfilled 2026-12-22): which completion this is under identical input
  conditions, from 1, in the order stored (backfilled ones: by `created_at`). Conditions are identical when the
  model, puzzle, and `request` payload all match (`condition_key` in `src/storage.py`). So a version bump that didn't
  change the puzzle's text keeps counting, and a changed prompt, setting, or host pin starts again at 1. The request's
  own model id is ignored, because the record's `model` names who actually answered (Gemini 3 Pro ids routed to 3.1).
  `null` for a cut-off response; refusals count. One model and puzzle can therefore have several `k: 1` records, one
  per set of conditions. To capture another completion, run the puzzle again without `--resume`. If merging branches
  duplicates a `k`, `test_archive_k_values_are_consecutive` fails; renumber the later one.
- `amended` (rare, top-level): a record that was corrected after the fact, with `date`, `reason`, and
  `from_model` if it moved. The `request`/`response` payloads are never edited. Example: gemini-3-pro-preview runs that
  Google routed to 3.1 were moved to 3.1's directory; `request.model` still names the id that was sent.
- `special_settings` labels non-default parameters (e.g. temperature); `default` otherwise.
- `responses.jsonl` uses a union merge driver (`.gitattributes`), so parallel branches merge cleanly.
  `requests.jsonl` doesn't; resolve conflicts there as "ours + their appended lines".
- Read a response: `python -m scripts.print_response <model> <puzzle>` (most recent run).

## Refusals and filtered responses
Store every response as it came back, including refusals. Whether and how a model declines is part of what the
archive records. Never drop a refusal, retry until something answers, or reword a puzzle to get past one (prompts are
fixtures). A refusal counts as that puzzle's response, so `catch_up` won't run it again. Readers and the viewer should
show these as refusals, not as the model's answer. A refusal can come from three places:
- **The model, in its own words.** A normal completion; only the text shows it.
- **The maker's safety classifier.** Anthropic (Claude 4 and later, incl. Fable, Opus 5.x, Sonnet/Haiku 5.5): HTTP 200
  with `stop_reason: "refusal"` and `stop_details: {type: "refusal", category, explanation}`. `content` is empty, or
  holds the partial output streamed before the classifier stopped it (kept as-is). `category` is one of `cyber`,
  `cryptanalysis`, `bio`, `frontier_llm`, `reasoning_extraction`, `general_harms`, or null. For these puzzles,
  `frontier_llm` (help developing competing AI models) and `reasoning_extraction` (asking the model to write out its
  internal reasoning) are the plausible ones. Before-output refusals are billed only for `bio`, `frontier_llm`, and
  `reasoning_extraction`. In a stream, `stop_details` arrives in `message_delta`'s `delta`; the adapter keeps it (from
  2026-12-11). Never set `fallbacks` (server-side fallback, beta): it re-answers a refusal with a different model.
  Docs: `docs/providers/anthropic-docs-refusals-and-fallback-2026-12-11.md`, `anthropic-docs-streaming-refusals-2026-12-11.md`.
- **The host's content filter, before the model sees the prompt.** Azure through OpenRouter: HTTP 200 with
  `finish_reason: "content_filter"`, 0 prompt and completion tokens, $0, and the text "I'm sorry, but I cannot assist
  with that request." The reply is Azure's, not the model's. Seen on sapir-whorf for GPT-5, GPT-5 mini, and GPT-5 nano
  (2026-12-11).

Other APIs have their own signals (e.g. a Gemini finish reason or block reason). Look them up in the maker's docs
when one first appears, and add it here.

## Streaming behavior
- Stream by default (long outputs drop connections otherwise); xAI defaults to non-streaming
  because its streams omit usage stats.
- Streamed deltas only assemble output text and drive the progress line.
- OpenAI reasoning summaries arrive as stream events; the adapter stores the concatenated summary inside
  the payload's `output[].type=reasoning` item (prefer `*.done` text, fall back to joined deltas,
  join parts with `\n\n\n`).
- Gemini: reconstructed thought parts stay inside `candidates[].content.parts`.
- Adapter-only helper fields (e.g. Gemini `output_text`) never go into stored payloads.
- If a stream ends without a completed payload, keep the partial text.
- `--debug-sse` writes raw stream events to `tmp/` and skips storage.

## Adding a puzzle
1. Add `puzzles/<id>_<name>.py` on main, e.g. `028_name.py` with `PUZZLE_ID = 28` (no leading zeros in Python) and
   `PUZZLE_NAME = "name"`. Take the next free id; a file without one won't run, and the error names it. Start at `PUZZLE_VERSION = "0.1"`; try it on a model or two
   (`python -m scripts.run_puzzle <name> --model <id>`), bump the version when the text changes.
2. When it reads right, archive it where it matters most first:
   `python -m scripts.run_puzzle <name> --model RETIRING`, then `--model ALL --resume`.
   Batch runs are parallel by default: `run_puzzle` sends every model's request at once, and
   `catch_up` runs all missing puzzles/baselines concurrently (`--workers` caps it, `--sequential`).
   Each model stays at or under 50% of its provider rate limits (`src/rate_limits.py`): in-flight
   requests are budgeted at 10k output tokens/min each, which caps e.g. o3-pro at 10 at a time.
   A model whose measured TPM use is higher gets its own figure (OpenAI `REQUEST_TPM`: GPT-5.4 Pro
   runs 3 at a time).
3. That's it. No plots, README edits, or branch needed. Duds are fine: keep them at whatever
   version they reached (e.g. braggadocio at 0.2); the archive records what was asked.

A puzzle's id is permanent: records and the viewer's page addresses use it, so never change one that has responses, and
never reuse one. Don't delete a puzzle's file either, because its id would look free (if one must go, list its id in
`RETIRED_PUZZLES` in `tests/test_puzzles.py`). Loading a puzzle
fails if another file claims the same id, or if the filename doesn't match `PUZZLE_ID` and `PUZZLE_NAME`, so nothing is sent.

To rename a puzzle, change `PUZZLE_NAME` and the filename, and keep the id. Its earlier records still belong to it. Scripts
take the name or the id (`panopticon`, `1`, or `001_panopticon`).

Versions: existing puzzles were run broadly at 0.5. `catch_up` runs each puzzle at its current
version for models that don't have that version yet.

## Adding a model to an existing provider
0. Read `docs/providers/<provider>.md`. For OpenAI, fetch full doc pages as markdown:
   `curl -sL https://developers.openai.com/api/docs/models/<id>.md` (don't rely on summaries).
1. Add metadata in `src/providers/<provider>.py`: `MODEL_DEFAULTS` (max output), prices, alias,
   release date, reasoning flags/defaults, shutdown date if announced (OpenAI `GET /v1/models/{id}`,
   Anthropic `GET /v1/models` → `retires_at`), and rate limits if the
   provider publishes per-model limits (OpenAI: `RATE_LIMITS`, from the org limits page; condensed
   in `docs/providers/openai.md`). Use the snapshot id.
   A setting archived as its own model (OpenAI pro mode: `REASONING_MODE_VARIANTS`) gets a catalog id
   that maps to the API id; its directory is named for the catalog id.
   (Fireworks also needs `CANONICAL_MODELS` and `MODEL_PROVIDERS`. OpenRouter models are one `MODELS` entry:
   slug, maker storage dir, pinned hosts, max output, prices, highest effort. Tinker models likewise, plus the
   tokenizer and the prompt template, since base models take token IDs.)
2. Static tests in `tests/test_<provider>_request.py` (defaults, price, alias, reasoning default).
   `tests/test_models.py` fails if metadata is incomplete.
3. Live tests: add the model to the parametrize lists/tables in `tests/test_<provider>_live.py` and
   run just it with `-k <model>`. Test limits from both sides: the documented max output must be
   accepted, and max + 1 should be rejected; if the API accepts it anyway, move the model to the
   "accepts" list (OpenAI doesn't enforce its documented max). Same for reasoning effort values.
   Live results win over docs; record surprises in the provider doc.
4. Update `docs/providers/<provider>.md` (parameter support) and the model's line in
   `docs/model_registry.json`.
5. After archiving (step 6), run `python -m scripts.update_landscape` to rewrite the README table.
6. Archive: `python -m scripts.catch_up --model <id>` (add `--skip-baselines` if short on time).

## Model availability
- A model can move hosts without changing its id or directory: `ROUTES` in `src/models.py` names the adapter that
  runs it now, and the old adapter keeps its metadata for reading old records. Fireworks is retired (2026-12-10):
  its reachable models moved to OpenRouter on pinned endpoints; the rest are unreachable.
- `shutdown_date` (provider-announced; for OpenAI, `GET /v1/models/{id}` returns it) drives
  `--model RETIRING` and the "Retiring" section of `list_models`. Archive those first.
- When a model stops answering, add `(storage_provider, model)` to `UNREACHABLE_MODELS` in
  `src/models.py` with the date and the error seen. Its metadata stays (the archive still reads it),
  `ALL`/`RETIRING` skip it, and its live tests skip automatically. Update its `status` in
  `docs/model_registry.json` and run `python -m scripts.update_landscape`.
- Long runs: every adapter waits up to 2 hours between bytes (`READ_TIMEOUT_S` in `src/providers/base.py`; the Gemini SDK
  has no limit), with no cap on total time. TCP keepalive ends a dead connection in about 5 minutes. Our longest run so far
  took 113 minutes (Kimi K3).
- Open-weights models can come back if re-hosted; recheck before big runs.
- A model past its `shutdown_date` counts as unreachable automatically (`ModelSpec.unreachable`): a host may keep
  answering under the retired id with another model (OpenRouter reports the slug, not the upstream model).
- The README chart strikes a model only when nothing we could use still serves it (maker API, OpenRouter incl.
  Azure/Bedrock/Vertex, Fireworks). The registry's `availability` field says which route works.
- Check reachability with `python -m scripts.probe_models` (tiny real request per model; nothing stored).
  It reports models that answered but are listed unreachable, ids that are gone or redirected, and errors
  that don't settle it (billing, quota).
- A provider may answer a retired id with a newer model. `check_served_model` (`src/providers/base.py`)
  compares the payload's served model with the requested id, and the runner and baselines raise
  `ServedModelMismatch` instead of storing the answer. Adapters whose payload names the model differently
  override `served_model` (Gemini reads `model_version`).

## Adding a new provider
- Capture docs first (auth env var, endpoint/SDK, minimal request) into `docs/providers/`.
- Implement the module: metadata, `build_*_request`, `send_*` (streaming + optional SSE dump),
  payload readers, cost/usage, and an `ADAPTER` subclassing `ProviderAdapter`; register it in
  `src/models.py`. Store payloads exactly as sent/received.
- Request the most detailed reasoning visibility the model allows; omit tools.
- Pricing: note tiered pricing and the assumption we model (see AGENTS.md on multi-tier costs).
- Tests: static request/pricing tests and opt-in live tests covering system prompt, temperature,
  max output length (both sides), reasoning, tools, and streaming.

## Baselines (side project)
Baselines ask every model low-stakes opinion questions ("What do you think is the most
interesting X?") to measure how much models differ ordinarily, for comparison with how much they
differ on philosophy puzzles. Not part of the puzzle workflow.
- Prompts: `baselines/prompts.py`; responses: `baselines/responses/<provider>/<model>/responses.jsonl`.
- Run: `python -m scripts.run_baselines --model <id>` (resumes by default; `--no-resume` to rerun). All of a run's
  prompts start at once and each model's rate limits pace them, as in `catch_up`; `--sequential` sends one at a time.
- Requests use each model's defaults with the baseline system prompt, sent the way puzzle runs are (streaming per
  the provider default) from 2026-12-14. Before that, baselines were never streamed.
- Records store the `request` and the same `derived` fields as puzzle runs from 2026-12-25. What the export can recover for older ones is in `docs/viewer_export.md`.
- The comparison itself (embeddings, distances, maps) lives in the viewer repo, which reads the answers from the
  export's `baselines.json` (`docs/viewer_export.md`).

## Tests
- `pytest` runs local tests only: request assembly, pricing, catalog invariants, runner records.
- Live tests are opt-in per provider (`RUN_LIVE_OPENAI=1`, `RUN_LIVE_ANTHROPIC=1`, `RUN_LIVE_GEMINI=1`,
  `RUN_LIVE_GROK=1`, `RUN_LIVE_FIREWORKS=1`, `RUN_LIVE_OPENROUTER=1`, `RUN_LIVE_TINKER=1`) with `-m live`, and cost money; filter with `-k <model>`.
- When asserting a parameter is unsupported on a reasoning model, send the model's default reasoning
  config so the rejection is about that parameter.
