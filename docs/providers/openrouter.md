# OpenRouter Provider Notes

One key reaches ~470 models from most labs, served by the labs themselves or by other hosts
(Azure, Amazon Bedrock, Google Vertex, DeepInfra, ...). We use it for models we can't reach directly, and
it replaced Fireworks for open-weights models on 2026-12-10.

- API: Chat Completions (`POST https://openrouter.ai/api/v1/chat/completions`), adapter `src/providers/openrouter.py`.
- Auth: `OPENROUTER_API_KEY` (OpenRouter's name) or `OPEN_ROUTER_API_KEY` (what Will's `.env` uses).
- Docs: index at https://openrouter.ai/docs/llms.txt; pages are markdown (`.md`). Snapshots here:
  `openrouter-docs-reasoning-tokens-2026-12-10.md`, `openrouter-docs-provider-routing-2026-12-10.md`.
- Catalog (public, no key): `GET /api/v1/models`. Each model has `created`, `canonical_slug` (dated, e.g.
  `google/gemini-4-argon-20261013`), `reasoning` (`supported_efforts`, `default_effort`, `mandatory`), and
  `top_provider.max_completion_tokens`. `GET /api/v1/models/{slug}/endpoints` lists the hosts serving a model.
- Key status: `GET /api/v1/key` shows the key's spend cap ($100 on Will's key, 2026-12-10). It reports no request
  rate limit (`rate_limit.requests: -1`), and the upstream host's limits still apply. `GET /api/v1/credits` works with
  this key and gives `total_credits` / `total_usage` (the balance is the difference: $25 / $4.14 on 2026-12-11).
- Limits docs: https://openrouter.ai/docs/api_reference/limits.md (credit limits → 402, budget limits → 403, rate
  limits → 429).

## In-flight spending budget (402), paced by the adapter
OpenRouter charges when a request finishes, so for prepaid accounts below an unpublished balance threshold it holds
each running request's worst-case cost: input tokens plus `max_tokens` at the endpoint's prices. All holds across the
account (API and web UI) must fit in a budget that is a fraction of the current balance, up to a ceiling. The fraction,
ceiling, and threshold are "managed dynamically" and not published. When a request ends, its hold becomes its actual
cost for a short settlement window. A request that doesn't fit is rejected with 402 before it reaches any host, so it
isn't charged:
- `reason: "in_flight_budget_exhausted"` (`limit_source: "openrouter_in_flight_budget"`): transient. Wait `Retry-After`
  (120 s when we hit it) and resend.
- `reason: "weight_exceeds_budget"`: this one request is bigger than the whole budget, so retrying won't help.

Observed 2026-12-11 at a ~$22.50 balance: of 12 simultaneous Gemini 4 Argon requests (each holding 65,536 × $20/M ≈
$1.31), 8 got through and 4 got the transient 402, so the budget was ~$10.50, about half the balance. How the
adapter handles it:
- `IN_FLIGHT_BUDGET_USD` (openrouter.py) records that budget; all OpenRouter models share it. `SpendLimiter`
  (src/rate_limits.py) keeps the summed `worst_case_cost` of running requests under `TARGET_FRACTION` of it, which is
  about 4 Argon requests at a time. Cheap models hold little (DeepSeek V3.2 $0.03, Llama 3.3 $0.006, 4o $0.06).
  Raise the constant after adding credits.
- `send_chat_request` retries the transient 402 after `Retry-After`, up to `BUDGET_RETRIES` times, because the budget
  moves with the balance and with any web-UI use. It doesn't retry `weight_exceeds_budget` or any other error.
- We don't lower `max_tokens` to fit more: the max output is part of what the system prompt tells the model.

## How the adapter calls it
- Records are stored under the model's maker (`responses/gemini/gemini-4-argon/`), and the request uses the OpenRouter slug.
  Each response record has `derived.served_by = {"api": "openrouter", "host": <payload provider>, "pinned": [...]}`.
  Readers parse each record with the adapter named in `api`, since a directory can mix APIs.
- Models that moved here from another adapter keep their id, directory, and display name (`ROUTES` in `src/models.py`).
- Choosing hosts: prefer the maker's own endpoint, else native precision (endpoint tags carry the quantization:
  `baidu/fp8`, `coreweave/fp16`), and check live that reasoning comes back. OpenRouter's endpoint list says a host
  supports `reasoning`, yet Amazon Bedrock answers Kimi K2.5 in instant mode with no thinking.
- Each model is pinned to hosts we choose (`provider: {only: [...], allow_fallbacks: false, require_parameters: true}`),
  so OpenRouter can't silently switch hosts or drop our reasoning setting. The response's top-level
  `provider` names the host that served it (e.g. "Google").
- Reasoning: `reasoning: {effort: ...}` at the model's highest supported effort. For Gemini, OpenRouter maps effort to
  `thinkingLevel` (`xhigh` → `high`). Readable thought summaries come back in `message.reasoning`, and
  `message.reasoning_details` holds `reasoning.text` and `reasoning.encrypted` items. Both are kept in the payload.
- Streaming: SSE with `: OPENROUTER PROCESSING` keepalive comments. Usage (incl.
  `completion_tokens_details.reasoning_tokens` and the actual `cost`) arrives only in the last chunk, and a mid-stream
  failure arrives as an event with `error`. The adapter turns the stream into a non-streaming-shaped payload.
- **The response `model` is always the OpenRouter slug**, so if the maker reroutes a retired id upstream (Google
  routes Argon to Carbon on 2026-12-15; 3.5/3.7 Flash already), OpenRouter still answers 200 under the old
  name. The served-model check can't see this, so a model past its `shutdown_date` counts as unreachable automatically
  (`ModelSpec.unreachable`).
- "Provisional" hosts are excluded by default account settings. MiniMax M4 and DeepSeek V3.2-Exp are only on such hosts (404).
- Open-weights models on third-party hosts may be quantized. Pin hosts (or set `provider.quantizations`) when adding them.

## Models
### gemini-4-argon (Gemini 4 Argon), live-verified 2026-12-10
- Why OpenRouter: our Gemini key gets 404 "no longer available to new users" (Google closes deprecated models to
  projects that never called them). Retiring: routes to Gemini 4 Carbon from 2026-12-15 (`shutdown_date`).
- Hosts: `google-vertex`, `google-ai-studio`; served by "Google" (Vertex) in every test.
- Max output: 65,536 (Google's documented synchronous max; longer needs Google's background "long decode").
  Not enforced via OpenRouter: 65,537 and 1,000,001 were accepted.
- Reasoning: mandatory. Effort `low`/`medium`/`high`/`xhigh` accepted (xhigh = high); `none` → 400
  "Reasoning is mandatory". Default here: `high`.
- `temperature`, `top_p`, and `tools` are accepted.
- Price: $4 / $20 per M tokens (OpenRouter list price, equal to Google's standard rate).

### Moved from other adapters (2026-12-10 / 2026-12-11, live-verified)
| id | slug | pinned endpoint | max output | reasoning | notes |
| --- | --- | --- | --- | --- | --- |
| `gpt-4o-2024-05-13` | `openai/gpt-4o-2024-05-13` | `azure` (only host) | 4,096 (Azure cap; we stated 64,000 on the OpenAI API, outputs were under 1,200) | none | $5 / $15 |
| `gpt-5-2025-08-07`, `gpt-5-mini-2025-08-07`, `gpt-5-nano-2025-08-07` (2026-12-11) | `openai/gpt-5`, `openai/gpt-5-mini`, `openai/gpt-5-nano` | `azure` (only host; endpoints named `Azure \| openai/gpt-5-2025-08-07` etc., the same snapshots) | 128,000 (OpenAI's documented max, as stated before; Azure lists 128,000 for GPT-5 and 360,000 for mini/nano; 128,001 accepted by all, 360,001 by nano) | `{"effort": "high", "summary": "detailed"}` as on the OpenAI API; mandatory (`none` → 400); `minimal`…`xhigh` accepted (OpenAI rejected xhigh); returns `reasoning.summary` text + `reasoning.encrypted` | $1.25 / $10, $0.25 / $2, $0.05 / $0.40; temperature → 404 "No endpoints found that can handle the requested parameters" (not supported, never sent); tools OK. **Azure content filter**, see below |
| `deepseek-v3p2` | `deepseek/deepseek-v3.2` | `baidu/fp8` (native FP8; DeepInfra is FP4) | 64,000 (as on Fireworks) | `{"enabled": true}` (on/off only), readable | $0.28 / $0.42; this endpoint rejects tools |
| `llama-v3p3-70b-instruct` | `meta-llama/llama-3.3-70b-instruct` | `coreweave/fp16` (full precision) | 8,192 (as on Fireworks) | none | $0.71 / $0.71 |

None of the three hosts enforces the max (max+1 accepted). Temperature is accepted on all of them.

**Azure content filter.** Azure screens prompts before the model sees them. GPT-5 nano's sapir-whorf request (rows of raw
token IDs) came back 200 with `finish_reason: "content_filter"`, 0 prompt and completion tokens, $0, the content
"I'm sorry, but I cannot assist with that request.", and only an encrypted reasoning item (2026-12-11). That reply is
Azure's, not the model's. We archive it as-is, like any response; readers can tell it apart by the `content_filter` finish reason.
Not moved:
- **Kimi K2.5**: Bedrock (non-provisional) ignores reasoning and answers in instant mode. The archived Fireworks runs had
  ~12k chars of reasoning each, so Bedrock would archive a different mode under the same name. The other host,
  SiliconFlow INT4, is provisional, which Will's account settings exclude.
- **DeepSeek V3.1**: only DeepInfra FP4 (4-bit) or provisional SiliconFlow FP8.
Allowing provisional providers (https://openrouter.ai/settings/privacy) would open SiliconFlow for both.

## Reachability survey (2026-12-10)
One tiny request per slug. Hosts are in `docs/model_release_registry.md`. Notably, these models are gone from their
makers but still served elsewhere:
- Azure: `openai/gpt-4o-2024-05-13` (archived and supported, runner currently on the OpenAI API), `openai/gpt-4.1-nano`,
  `openai/gpt-5`, `openai/gpt-5-mini`, `openai/gpt-5-nano` (dated 2025-08-07 snapshots; OpenAI shut them down 2026-12-11; all three now run here),
  `openai/gpt-5.1-codex(-mini/-max)`, `openai/gpt-5.2-codex`.
- Amazon Bedrock: `anthropic/claude-opus-4.1`, `anthropic/claude-sonnet-4.5`, `moonshotai/kimi-k2.5` (archived).
- Third-party open-weights hosts: `deepseek/deepseek-v3.2` and `deepseek/deepseek-chat-v3.1` (both archived),
  `meta-llama/llama-3.3-70b-instruct` (archived), and most DeepSeek, Llama 3.1–4, Qwen 2.5–4, GLM, MiniMax,
  Inkling, Nemotron, MiMo, and Muse models.
- Not on OpenRouter: Claude Opus 4 / Sonnet 4 (Google Cloud only), Claude 3.x, o1/o3-mini/o4-mini, GPT-4 Turbo,
  GPT-3.5, any retired Grok, Kimi K2 0905, Qwen3-VL 235B Thinking, Qwen2.5-VL 32B.
