# OpenRouter Provider Notes

One key reaches ~470 models from most labs, served by the labs themselves or by other hosts
(Azure, Amazon Bedrock, Google Vertex, DeepInfra, ...). We use it for models we can't reach directly, and
it replaced Fireworks for open-weights models on 2026-12-10.

- API: Chat Completions (`POST https://openrouter.ai/api/v1/chat/completions`), adapter `src/providers/openrouter.py`.
- Auth: `OPENROUTER_API_KEY` (Will's `.env` since 2026-12-11; the older `OPEN_ROUTER_API_KEY` still works).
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

Observed 2026-12-11, and not consistent:
- At a ~$22.50 balance, of 12 simultaneous Gemini 4 Argon requests (each holding 65,536 × $20/M ≈ $1.31), 8 got
  through and 4 got the transient 402: a budget of ~$10.50, about half the balance.
- Hours later, at a ~$19.30 balance, 6 overlapping 2-4 minute requests to Moonshot (4 × Kimi K3 holding
  943,718 × $15/M ≈ $14.16 each, 2 × K3.1 Pro ≈ $9.44 each, ~$75 in total) all got through, as did one K3 request
  alone, whose hold exceeds the whole earlier budget.

How the adapter handles it:
- `IN_FLIGHT_BUDGET_USD` (openrouter.py) records the budget, now the later lower bound ($75); all OpenRouter models
  share it. `SpendLimiter` (src/rate_limits.py) keeps the summed `worst_case_cost` of running requests under
  `TARGET_FRACTION` of it: 2 Kimi K3 requests at a time, or about 28 Argon. Cheap models hold little (Inkling 2 Mini
  $0.28, DeepSeek V3.2 $0.03, Llama 3.3 $0.006, 4o $0.06). If OpenRouter tightens it again, the retry below absorbs it;
  lower the constant if the 402s become frequent.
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
- **The response `model` is always the OpenRouter slug**, so if the maker reroutes a retired id upstream (Google's
  Gemini API routes Argon to Carbon since 2026-12-15; 3.5/3.7 Flash already), OpenRouter still answers 200 under the old
  name. The served-model check can't see this, so a model past its `shutdown_date` counts as unreachable automatically
  (`ModelSpec.unreachable`).
- "Provisional" hosts are excluded by default account settings. MiniMax M4 and DeepSeek V3.2-Exp are only on such hosts (404).
- Open-weights models on third-party hosts may be quantized. Pin hosts (or set `provider.quantizations`) when adding them.

## Models
### gemini-4-argon (Gemini 4 Argon), live-verified 2026-12-10
- Why OpenRouter: our Gemini key gets 404 "no longer available to new users" (Google closes deprecated models to
  projects that never called them), and since 2026-12-15 the Gemini API answers it as Gemini 4 Carbon. Vertex keeps its
  own schedule: it lists Argon's retirement as "October 13, 2027 or later" (https://docs.cloud.google.com/vertex-ai/generative-ai/docs/learn/model-versions,
  checked 2026-12-21), and a tiny request that day was served by `google-vertex/global`. So Argon has no `shutdown_date`.
- Host: `google-vertex` only, since 2026-12-21. `google-ai-studio` was allowed before, but is now where the redirect applies.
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

### Moonshot AI (Kimi) and Thinking Machines (Inkling), added 2026-12-11, live-verified
Stored under `responses/kimi/` and `responses/thinkingmachines/`. Each is pinned to one endpoint.
| id | slug | pinned endpoint (served by) | max output | reasoning sent | price (in / out per M) |
| --- | --- | --- | --- | --- | --- |
| `kimi-k2.6` | `moonshotai/kimi-k2.6` | `moonshotai` (Moonshot AI) | 235,929 | `{"enabled": true}` | $0.95 / $4 |
| `kimi-k2.7-code` | `moonshotai/kimi-k2.7-code` | `moonshotai` (Moonshot AI) | 235,929 | `{"enabled": true}` | $0.95 / $4 |
| `kimi-k3` | `moonshotai/kimi-k3` | `moonshotai` (Moonshot AI) | 943,718 | `{"effort": "max"}` | $3 / $15 |
| `kimi-k3.1-pro` | `moonshotai/kimi-k3.1-pro` | `moonshotai/mxfp4` (Moonshot AI) | 943,718 | `{"effort": "max"}` | $2 / $10 |
| `inkling` | `thinkingmachines/inkling` | `modal/nvfp4` (Modal) | 262,144 | `{"effort": "max"}` | $1.20 / $5 |
| `inkling-small` | `thinkingmachines/inkling-small` | `deepinfra/fp4` (DeepInfra) | 262,144 | `{"effort": "max"}` | $0.45 / $1.20 |
| `inkling-2-small` | `thinkingmachines/inkling-2-small` | `deepinfra/fp4` (DeepInfra) | 943,718 | `{"effort": "max"}` | $0.285 / $0.95 |
| `inkling-2-mini` | `thinkingmachines/inkling-2-mini` | `deepinfra/fp4` (DeepInfra) | 943,718 | `{"effort": "max"}` | $0.075 / $0.30 |

**Inkling 2 Small and Mini moved to Tinker on 2026-12-12** (`docs/providers/tinker.md`). DeepInfra accepted
`max_tokens` 943,718 (and lists 943,718 as the endpoint max) but stopped Inkling 2 Mini at exactly 65,536 completion
tokens (65,535 reasoning, `native_finish_reason: length`) on 8 of 17 puzzles, leaving no answer. None of Inkling 2
Small's or Inkling-Small's DeepInfra runs exceeded 27,550 tokens, so whether the cap applies to them is unverified.
Inkling-Small stays on DeepInfra, its only host. The 8 puzzles rerun on Tinker all finished in under 40k tokens, so
DeepInfra's serving also made Inkling 2 Mini reason much longer than Thinking Machines' host does
(`docs/providers/tinker.md`).

- **Errors inside a 200.** A host that fails mid-generation can still come back HTTP 200 with a choice-level
  `error` and `finish_reason: "error"` (Moonshot, non-streaming: 502 "Network connection lost", partial reasoning, no
  content). The adapter raises on it instead of storing it (two Kimi K3 baselines were saved that way, removed, and
  rerun). A Moonshot outage also produced 521s and mid-stream 502s for 14 K3 requests; all succeeded on retry.
- **Hosts.** Kimi: Moonshot's own endpoints (the weights are natively quantized: K2.x INT4, K3.x MXFP4 with
  quantization-aware training, per the Hugging Face cards). Inkling: OpenRouter has no Thinking Machines endpoint, so
  hosts serving their NVFP4 weights. Inkling 2 Small was trained in NVFP4 and Inkling 2 Mini ships as NVFP4/MXFP8, so
  that's native precision. For Inkling and Inkling-Small (BF16 originals) it's Thinking Machines' own NVFP4
  checkpoint. Inkling's only working host is Modal (Together is down), and Inkling-Small's only host is DeepInfra.
  DeepInfra also has the full max output for Inkling 2 (several other Inkling 2 Mini hosts cap at 65,536).
- **Max output** is the endpoint's cap, 90% of the context. Moonshot documents K3-series `max_completion_tokens` as
  "defaults to 131072 and can be set up to 1048576", and no separate K2.x max. Thinking Machines documents none
  (Tinker: "generation can run to the end of the model's context"). No endpoint enforces it (max + 1 accepted).
  The system prompt's length table gained a 943,718 row ("about 236,000 words").
- **Effort** really changes the work done: on a two-part arithmetic prompt, `max` used 1.7-14× the reasoning tokens
  of `low` on every pinned endpoint. Inkling presets (Tinker cookbook): none 0.0, minimal 0.1, low 0.2, medium 0.7,
  high 0.9 (default), xhigh = max 0.99, the level Thinking Machines' benchmarks use. OpenRouter lists `max` as
  Inkling's highest, not `xhigh` (both are accepted). Kimi K3 / K3.1 Pro take low / high / max (Moonshot's default
  is max). K2.6 and K2.7 Code have thinking on/off only.
- **Reasoning off.** Kimi K2.7 Code and Inkling 2 Small reject it (400 "Reasoning is mandatory"). The rest answer with
  no reasoning at effort `none`, including K3 and K3.1 Pro, which Moonshot documents as always reasoning.
- **Temperature** is accepted everywhere, including Moonshot, whose docs say it's fixed at 1.0 and other values
  "return an error". We never send it. **Tools** are accepted everywhere.
- Readable reasoning comes back in `message.reasoning` on every endpoint.
- **Retiring.** Moonshot retires all K2-series models "by the end of December 2026" and closed them to its new users on
  2026-10-31 (`kimi-docs-model-list-2026-12-11.md`, pricing page). Moonshot reroutes retired ids and OpenRouter
  reports the slug, so `kimi-k2.6` and `kimi-k2.7-code` have `shutdown_date` 2026-12-31 and count as unreachable after.
  Other hosts serve the open weights (e.g. Crusoe BF16, Parasail INT4 for K2.6) if we want them later. Inkling leaves
  Tinker on 2026-12-14; Modal serves it independently.
- Not on OpenRouter: Kimi K2 Thinking (retired by Moonshot in May 2026, by Tinker in June) and Inkling 2 Mini Base
  (Tinker only; see `docs/providers/tinker.md`).
- Moonshot's docs are fetchable as markdown: `https://platform.kimi.ai/docs/<path>.md`, index at
  `https://platform.kimi.ai/docs/llms.txt`. Snapshots: `kimi-docs-model-list-2026-12-11.md`,
  `kimi-docs-model-parameters-2026-12-11.md`, `kimi-docs-platform-changelog-2026-12-11.md`.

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
