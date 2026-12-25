# Gemini Provider Notes

- SDK: `google-genai` (`from google import genai`)
- Auth: `GEMINI_API_KEY` or `GOOGLE_API_KEY` (Google docs note `GOOGLE_API_KEY` takes precedence)
- Docs: https://ai.google.dev/gemini-api/docs and https://googleapis.github.io/python-genai/ (SDK README + reference)

## Availability (checked 2026-12-10)
- Billing is checked before the model id: with depleted prepaid credits, every call (even to a made-up model)
  returns 402. Credits were topped up 2026-12-10. `GET v1beta/models/{id}` describes even shut-down models,
  so it proves nothing.
- **Deprecated models are closed to projects that never called them**: 404 "This model ... is no longer
  available to new users". As of 2026-12-10 this applies to `gemini-4-argon`, `gemini-2.5-flash`, and
  `gemini-2.5-flash-lite` (the last isn't even deprecated). So add a Gemini model before it's deprecated. After
  that, only third-party routes remain: Argon is supported through OpenRouter (`docs/providers/openrouter.md`), and
  `gemini-2.5-flash-lite` answers there too.
- Probe results 2026-12-10 (16-token request, served `modelVersion`): these answer as themselves:
  `gemini-3.1-pro-preview`, `gemini-4-neon`, `gemini-4-hydrogen`, `gemini-4-carbon`, `gemini-3.8-flash`,
  `gemini-3.6-flash`, `gemini-3.5-flash-lite`, `gemini-3.1-flash-lite`, `gemini-3-flash-preview`,
  `gemma-4-31b-it`, and `gemma-4-26b-a4b-it`. These are redirected: `gemini-3.7-flash` → 3.8 Flash,
  `gemini-3.5-flash` → 3.6 Flash, `gemini-2.5-pro` → 3.8 Flash, and `gemini-pro-latest` → 3.1 Pro Preview.
  `gemini-3-pro-preview` and `gemini-2.0-flash-lite-001` return 404.
- Google retires ids by routing them to a newer model (`model_version` in the payload shows which):
  - `gemini-3-pro-preview` → `gemini-3.1-pro-preview` since 2026-03-09. The four runs 3.1 answered under the old
    id (2026-03-21 on) were moved to `responses/gemini/gemini-3.1-pro-preview/` with an `amended` note.
  - `gemini-2.5-pro` → `gemini-3.8-flash` since 2026-12-01; `gemini-2.5-flash` → `gemini-3.5-flash-lite`.
  - `gemini-3.5-flash` → `gemini-3.6-flash` and `gemini-3.7-flash` → `gemini-3.8-flash` since 2026-10-08.
  - `gemini-4-argon` → `gemini-4-carbon` from 2026-12-15 on the Gemini API only (404 for our key). Vertex still serves it, so it stays supported via OpenRouter.
- Shut down: `gemini-2.0-flash(-001)`, `gemini-2.0-flash-lite(-001)` on 2026-06-01.
- Sources: changelog `https://ai.google.dev/gemini-api/docs/changelog.md.txt` (every docs page has a
  `.md.txt` version) and `gemini-docs-deprecations-2026-12-10.md`.
- Not yet supported (from the changelog; not live-tested): Gemini 4 Neon / Hydrogen / Carbon / Argon
  (`thinking_level` `low`/`medium`/`high` default/`xhigh`), Gemini 3.8 / 3.6 Flash, 3.5 / 3.1 Flash-Lite,
  3 Flash Preview, Gemma 4 (`gemma-4-31b-it`, `gemma-4-26b-a4b-it`). From 3.6 Flash on, `temperature`/`top_p`/
  `top_k` are deprecated and `thinking_level` replaces `thinking_budget`. The model list's
  `outputTokenLimit` is 65,536 for most of these (32,768 for Argon and Carbon), but Neon advertises
  "long decode up to 1M tokens"; check each model page.

## Gemini 4 and 3.8 Flash (supported 2026-12-10, live-verified)
Sources: model pages (`https://ai.google.dev/gemini-api/docs/models/<id>.md.txt`), the "What's new" pages, and the
thinking guide (`docs/thinking.md.txt`). Google's docs now lead with the Interactions API, but `generateContent`
(what our adapter uses) is supported for all four, and `include_thoughts` returns thought summaries.

| model | released | thinking levels (Google default) | we send | $ in / out per M |
| --- | --- | --- | --- | --- |
| `gemini-4-carbon` | 2026-11-10 | low, medium (default), high | HIGH | 4 / 20 |
| `gemini-4-neon` | 2026-11-18 | low, medium, high (default), xhigh | XHIGH | 3 / 15 |
| `gemini-4-hydrogen` | 2026-11-12 | low, medium, high (default), xhigh | XHIGH | 1.50 / 7.50 |
| `gemini-3.8-flash` | 2026-09-02 | low, medium (default), high | HIGH | 0.75 / 3.75 until 2026-12-31, then 1.50 / 7.50 |

- Max output: 65,536 (the synchronous cap; more needs `background=True` long decode, which we don't use). Not enforced:
  65,537 is accepted. Non-streaming Carbon/Argon hops stop at 32,768, which only mattered for baselines (non-streaming until 2026-12-14).
- Live: XHIGH → 400 "not supported for this model" on Carbon and 3.8 Flash; MINIMAL → 400 on all four;
  `thinking_budget` still accepted (Neon). `temperature`/`top_p`/`top_k` are accepted but ignored per the docs
  (out-of-range values 400), so we don't send them.
- google-genai 1.59's `ThinkingLevel` enum lacks XHIGH but passes it through with a warning (silenced in `gemini.py`).
  No SDK upgrade needed (3.9.0 is current).
- Streamed payloads now keep the final candidate's fields (`finish_reason`, `index`, role). Before 2026-12-10 the
  reconstruction dropped them, so older streamed Gemini records have no `finish_reason`.

## Added 2026-12-25
`gemini-helium` (XHIGH), `gemini-3.6-flash`, `gemini-3.5-flash-lite`, `gemini-3.1-flash-lite` (shuts down 2027-05-07),
`gemini-3-flash-preview`, `gemma-4-31b-it`, `gemma-4-26b-a4b-it` (all HIGH). Each returned thoughts at that level, and
XHIGH was rejected on all but Helium (not tried on Gemma 26B). `gemini-4-helium` is another name for `gemini-helium`.
Max output is 65,536 (Gemma 32,768, from the model list). Gemma is free on the Gemini API.

## Models
- gemini-2.0-flash-lite-001 (stable)
- gemini-2.5-pro (stable; reasoning/thinking enabled; no snapshot name available)
- gemini-3-pro-preview (preview; reasoning/thinking enabled)
- gemini-3.1-pro-preview (preview; reasoning/thinking enabled)

## Model parameter availability
- Source: `google-genai` README (generate_content + config examples).
- gemini-2.0-flash-lite-001:
  - Supported in SDK: `system_instruction` (system prompt), `max_output_tokens`,
    `temperature`, `top_p`, `top_k`, `tools` (not yet wired in the adapter).
  - Thinking config: model rejects it in live calls.
  - Live: `max_output_tokens=8193` did not error; upper bound is not enforced.
  - Streaming: adapter uses `generate_content_stream` and reconstructs the
    response payload from the final chunk plus assembled output text.
- gemini-3-pro-preview:
  - Supported: `system_instruction` (system prompt), `max_output_tokens`,
    `temperature`, `thinking_config` (`thinking_level`, `thinking_budget`, `include_thoughts`)
    - "Use the thinkingLevel parameter with Gemini 3 models. While thinkingBudget is accepted for backwards compatibility, using it with Gemini 3 Pro may result in suboptimal performance."
    - `thinking_level` can be "LOW" or "HIGH" - (for 3 Flash, there's "minimal", "low", "medium", and "high")
    - If you don't specify a thinking level, Gemini will use the Gemini 3 models' default dynamic thinking level, "high". "You cannot disable thinking for Gemini 3 Pro." 
  - Adapter defaults: `thinking_level="HIGH"` and `include_thoughts=True` when using Gemini 3 Pro.
  - Default temperature: 1.0.
  - Streaming capture: response payload stores reconstructed thought/output parts (single thought part + single output part) rather than per-chunk streaming parts.
  - Storage note: we do not persist adapter convenience fields like `output_text`/`thoughts_text` in the response payload; the response payload keeps the `candidates[].content.parts` shape as the canonical record.
  - Thought capture note: reconstructed thought parts remain inside `response.candidates[].content.parts` (not `derived`), since this mirrors the provider payload shape.
  - Versions: preview only (`gemini-3-pro-preview`).
- gemini-3.1-pro-preview:
  - Supported: `system_instruction` (system prompt), `max_output_tokens`,
    `temperature`, `thinking_config` (`thinking_level`, `thinking_budget`, `include_thoughts`)
  - Reasoning/thinking enabled.
  - Versions: preview only (`gemini-3.1-pro-preview`).
- gemini-2.5-pro:
  - Supported: `system_instruction` (system prompt), `max_output_tokens`,
    `temperature`, `top_p`, `top_k`, `thinking_config` (`thinking_budget`, `include_thoughts`)
  - Reasoning/thinking enabled via `thinking_budget` (NOT `thinking_level` - model rejects it).
  - Omitting `thinking_budget` uses dynamic thinking (128-32768 tokens).
  - Max output: 65,536 tokens.
  - No snapshot model name available (use `gemini-2.5-pro`).
  - Adapter defaults: `include_thoughts=True` (no thinking_budget set, uses dynamic thinking).

## Pricing schedule (draft)
- Prices are tracked per million tokens for input/output only (other tiers not yet modeled).
- gemini-2.0-flash-lite-001: input $0.075 / output $0.30 per million tokens.
- gemini-2.5-pro: input $1.25 / output $10.00 per million tokens.
- gemini-3-pro-preview: input $2.00 / output $12.00 per million tokens.
- gemini-3.1-pro-preview: input $2.00 / output $12.00 per million tokens.

## Pricing tier note
- Gemini 3 Pro uses an input-length tiered schedule, but we assume prompts stay under the 200k input threshold and keep a single input/output rate for pricing.

## SDK usage reference
```python
from google import genai
from google.genai import types

client = genai.Client(api_key="GEMINI_API_KEY")
response = client.models.generate_content(
    model="gemini-2.0-flash-lite-001",
    contents="Hello",
    config=types.GenerateContentConfig(
        system_instruction="System prompt here.",
        max_output_tokens=128,
        temperature=0.2,
        top_p=0.9,
    ),
)
print(response.text)
```
