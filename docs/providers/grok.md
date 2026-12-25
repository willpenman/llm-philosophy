# Grok Provider Notes

- NOTE: Grok usage appears to include a large hidden prompt prefix that is reported as part of
  `prompt_tokens_details.text_tokens` and mostly shows up as `cached_tokens` (650 for no-system-prompt, 150
  when there is a system prompt). This inflates prompt token counts beyond the visible text.
  We do not yet model cached-token pricing; current cost estimates will overstate input cost.
- NOTE: Grok streaming currently omits usage stats in SSE chunks (contra docs). We default to non-streaming
  to retain usage data and since no model has so far pushed to high token outputs. If connections drop, users can rerun with `--streaming true`.
    - Actual SSE chunks (Jan 2026, incl 4.1): `{"id": "881b35e0-6d73-ccd5-74c4-5c7fa318adf0", "object": "chat.completion.chunk", "created": 1769224571, "model": "grok-4-1-fast-reasoning", "choices": [{"index": 0, "delta": {"content": " rebellion"}}], "system_fingerprint": "fp_8c17c6cdd4"} ... {"id": "881b35e0-6d73-ccd5-74c4-5c7fa318adf0", "object": "chat.completion.chunk", "created": 1769224572, "model": "grok-4-1-fast-reasoning", "choices": [{"index": 0, "delta": {}, "finish_reason": "stop"}], "system_fingerprint": "fp_8c17c6cdd4"}`

## Grok 4.20 and later (supported 2026-12-25)
- `grok-4.7`, `grok-4.6`, `grok-4.5`, `grok-4.3` take `reasoning_effort`; we send `xhigh`, their highest (accepted live).
  `grok-4.20-0309-reasoning` rejects it (400 "does not support parameter reasoningEffort").
- Chat Completions now returns readable reasoning in `message.reasoning_content` (every reasoning model above). The adapter
  stores it and labels it "raw"; xAI doesn't say whether it's a summary.
- Streams now report usage with `stream_options: {"include_usage": true}`, so the adapter streams by default. The notes
  below about missing usage and reasoning text describe the retired models.
- Max output: xAI sets no text output limit, so we state 90% of the context window (450,000 for 4.5-4.7, 900,000 for 4.3
  and 4.20). 450,000 was accepted on all of them.
- Prices per M: 4.5-4.7 $2 / $6; 4.3 and 4.20 $1.25 / $2.50.

## Availability (checked 2026-12-10)
- **No supported Grok model can be called any more.** On 2026-05-15 xAI retired `grok-3`, `grok-4-1-fast-*`,
  `grok-4-fast-*`, `grok-4-0709`, and `grok-code-fast-1`. The ids still return 200, but **grok-4.3 answers**
  (reasoning ids at `low` effort, non-reasoning at `none`), and the payload's `model` says `grok-4.3`. Our last true
  records are from 2026-04-25. See `grok-docs-may-15-2026-retirement.md`. The runner now refuses to store a
  response whose served model differs from the request.
- Current text models (`GET /v1/language-models`, docs.grok.com model pages): `grok-4.7` (2026-09-21),
  `grok-4.6` (2026-08-12), `grok-4.5` (2026-07-16), `grok-4.3` (2026-04-30), `grok-4.20-0309-reasoning` /
  `-non-reasoning` (2026-03-09), and `grok-4.20-multi-agent-0309` (not allowed on Chat Completions).
  - 4.5 / 4.6 / 4.7: 500k context, "no text output limit", `reasoning_effort` `low`/`medium`/`high` (default)/`xhigh`.
  - 4.3: 1M context, `reasoning_effort` `none`/`low` (default)/`medium`/`high`/`xhigh`.
  - Encrypted reasoning only (Responses API); no readable reasoning text.
- Docs moved to docs.grok.com (company name in docs: "SpaceXSI"); pages are fetchable as markdown, e.g.
  `curl -sL https://docs.grok.com/developers/models/grok-4.7.md`; index at https://docs.x.ai/llms.txt.
  Release notes snapshot: `grok-docs-release-notes-2026-12-10.md`.

- API: Chat Completions (`POST https://api.x.ai/v1/chat/completions`)
- Auth: `XAI_API_KEY`
- Docs: local copies in `docs/providers/grok-docs-reasoning.md` and `docs/providers/grok-docs-streaming.md` (remote docs are JS-rendered)
  - Underspecified: `max_tokens` (not documented and seems to be not respected)
- Timeout: docs recommend extending timeouts for reasoning models; adapter defaults to the shared 2 hours (`READ_TIMEOUT_S`).

## Models
- grok-4-1-fast-reasoning (Grok 4.1 Fast Reasoning)
- grok-3 (Grok 3)
- grok-2-vision-1212 (Grok 2) (unreachable as of march 2026)

## Model parameter availability
- Source: local xAI docs in repo (reasoning + streaming).
- grok-4-1-fast-reasoning:
  - Adapter supports: `messages` with `system` and `user` roles, `max_tokens`, `temperature`, `top_p`, `stream` (SSE).
  - Live-verified: system prompt, `temperature`.
  - Max output tokens: 256k (purported; unverified).
  - Not supported on reasoning models: `presencePenalty`, `frequencyPenalty`, `stop` (docs warn these return errors).
  - `top_p` (not documented in local guides; unverified).
  - Not supported: `reasoning_effort` (docs warn it returns an error for grok-4* reasoning models).
  - Reasoning visibility: no `reasoning_content` returned for Grok 4.x; encrypted reasoning only described for the Responses API, not the Chat Completions API.
  - Usage: docs mention `reasoning_tokens` in usage metrics; verify exact field shape live.
  - Usage shape (docs): `usage.prompt_tokens`, `usage.completion_tokens`, `usage.total_tokens`, plus
    `usage.prompt_tokens_details.{text_tokens,audio_tokens,image_tokens,cached_tokens}` and
    `usage.completion_tokens_details.{reasoning_tokens,audio_tokens,accepted_prediction_tokens,rejected_prediction_tokens}`.
- grok-3:
  - Adapter supports: `messages` with `system` and `user` roles, `max_tokens`, `temperature`, `top_p`, `stream` (SSE).
  - Live-verified: `temperature`.
  - Max output tokens: 16,384 (per Reddit experiments; unverified).
  - Reasoning: not a reasoning model (expects `reasoning_effort` to be rejected; live test added).
- grok-2-vision-1212:
  - Vision-capable model; adapter currently sends text-only requests.
  - Adapter supports: `messages` with `system` and `user` roles, `max_tokens`, `temperature`, `top_p`, `stream` (SSE).
  - Temperature: unverified (live test added).
  - Max output tokens: 131,072 (per xAI pricing sheet; unverified).
  - Reasoning: not a reasoning model (expects `reasoning_effort` to be rejected; live test added).

## Streaming payload shape
- SSE chunks look like `chat.completion.chunk` objects with `choices[].delta.content` and a terminating `data: [DONE]` event (per local streaming guide).
- The adapter reconstructs a final `chat.completion`-like payload from stream deltas when no final payload is delivered.

## Pricing schedule
- grok-4-1-fast-reasoning: input $0.20 / output $0.50 per million tokens.
- grok-3: input $3.00 / output $15.00 per million tokens.
- grok-2-vision-1212: input $2.00 / output $10.00 per million tokens.

## Usage counts
- `completion_tokens` leaves out reasoning; `completion_tokens_details.reasoning_tokens` is on top of it (prompt + completion +
  reasoning = `total_tokens`, all five archived Grok 4.1 Fast records with usage). Cost math before 2026-12-22 undercounted it.
