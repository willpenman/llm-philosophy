# OpenAI Provider Notes

- API: Responses (`POST https://api.openai.com/v1/responses`)
- Auth: `OPENAI_API_KEY`
- Docs: https://developers.openai.com/api/docs/ — every page is available as markdown by appending `.md`
  (e.g. `curl -sL https://developers.openai.com/api/docs/models/gpt-5-pro.md`). Read whole pages.
  - Local snapshots: `openai-docs-pasted.txt`, `openai-docs-responses-pasted.txt`, `openai-docs-gpt5.4.md`,
    `openai-docs-models-retiring-2026-12.md` (o3-pro, GPT-5 pro/mini/nano pages as fetched 2026-12-04).
- Shutdown dates: `GET /v1/models/{id}` returns `shutdown_date` (null if none announced); also
  https://developers.openai.com/api/docs/deprecations. Mirrored in `MODEL_SHUTDOWN_DATES`.
- SDK: openai-python `OpenAI()` client with Responses API, supports custom `base_url` (or `OPENAI_BASE_URL`) for OpenAI-compatible providers.

## Models
- Note that not all models appear consistently in the pricing on the docs
  - e.g. gpt-4o is listed on the pricing page as: gpt-4o ($2.50/$10), and gpt-4o-2024-05-13 ($5/$15). So there's clearly a difference due to price. The unmarked one probably points to gpt-4o-2024-11-20, and there's another one in the pricing that's only listed under fine-tuning, gpt-4o-2024-08-16 (which in the Models part is surprisingly marked as 'default')
- 5.2
- 5.1
- 5
- 5 mini
- 5 nano
- 5.2 Codex
- 5.1 Codex
- 5.1 Codex Max
- 5 Codex
- 5.2 Pro
- 5 Pro
- o3 pro
- o3
- o4 mini
- 4.1 nano
- o1 pro
- 4.5 preview (deprecated)
- o3 mini
- o1
- o1 mini (deprecated)
- o1 preview (deprecated)
- 4o
- 4o mini
- 4 turbo
- 5.2
- babbage 002 (deprecated)
- 4o
- 5.1 Codex mini
- 3.5 turbo
  - gpt-3.5-turbo-instruct (shutdown 9/28/26)
  - gpt-3.5-turbo-1106 (shutdown 9/28/26)
- 4
  - gpt-4-1106-preview (shutdown 3/26/26)
  - gpt-4-0613
  - gpt-4-0314 (shutdown 3/26/26)
  - gpt-4-0125 (i.e. 4 turbo preview (?) - deprecated, shuts down 3/26/26)
- oss-120b
- oss-20b

(excludes 'chat' models like 5.2 Chat, and various other TTS, image gen, realtime audio, embedding etc. models)

## Model parameter availability
- Source: pasted Responses API docs below plus live call results.
- Constraints: `max_output_tokens` is required for any call, and must be >= 16.
- o3-2025-04-16:
  - Supported: `system`/`user` input items, `max_output_tokens`, `reasoning` (`effort`, `summary`), `tools`, `tool_choice`, `seed`, `stream`, `stream_options` (per docs and live-verified).
  - Not supported: `temperature`, `top_p` (live call returns 400 unsupported parameter).
  - Max output upper bound is not reliably enforced in live calls (100001 and 1000001 both succeeded); trust docs for the effective limit.
  - Reasoning effort values:
    - Live: `low`, `medium`, `high` accepted; others (e.g. `ultra`) rejected - 400 unsupported.
  - Error shape observed for invalid `max_output_tokens` (below minimum): HTTP 400, `invalid_request_error`, `param: max_output_tokens`, `code: integer_below_min_value`.
- Debugging note: a `--debug-sse` run records raw SSE event JSONL (event objects such as `response.completed` and `response.reasoning_text.done`) under `tmp/` without writing to request/response JSONL storage.
- Streaming note: when SSE includes reasoning summary deltas (e.g. `response.reasoning_summary_text.delta`), the runner stores a concatenated summary inside the response payload reasoning item (`output[].type=reasoning`), preferring `*.done` content and falling back to joined deltas, using `\n\n\n` between parts.
- gpt-5-2025-08-07:
  - Supported: `system`/`user` input items, `max_output_tokens`, `reasoning` (`effort`, `summary`), `tools`, `tool_choice`, `stream`, `stream_options` (live-verified).
  - Not supported: `temperature`, `top_p` (live call returns 400 unsupported parameter).
  - Reasoning effort values: `low`, `medium`, `high` accepted (live-verified).
  - Defaults: `max_output_tokens=128000`.
- gpt-5.2-2025-12-11:
  - Supported: `system`/`user` input items, `max_output_tokens`, `reasoning` (`effort`, `summary`), `tools`, `tool_choice`, `seed`, `stream`, `stream_options`.
  - Not supported: `temperature` (live call returns 400 unsupported parameter).
  - Unverified: `top_p`.
  - Defaults: `max_output_tokens=128000`.
- gpt-4o-2024-05-13:
  - Supported: `system`/`user` input items, `max_output_tokens`, `temperature`, `top_p` (docs and live confirmation).
  - Not supported: `reasoning` (docs and live confirmation).
  - Constraints: `max_output_tokens` upper bound expected 64k output (per docs; unconfirmed).
- gpt-4-0613:
  - Supported: `system`/`user` input items, `max_output_tokens`, `temperature`, `top_p`, `tools` (expected based on model generation).
  - Not supported: `reasoning` (predates reasoning models).
  - Constraints: `max_output_tokens=8192`.
- Retiring batch (all shut down 2026-12-11; added and live-verified 2026-12-04):
  - Common to o3-pro-2025-06-10, gpt-5-pro-2025-10-06, gpt-5-mini-2025-08-07, gpt-5-nano-2025-08-07:
    - Supported: `system`/`user` input items, `max_output_tokens`, `reasoning` with `summary: "detailed"`, `tools` (`tool_choice: required`), `stream`.
    - Not supported: `temperature`, `top_p` (400 unsupported parameter, with reasoning at the model default).
    - `max_output_tokens`: the documented max is accepted, and so are max + 1 and 1,000,001 (not enforced). Values below 16 are rejected.
  - o3-pro-2025-06-10: max output 100,000; $20 / $80 per M. Reasoning effort `low`/`medium`/`high` accepted; `none`/`minimal`/`xhigh` rejected. Streaming works even though the model page doesn't list it (page suggests background mode for long requests; not needed so far). Responses API only.
  - gpt-5-pro-2025-10-06: max output 272,000; $15 / $120 per M. Reasoning effort only `high` (`none`/`minimal`/`low`/`medium`/`xhigh` rejected). Responses API only; calls take minutes even for trivial prompts.
  - gpt-5-mini-2025-08-07: max output 128,000; $0.25 / $2 per M. Reasoning effort `minimal`/`low`/`medium`/`high` accepted; `none`/`xhigh` rejected.
  - gpt-5-nano-2025-08-07: max output 128,000; $0.05 / $0.40 per M. Same effort support as mini.
  - Defaults: effort `high` for all four (their highest), summary `detailed`, streaming.
- Shut down 2026-10-23 (404 `model_not_found` as of 2026-12-04): gpt-4-0613, gpt-4o-2024-05-13. Their notes above are historical.
- `max_output_tokens` above the documented max is never rejected for any model tested (o3 through GPT-5.4 Pro and the retiring batch); trust docs for the effective limit.

## Reasoning effort defaults (docs excerpt)
- Supported values: `none`, `minimal`, `low`, `medium`, `high`, `xhigh`.
- gpt-5.1 defaults to `none` (no reasoning). Supported values for gpt-5.1: `none`, `low`, `medium`, `high`. Tool calls supported for all reasoning values in gpt-5.1.
- All models before gpt-5.1 default to `medium` reasoning effort, and do not support `none`.
- gpt-5-pro defaults to (and only supports) `high` reasoning effort.
- `xhigh` is supported for all models after gpt-5.1-codex-max.

## Pricing schedule
- Prices are tracked per million tokens for input/output only (other tiers not yet modeled).
- o3-2025-04-16: input $2.00 / output $8.00 per million tokens.
- gpt-4o-2024-05-13: input $2.50 / output $10.00 per million tokens.
- gpt-5-2025-08-07: input $1.25 / output $10.00 per million tokens.
- gpt-5.2-2025-12-11: input $1.75 / output $14.00 per million tokens.
- gpt-4-0613: input $30.00 / output $60.00 per million tokens.
- o3-pro-2025-06-10: input $20.00 / output $80.00 per million tokens.
- gpt-5-pro-2025-10-06: input $15.00 / output $120.00 per million tokens.
- gpt-5-mini-2025-08-07: input $0.25 / output $2.00 per million tokens.
- gpt-5-nano-2025-08-07: input $0.05 / output $0.40 per million tokens.

## Rate limits (Will's org, recorded 2026-12-04)
Runners keep each model at or under **50%** of these (`TARGET_FRACTION` in `src/rate_limits.py`;
per-model values in `RATE_LIMITS` in `src/providers/openai.py`). A streaming request spends tokens
at its output speed while it runs; our logs (output incl. reasoning ÷ duration) peak around 9k
tokens/min per request, and pro models run ~1.2k/min. Budgeting 10k/min per in-flight request, each
model may have 50% × TPM / 10k requests in flight: o3-pro 10, GPT-5 Pro 20, o3 100, GPT-5 200,
GPT-5 mini/nano 500. Request starts also stay under 50% of RPM. Re-copy from
https://platform.openai.com/settings/organization/limits when the tier changes.

| Model / shared-limit group | TPM | RPM |
| --- | ---: | ---: |
| o3 (`o3-2025-04-16`, shares with `chatgpt-o-latest`) | 2M | 10k |
| o3-pro (`o3-pro-2025-06-10`) | 200k | 1k |
| gpt-4o (incl. `gpt-4o-2024-05-13`), gpt-4.1 | 2M | 10k |
| gpt-4o-mini, gpt-4.1-mini | 10M | 10k |
| gpt-5, gpt-5.1, gpt-5.2, gpt-5.3-codex, gpt-5.4, gpt-5.5 | 4M | 10k |
| gpt-5-mini, gpt-5-nano, gpt-5.4-mini, gpt-5.4-nano | 10M | 10k |
| gpt-5-pro (`gpt-5-pro-2025-10-06`), gpt-5.2-pro, gpt-5.4-pro | 400k | 1k |
| gpt-5.5-pro | 1M | 1k |
| gpt-5.6-sol (also `gpt-5.6`), gpt-5.6-terra, chat-latest | 4M | 10k |
| gpt-5.6-luna, gpt-6-luna | 10M | 10k |
| gpt-6-astra, gpt-6-sol, gpt-6.1-sol, gpt-6.1-terra, gpt-6.2-astra, gpt-6.2-sol (and `-healthcare` variants) | 4M | 10k |
| gpt-5-search-api (unused) | 200k | 1k |
| Default for any unlisted model (`*`) | 250k | 3k |

Long-context variants have separate limits: gpt-4.1 5M/1k, gpt-4.1-mini 10M/2k, gpt-5.4 10M/2k,
gpt-5.4-pro 1M/200, gpt-5.5 10M/2k, gpt-5.5-pro 5M/1k (TPM/RPM). Our prompts are short, so these
don't apply. Omitted: audio, realtime, transcription, TTS, image, embeddings, moderation.
