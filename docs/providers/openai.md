# OpenAI Provider Notes

- API: Responses (`POST https://api.openai.com/v1/responses`)
- Auth: `OPENAI_API_KEY`
- Docs: https://developers.openai.com/api/docs/ — every page is available as markdown by appending `.md`
  (e.g. `curl -sL https://developers.openai.com/api/docs/models/gpt-5-pro.md`). Read whole pages.
  - Local snapshots: `openai-docs-pasted.txt`, `openai-docs-responses-pasted.txt`, `openai-docs-gpt5.4.md`,
    `openai-docs-models-retiring-2026-12.md` (o3-pro, GPT-5 pro/mini/nano pages as fetched 2026-12-04),
    `openai-docs-deprecations-2026-12-10.md` (full deprecations page).
  - Release dates: https://developers.openai.com/api/docs/changelog.md lists every API model launch by day.
- Shutdown dates: `GET /v1/models/{id}` returns `shutdown_date` (null if none announced); also
  https://developers.openai.com/api/docs/deprecations. Mirrored in `MODEL_SHUTDOWN_DATES`.
- SDK: openai-python `OpenAI()` client with Responses API, supports custom `base_url` (or `OPENAI_BASE_URL`) for OpenAI-compatible providers.

## Models (checked 2026-12-10)
Release dates, sources, and status for every model are in `docs/model_release_registry.md`. API state
(`GET /v1/models`, then `GET /v1/models/{id}` for `shutdown_date`, then a 16-token request to each id):
- Supported: see `MODEL_DEFAULTS` in `src/providers/openai.py`. All answer except gpt-4-0613 and
  gpt-4o-2024-05-13 (shut down 2026-10-23).
- Supported since 2026-12-21, retiring 2027-01-14 (OpenAI's notice to Will and `shutdown_date`): `gpt-4.1-2025-04-14`, `gpt-4.1-mini-2025-04-14`, `gpt-4o-2024-08-06`,
  `gpt-4o-2024-11-20`, `gpt-4o-mini-2024-07-18`.
- Answer but unsupported, with shutdown dates where announced:
  - Retiring 2027-04-01: `gpt-5.1-2025-11-13`, `gpt-5.3-codex`, `gpt-5.4-nano-2026-03-17`.
  - No date: `gpt-5.4-mini-2026-03-17`, `gpt-5.5-2026-04-23`, `gpt-5.5-pro-2026-04-23`, `gpt-5.6-sol`,
    `gpt-5.6-terra`, `gpt-5.6-luna`, `gpt-6-sol`, `gpt-6-luna`, `gpt-6.1-sol`, `gpt-6.1-terra`,
    `gpt-6.2-sol`, `chat-latest` (moving pointer to the ChatGPT model; don't archive under it).
  - `gpt-6-astra`, `gpt-6.2-astra`, and `gpt-6.3-astra` (released 2026-12-11) are supported since 2026-12-12, plus
    `gpt-6.2-astra-pro` (our id for 6.2 Astra in pro mode). None has a shutdown date.
  - The GPT-5.6/6.x ids are undated in the models list, and `GET /v1/models` shows no dated snapshots for them.
    Check for snapshot ids before adding one, so the archive pins a fixed model.
- Restricted (not generally callable): GPT-Rosalind / GPT-6 Rosalind, GPT-5.6 Cyber, GPT-6 Cyber, `-healthcare` configs.
- Gone (404 `model_not_found` on 2026-12-10): o4-mini, o3-mini, o1, o1-pro, gpt-4.1-nano, gpt-4-turbo,
  gpt-3.5-turbo, gpt-4.5-preview, babbage-002, all `*-codex` ids except gpt-5.3-codex. Shutdown dates in the
  deprecations snapshot.
- GPT-6.x notes from the changelog (verify live before relying on them): GPT-6 Astra has no `none` effort and
  rejects custom `temperature`/`top_p` and `logprobs`; pro models are now `reasoning.mode: "pro"` on the base
  model (the deprecations page's replacement for gpt-5-pro / o3-pro), not separate `*-pro` ids; tool calling
  needs the Responses API; GPT-5.5 defaults reasoning effort to `medium`.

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
- gpt-4o-2024-08-06, gpt-4o-2024-11-20, gpt-4o-mini-2024-07-18, gpt-4.1-2025-04-14, gpt-4.1-mini-2025-04-14 (added and
  live-verified 2026-12-21; retiring 2027-01-14):
  - Supported: `system`/`user` input items, `max_output_tokens`, `temperature`, `top_p`, `stream`. Not reasoning models.
  - Documented max output (what we send and state): 16,384 for the 4o family, 32,768 for 4.1. Not enforced: max + 1 and
    over 900,000 are accepted.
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
- Shut down 2026-12-11 (404 `model_not_found` "has been deprecated", probed 2026-12-11): o3, o3-pro, gpt-5, gpt-5-pro,
  gpt-5-mini, gpt-5-nano. Their notes above are historical. OpenRouter's Azure endpoint still serves `openai/gpt-5`,
  `openai/gpt-5-mini`, `openai/gpt-5-nano` (2026-12-11); `openai/gpt-5-pro`, `openai/o3`, `openai/o3-pro` have no host.
  gpt-5, gpt-5-mini, gpt-5-nano now run there (docs/providers/openrouter.md).
- Added and live-verified 2026-12-25: gpt-6.2-sol, 6.1-terra, 6.1-sol, 6-sol,
  6-luna, 5.6-sol, 5.6-terra, 5.6-luna (effort `max`); gpt-5.5, 5.5-pro, 5.4-mini, 5.4-nano, 5.3-codex (`xhigh`); gpt-5.1
  (`high`). Max output 128,000 for all, not enforced (1,000,001 accepted). All reject `temperature` and `top_p` at these
  efforts. Accepted and rejected efforts are in `REASONING_EFFORTS` in `tests/test_openai_live.py`; 5.3 Codex accepts `none`
  although its model page doesn't list it.
  GPT-5.5 Pro is paced like 5.4 Pro (60k TPM per request), unmeasured. Codex models OpenAI dropped, and GPT-4.1 nano, run
  on Azure through OpenRouter.
- gpt-6.3-astra, gpt-6.2-astra, gpt-6-astra (added and live-verified 2026-12-12; model pages, reasoning guide, migration guides):
  - No dated snapshot ids (`GET /v1/models` lists only the plain ids and `-healthcare` configs), so we archive under the
    plain id. Responses report the same id in `model`, so `check_served_model` passes; it will catch a silent redirect.
  - Supported: `system`/`user` input items, `max_output_tokens`, `reasoning` with `summary: "detailed"` (summaries come
    back at effort `max`, but not on every request: with a few hundred reasoning tokens a summary sometimes doesn't
    come back in either mode; ~1,500 reasoning tokens gave a 3-part summary), `tools`, `stream`.
  - Not supported: `temperature`, `top_p` (400 unsupported parameter, live).
  - Reasoning effort: `low`, `medium`, `high`, `xhigh`, `max` accepted; `none`, `minimal` rejected (live, all three).
    Default here: `max`.
  - Prices: 6.3 and 6.2 Astra $8 / $40; GPT-6 Astra $10 / $50.
  - Reasoning mode: standard (we don't send `mode`). Pro mode is the next section.
  - Max output 128,000: accepted, and so is 1,000,001 (not enforced, as with every OpenAI model so far).
  - From GPT-6.2 on, top-level `instructions` is appended after `input`. We send the system prompt as the first
    `input` message (`role: "system"`), so the order is unchanged.
- `max_output_tokens` above the documented max is never rejected for any model tested (o3 through GPT-6.3 Astra and the retiring batch); trust docs for the effective limit.

## Pro: separate model ids (GPT-5.x) vs. a reasoning mode (GPT-5.6 on)
- GPT-5.x Pro models (`gpt-5.4-pro-2026-03-05` etc.) are their own API ids with their own prices ($30 / $180 for 5.4 Pro
  vs $2.50 / $15 for 5.4). Effort still applies within them (5.4 Pro accepts `medium`/`high`/`xhigh`; we run `xhigh`).
  "Existing Pro model IDs keep their current behavior and pricing" (reasoning guide).
- From GPT-5.6, pro is `reasoning.mode: "pro"` on the base id, billed at the base model's token rates. The guide says mode
  and effort are independent, and live runs on 2026-12-12 agree. The same counting question on 6.2 Astra:

  | mode, effort | input tokens | output (reasoning) | time |
  | --- | ---: | ---: | ---: |
  | standard, `low` | 44 | 69 (14) | 3s |
  | standard, `max` | 44 | 355 (306) | 7s |
  | pro, `low` | 1,821 | 114 (13) | 6s |
  | pro, `max` | 2,224 | 902 (781) | 17s |

  So pro at `max` is its own configuration, not a higher effort level. Pro also bills ~2k input tokens of internal
  passes on any prompt, and its output can exceed `max_output_tokens` (a 16-token cap billed 26-98 tokens and completed).
- Archive policy: every model runs at one setting (its highest effort). A pro mode is archived as its own model so the base
  model stays in standard mode: `REASONING_MODE_VARIANTS` in `src/providers/openai.py` maps our catalog id to (API id,
  mode). `gpt-6.2-astra-pro` sends `model: "gpt-6.2-astra"` with `reasoning: {"mode": "pro", "effort": "max", ...}` and is
  stored in `responses/openai/gpt-6.2-astra-pro/`. The served-model check compares against the API id, and the request
  payload shows the mode. GPT-5.4 Pro is the same idea with OpenAI's own id. Like 5.4 Pro, it's included in `ALL`.
- Pro support: 6.2 Astra and GPT-6 Astra accept it (any effort `low`–`max`); 6.3 Astra rejects `reasoning.mode` (400).
  GPT-6 Astra Pro isn't archived (not requested); adding it is one `REASONING_MODE_VARIANTS` entry plus metadata.
- Rate limits: the pro variant shares 6.2 Astra's limit group (same API model). 5.4 Pro's internal turns counted
  ~55k each against TPM; pro mode may do the same, but 6.2 Astra's 4M TPM leaves room (13 × 60k = 780k, under the 2M
  we allow). Not measured.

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
- gpt-4o-2024-08-06, gpt-4o-2024-11-20: input $2.50 / output $10.00 per million tokens.
- gpt-4o-mini-2024-07-18: input $0.15 / output $0.60 per million tokens.
- gpt-4.1-2025-04-14: input $2.00 / output $8.00 per million tokens.
- gpt-4.1-mini-2025-04-14: input $0.40 / output $1.60 per million tokens.
- gpt-5-2025-08-07: input $1.25 / output $10.00 per million tokens.
- gpt-5.2-2025-12-11: input $1.75 / output $14.00 per million tokens.
- gpt-4-0613: input $30.00 / output $60.00 per million tokens.
- o3-pro-2025-06-10: input $20.00 / output $80.00 per million tokens.
- gpt-5-pro-2025-10-06: input $15.00 / output $120.00 per million tokens.
- gpt-5-mini-2025-08-07: input $0.25 / output $2.00 per million tokens.
- gpt-5-nano-2025-08-07: input $0.05 / output $0.40 per million tokens.
- gpt-6.3-astra, gpt-6.2-astra: input $8.00 / output $40.00 per million tokens (short context, ≤272k input;
  above that, $16 / $60 for the whole request, which our prompts never reach).

### GPT-6.2 Astra promotion (Will's org)
OpenAI's notice to Will's org: "Until January 15, 2027 we'll be discounting your GPT-6.2 Astra costs by 50%.
This discount will be reflected as GPT-6.2 Astra usage reduced by 50%." It's an account offer, not on the public
pricing page. We keep list prices in `PRICE_SCHEDULES_USD_PER_MILLION`, so for GPT-6.2 Astra runs through
2027-01-15 the runner's cost lines (and catch-up totals) show twice what's billed. The stored `usage` is the
model's actual token count; the halving happens only on the bill. After the 15th, costs shown match the bill again.

## Rate limits (Will's org, recorded 2026-12-04)
Runners keep each model at or under **50%** of these (`TARGET_FRACTION` in `src/rate_limits.py`;
per-model values in `RATE_LIMITS` in `src/providers/openai.py`). A streaming request spends tokens
at its output speed while it runs; our logs (output incl. reasoning ÷ duration) peak around 9k
tokens/min per request, and pro models run ~1.2k/min. Budgeting 10k/min per in-flight request, each
model may have 50% × TPM / 10k requests in flight: o3-pro 10, GPT-5 Pro 20, o3 100, GPT-5 200,
GPT-5 mini/nano 500. Request starts also stay under 50% of RPM. Re-copy from
https://platform.openai.com/settings/organization/limits when the tier changes.

**GPT-5.4 Pro counts far more against TPM than it bills, so it runs 3 at a time** (`REQUEST_TPM` in
`src/providers/openai.py`). Measured 2026-12-12 by polling `x-ratelimit-remaining-tokens` with tiny
5.4 Pro requests (16 max output tokens) every 10s while one real request ran (asymmetry, created 15:20:31,
done 15:36:04, 21.6k output tokens):
- Admission counts nothing: `max_output_tokens` (128k) isn't reserved, despite the rate-limit guide's
  "maximum of `max_tokens` and the estimated number of tokens". So an over-limit Pro request isn't
  refused with an HTTP 429. The 200 stream ends in an `error` event instead, which the SDK raises as a bare
  `APIError` ("OpenAI API error: Rate limit reached…", no status code).
- The model's hidden internal turns (the model page: "multi-turn model interactions before
  responding") each take a ~50-60k lump: seen ~4, ~6 and ~8 minutes in. Rate-limit errors report the
  lump as "Requested 50,416-60,634".
- The bucket refills continuously (400k/min ≈ 6.7k/s; a 49k drop showed `reset 7.457s`), so the
  sustained rate is low. The risk is lumps landing together. A catch-up started 13 at once
  (the old 20-slot cap), their first turns all came due ~4 minutes in, 7 × ~55k fit in 400k, and the
  other 6 failed. Budgeting 60k per request keeps even fully aligned turns at 3 × 60k ≤ 50%.
- The headers aren't guaranteed: from 15:36 the same probes got 200s with no `x-ratelimit-*` headers
  at all (still missing at 15:45). Check that they're present before trusting a probe run.
- GPT-5.2 Pro ran 13 at once in the same catch-up without errors, but its usage wasn't measured. It
  keeps the 10k default (20 at a time) until a probe shows its turn size.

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
| gpt-5.6-luna, gpt-6-luna; 1B TPD each | 10M | 10k |
| gpt-6-astra, gpt-6-sol, gpt-6.1-sol (also `gpt-6.1-sol-ultrafast`), gpt-6.1-terra, gpt-6.2-astra, gpt-6.2-sol, gpt-6.3-astra (and `-healthcare` variants); 200M TPD each (added 2026-12-12) | 4M | 10k |
| gpt-5-search-api (unused) | 200k | 1k |
| Default for any unlisted model (`*`) | 250k | 3k |

Long-context variants have separate limits: gpt-4.1 5M/1k, gpt-4.1-mini 10M/2k, gpt-5.4 10M/2k,
gpt-5.4-pro 1M/200, gpt-5.5 10M/2k, gpt-5.5-pro 5M/1k (TPM/RPM). Our prompts are short, so these
don't apply. Omitted: audio, realtime, transcription, TTS, image, embeddings, moderation.
