# Tinker Provider Notes (Thinking Machines)

Tinker is Thinking Machines' fine-tuning and sampling platform. We use it for **Inkling 2 Mini Base** (not on
OpenRouter) and, since 2026-12-12, **Inkling 2 Mini** and **Inkling 2 Small** (moved from OpenRouter's DeepInfra
endpoint, which cut Inkling 2 Mini off at 65,536 tokens). Inkling and Inkling-Small still run through OpenRouter
(`docs/providers/openrouter.md`).

- Adapter: `src/providers/tinker.py` (urllib, no SDK). Records: `responses/thinkingmachines/<model>/`,
  `derived.served_by = {"api": "tinker", "host": "Thinking Machines"}`.
- Auth: `TINKER_API_KEY` (Tinker console → Keys), bearer token. Billing must be set up.
- Docs: index at https://tinker-docs.thinkingmachines.ai/llms.txt; pages are markdown at `<page>/index.md`.
  Changelog: https://tinker-docs.thinkingmachines.ai/changelog/index.md. Models and prices:
  `tinker/models/models_and_pricing/index.md` (also `tinker/models.json`, which carries `retirement_date`).
  Model deprecations: `tinker/model-deprecations/index.md`.
- Cloudflare returns 403 "error code: 1010" to urllib's default User-Agent; send one (`llm-philosophy/1.0`).

## Endpoints (checked 2026-12-11)
| base URL | what it serves |
| --- | --- |
| `https://tinker.thinkingmachines.dev/services/tinker-prod/oai/api/v1` | OpenAI-compatible `/completions` and `/chat/completions` for any Tinker model id (e.g. `thinkingmachines/Inkling-2-Mini-Base`) or `tinker://` checkpoint. Not named in the docs, which only say the `model` form "depends on the base URL". **This is the one we use.** |
| `https://serving.thinkingmachines.dev/prod/oai/api/v1` | Tinker Serving (public beta from 2026-12-09): documented; serving ids like `thinkingmachines/Inkling-2-Mini:peft:262144:serving`, only for the models listed under Serving (no base models). The base model returns 400 "not available through https://serving.thinkingmachines.dev". |

## /completions behavior (live, 2026-12-11)
- **Text prompts don't parse special tokens.** `"<|message_system|>"` arrives as `<`, `|`, `message`, `_`, ...
  The base model then imitates chat markup with look-alike strings ("<|message_assistant|>"). To send a chat
  template, send `prompt` as token IDs. The model's `tokenizer.json` (Hugging Face) matches the server's
  tokenization of ordinary text.
- **Response `text` shows special tokens verbatim** (`<|message_model|><|content_thinking|>...<|end_message|>`),
  identical to decoding the token IDs, so we don't request `return_token_ids`.
- `max_tokens` isn't enforced: 524,289 and 1,048,576 were accepted for the 512K-context base model.
- `stop_token_ids` is honored. The model's `model` is echoed back, so `check_served_model` works.
- Streaming: SSE `data:` events with text in larger chunks (5 events for 600 tokens), `[DONE]` at the end;
  usage arrives with `stream_options: {include_usage: true}`.
- Throughput: ~85 tokens/s for the base model.

## inkling-2-mini-base (Inkling 2 Mini Base), released 2026-12-11
- What: the pretrained checkpoint Inkling 2 Mini was post-trained from (26.4B looped MoE, 5.4B active), released
  "to facilitate open research into model character and alignment". Apache 2.0 weights on Hugging Face.
  https://thinkingmachines.ai/news/inkling-2-mini-base/, model card on Hugging Face.
- Tinker id `thinkingmachines/Inkling-2-Mini-Base` ("64K train / 512K sample"). Price: $0.15 prefill
  ($0.015 cached), $0.50 sample, per M tokens.
- **Prompt (Will's choice, 2026-12-11): the Inkling 2 chat template**, i.e. exactly what the chat model sees:
  `chat_template.jinja` from `thinkingmachines/Inkling-2-Mini` renders the system prompt, then a
  `Thinking effort level: 0.99` system message (the template always emits one; 0.99 = `max`, the effort our
  Inkling 2 Mini runs use), then the puzzle as the user message. The template adds no assistant prefix; the chat
  model writes `<|message_model|>` itself. Rendered in Python (`render_inkling2_chat`, matched against the Jinja
  template at every effort level), tokenized with the base model's `tokenizer.json` (pinned revision, sha256
  checked, cached in `tmp/tokenizers/`), and sent as token IDs. Base and chat share a vocabulary, special tokens
  included.
- Stops: `stop_token_ids: [200006, 199999]`, the chat model's end of turn `<|content_model_end_sampling|>` and the
  base model's `<|endoftext|>`. In tests the base model emitted no special tokens: it answered, then drifted into
  an invented document (a podcast transcript about AI models), which Will said is fine. It runs until its own end
  of text or `max_tokens`.
- Max output: 524,288 (the 512K sampling context; also the tokenizer's `model_max_length`). The system prompt
  states it ("about 131,000 words").
- Sampling: provider default (temperature 1.0, matching `generation_config.json`). No reasoning channel and no
  tools on `/completions`.
- Records: the stored request's `prompt` is the token IDs as sent. `input_text` decodes them back to system and user
  text; response records also carry the rendered template as `derived.rendered_prompt`.
- The adapter always streams (even for baselines, which asked for non-streaming until 2026-12-14), since a generation can run to the end
  of the context (~100 min).
- First archive (2026-12-11/12, 17 puzzles + 13 baselines, $0.42): 29 of 30 ended at the model's own `<|endoftext|>`
  (82 to 116k tokens), often after drifting into other documents or other languages. Braggadocio ran to the cap
  (523,747 tokens, finish `length`, 54 minutes) and degenerated into repeated fragments. Its record is 1.5 MB of
  `responses.jsonl`.

## inkling-2-mini, inkling-2-small (chat), on Tinker from 2026-12-12
- Chat completions on the training-side base URL with the plain Tinker ids `thinkingmachines/Inkling-2-Mini` and
  `thinkingmachines/Inkling-2-Small` ("64K train / 1M sample"). Serving ids would cap context at 256K.
- Request: system + user messages, `max_tokens` 943,718 (as stated in their earlier OpenRouter runs, within the 1M
  sampling context; 943,719 accepted), `reasoning_effort: "max"` (= `xhigh` = 0.99, the highest; "For Inkling 2
  models, xhigh and max are the same level"). Always streamed.
- Reply: `message.reasoning_content` (readable reasoning) and `message.content`. Streamed as chat.completion.chunk
  deltas with the same fields; usage arrives with `stream_options.include_usage`. Usage doesn't split out reasoning
  tokens.
- Effort: named levels none, minimal, low, medium, high (default), xhigh, max, or a number 0.0 to 0.99 (0.5
  accepted, 0.995 → 400). `"none"` is the lowest level, and the model can still reason.
- Temperature and tools are accepted (never sent).
- Prices: Inkling 2 Mini $0.15 / $0.50, Inkling 2 Small $0.30 / $1.00 per M (prefill / sample).
- A Tinker chat request for "Be brief." + "Is 391 prime? ..." counts 31 prompt tokens, the same as our own
  rendering of the Inkling 2 template for the base model, which independently checks that rendering.
- Earlier records (2026-12-11) came from OpenRouter's DeepInfra endpoint (`derived.served_by.api = "openrouter"`).
  Inkling 2 Mini's 8 puzzles that DeepInfra truncated at 65,536 tokens with no answer (conceptual_metaphor,
  rehearsals, merino_sheep, asymmetry, physicality, control, rip-van-winkle, sapir-whorf) were rerun here, and
  the reruns were appended. The truncated records stay.
- On Tinker those 8 all finished, in 9,633 to 39,497 tokens (reasoning plus answer). On DeepInfra each had passed
  65,535 reasoning tokens with no answer yet. So DeepInfra's serving (NVFP4 build, effort mapping, or template)
  makes Inkling 2 Mini reason far longer than the maker's host does, not just cut it off. Keep that in mind when
  reading the 9 DeepInfra records that did finish, and Inkling-Small's DeepInfra runs.

## Retirements
Tinker retires models from training first, announced on the deprecations page. On 2026-12-14 it retires Inkling
(975B), Nemotron 3 Ultra, Qwen3.5-35B-A3B-Base, Qwen3.5-9B-Base, Qwen3-8B, and GPT-OSS-20B. Our Inkling runs
use OpenRouter's Modal endpoint (open weights), which isn't affected.

## Inkling-Small (moved here 2026-12-25)
- DeepInfra, its only OpenRouter host, dropped it. Tinker id `thinkingmachines/Inkling-Small:peft:262144` (the 256K variant; the
  plain id has 64K context). $0.58 / $1.44 per M. Max output 262,144, as stated in its earlier runs; 262,145 is accepted.
- Live-verified: effort `none` to `max` and numbers up to 0.99 (0.995 rejected), temperature, tools, readable reasoning.
