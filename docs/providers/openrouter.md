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
- Key status: `GET /api/v1/key` shows the spend cap ($100 on Will's key, 2026-12-10). It reports no request
  rate limit (`rate_limit.requests: -1`), so the adapter sets no pacing limit; the upstream host's limits still apply.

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

### Moved from other adapters (2026-12-10, live-verified)
| id | slug | pinned endpoint | max output | reasoning | notes |
| --- | --- | --- | --- | --- | --- |
| `gpt-4o-2024-05-13` | `openai/gpt-4o-2024-05-13` | `azure` (only host) | 4,096 (Azure cap; we stated 64,000 on the OpenAI API, outputs were under 1,200) | none | $5 / $15 |
| `deepseek-v3p2` | `deepseek/deepseek-v3.2` | `baidu/fp8` (native FP8; DeepInfra is FP4) | 64,000 (as on Fireworks) | `{"enabled": true}` (on/off only), readable | $0.28 / $0.42; this endpoint rejects tools |
| `llama-v3p3-70b-instruct` | `meta-llama/llama-3.3-70b-instruct` | `coreweave/fp16` (full precision) | 8,192 (as on Fireworks) | none | $0.71 / $0.71 |

None of the three hosts enforces the max (max+1 accepted). Temperature is accepted on all of them.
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
  `openai/gpt-5.1-codex(-mini/-max)`, `openai/gpt-5.2-codex`.
- Amazon Bedrock: `anthropic/claude-opus-4.1`, `anthropic/claude-sonnet-4.5`, `moonshotai/kimi-k2.5` (archived).
- Third-party open-weights hosts: `deepseek/deepseek-v3.2` and `deepseek/deepseek-chat-v3.1` (both archived),
  `meta-llama/llama-3.3-70b-instruct` (archived), and most DeepSeek, Llama 3.1–4, Qwen 2.5–4, GLM, MiniMax,
  Inkling, Nemotron, MiMo, and Muse models.
- Not on OpenRouter: Claude Opus 4 / Sonnet 4 (Google Cloud only), Claude 3.x, o1/o3-mini/o4-mini, GPT-4 Turbo,
  GPT-3.5, any retired Grok, Kimi K2 0905, Qwen3-VL 235B Thinking, Qwen2.5-VL 32B.
