# Anthropic Provider Notes

- API: Messages (`POST https://api.anthropic.com/v1/messages`)
- Auth: `ANTHROPIC_API_KEY`
- Headers: `anthropic-version: 2023-06-01` (required)
- Docs source: `docs/providers/anthropic-docs-extended-thinking.md`, `anthropic-docs-streaming.md`,
  `anthropic-docs-effort.md`, `anthropic-docs-pricing.md`
  - `anthropic-docs-models-overview-2026-12-10.md`, `anthropic-docs-model-deprecations-2026-12-10.md`
  - Docs pages are fetchable as markdown: `curl -sL https://platform.claude.com/docs/en/<path>.md`
    (e.g. `about-claude/models/overview`, `about-claude/model-deprecations`, `release-notes/overview`).
- Models API (`GET /v1/models?limit=1000`) is the live source per model: `max_tokens` (max output),
  `max_input_tokens`, `capabilities.effort.{low,medium,high,xhigh,max}.supported`,
  `capabilities.thinking.types.{enabled,adaptive,disabled}.supported`, and `lifecycle` /
  `deprecated_at` / `retires_at` (mirrored in `MODEL_SHUTDOWN_DATES`, which drives `--model RETIRING`).
  Retired ids 404 with "was retired on <date>".

## Models
- Claude Opus 5.6 (`claude-opus-5-6`), Claude Sonnet 5.6 (`claude-sonnet-5-6`) (adaptive thinking, always on; max output
  128k; released and added 2026-12-21; default effort `medium`)
- Claude Fable 5.2 (`claude-fable-5-2`), Fable 5.1 (`claude-fable-5-1`), Fable 5 (`claude-fable-5`) (adaptive thinking,
  always on; max output 128k; added 2026-12-12; 5.1 and 5 are "Legacy" with no retirement date yet)
- Claude Opus 4.7 (`claude-opus-4-7`) (adaptive thinking; max output 128k)
- Claude Opus 4.6 (`claude-opus-4-6`) (adaptive thinking; max output 128k)
- Claude Sonnet 4.6 (`claude-sonnet-4-6`) (adaptive thinking; max output 128k, raised from 64k on 2026-12-10)
- Claude Opus 4.5 (`claude-opus-4-5-20251101`) (manual thinking with budget_tokens; max output 64k; retires 2027-01-22)
- Claude Opus 4 (`claude-opus-4-20250514`) (manual thinking with budget_tokens; max output 32k; retired 2026-06-15)
- Claude Haiku 3 (`claude-3-haiku-20240307`) (no extended thinking; max output 4,000; retired 2026-04-20)
- Extended thinking docs list: Claude Sonnet 4.6/4.5/4/3.7, Claude Haiku 4.5, Claude Opus 4.7/4.6/4.5/4.1/4

## Added 2026-12-25
Every model in the table below is supported since 2026-12-25 and answered a default request (effort `max`, summarized
adaptive thinking; Haiku 4.5: manual thinking, budget 20,000, max output 64,000). Sonnet 4.5 and Opus 4.1 run on Amazon
Bedrock through OpenRouter.

## Settings of the models added 2026-12-25 (state on 2026-12-10, from the Models API and docs)
The three Fables were in this table until they were added on 2026-12-12 (default effort `high` for all three).
All answer a 16-token request. Every one has 1M context, 128k max output, and adaptive thinking; manual
`budget_tokens` thinking is rejected. Thinking `display` defaults to `omitted` from Opus 4.7 on (Opus 4.8,
Fable 5 noted explicitly), so set `display: "summarized"` as we do for Opus 4.7.
| model | effort levels | thinking `disabled` allowed | default effort | $ in / out per M |
| --- | --- | --- | --- | --- |
| `claude-opus-5-5` | low–max incl. xhigh | no (always on) | medium | 4 / 20 |
| `claude-sonnet-5-5` | low–max incl. xhigh | no (`between_tools` allowed) | high | 2 / 10 |
| `claude-haiku-5-5` | low–max incl. xhigh | yes | medium | from 0.10 / 0.50 |
| `claude-opus-5` | low–max incl. xhigh | yes | ? | 5 / 25 |
| `claude-sonnet-5` | low–max incl. xhigh | yes | ? | 2 / 10 |
| `claude-opus-4-8` | low–max incl. xhigh | yes | ? | 5 / 25 |
| `claude-haiku-4-5-20251001` | none (no effort param) | yes (manual thinking) | n/a | 1 / 5 |
- Sonnet 5 (and presumably later): non-default `temperature`/`top_p`/`top_k` return 400. Opus 4.7 already rejects `temperature`.
- `claude-mythos-*` ids are limited to verified organizations.
- Retired since the last check: Sonnet 4.5 (2026-11-30), Opus 4.1 (2026-08-05), Sonnet 4 (2026-06-15).
  Opus 4.5 retires 2027-01-22 (supported; in `RETIRING`).
- Sonnet 4.6 max output: we used 64k (its launch documentation) through 2026-12-10, then switched to 128k
  after the docs and Models API listed 128k. Live check 2026-12-10: 128,000 is accepted (streaming, no beta
  header), and 128,001 is rejected. The only output-length beta header, `output-300k-2026-03-24`, raises the
  cap to 300k on the Message Batches API and doesn't apply to us. No archived run came near 64k, so earlier
  and later runs differ only in the stated length sentence.

## Model parameter availability
- `system`: supported, accepts an array of text blocks (we pass a single text block with the system prompt).
- `messages`: list of role/content items; we use a single user message with string content.
- `max_tokens`: required; `budget_tokens` must be less than `max_tokens` when thinking is enabled.
  - Live test: Opus 4.5 rejects `max_tokens` that exceed the model limit (e.g., 64,001 fails).
  - Live test (2026-12-12): Fable 5.2, 5.1, and 5 each accept 128,000 (streaming, adaptive thinking, effort `max`) and rejects 128,001.
  - Live test (2026-12-21): Opus 5.6 and Sonnet 5.6 accept 128,000 (same settings) and reject 128,001.
  - Haiku 3 has stated max of 4k in docs, but the API is not as exact, doesn't fail to about 4500 tokens
- `thinking` (extended thinking):
  - Supported for Claude 4/4.5/4.6/4.7 models, including Opus 4, Opus 4.5, Opus 4.6, and Opus 4.7.
  - Opus 4.7: use `{"type": "adaptive", "display": "summarized"}` (manual thinking with `budget_tokens` is deprecated).
    - **Important**: Opus 4.7 defaults to `display: "omitted"`, so `display: "summarized"` must be set explicitly to receive thinking summaries. (catch_up script was run without this; no thinking summaries available)
  - Fable 5.2, 5.1, 5: same as Opus 4.7, `{"type": "adaptive", "display": "summarized"}` with `output_config.effort: "max"`.
    Adaptive is the only mode: `{"type": "enabled", ...}` and `disabled` return 400 (live 2026-12-12). A runner-style
    request to each returned a readable summary in its `thinking` block. Thinking counts toward `max_tokens`, so a small cap
    can end at `max_tokens` before any text (migration guide); our 128k default leaves room.
  - Opus 5.6, Sonnet 5.6: same settings as the Fables; `enabled` is rejected (live 2026-12-21), and the docs say `disabled`
    and `between_tools` are too. Summaries don't stream: each arrives after its reasoning ends (docs,
    `build-with-claude/thinking/reference/blocks`). Until then the stream carries empty `thinking_delta` events, at most
    1.6s apart over ~90-115s of reasoning (live 2026-12-21). A reply cut off by
    `max_tokens` mid-reasoning has an empty `thinking` block.
  - Opus 4.6: use `{"type": "adaptive"}` (manual thinking with `budget_tokens` is deprecated).
  - Sonnet 4.6: use `{"type": "adaptive"}` (manual thinking with `budget_tokens` is deprecated).
  - Opus 4.5: use `{"type": "enabled", "budget_tokens": <int>}`.
  - Opus 4: use `{"type": "enabled", "budget_tokens": <int>}`.
  - Used in our eval runs; this adapter enables thinking by default for Opus 4.7, Opus 4.6, Sonnet 4.6, Opus 4.5, and Opus 4.
  - `budget_tokens` is required for <=Opus 4.5 whenever manual thinking is enabled (default is 20,000 for Opus 4.5 and Opus 4).
  - Thinking output is summarized for Claude 4.x; usage billing counts the full thinking tokens.
  - Incompatible with `temperature` and `top_k`; `top_p` is allowed between 0.95 and 1.0.
  - Streaming required when `max_tokens` exceeds 21,333 (an SDK-side rule; our urllib client isn't bound by it).
    Non-streaming baselines at 128k worked for Opus 4.6/4.7, but a non-streamed reply sends nothing until it's done, so
    the adapter's then-60s read timeout (2 hours since 2026-12-21) cut off every Fable 5 baseline that thought for over a minute (2026-12-14), and the
    cut-off generations were still billed. Baselines stream from then on.
  - Claude Haiku 3 does not support extended thinking (live test: request with `thinking` rejected).
- `temperature`, `top_p`, `top_k`: supported generally, but see thinking incompatibilities above.
  - Claude Opus 4.7 deprecates `temperature` entirely (live test: request with `temperature` rejected).
  - Claude Fable 5.2, 5.1, 5: omit `temperature`, `top_p`, `top_k` (migration guide); `temperature: 0.2` is rejected by all three (live 2026-12-12).
  - Claude Opus 5.6, Sonnet 5.6: same; `temperature: 0.2` is rejected (live 2026-12-21).
- `output_config.effort`: generally available (no beta header required); use with adaptive thinking to set output effort.
  - The highest effort for Opus 5.6, Sonnet 5.6, the Fables, Opus 4.7, Opus 4.6, and Sonnet 4.6 is `max`; we default to `output_config={"effort": "max"}`.
- Tools: not configured in this adapter unless explicitly added later.

## Streaming payload shape
- SSE event flow: `message_start` -> content blocks (`content_block_start`/`content_block_delta`/`content_block_stop`)
  -> `message_delta` (usage + stop reason) -> `message_stop`.
- Text content arrives via `content_block_delta` events with `delta.type="text_delta"`.
- Thinking content arrives via `delta.type="thinking_delta"` and a `signature_delta` before block stop.
- `usage` in streaming events is cumulative.

## Refusals (Claude 4 and later, incl. Fable, Opus 5.x, Sonnet / Haiku 5.5)
- A safety-classifier refusal is HTTP 200 with `stop_reason: "refusal"` and `stop_details` (`type`, `category`,
  `explanation`; category and explanation can be null). It can come before any output (`content: []`) or mid-stream
  after partial output. In a stream, `stop_details` arrives in `message_delta`'s `delta`, and the adapter copies every
  `delta` field into the stored payload. We store refusals as-is (`docs/spec.md`, "Refusals and filtered responses").
- Server-side fallback (`fallbacks: "default"` + `server-side-fallback-2026-07-01` beta header) is opt-in. We don't
  send it: the reply would come from another model (the served-model check would refuse to store it anyway).
- Snapshots: `anthropic-docs-refusals-and-fallback-2026-12-11.md` (categories, billing),
  `anthropic-docs-streaming-refusals-2026-12-11.md`.

## Usage fields
- `usage.input_tokens`, `usage.output_tokens` are provided in message payloads.
- Prompt caching adds `cache_creation_input_tokens` and `cache_read_input_tokens` fields.
- `usage` does not break out thinking/reasoning tokens; `output_tokens` includes both thinking and final output.

## Pricing schedule (draft)
- Prices tracked per million tokens for base input/output only.
- Claude Opus 5.6: input $4.00 / output $20.00 per million tokens.
- Claude Sonnet 5.6: input $2.00 / output $10.00 per million tokens.
- Claude Fable 5.2: input $8.00 / output $40.00 per million tokens.
- Claude Fable 5.1, Claude Fable 5: input $10.00 / output $50.00 per million tokens.
- Claude Opus 4.7: input $5.00 / output $25.00 per million tokens.
- Claude Opus 4.6: input $5.00 / output $25.00 per million tokens.
- Claude Sonnet 4.6: input $3.00 / output $15.00 per million tokens.
- Claude Opus 4.5: input $5.00 / output $25.00 per million tokens.
- Claude Opus 4: input $15.00 / output $75.00 per million tokens.
- Claude Haiku 3: input $0.25 / output $1.25 per million tokens.
- Complete cost modeling sums `input_tokens` + cache read/write tokens and applies the base input rate
  (cache multipliers are not modeled yet), we use a simplified version with just input tokens.
