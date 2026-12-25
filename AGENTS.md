# AGENTS.md

## Mission
Archive how LLMs answer philosophy puzzles about their own kind of being, across providers, before the models are shut down. The repo holds the puzzles, a shared system prompt, the runner, and the append-only record of requests and responses; a viewer on Will's site presents them. Favor getting responses captured over polish.

## Development
- Use python (3.13) through the venv: `source .venv/bin/activate`
- For API reference, do not trust your intuition. Consult local docs in provider-specific file (e.g. `docs/providers/openai.md`) and/or use web search to identify current api syntax. When unsure, highlight to user and wait to finish the task until given confirmation.
  - Read whole doc pages, not web-agent summaries. OpenAI docs are fetchable as markdown: `curl -sL https://developers.openai.com/api/docs/<path>.md` (e.g. `models/gpt-5-pro`, `deprecations`, `guides/background`).
- Work on main; no feature branches needed for puzzles or models.
- Runners stay at or under 50% of each model's provider rate limits (`TARGET_FRACTION` in `src/rate_limits.py`). Don't raise concurrency by bypassing the limiter; record new limits in the provider module instead (OpenAI's are condensed in `docs/providers/openai.md`).
- Task wrap-up: 
  - Document any long-term insights about agent abilities and directions here
  - Document model-specific parameter availability in the provider-specific file.
  - Keep `docs/model_registry.json` current (every notable model; fields in `docs/model_release_registry.md`), then run `python -m scripts.update_landscape` to rewrite the README "Model landscape" table from it. Rerun that after archiving a model's first response, which makes it bold.
- The README is public-facing (it's the repo's face on GitHub), and Will writes its prose. Agents update the landscape table (through the registry, never by hand) and nothing else there unless Will asks. Put explanations, caveats, and status notes in `docs/`.

## Puzzle focus
- Puzzles are meant to be specific to LLM ontology and contemporary model behavior, not restating classic philosophical puzzles.
- Adding one is a file in `puzzles/` (`<id>_<name>.py`, next free id; ids are permanent and never reused) plus `python -m scripts.run_puzzle <name> --model RETIRING`, then `--model ALL --resume`. See `docs/spec.md`.
- Never delete a puzzle file, even a dud: its responses and viewer page belong to its id, which would look free again. If one is about to be deleted, remind Will.

## Testing guidance
- Prefer minimal, local tests that validate core invariants and avoid external dependencies.
- When adding new provider/model functionality, create tests that verify the parameters and values most relevant to this eval suite: system prompt, temperature, max output length, level of reasoning/thinking, tool use. These differ per model and some models may not have these available!
- Test limits from both sides: the documented value should be accepted and the first value past it rejected (e.g. stated max output, and max + 1). Docs and actual enforcement often differ; when the API accepts the out-of-range value, record that by moving the model to the "accepts" list.
- Consider existing tests before adding new ones; do not duplicate tests.
- Group tests thematically using section comments (keep similar live checks clustered).
- When adding support for a new model, use the parametrize lists to add it per live test; test only the new one by passing the -k flag
- Paid/live provider tests must be opt-in and clearly labeled with cost and env requirements, pass in the relevant RUN_LIVE flag (e.g., `source .venv/bin/activate && RUN_LIVE_OPENAI=1 pytest -k streaming_captures_long_output_live -m live`). Default runs should skip them.
- OpenRouter live tests: `RUN_LIVE_OPENROUTER=1 pytest tests/test_openrouter_live.py -m live -k <model>`.
- Tinker live tests: `RUN_LIVE_TINKER=1 pytest tests/test_tinker_live.py -m live`.
- Live streaming tests can take longer than typical unit tests; allow up to ~60s for them to complete. Pro models (o3-pro, GPT-5.x Pro) take minutes per call; run one background pytest per model with `-k` to parallelize.
- Live tests for models in `UNREACHABLE_MODELS` skip automatically (`tests/conftest.py`), so keep retired models in the lists as a record.

## Pointers
- Layout, storage schema, puzzle/model workflows, and availability handling live in `docs/spec.md`.
- `python -m scripts.export_viewer` normalizes the archive for the viewer site (separate repo); the format and its status/thinking labels are in `docs/viewer_export.md`. Check it after adding a provider or model.
- `python -m scripts.list_models` shows what's reachable, retiring (with shutdown dates), and unreachable.
- `python -m scripts.probe_models` sends one tiny real request per supported model and reports ok / gone / redirected / couldn't tell. Run it before a big run.
- `docs/providers/other-labs.md`: how to reach labs we don't have adapters for yet. `docs/providers/openrouter.md`: the OpenRouter adapter (one key for most labs outside OpenAI, Anthropic, Google, and xAI). `docs/providers/tinker.md`: Thinking Machines' Tinker, for Inkling 2 Mini Base, the Inkling 2 chat models, and Inkling-Small.

## Long-term insights
- Cost modeling needs to support multi-tier pricing (modality, service tier, long-output tiers like Gemini) beyond simple input/output rates.
- Availability changes silently: in Dec 2026 a check found 4 dead closed models and every Fireworks-hosted model gone. Before a big run, probe with `list_models` plus a tiny request per model; a 404 on a tiny request is the reliable signal (provider model lists lag in both directions).
- OpenAI exposes `shutdown_date` on `GET /v1/models/{id}`; use it for `MODEL_SHUTDOWN_DATES`.
- Anthropic's `GET /v1/models` exposes `retires_at`, `max_tokens`, and per-model effort/thinking capabilities; use it the same way.
- A 200 doesn't mean the model still exists. Providers retire ids by routing them to a newer model: xAI sent grok-3 and grok-4.1-fast to grok-4.3 on 2026-05-15, Google sent gemini-3-pro-preview to 3.1 on 2026-03-09 (four runs filed as "3 Pro" were 3.1's; they were moved to 3.1 with an `amended` note) and gemini-2.5-pro to 3.8 Flash on 2026-12-01, and DeepSeek, Qwen, and Mistral do the same. The payload's `model` (`model_version` on Gemini) is the truth. The runner and baselines now refuse to store a mismatch (`check_served_model`).
- Provider docs are mostly fetchable as whole markdown pages: OpenAI `<url>.md`, Anthropic `platform.claude.com/docs/en/<path>.md`, Gemini `<url>.md.txt`, xAI `docs.grok.com/...md`, Mistral `docs.mistral.ai/llms/.../llms.txt`, Z.ai / MiniMax / QwenCloud / Kimi (`platform.kimi.ai/docs/<path>.md`) `<url>.md`, Tinker `tinker-docs.thinkingmachines.ai/<page>/index.md`. The changelogs give exact launch and shutdown dates. Web search summaries of post-2026 releases often conflict, so prefer the maker's page.
- Gemini checks billing before the model id, so a 402 "prepayment credits are depleted" says nothing about availability.
- Every response record says where it ran (`derived.served_by`: `api` + `host`), and readers parse by `api`. Hosting changes over a model's life (OpenAI API → Azure via OpenRouter; Fireworks → OpenRouter), so don't infer the host from the directory. Models move hosts via `ROUTES` in `src/models.py`.
- A host can silently cap output below what it lists and accepts: DeepInfra took `max_tokens` 943,718 for Inkling 2 Mini but stopped at exactly 65,536, mid-reasoning. After a first archive run, look for `length` finishes at round numbers below the stated max.
- When pinning an OpenRouter host, check live that it keeps the model's behavior: endpoint tags show quantization (prefer native/full precision), and a host can silently drop reasoning (Bedrock serves Kimi K2.5 without thinking).
- A model retired by its maker may still be served elsewhere: OpenRouter reaches Azure (gpt-4o-2024-05-13; GPT-5, mini and nano after OpenAI shut them down 2026-12-11), Amazon Bedrock (Claude Opus 4.1, Sonnet 4.5), and third-party open-weights hosts. The README chart strikes a model only when no such route remains. OpenRouter's response `model` is always the slug, so it hides upstream redirects; that's why a model past its `shutdown_date` now counts as unreachable automatically.
- SDK enums can lag the API: google-genai 1.59 lacks `ThinkingLevel.XHIGH` but passes unknown values through with a warning, so check that before upgrading an SDK across major versions.
- Google closes deprecated models to projects that never called them (404 "no longer available to new users"; Gemini 4 Argon was lost this way). Add a Gemini model while it's current, not when its deprecation is announced.
- OpenAI accepts `max_output_tokens` far above the documented max (no model rejects max + 1), so the documented max is what we use and state in the system prompt.
- OpenRouter has no request rate limit on paid models, but on a small prepaid balance it caps money in flight. Each running request holds input + `max_tokens` at list price, and the holds may total about half the balance. Argon's 65k max output holds $1.31, so 12 at once on a $22 balance got four 402s. The adapter paces by dollars (`IN_FLIGHT_BUDGET_USD`) and retries that 402. The budget is dynamic: hours later, at a lower balance, ~$75 of overlapping Kimi K3 holds all went through. Test before assuming a big hold is refused; the retry is what keeps runs safe. See `docs/providers/openrouter.md`.
- Finish archiving before a model's shutdown date, not on it: the six OpenAI models due 2026-12-11 already returned 404 by that evening, Pacific time (already 2026-12-12 in UTC), and missed all 12 new puzzles. The fix in progress went to the wrong venv (next note).
- Refusals are archived as-is, never dropped or retried away; see "Refusals and filtered responses" in `docs/spec.md`. They come from the model, the maker's classifier (Anthropic's `stop_reason: "refusal"` with a `stop_details.category`; expect some from Fable and other Claude models on these LLM-ontology puzzles), or the host (Azure's filter blocked sapir-whorf for all three GPT-5 models with a 200 and a canned reply).
- Run scripts from this repo's `.venv`. The OpenAI adapter imports its SDK only at send time, so another venv fails after each request is logged ("No module named 'httpx'"). The other adapters use urllib, so they still work and the cause isn't obvious.
- Finish a new model's live tests before its first archive run: results sometimes change what we send (Will, 2026-12-25).
- OpenRouter's maker endpoints can be blocked by account settings (DeepSeek's trains on prompts, MiniMax's is "provisional"): a
  404 naming "data policy" or "provisional providers" means pick another host, not that the model is gone.
- Some hosts report more reasoning tokens than output tokens (DeepInfra's gpt-oss-120b); output is what's billed, so the export
  leaves that split null.
- Refactors of the runner can be checked offline: snapshot dry-run request payloads for every model × puzzle, plus full runs with the provider send mocked to return stored payloads, then diff before/after.
- On a third-party host, check that the effort setting does anything: send one prompt at the lowest and highest effort and compare reasoning tokens (cheap). Every Kimi/Inkling host honored it (2026-12-11). Docs also overstate restrictions: Moonshot's "fixed" temperature and "always reasons" K3 both gave way through OpenRouter.
- Billed tokens don't show rate-limit use. GPT-5.4 Pro bills ~1.2k output tokens/min but its hidden internal turns take ~50-60k of TPM each, and requests started together hit their turns together. A catch-up of 13 at once lost 6 to rate-limit errors that arrived mid-stream, not as 429s. To size a model's in-flight cap, poll `x-ratelimit-remaining-tokens` with tiny requests while one real request runs (`docs/providers/openai.md`). OpenAI sometimes leaves those headers out, so check they're present.
- Account-only discounts (e.g. 50% off GPT-6.2 Astra for Will's org until 2027-01-15) aren't on public price pages. Keep list prices in the price schedules and note the promo and its end date in the provider doc, so a reader knows shown costs overstate the bill.
- OpenAI made pro a `reasoning.mode` from GPT-5.6 on. Mode stacks with effort, and we run one setting per model, so a pro mode is archived as its own catalog model mapped to the base API id (`REASONING_MODE_VARIANTS`). A provider turning a model into a parameter gets the same treatment when it changes the configuration in a way effort doesn't.
- Baselines and puzzle runs share request settings, streaming included. A non-streamed reply sends nothing until it's done, so a read timeout meant for gaps between chunks caps the whole generation: Anthropic's 60s cut off Fable 5's longer baselines (2026-12-14), and those generations were still billed.
- One maker can retire a model on one API and keep it on another: the Gemini API routes Argon to Carbon since 2026-12-15, but Vertex serves it until at least 2027-10-13. Check each host's own lifecycle page before calling a model gone, and pin the host that still has it.
- A dropped connection looks like a normal end of stream to Python's HTTP reader, so three cut-off responses were filed as whole (a wifi change, 2026-12-14). Only the provider's finish reason proves an answer ended; it's stored as `derived.completed`, and a new adapter must implement `finish_reason` and pass mid-stream failures through `raise_with_partial`, or the partial text is lost (it was for 8 Opus 5.6 puzzles when the balance ran out, 2026-12-21). Never add a short read timeout: use `READ_TIMEOUT_S` in `src/providers/base.py`.
- Base models need their prompt as token IDs on Tinker: its text prompts don't parse special tokens, so a chat template sent as text arrives as literal characters and the model imitates it. Cloudflare in front of Tinker 403s ("1010") urllib's default User-Agent.
