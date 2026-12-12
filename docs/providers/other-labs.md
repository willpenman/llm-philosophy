# Labs Without an Adapter (checked 2026-12-10)

Since 2026-12-11, Moonshot AI (Kimi K2.6, K2.7 Code, K3, K3.1 Pro) and Thinking Machines (Inkling, Inkling-Small)
run through OpenRouter, and Thinking Machines' Inkling 2 Mini Base, Inkling 2 Mini, and Inkling 2 Small through Tinker
(`docs/providers/openrouter.md`, `docs/providers/tinker.md`). Their rows below are kept for reference.

How each lab's models can be reached, for when we add them. Release dates, sources, and the host that served
each model are in `docs/model_release_registry.md`. **Every lab below is reachable through OpenRouter**
(`docs/providers/openrouter.md`; one tiny request per model on 2026-12-10), which is the planned route
(Will is moving off Fireworks). The Fireworks column records what Fireworks serverless covers, for reference.
First-party APIs are **not verified**: read each lab's docs before writing code (AGENTS.md: don't trust
intuition for API syntax).

| Lab | Docs (fetched) | Fireworks serverless ids that answered | First-party API |
| --- | --- | --- | --- |
| DeepSeek | https://api-docs.deepseek.com/updates | `deepseek-v4p1-flash`, `deepseek-v4p1-flash-1017` | `deepseek-flash` (= V4.1 Flash 1017), `deepseek-v4-pro`. Chat Completions, Responses, and Messages formats; thinking effort `low`/`high`/`max`. No key yet (`DEEPSEEK_API_KEY`). |
| Moonshot AI | https://platform.kimi.ai/docs/llms.txt (`.md` pages) | `kimi-k3`, `kimi-k3p1-pro` | Kimi API (`api.moonshot.ai/v1`, `MOONSHOT_API_KEY`): Chat Completions, Responses, Messages formats; no key. Supported via OpenRouter on Moonshot's endpoints (2026-12-11). |
| Qwen (Alibaba) | https://docs.qwencloud.com/changelog/models (`.md` works) | `qwen3p8-max`, `qwen3p8-2p4t-a95b`, `qwen4-max` | QwenCloud; changelog says OpenAI- and Anthropic-compatible. Retires preview ids by routing them (`qwen4-max-preview` → `qwen4-max`). |
| Mistral | https://docs.mistral.ai/llms.txt; model pages at `/llms/models/<id>/llms.txt` | none | Mistral API (ids like `mistral-large-4-0`). Retired ids either 400 `invalid_model` **or route to a replacement**. |
| Meta (Muse) | https://ai.meta.com/blog/introducing-muse-spark-msl/ | `muse-spark-open` | Meta's Muse API; unverified (private preview at Muse Spark's launch). |
| Thinking Machines | https://thinkingmachines.ai/news/; Tinker docs https://tinker-docs.thinkingmachines.ai/llms.txt | `inkling-2-small`, `inkling-2-mini` (`inkling` is listed but 404s) | Tinker (`TINKER_API_KEY`): OpenAI-compatible chat completions and `/completions`. Base model supported via Tinker, chat models via OpenRouter (2026-12-11). |
| Z.ai (Zhipu) | https://docs.z.ai/release-notes/new-released.md | `glm-5p3`, `glm-5p3-flash` | Z.ai API; unverified. |
| MiniMax | https://platform.minimax.io/docs/release-notes/models.md | `minimax-m3`, `minimax-m3p1-flash` | MiniMax API; unverified. |
| Tencent | https://huggingface.co/tencent/Hy4-Preview | `hy4-flash` | unverified. |
| NVIDIA | https://build.nvidia.com/nvidia/nemotron-3-ultra-550b-a55b.md | `nemotron-lightning-3p5-30b-a3b` (`nemotron-3-ultra-nvfp4` returned 503 overloaded) | build.nvidia.com hosted endpoints; unverified. |
| Xiaomi | https://epoch.ai/models/mimo-v2-6-pro | none | unverified. |

## Notes for adding these
- Reasoning visibility differs per model and host. The Fireworks adapter already handles
  `reasoning_content` (`docs/providers/fireworks.md`). Each new model still needs the live tests in
  AGENTS.md: system prompt, temperature, max output (both sides), reasoning, tools.
- Served-model checks matter more here: DeepSeek, Qwen, Mistral, Google, and xAI all retire ids by routing
  them to a newer model. Fireworks reports display names for some models (`qwen3p8-2p4t-a95b` answers as
  "Qwen 3.8 Max"), so the runner's served-model check would reject it as written; adjust `served_model`
  for that model before adding it.
- OpenRouter (`https://openrouter.ai/api/v1/models`, public, no key) lists ~470 models with `created`
  timestamps, which makes it a useful cross-lab release-date index. With one key it can reach nearly every
  lab here, but it routes across hosts: pin the host and check reasoning visibility before archiving through it.

## Labs considered but not added to the README chart
Seen on OpenRouter with recent releases. Add a row if any becomes important:
- Amazon: Ergo 1.0 (OpenRouter 2026-12-01), open-weight 1.1T MoE.
- Reflection AI: Beam 1.0 501B-A23B (2026-10-16), open weights.
- Cohere: Command A+ (2026-09-22).
- StepFun: Step 5 (2026-11-30).
- Baidu: ERNIE 5.5 Flash preview (2026-11-10).
- ByteDance Seed: Seed 2.1 Turbo (2026-08-12).
- Inclusion AI (Ant Group): Ling 3.x.
- Sakana (Fugu), Upstage (Solar Pro 4), Liquid (LFM 3), IBM (Granite 4.2).
