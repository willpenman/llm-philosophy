# Model Release Registry

Source of truth for release timing, availability, and references.

## README landscape marks
How the README's "Model landscape" table marks models (Will writes the README's prose; this is the working detail):
- **Bold**: supported, with responses on record.
- ~~Struck~~: can't be called anywhere we could use: not on the maker's API, and not on another host through
  OpenRouter (Azure, Amazon Bedrock, Google Vertex, ...) or Fireworks. A model that's still served somewhere but
  isn't wired into our runner stays unstruck. An id the maker silently redirects to a newer model counts as gone.
- Bold, not struck, but can't get new responses (as of 2026-12-11):
  - Kimi K2.5 and DeepSeek V3.1: their remaining hosts drop reasoning or quantize to 4 bits.
  - Claude Opus 4: only on Google Cloud.
- GPT-5, GPT-5 mini, and GPT-5 nano run on Azure through OpenRouter since OpenAI shut them down on 2026-12-11.

Columns:
- provider: company or ecosystem
- model: model family or snapshot
- release_date: YYYY-MM-DD (approximate when only a public announcement date is available)
- available: yes/no/preview (note upcoming shutdowns); for open-weights models, which host serves it
- source: reference URL for the release timing
- notes: optional context (e.g., deprecations)

Availability last checked **2026-12-10**:
- Supported models: `python -m scripts.probe_models` (one tiny real request each).
- Other OpenAI, Anthropic, xAI, and Fireworks ids: one tiny raw request each. A 404 means gone. A 200 counts only if the payload's `model` matches: xAI answers retired ids with grok-4.3.
- Google: one tiny request each (after the AI Studio credits were topped up), plus the changelog. Mistral, DeepSeek, Qwen: the provider's changelog or deprecations page, since we have no keys for them.
- OpenRouter (one key, ~470 models across hosts incl. Azure, Amazon Bedrock, Google Vertex): one tiny request per slug on 2026-12-10, noting the host that served it. A 200 there doesn't override a maker-side redirect (Gemini 3.5/3.7 Flash still answer through OpenRouter but Google reroutes them).
- "unverified" means nothing was called.
- `available` says whether the model can be called anywhere we could use, and how. A model counts as available even when our runner doesn't support it or Fireworks doesn't host it; Fireworks gaps are noted for reference.
- Dates without a maker's changelog come from announcements or press; "(OpenRouter listing)" marks the date OpenRouter added the model (`GET https://openrouter.ai/api/v1/models` → `created`).

| provider | model | release_date | available | source | notes |
| --- | --- | --- | --- | --- | --- |
| Anthropic | Claude Opus 5.6 (`claude-opus-5-6`) | 2026-12-21 | yes | https://platform.claude.com/docs/en/release-notes/overview | Supported (added 2026-12-21; no responses yet). $4 / $20. Adaptive thinking always on (we request `display: "summarized"`, effort `max`); default effort `medium`; 128k max output. Retirement not sooner than 2027-12-21. |
| Anthropic | Claude Sonnet 5.6 (`claude-sonnet-5-6`) | 2026-12-21 | yes | https://platform.claude.com/docs/en/release-notes/overview | Supported (added 2026-12-21; no responses yet). $2 / $10. Adaptive thinking always on (we request `display: "summarized"`, effort `max`); default effort `medium`; 128k max output. Retirement not sooner than 2027-12-21. |
| Anthropic | Claude Fable 5.2 (`claude-fable-5-2`) | 2026-11-09 | yes | https://platform.claude.com/docs/en/release-notes/overview | Supported (added 2026-12-12; no responses yet). $8 / $40. Adaptive thinking always on (we request `display: "summarized"`, effort `max`); default effort `high`; 128k max output. |
| Anthropic | Claude Mythos 5.2 (`claude-mythos-5-2`) | 2026-11-09 | no | https://platform.claude.com/docs/en/release-notes/overview | Verified organizations only (Cyber Verification Program). |
| Anthropic | Claude Haiku 5.5 (`claude-haiku-5-5`) | 2026-10-07 | yes | https://platform.claude.com/docs/en/release-notes/overview | Not supported. Adaptive thinking (can be disabled); default effort `medium`. |
| Anthropic | Claude Sonnet 5.5 (`claude-sonnet-5-5`) | 2026-09-28 | yes | https://platform.claude.com/docs/en/release-notes/overview | Not supported. $2 / $10. Default effort `high`. |
| Anthropic | Claude Opus 5.5 (`claude-opus-5-5`) | 2026-09-22 | yes | https://platform.claude.com/docs/en/release-notes/overview | Not supported. $4 / $20. Adaptive thinking always on; default effort `medium`. |
| Anthropic | Claude Fable 5.1 (`claude-fable-5-1`) | 2026-09-01 | yes (legacy, no retirement date) | https://platform.claude.com/docs/en/release-notes/overview | Supported (added 2026-12-12; no responses yet). $10 / $50. Same settings as Fable 5.2. |
| Anthropic | Claude Mythos 5.1 (`claude-mythos-5-1`) | 2026-09-01 | no | https://platform.claude.com/docs/en/release-notes/overview | Project Glasswing participants only. |
| Anthropic | Claude Opus 5 (`claude-opus-5`) | 2026-07-24 | yes | https://platform.claude.com/docs/en/release-notes/overview | Not supported. $5 / $25. Thinking on by default. |
| Anthropic | Claude Sonnet 5 (`claude-sonnet-5`) | 2026-06-30 | yes | https://platform.claude.com/docs/en/release-notes/overview | Not supported. Manual thinking removed; non-default `temperature`/`top_p`/`top_k` return 400. |
| Anthropic | Claude Fable 5 (`claude-fable-5`) | 2026-06-09 | yes (legacy, no retirement date) | https://www.anthropic.com/news/claude-fable-5-mythos-5 | Supported (added 2026-12-12; no responses yet). $10 / $50. Same settings as Fable 5.2. "Mythos-class" model for general use. Suspended 2026-06-12 to 2026-07-01 under US export controls, then redeployed with cyber classifiers (https://www.anthropic.com/news/redeploying-fable-5). |
| Anthropic | Claude Mythos 5 (`claude-mythos-5`) | 2026-06-09 | no | https://www.anthropic.com/news/claude-fable-5-mythos-5 | Project Glasswing participants only. Same underlying model as Fable 5. |
| Anthropic | Claude Opus 4.8 (`claude-opus-4-8`) | 2026-05-28 | yes | https://platform.claude.com/docs/en/release-notes/overview | Not supported. Thinking display defaults to `omitted`, as on Opus 4.7. |
| Anthropic | Claude Opus 4.7 (`claude-opus-4-7`) | 2026-04-16 | yes | https://www.anthropic.com/news/claude-opus-4-7 | Supported. |
| Anthropic | Claude Mythos Preview (`claude-mythos-preview`) | 2026-04-07 | no | https://anthropic.com/glasswing | Invitation-only research preview (Project Glasswing). Deprecated 2026-06-09; retirement TBA. |
| Anthropic | Claude Sonnet 4.6 (`claude-sonnet-4-6`) | 2026-02-17 | yes | https://www.anthropic.com/news/claude-sonnet-4-6 | Supported. Max output 128k (we used 64k until 2026-12-10; 128,000 live-verified with no beta header). |
| Anthropic | Claude Opus 4.6 (`claude-opus-4-6`) | 2026-02-05 | yes | https://www.anthropic.com/news/claude-opus-4-6 | Supported. |
| Anthropic | Claude Opus 4.5 (`claude-opus-4-5-20251101`) | 2025-11-24 | yes (retiring 2027-01-22) | https://www.anthropic.com/news/claude-opus-4-5 | Supported. Deprecated 2026-11-23. |
| Anthropic | Claude Haiku 4.5 (`claude-haiku-4-5-20251001`) | 2025-10-15 | yes | https://www.anthropic.com/news/claude-haiku-4-5 | Not supported. Retirement "not sooner than 2026-10-15", so it could be deprecated soon. |
| Anthropic | Claude Sonnet 4.5 (`claude-sonnet-4-5-20250929`) | 2025-09-29 | Anthropic no (retired 2026-11-30); yes via OpenRouter (Amazon Bedrock) | https://www.anthropic.com/news/claude-sonnet-4-5 | Not supported. |
| Anthropic | Claude Opus 4.1 (`claude-opus-4-1-20250805`) | 2025-08-05 | Anthropic no (retired 2026-08-05); yes via OpenRouter (Amazon Bedrock); also Google Cloud | https://www.anthropic.com/news/claude-opus-4-1 | Not supported. |
| Anthropic | Claude Opus 4 (`claude-opus-4-20250514`) | 2025-05-22 | Anthropic no (retired 2026-06-15); Google Cloud (Google managed) only, per Anthropic; not on OpenRouter | https://www.anthropic.com/news/claude-4 | Supported; responses archived. API returns 404 "retired on 2026-06-15". |
| Anthropic | Claude Sonnet 4 (`claude-sonnet-4-20250514`) | 2025-05-22 | Anthropic no (retired 2026-06-15); Google Cloud (Google managed) only, per Anthropic; not on OpenRouter | https://www.anthropic.com/news/claude-4 | Not supported. |
| Anthropic | Claude 3.7 Sonnet (`claude-3-7-sonnet-20250219`) | 2025-02-24 | no (retired 2026-02-19) | https://www.anthropic.com/news/claude-3-7-sonnet | Deprecated October 28, 2025. |
| Anthropic | Claude 3.5 Haiku (`claude-3-5-haiku-20241022`) | 2024-10-22 | no (retired 2026-02-19) | https://www.anthropic.com/news/3-5-models-and-computer-use | Deprecated December 19, 2025. |
| Anthropic | Claude 3.5 Sonnet v2 (`claude-3-5-sonnet-20241022`) | 2024-10-22 | no (retired 2025-10-28) | https://www.anthropic.com/news/3-5-models-and-computer-use | Retired October 28, 2025. |
| Anthropic | Claude 3.5 Sonnet (`claude-3-5-sonnet-20240620`) | 2024-06-20 | no (retired 2025-10-28) | https://www.anthropic.com/news/claude-3-5-sonnet | First 3.5 model. Retired October 28, 2025. |
| Anthropic | Claude 3 Opus (`claude-3-opus-20240229`) | 2024-03-04 | no (retired 2026-01-05) | https://www.anthropic.com/news/claude-3-family | Claude 3 family launch. Retired January 5, 2026. |
| Anthropic | Claude 3 Sonnet (`claude-3-sonnet-20240229`) | 2024-03-04 | no (retired 2025-07-21) | https://www.anthropic.com/news/claude-3-family | Claude 3 family launch. Retired July 21, 2025. |
| Anthropic | Claude 3 Haiku (`claude-3-haiku-20240307`) | 2024-03-13 | no (retired 2026-04-20) | https://www.anthropic.com/news/claude-3-haiku | Supported; responses archived. |
| OpenAI | GPT-6.3 Astra (`gpt-6.3-astra`) | 2026-12-11 | yes | https://developers.openai.com/api/docs/changelog | Supported (added 2026-12-12; no responses yet). Current flagship. $8 / $40. Efforts `low`–`max`; no `pro` reasoning mode. No dated snapshot id. |
| OpenAI | GPT-6.2 Astra (`gpt-6.2-astra`) | 2026-11-17 | yes | https://developers.openai.com/api/docs/changelog | Supported (added 2026-12-12; no responses yet), standard reasoning mode. $8 / $40 list; 50% off for Will's org until 2027-01-15 (`docs/providers/openai.md`). Pro is `reasoning.mode: "pro"`, not a separate id; we archive it as GPT 6.2 Astra Pro (`gpt-6.2-astra-pro`, our catalog id). No dated snapshot id. |
| OpenAI | GPT-6.2 Sol (`gpt-6.2-sol`) | 2026-11-17 | yes | https://developers.openai.com/api/docs/changelog | Not supported. |
| OpenAI | GPT-6 Cyber (`gpt-6-cyber`) | 2026-11-05 | no | https://developers.openai.com/api/docs/changelog | Authorized security research only (Daybreak). |
| OpenAI | GPT-6 Rosalind (`gpt-6-rosalind`) | 2026-10-30 | no | https://developers.openai.com/api/docs/changelog | Life sciences; approved organizations only. |
| OpenAI | GPT-6.1 Terra (`gpt-6.1-terra`) | 2026-10-26 | yes | https://developers.openai.com/api/docs/changelog | Not supported. |
| OpenAI | GPT-6.1 Sol (`gpt-6.1-sol`) | 2026-09-29 | yes | https://developers.openai.com/api/docs/changelog | Not supported. |
| OpenAI | GPT-6 Sol (`gpt-6-sol`) | 2026-09-22 | yes | https://developers.openai.com/api/docs/changelog | Not supported. $2 / $10. |
| OpenAI | GPT-6 Luna (`gpt-6-luna`) | 2026-09-22 | yes | https://developers.openai.com/api/docs/changelog | Not supported. $0.10 / $0.50. |
| OpenAI | GPT-6 Astra (`gpt-6-astra`) | 2026-09-03 | yes | https://openai.com/index/gpt-6-astra/ | Supported (added 2026-12-12; no responses yet). $10 / $50. Efforts `low`–`max` (we run `max`); no custom `temperature`/`top_p`. Accepts `reasoning.mode: "pro"` (not archived). |
| OpenAI | GPT-5.6 Cyber (`gpt-5.6-cyber`) | 2026-08-07 | no | https://developers.openai.com/api/docs/changelog | Authorized security research only. |
| OpenAI | GPT-5.6 Sol (`gpt-5.6-sol`) | 2026-07-09 | yes | https://developers.openai.com/api/docs/changelog | Not supported. Limited preview from 2026-06-26 (https://www.macrumors.com/2026/06/26/openai-gpt-5-6-sol/); public API 2026-07-09. `gpt-5.6` aliases to Sol. |
| OpenAI | GPT-5.6 Terra (`gpt-5.6-terra`) | 2026-07-09 | yes | https://developers.openai.com/api/docs/changelog | Not supported. |
| OpenAI | GPT-5.6 Luna (`gpt-5.6-luna`) | 2026-07-09 | yes | https://developers.openai.com/api/docs/changelog | Not supported. |
| OpenAI | GPT-5.5 (`gpt-5.5-2026-04-23`) | 2026-04-23 | yes | https://openai.com/index/introducing-gpt-5-5/ | Not supported. API changelog entry 2026-04-24. |
| OpenAI | GPT-5.5 Pro (`gpt-5.5-pro-2026-04-23`) | 2026-04-23 | yes | https://developers.openai.com/api/docs/changelog | Not supported. Responses API only. |
| OpenAI | GPT-Rosalind (`gpt-rosalind-research`) | 2026-04-16 | no | https://openai.com/index/introducing-gpt-rosalind/ | "for life sciences research," not generally available |
| OpenAI | GPT-5.4 mini (`gpt-5.4-mini-2026-03-17`) | 2026-03-17 | yes | https://developers.openai.com/api/docs/changelog | Not supported. |
| OpenAI | GPT-5.4 nano (`gpt-5.4-nano-2026-03-17`) | 2026-03-17 | yes (shutdown 2027-04-01) | https://developers.openai.com/api/docs/changelog | Not supported. |
| OpenAI | GPT-5.4 (`gpt-5.4-2026-03-05`) | 2026-03-05 | yes | https://openai.com/index/introducing-gpt-5-4/ | Supported. |
| OpenAI | GPT-5.4 Pro (`gpt-5.4-pro-2026-03-05`) | 2026-03-05 | yes | https://openai.com/index/introducing-gpt-5-4/ | Supported. |
| OpenAI | GPT-5.3 Codex (`gpt-5.3-codex`) | 2026-02-05 | yes (shutdown 2027-04-01) | https://openai.com/index/introducing-gpt-5-3-codex/ | Not supported. Answers on the Responses API. |
| OpenAI | GPT-5.2 (`gpt-5.2-2025-12-11`) | 2025-12-11 | yes | https://openai.com/index/introducing-gpt-5-2/ | Supported. |
| OpenAI | GPT-5.2 Pro (`gpt-5.2-pro-2025-12-11`) | 2025-12-11 | yes | https://openai.com/index/introducing-gpt-5-2/ | Supported. |
| OpenAI | GPT-5.2-Codex (`gpt-5.2-codex`) | 2025-12-18 | OpenAI no (shut down 2026-07-23); yes via OpenRouter (Azure) | https://developers.openai.com/codex/changelog | Codex-only release. |
| OpenAI | GPT-5.1 (`gpt-5.1-2025-11-13`) | 2025-11-13 | yes (shutdown 2027-04-01) | https://openai.com/index/gpt-5-1-for-developers/ | Not supported. |
| OpenAI | GPT-5.1-Codex (`gpt-5.1-codex`) | 2025-11-13 | OpenAI no (shut down 2026-07-23); yes via OpenRouter (Azure) | https://developers.openai.com/codex/changelog | Codex release note. |
| OpenAI | GPT-5.1-Codex-Mini (`gpt-5.1-codex-mini`) | 2025-11-13 | OpenAI no (shut down 2026-07-23); yes via OpenRouter (Azure) | https://developers.openai.com/codex/changelog | Codex release note. |
| OpenAI | GPT-5.1-Codex-Max (`gpt-5.1-codex-max`) | 2025-11-13 | OpenAI no (shut down 2026-07-23); yes via OpenRouter (Azure) | https://developers.openai.com/codex/changelog | Codex release note. |
| OpenAI | GPT-5 (`gpt-5-2025-08-07`) | 2025-08-07 | OpenAI no (shut down 2026-12-11); yes via OpenRouter (Azure) | https://openai.com/index/introducing-gpt-5/ | Announcement. Supported; **via OpenRouter** (Azure) from 2026-12-11. Earlier responses archived from the OpenAI API. |
| OpenAI | GPT-5 Pro (`gpt-5-pro-2025-10-06`) | 2025-08-07 | no (shut down 2026-12-11; no OpenRouter host) | https://openai.com/index/introducing-gpt-5/ | Pro availability listed in announcement; API snapshot 2025-10-06. Supported until 2026-12-11 (added 2026-12-04). |
| OpenAI | GPT-5 mini (`gpt-5-mini-2025-08-07`) | 2025-08-07 | OpenAI no (shut down 2026-12-11); yes via OpenRouter (Azure) | https://openai.com/index/introducing-gpt-5-for-developers/ | API release (mini/nano). Supported (added 2026-12-04); **via OpenRouter** (Azure) from 2026-12-11. Earlier responses archived from the OpenAI API. |
| OpenAI | GPT-5 nano (`gpt-5-nano-2025-08-07`) | 2025-08-07 | OpenAI no (shut down 2026-12-11); yes via OpenRouter (Azure) | https://openai.com/index/introducing-gpt-5-for-developers/ | API release (mini/nano). Supported (added 2026-12-04); **via OpenRouter** (Azure) from 2026-12-11. Earlier responses archived from the OpenAI API. |
| OpenAI (open weights) | gpt-oss-120b | 2025-08-05 | yes via OpenRouter (many hosts); Fireworks 404 | https://help.openai.com/en/articles/9624314-model-release-notes | Open-weight release. Not on the OpenAI API. |
| OpenAI (open weights) | gpt-oss-20b | 2025-08-05 | yes via OpenRouter (many hosts); Fireworks 404 | https://help.openai.com/en/articles/9624314-model-release-notes | Open-weight release. |
| OpenAI | GPT-5-Codex (`gpt-5-codex`) | 2025-09-15 | no (shut down 2026-07-23) | https://developers.openai.com/codex/changelog | Codex-only release. |
| OpenAI | GPT-5-Codex-Mini (`gpt-5-codex-mini`) | 2025-11-06 | no (404 on 2026-12-10) | https://developers.openai.com/codex/changelog | Codex-only release. |
| OpenAI | GPT-4.5 Preview (`gpt-4.5-preview`) | 2025-02-27 | no (shut down 2025-07-14) | https://openai.com/index/introducing-gpt-4-5/ | Research preview. |
| OpenAI | GPT-4.1 (`gpt-4.1-2025-04-14`) | 2025-04-14 | yes (shutdown 2027-01-14) | https://openai.com/index/gpt-4-1/ | Supported (added 2026-12-21; no responses yet). API release (4.1, 4.1 mini, 4.1 nano). |
| OpenAI | GPT-4.1 mini (`gpt-4.1-mini-2025-04-14`) | 2025-04-14 | yes (shutdown 2027-01-14) | https://openai.com/index/gpt-4-1/ | Supported (added 2026-12-21; no responses yet). |
| OpenAI | GPT-4.1 nano (`gpt-4.1-nano`) | 2025-04-14 | OpenAI no (shut down 2026-10-23); yes via OpenRouter (Azure) | https://openai.com/index/gpt-4-1/ | |
| OpenAI | OpenAI o3 (`o3-2025-04-16`) | 2025-04-16 | no (shut down 2026-12-11; no OpenRouter host) | https://openai.com/index/introducing-o3-and-o4-mini/ | API release. Supported until 2026-12-11. |
| OpenAI | OpenAI o4-mini (`o4-mini`) | 2025-04-16 | no (shut down 2026-10-23) | https://openai.com/index/introducing-o3-and-o4-mini/ | API release. |
| OpenAI | OpenAI o3-pro (`o3-pro-2025-06-10`) | 2025-06-10 | no (shut down 2026-12-11; no OpenRouter host) | https://help.openai.com/en/articles/9624314-model-release-notes | Pro release note. Supported until 2026-12-11 (added 2026-12-04). |
| OpenAI | OpenAI o3-mini (`o3-mini`) | 2025-01-31 | no (shut down 2026-10-23) | https://openai.com/index/openai-o3-mini/ | Announcement. |
| OpenAI | GPT-4o (`gpt-4o-2024-11-20`) | 2024-11-20 | yes (shutdown 2027-01-14) | https://developers.openai.com/api/docs/deprecations | Supported (added 2026-12-21; no responses yet). Last GPT-4o snapshot. |
| OpenAI | GPT-4o (`gpt-4o-2024-08-06`) | 2024-08-06 | yes (shutdown 2027-01-14) | https://developers.openai.com/api/docs/deprecations | Supported (added 2026-12-21; no responses yet). Structured-outputs snapshot. |
| OpenAI | GPT-4o (`gpt-4o-2024-05-13`) | 2024-05-13 | OpenAI no (shut down 2026-10-23); yes via OpenRouter (Azure) | https://openai.com/index/gpt-4o-and-more-tools-to-chatgpt-free/ | Announcement. **Supported via OpenRouter** (Azure, from 2026-12-10; max output 4,096). Earlier responses archived from the OpenAI API. |
| OpenAI | GPT-4o mini (`gpt-4o-mini-2024-07-18`) | 2024-07-18 | yes (shutdown 2027-01-14) | https://openai.com/index/gpt-4o-mini-advancing-cost-efficient-intelligence/ | Supported (added 2026-12-21; no responses yet). |
| OpenAI | OpenAI o1-preview (`o1-preview`) | 2024-09-12 | no (shut down 2025-07-28) | https://openai.com/index/introducing-openai-o1-preview/ | Preview release. |
| OpenAI | OpenAI o1-mini (`o1-mini`) | 2024-09-12 | no (shut down 2025-10-27) | https://openai.com/index/openai-o1-mini-advancing-cost-efficient-reasoning/ | Preview release. |
| OpenAI | OpenAI o1 (`o1-2024-12-17`) | 2024-12-17 | no (shut down 2026-10-23) | https://openai.com/index/o1-and-new-tools-for-developers/ | Snapshot date in announcement. |
| OpenAI | OpenAI o1-pro (`o1-pro`) | 2024-12-05 | no (shut down 2026-10-23) | https://openai.com/index/introducing-chatgpt-pro/ | Pro mode announced with ChatGPT Pro. |
| OpenAI | GPT-4 Turbo (`gpt-4-turbo`) | 2023-11-06 | no (shut down 2026-10-23) | https://openai.com/blog/new-models-and-developer-products-announced-at-devday | DevDay launch. |
| OpenAI | GPT-4 (`gpt-4`, `gpt-4-0613`) | 2023-03-14 | no (shut down 2026-10-23) | https://help.openai.com/en/articles/6825453-chatgpt-release-notes | 0314 checkpoint launch; 0613 checkpoint upgrade later in 2023. `gpt-4-0613` supported; responses archived. |
| OpenAI | GPT-3.5 Turbo (`gpt-3.5-turbo`) | 2023-03-01 | no (shut down 2026-10-23; 1106 on 2026-09-28) | https://openai.com/blog/introducing-chatgpt-and-whisper-apis | ChatGPT API launch with initial 0301 checkpoint, (early 2023, shut down Sept 2024 - note that the updated date of 2024 in the blog post is misleading). Later upgrades: 0613 (mid-2023, shut down Sept 2024), 1106 (late 2023) and 0125 (early 2024). |
| OpenAI | babbage-002 (`babbage-002`) | 2023-08-22 | no (shut down 2026-09-28) | https://platform.openai.com/docs/models/babbage-002 | Release date supplied by maintainer. |
| OpenAI | ChatGPT (GPT-3.5) | 2022-11-30 | no | https://openai.com/hu-HU/index/chatgpt/ | Research preview launch. Not an API model. |
| Google | Gemini 4 Neon (`gemini-4-neon`) | 2026-11-18 | yes | https://ai.google.dev/gemini-api/docs/changelog | **Supported** (2026-12-10). $3 / $15. Thinking levels `low`/`medium`/`high` (default)/`xhigh`; we send XHIGH. |
| Google | Gemini 4 Hydrogen (`gemini-4-hydrogen`) | 2026-11-12 | yes | https://ai.google.dev/gemini-api/docs/changelog | **Supported** (2026-12-10). $1.50 / $7.50; free tier. Thinking levels up to `xhigh`; we send XHIGH. |
| Google | Gemini 4 Carbon (`gemini-4-carbon`) | 2026-11-10 | yes | https://ai.google.dev/gemini-api/docs/changelog | **Supported** (2026-12-10). "Most capable reasoning model." $4 / $20. Thinking levels `low`/`medium` (default)/`high`; we send HIGH. |
| Google | Gemini 4 Argon (`gemini-4-argon`) | 2026-10-13 | yes via OpenRouter (Google); our Gemini key gets 404 "no longer available to new users"; the Gemini API routes it to Carbon since 2026-12-15, Vertex doesn't (retirement 2027-10-13 or later) | https://ai.google.dev/gemini-api/docs/changelog | **Supported via OpenRouter**, pinned to Vertex (added 2026-12-10). Deprecated on the Gemini API 2026-12-01. |
| Google | Gemini 3.8 Flash (`gemini-3.8-flash`) | 2026-09-02 | yes | https://ai.google.dev/gemini-api/docs/changelog | **Supported** (2026-12-10). $0.75 / $3.75 (introductory through 2026-12-31). Thinking levels `low`/`medium` (default)/`high`; we send HIGH. Retired ids `gemini-2.5-pro` and `gemini-3.7-flash` route here. |
| Google | Gemini 3.7 Flash (`gemini-3.7-flash`) | 2026-08-13 | no (routes to 3.8 Flash since 2026-10-08) | https://ai.google.dev/gemini-api/docs/changelog | Redirect confirmed 2026-12-10 (`modelVersion`). |
| Google | Gemini 3.6 Flash (`gemini-3.6-flash`) | 2026-07-21 | yes | https://ai.google.dev/gemini-api/docs/changelog | Not supported. `temperature`/`top_p`/`top_k` deprecated from this release on. |
| Google | Gemini 3.5 Flash-Lite (`gemini-3.5-flash-lite`) | 2026-07-21 | yes | https://ai.google.dev/gemini-api/docs/changelog | Not supported. `gemini-2.5-flash` routes here. |
| Google | Gemini 3.5 Flash (`gemini-3.5-flash`) | 2026-05-19 | no (routes to 3.6 Flash since 2026-10-08) | https://ai.google.dev/gemini-api/docs/changelog | Redirect confirmed 2026-12-10 (`modelVersion`). |
| Google | Gemini 3.1 Flash-Lite (`gemini-3.1-flash-lite`) | 2026-03-03 | yes | https://ai.google.dev/gemini-api/docs/changelog | Not supported. Preview 2026-03-03 (shut down 2026-05-25); GA 2026-05-07. |
| Google (open weights) | Gemma 4 (`gemma-4-31b-it`, `gemma-4-26b-a4b-it`) | 2026-04-02 | yes (Gemini API) | https://ai.google.dev/gemini-api/docs/changelog | Not supported. |
| Google | Gemini Deep Think 3 | 2026-02-12 | no | https://blog.google/innovation-and-ai/models-and-research/gemini-models/gemini-3-deep-think/ | Not available via API, AI Ultra subscribers only. |
| Google | Gemini 3.1 Pro Preview (`gemini-3.1-pro-preview`) | 2026-02-19 | preview | https://blog.google/innovation-and-ai/models-and-research/gemini-models/gemini-3-1-pro/ | Supported. Not deprecated per Google. `gemini-pro-latest` points here. |
| Google | Gemini 3 Flash Preview (`gemini-3-flash-preview`) | 2025-12-17 | preview | https://ai.google.dev/gemini-api/docs/changelog | Not supported. |
| Google | Gemini 3 Pro Preview (`gemini-3-pro-preview`) | 2025-11-18 | no (shut down 2026-03-09; routed to 3.1 Pro Preview, now 404) | https://ai.google.dev/gemini-api/docs/changelog | Supported; responses archived. Four runs from 2026-03-21 on (rehearsals 0.5, fermi 0.1/0.2/0.5) were answered by 3.1 Pro Preview; on 2026-12-10 they were moved to its directory with an `amended` note. |
| Google | Gemini 2.5 Flash-Lite (`gemini-2.5-flash-lite`) | 2025-07-22 | yes via OpenRouter (Google AI Studio); our key gets 404 "no longer available to new users" | https://cloud.google.com/blog/products/ai-machine-learning/gemini-2-5-flash-lite-flash-pro-ga-vertex-ai | Stable version release. Not supported. Not deprecated per Google, but closed to projects that never used it. |
| Google | Gemini 2.5 Pro (`gemini-2.5-pro`) | 2025-06-17 | no (routes to 3.8 Flash since 2026-12-01) | https://cloud.google.com/blog/products/ai-machine-learning/gemini-2-5-flash-lite-flash-pro-ga-vertex-ai | Supported; responses archived. No snapshot name available. |
| Google | Gemini 2.5 Flash (`gemini-2.5-flash`) | 2025-06-17 | no (routes to 3.5 Flash-Lite since 2026-12-01; 404 for us as a new user) | https://cloud.google.com/blog/products/ai-machine-learning/gemini-2-5-flash-lite-flash-pro-ga-vertex-ai | GA release. Not supported. |
| Google | Gemini 2.0 Flash Lite (`gemini-2.0-flash-lite-001`) | 2025-02-25 | no (shut down 2026-06-01; 404) | https://cloud.google.com/vertex-ai/generative-ai/docs/models/gemini/2-0-flash-lite | Supported; responses archived. |
| Google | Gemini 2.0 Pro (`gemini-2.0-pro`) | 2025-02-05 | no | https://blog.google/innovation-and-ai/models-and-research/google-deepmind/gemini-model-updates-february-2025/ | Experimental release. Not supported. |
| Google | Gemini 2.0 Flash (`gemini-2.0-flash`) | 2025-02-05 | no (shut down 2026-06-01) | https://blog.google/innovation-and-ai/models-and-research/google-deepmind/gemini-model-updates-february-2025/ | GA release. Not supported. |
| Google | Gemini 2.0 Flash Experimental | 2024-12-11 | no (deprecated) | https://blog.google/technology/google-deepmind/google-gemini-ai-update-december-2024/ | Experimental preview. Superseded by GA. |
| Google | Gemini 1.5 Pro v2 (`gemini-1.5-pro-002`) | 2024-09-24 | no | https://developers.googleblog.com/en/updated-production-ready-gemini-models-reduced-15-pro-pricing-increased-rate-limits-and-more/ | Updated production model. Not supported. |
| Google | Gemini 1.5 Flash v2 (`gemini-1.5-flash-002`) | 2024-09-24 | no | https://developers.googleblog.com/en/updated-production-ready-gemini-models-reduced-15-pro-pricing-increased-rate-limits-and-more/ | Updated production model. Not supported. |
| Google | Gemini 1.5 Pro (`gemini-1.5-pro-001`) | 2024-05-24 | no (deprecated) | https://ai.google.dev/gemini-api/docs/changelog#09-29-2025 | Deprecation announced 2025-09-29. |
| Google | Gemini 1.5 Flash (`gemini-1.5-flash-001`) | 2024-05-24 | no (deprecated) | https://developers.googleblog.com/en/gemini-15-pro-and-15-flash-now-available/ | GA release. Superseded by v2. |
| Google | Gemini 1.0 Pro (`gemini-1.0-pro`) | 2023-12-06 | no (deprecated) | https://blog.google/technology/ai/google-gemini-ai/ | Original Gemini launch. |
| xAI | Grok 4.7 (`grok-4.7`) | 2026-09-21 | yes | https://x.ai/news/grok-4-7 | Not supported. Reasoning effort `low`/`medium`/`high` (default)/`xhigh`; "no text output limit"; 500k context. In the API list from 2026-09-02. |
| xAI | Grok 4.6 (`grok-4.6`) | 2026-08-12 | yes | https://x.ai/news/grok-4-6 | Not supported. Same effort levels as 4.7. |
| xAI | Grok 4.5 (`grok-4.5`) | 2026-07-16 | yes | https://x.ai/news/grok-4-5 | Not supported. In the API list from 2026-06-29. |
| xAI | Grok 4.3 (`grok-4.3`) | 2026-04-30 | yes | https://www.artificialanalysis.ai/articles/xai-launches-grok-4-3-with-improved-agentic-performance-and-lower-pricing | Not supported. App beta 2026-04-17. Retired Grok ids redirect here. Effort `none`–`xhigh`, default `low`. |
| xAI | Grok 4.20 (`grok-4.20-0309-reasoning`, `grok-4.20-0309-non-reasoning`) | 2026-02-17 | yes | https://x.com/elonmusk/status/2023829664318583105 | Not supported. Beta 2026-02-17; dated 0309 snapshots live in the API 2026-03-09. Multi-agent variant (`grok-4.20-multi-agent-0309`) isn't allowed on Chat Completions. |
| xAI | Grok 4.1 (`grok-4-1-fast-reasoning`) | 2025-11-17 | no (retired 2026-05-15; redirects to grok-4.3) | https://x.ai/news/grok-4-1/ | Supported; responses archived (last 2026-04-25, before the redirect). |
| xAI | Grok 4 Fast (`grok-4-fast`) | 2025-09-19 | no (retired 2026-05-15) | https://docs.x.ai/docs/release-notes | Efficiency-focused variant. Not supported. |
| xAI | Grok 2.5 | 2025-08 | no | https://en.wikipedia.org/wiki/Grok_(chatbot) | Source-available release. Not supported. |
| xAI | Grok 4 (`grok-4-0709`) | 2025-07-09 | no (retired 2026-05-15) | https://x.ai/news/grok-4 | Flagship release with tool use. Not supported. |
| xAI | Grok 4 Code (`grok-4-code`) | 2025-07-09 | no | https://x.ai/news/grok-4 | Code-focused variant. Not supported. The API coding model was `grok-code-fast-1`, retired 2026-05-15. |
| xAI | Grok 3 (`grok-3`) | 2025-02-19 | no (retired 2026-05-15; redirects to grok-4.3) | https://x.ai/blog/grok-3 | Supported; responses archived (last 2026-04-25, before the redirect). |
| xAI | Grok 2 Vision (`grok-2-vision-1212`) | 2024-12-12 | no (404) | https://docs.x.ai/docs/release-notes | Supported; responses archived. |
| xAI | Grok 2 (`grok-2`) | 2024-08 | no (deprecated) | https://console.x.ai | Deprecated in xAI console (user-verified). |
| xAI | Grok 2 mini (`grok-2-mini`) | 2024-08 | no (deprecated) | https://console.x.ai | Deprecated in xAI console (user-verified). |
| xAI | Grok 1.5 Vision | 2024-04-12 | no (deprecated) | https://console.x.ai | Deprecated in xAI console (user-verified). |
| xAI | Grok 1.5 | 2024-03-29 | no (deprecated) | https://console.x.ai | Deprecated in xAI console (user-verified). |
| xAI | Grok 1 | 2023-11-04 | no (deprecated) | https://console.x.ai | Deprecated in xAI console (user-verified). |
| DeepSeek | DeepSeek V4.1 Flash 1017 | 2026-10-17 | yes (DeepSeek API `deepseek-flash`, unverified; OpenRouter, many hosts incl. DeepSeek; Fireworks `deepseek-v4p1-flash-1017`) | https://api-docs.deepseek.com/updates | Not supported. Top model by OpenRouter tokens in Nov 2026. |
| DeepSeek | DeepSeek V4.1 Flash | 2026-09-10 | yes (OpenRouter, many hosts; Fireworks `deepseek-v4p1-flash`) | https://api-docs.deepseek.com/updates | Not supported. On DeepSeek's API, `deepseek-flash` now means the 1017 update. |
| DeepSeek | DeepSeek V4 Flash Vision Exp | 2026-08-21 | DeepSeek API no (retired 2026-09-10); yes via OpenRouter (DeepInfra) | https://api-docs.deepseek.com/updates | Experimental. |
| DeepSeek | DeepSeek V4 Pro GA (`deepseek-v4-pro`) | 2026-08-13 | yes (DeepSeek API, unverified; OpenRouter `deepseek-v4-pro-0813`, many hosts incl. DeepSeek) | https://api-docs.deepseek.com/updates | Not supported. Replaced the April preview under the same id; thinking effort `low`/`high`/`max`. DeepSeek reversed a plan to retire it on 2026-09-14. |
| DeepSeek | DeepSeek V4 Flash GA | 2026-07-31 | DeepSeek API no (retired 2026-09-10); yes via OpenRouter (`deepseek-v4-flash-0731`, many hosts) | https://api-docs.deepseek.com/updates | |
| DeepSeek | DeepSeek V4 Pro | 2026-04-24 | DeepSeek API no (replaced in place by GA); yes via OpenRouter (third-party hosts); Fireworks 404 | https://api-docs.deepseek.com/news/news260424 | |
| DeepSeek | DeepSeek V4 Flash | 2026-04-24 | DeepSeek API no (retired 2026-09-10); yes via OpenRouter (many hosts); Fireworks 404 | https://api-docs.deepseek.com/news/news260424 | |
| DeepSeek | DeepSeek V3.2 (`deepseek-v3p2`) | 2025-12-01 | yes via OpenRouter (Baidu, DeepInfra, Featherless, SiliconFlow); Fireworks 404 | https://api-docs.deepseek.com/news/news251201 | Open-source release announcement. **Supported via OpenRouter** (pinned `baidu/fp8`, from 2026-12-10). Earlier responses archived from Fireworks. |
| DeepSeek | DeepSeek V3.2-Speciale | 2025-12-01 | no | https://api-docs.deepseek.com/news/news251201 | Advanced reasoning variant. Not supported. |
| DeepSeek | DeepSeek V3.2-Exp | 2025-09-29 | OpenRouter: provisional host only (SiliconFlow; excluded by default account settings) | https://api-docs.deepseek.com/news/news250929 | Experimental. Superseded by V3.2. |
| DeepSeek | DeepSeek V3.1 (`deepseek-v3p1`) | 2025-08-21 | OpenRouter: DeepInfra FP4 or SiliconFlow FP8 (provisional); Fireworks 404 | https://huggingface.co/deepseek-ai/DeepSeek-V3.1 | Hybrid V3+R1 model. Supported; responses archived (Fireworks). Not moved: only a 4-bit host is open to us. |
| DeepSeek | DeepSeek R1-0528 (`deepseek-reasoner`) | 2025-05-28 | yes via OpenRouter (DeepInfra, Featherless, SiliconFlow, StreamLake) | https://api-docs.deepseek.com/updates/ | Updated R1 with function calling. Not supported. |
| DeepSeek | DeepSeek V3-0324 (`deepseek-v3-0324`) | 2025-03-24 | yes via OpenRouter (Featherless, SiliconFlow); Fireworks 404 | https://api-docs.deepseek.com/updates/ | MIT License release. Not supported. |
| DeepSeek | DeepSeek R1 | 2025-01-20 | no (deprecated) | https://fireworks.ai/models | Deprecated in Fireworks serverless (user-verified). |
| DeepSeek | DeepSeek V3 | 2024-12-26 | yes via OpenRouter (`deepseek/deepseek-chat`: DeepInfra, StreamLake) | https://en.wikipedia.org/wiki/DeepSeek | 671B MoE model. |
| DeepSeek | DeepSeek V2.5 | 2024-09 | no (deprecated) | https://fireworks.ai/models | Deprecated in Fireworks serverless (user-verified). |
| DeepSeek | DeepSeek Coder V2 | 2024-07 | no (deprecated) | https://fireworks.ai/models | Deprecated in Fireworks serverless (user-verified). |
| DeepSeek | DeepSeek V2 | 2024-05 | no (deprecated) | https://fireworks.ai/models | Deprecated in Fireworks serverless (user-verified). |
| DeepSeek | DeepSeek LLM | 2023-12 | no (deprecated) | https://fireworks.ai/models | Deprecated in Fireworks serverless (user-verified). |
| DeepSeek | DeepSeek Coder | 2023-11 | no (deprecated) | https://fireworks.ai/models | Deprecated in Fireworks serverless (user-verified). |
| Moonshot AI | Kimi K3.1 Pro (`kimi-k3.1-pro`) | 2026-10-23 | yes (Moonshot API; OpenRouter incl. Moonshot AI; Fireworks `kimi-k3p1-pro`) | https://openrouter.ai/moonshotai/kimi-k3.1-pro | Supported 2026-12-11 via OpenRouter, pinned to Moonshot's endpoint. Post-trained K3. Date is the OpenRouter listing. |
| Moonshot AI | Kimi K3 (`kimi-k3`) | 2026-07-16 | yes (Moonshot API; OpenRouter incl. Moonshot AI; Fireworks `kimi-k3`) | https://github.com/MoonshotAI/Kimi-K3 | Supported 2026-12-11 via OpenRouter (Moonshot's endpoint). Hosted 2026-07-16; open weights (2.8T MoE, MXFP4 QAT, custom license) 2026-07-27. |
| Moonshot AI | Kimi K2.7 Code (`kimi-k2.7-code`) | 2026-06-12 | yes until end of Dec 2026 on Moonshot (closed to new users 2026-10-31); OpenRouter incl. Moonshot AI | https://platform.kimi.ai/docs/platform-changelog.md | Supported 2026-12-11 via OpenRouter (Moonshot's endpoint). Moonshot retires all K2-series models "by the end of December 2026"; `shutdown_date` 2026-12-31. OpenRouter listing 2026-06-12. Not in the README chart. |
| Moonshot AI | Kimi K2.6 (`kimi-k2.6`) | 2026-04-20 | yes until end of Dec 2026 on Moonshot (closed to new users 2026-10-31); OpenRouter incl. Moonshot AI; Tinker; Fireworks 404 | https://huggingface.co/moonshotai/Kimi-K2.6 | Supported 2026-12-11 via OpenRouter (Moonshot's endpoint). Retiring with the K2 series; `shutdown_date` 2026-12-31. Open weights (INT4) stay on other hosts. |
| Moonshot AI | Kimi K2.5 (`kimi-k2p5`) | 2026-01-27 | OpenRouter: Amazon Bedrock (answers without reasoning) or SiliconFlow INT4 (provisional); Fireworks 404 | https://techcrunch.com/2026/01/27/chinas-moonshot-releases-a-new-open-source-model-kimi-k2-5-and-a-coding-agent/ | Open-source K2.5 release. Supported; responses archived (Fireworks, with reasoning). Not moved: no non-provisional host keeps reasoning on. |
| Moonshot AI | Kimi K2 Thinking (`kimi-k2-thinking`) | 2025-11-06 | no (Moonshot retired it May 2026, Tinker 2026-06-12; not on OpenRouter; Fireworks 404) | https://platform.moonshot.ai/blog/posts/changelog | K2 Think release on Kimi Open Platform. Not supported. |
| Moonshot AI | Kimi K2 (`kimi-k2-instruct-0905`) | 2025-09-05 | no (Fireworks 404; not on OpenRouter) | https://huggingface.co/moonshotai/Kimi-K2-Instruct-0905 | K2 Instruct release on HuggingFace. Supported; responses archived. |
| Moonshot AI | Kimi K2 (`kimi-k2-0711-preview`) | 2025-07-11 | preview | https://platform.moonshot.ai/blog/posts/changelog | K2 preview release on Kimi Open Platform. Not supported. |
| Moonshot AI | Kimi K1.5 | 2025-01-20 | no (deprecated) | https://fireworks.ai/models | Deprecated in Fireworks serverless (user-verified). |
| Moonshot AI | Kimi (chatbot) | 2023-10 | no (deprecated) | https://fireworks.ai/models | Deprecated in Fireworks serverless (user-verified). |
| Meta | Muse Ember 1.1 | 2026-12-08 | unverified (OpenRouter lists only a `:free` variant) | https://openrouter.ai/meta/muse-ember-1.1 | Not supported. Date is the OpenRouter listing. |
| Meta | Muse Ember | 2026-11-09 | yes via OpenRouter (Google) | https://research.meta.ai/blog/muse-ember | Not supported. Smallest Muse model; $0.10 / $0.50. |
| Meta (open weights) | Muse Spark Open | 2026-10-15 | yes (OpenRouter; Fireworks `muse-spark-open`) | https://huggingface.co/blog/apiextensions/what-is-muse-spark-open | Not supported. 816B MoE (42B active), proprietary license. |
| Meta | Muse Wonder | 2026-10-12 | yes via OpenRouter (Google) | https://openrouter.ai/meta/muse-wonder | Not supported. Meta's top tier. Date is the OpenRouter listing. |
| Meta | Muse Spark 1.3 | 2026-09-02 | yes via OpenRouter (Meta) | https://cryptobriefing.com/meta-muse-models-google-cloud/ | Not supported. Updates 1.1 (2026-07-16) and 1.2 (2026-08-05) per OpenRouter listings. |
| Meta (open weights) | Muse Glimmer 30B | 2026-08-10 | yes via OpenRouter (DeepInfra) | https://www.cnbc.com/2026/08/10/meta-muse-glimmer-open-weight-ai.html | Not supported. Dense, distilled from Muse Spark. |
| Meta | Muse Spark | 2026-04-08 | superseded by 1.1–1.3 (OpenRouter lists 1.1 onward) | https://techcrunch.com/2026/04/08/meta-debuts-the-muse-spark-model-in-a-ground-up-overhaul-of-its-ai/ | First Meta Superintelligence Labs model; private API preview at launch (https://ai.meta.com/blog/introducing-muse-spark-msl/). |
| Meta (open weights) | Llama 4 Scout | 2025-04-05 | yes via OpenRouter (DeepInfra) | https://fireworks.ai/models | Not supported. |
| Meta (open weights) | Llama 4 Maverick | 2025-04-05 | yes via OpenRouter (Parasail) | https://fireworks.ai/models | Not supported. |
| Meta (open weights) | Llama 3.3 70B (`llama-v3p3-70b-instruct`) | 2024-12-06 | yes via OpenRouter (Groq, Bedrock, DeepInfra, ...); Fireworks 404 | https://techcommunity.microsoft.com/blog/machinelearningblog/microsoft-azure-ai-foundry-welcomes-meta-llama-3-3-70b-model/4355199 | **Supported via OpenRouter** (pinned `coreweave/fp16`, from 2026-12-10). Earlier responses archived from Fireworks. |
| Meta (open weights) | Llama 3.2 | 2024-09-25 | yes via OpenRouter (3B; Parasail, rate-limited at check) | https://fireworks.ai/models | Not supported. |
| Meta (open weights) | Llama 3.1 | 2024-07-23 | yes via OpenRouter (70B Bedrock; 8B Groq, Bedrock, ...) | https://fireworks.ai/models | Not supported. |
| Meta (open weights) | Llama 3 | 2024-04-18 | no (deprecated) | https://fireworks.ai/models | Deprecated in Fireworks serverless (user-verified). |
| Meta (open weights) | Llama 2 | 2023-07-18 | no (deprecated) | https://fireworks.ai/models | Deprecated in Fireworks serverless (user-verified). |
| Meta (open weights) | Llama 1 (LLaMA) | 2023-02-27 | no (deprecated) | https://fireworks.ai/models | Deprecated in Fireworks serverless (user-verified). |
| Mistral | Mistral Large 4 (`mistral-large-4-0`) | 2026-10-05 | yes (Mistral API, unverified; OpenRouter served by Mistral) | https://docs.mistral.ai/models/mistral-large-4-0 | Not supported. Open weights (1T MoE, 49B active), Mistral Ecosystem Open-Weight license; weights published 2026-10-29. |
| Mistral | Mistral Medium 3.5 (`mistral-medium-3-5`) | 2026-04-28 | yes (deprecated; retires 2027-04-30; OpenRouter served by Mistral) | https://docs.mistral.ai/models/mistral-medium-3-5-26-04 | Not supported. Configurable reasoning effort. |
| Mistral (open weights) | Mistral Small 4 (`mistral-small-2603`) | 2026-03-16 | yes (OpenRouter served by Mistral) | https://docs.mistral.ai/models/mistral-small-4-0-26-03 | Not supported. Apache 2.0; merges Magistral, Pixtral, and Devstral. |
| Mistral (open weights) | Mistral Large 3 (`mistral-large-2512`) | 2025-12-02 | yes (deprecated; retires 2027-04-30; OpenRouter served by Mistral) | https://docs.mistral.ai/models/mistral-large-3-25-12 | Not supported. Apache 2.0. |
| Mistral (open weights) | Mistral Small 3.1 | 2025-03-17 | Mistral no (retired 2025-11-30); yes via OpenRouter (Cloudflare) | https://mistral.ai/news/mistral-small-3-1 | Not supported. |
| Mistral (open weights) | Mistral Small 3 | 2025-01-30 | Mistral no (retired 2025-11-30); OpenRouter lists one host (rate-limited at check) | https://mistral.ai/en/news/mistral-small-3 | Not supported. |
| Mistral (open weights) | Mistral Large 2 | 2024-07-24 | no (retired 2025-03-30) | https://mistral.ai/en/news/mistral-large-2407 | Research license release. Not supported. |
| Mistral (open weights) | Mixtral 8x22B | 2024-04-17 | no (retired 2025-03-30) | https://mistral.ai/news/mixtral-8x22b | Announcement. |
| Mistral (open weights) | Mixtral 8x7B | 2023-12-11 | no (retired 2025-03-30) | https://legal.mistral.ai/ai-governance/models/mixtral-8-7b | Model lifecycle table. |
| Mistral (open weights) | Mistral 7B | 2023-09-27 | no (retired 2025-03-30) | https://legal.mistral.ai/ai-governance/models/mistral-7-b | Model lifecycle table. |
| Qwen (open weights) | Qwen4-35B-A3B | 2026-12-04 | yes via OpenRouter (PrimeIntellect) | https://docs.qwencloud.com/changelog/models | Not supported. First open Qwen 4 model. |
| Qwen | Qwen4-Max (`qwen4-max`) | 2026-11-16 | yes (OpenRouter served by Alibaba; Fireworks `qwen4-max`) | https://siliconangle.com/2026/11/16/alibaba-launches-qwen4-max-with-training-attention-optimizations/ | Not supported. Closed weights; preview from 2026-11-11 (retired 2026-11-25, routes to `qwen4-max`). |
| Qwen (open weights) | Qwen3.8-2.4T-A95B | 2026-08-12 | yes (OpenRouter; Fireworks `qwen3p8-2p4t-a95b`) | https://docs.qwencloud.com/changelog/models | Not supported. Open-weights version of Qwen3.8-Max. Fireworks reports it as "Qwen 3.8 Max". |
| Qwen | Qwen3.8-Max (`qwen3.8-max`) | 2026-08-03 | yes (OpenRouter `qwen3.8-max-0902` via Alibaba; Fireworks `qwen3p8-max`) | https://docs.qwencloud.com/changelog/models | Not supported. Snapshot `qwen3.8-max-0902` 2026-09-02. |
| Qwen | Qwen3.7-Max (`qwen3.7-max-2026-05-20`) | 2026-05-20 | yes via OpenRouter (Alibaba) | https://docs.qwencloud.com/changelog/models | Not supported. Text-only, thinking on by default. |
| Qwen | Qwen3.6 (`qwen3.6-plus`; open `qwen3.6-35b-a3b`) | 2026-04-02 | yes via OpenRouter (Alibaba) | https://docs.qwencloud.com/changelog/models | Not supported. Plus 2026-04-02; open 35B-A3B 2026-04-16; Max-Preview 2026-04-20. |
| Qwen (open weights) | Qwen3.5 (397B-A17B and smaller) | 2026-02-16 | yes via OpenRouter (DeepInfra) | https://github.com/QwenLM/Qwen3.5 | Not supported. |
| Qwen (open weights) | Qwen3-VL 235B Thinking (`qwen3-vl-235b-thinking`) | 2025-09-21 | no (Fireworks 404; OpenRouter has only the Instruct variant) | https://huggingface.co/Qwen/Qwen3-VL-235B-A22B-Thinking/tree/main | Supported; responses archived. Commit history shows Sep 21 release. |
| Qwen (open weights) | Qwen3 | 2025-04-29 | original April checkpoint not served; the 2507 update is (OpenRouter `qwen3-235b-a22b-2507`) | https://www.alibabagroup.com/document-1853940226976645120 | Not supported. |
| Qwen (open weights) | Qwen2.5-VL 32B (`qwen2p5-vl-32b`) | 2025-01-26 | no (Fireworks 404; OpenRouter has only 72B) | https://qwenlm.github.io/blog/qwen2.5-vl/ | Supported; responses archived. |
| Qwen (open weights) | Qwen2.5-VL | 2025-01-26 | yes via OpenRouter (72B; Parasail, rate-limited at check) | https://qwenlm.github.io/blog/qwen2.5-vl/ | Not supported. |
| Qwen (open weights) | Qwen2.5-Coder | 2024-10-21 | yes via OpenRouter (32B; Cloudflare) | https://fireworks.ai/models | Not supported. |
| Qwen (open weights) | Qwen2.5 | 2024-09-19 | yes via OpenRouter (72B; DeepInfra) | https://fireworks.ai/models | Not supported. |
| Qwen (open weights) | Qwen2 | 2024-06-07 | no (deprecated) | https://fireworks.ai/models | Deprecated in Fireworks serverless (user-verified). |
| Qwen (open weights) | Qwen1.5 | 2024-02-04 | no (deprecated) | https://fireworks.ai/models | Deprecated in Fireworks serverless (user-verified). |
| Qwen (open weights) | Qwen-1.8B | 2023-11-30 | no (deprecated) | https://fireworks.ai/models | Deprecated in Fireworks serverless (user-verified). |
| Qwen (open weights) | Qwen-72B | 2023-11-30 | no (deprecated) | https://fireworks.ai/models | Deprecated in Fireworks serverless (user-verified). |
| Qwen (open weights) | Qwen-14B | 2023-09-25 | no (deprecated) | https://fireworks.ai/models | Deprecated in Fireworks serverless (user-verified). |
| Qwen (open weights) | Qwen-7B | 2023-08-03 | no (deprecated) | https://fireworks.ai/models | Deprecated in Fireworks serverless (user-verified). |
| Thinking Machines (open weights) | Inkling 2 Mini Base (`inkling-2-mini-base`) | 2026-12-11 | yes (Tinker; Hugging Face weights; not on OpenRouter) | https://thinkingmachines.ai/news/inkling-2-mini-base/ | Supported 2026-12-11 via Tinker. The pretrained checkpoint Inkling 2 Mini was post-trained from; shown the Inkling 2 chat template (`docs/providers/tinker.md`). Not in the README chart. |
| Thinking Machines (open weights) | Inkling 2 Mini (`inkling-2-mini`) | 2026-11-20 | yes (Tinker; OpenRouter; Fireworks `inkling-2-mini`) | https://thinkingmachines.ai/news/inkling-2-mini/ | Supported 2026-12-11 via OpenRouter (DeepInfra, native NVFP4); on Tinker from 2026-12-12 (DeepInfra truncated at 65,536 tokens). Apache 2.0; 26.4B total / 3.4B active, "small enough to run on your laptop". |
| Thinking Machines | Inkling 2 Small (`inkling-2-small`) | 2026-11-05 | yes (Tinker; OpenRouter; Fireworks `inkling-2-small`) | https://thinkingmachines.ai/news/ | Supported 2026-12-11 via OpenRouter (DeepInfra, native NVFP4); on Tinker from 2026-12-12. Launched on Tinker first; weights reported 2026-11-12. |
| Thinking Machines (open weights) | Inkling-Small (`inkling-small`) | 2026-07-30 | yes (Tinker; OpenRouter: DeepInfra) | https://thinkingmachines.ai/news/ | Supported 2026-12-11 via OpenRouter (DeepInfra, NVFP4 checkpoint). |
| Thinking Machines (open weights) | Inkling (`inkling`) | 2026-07-15 | yes via OpenRouter (Modal); leaves Tinker 2026-12-14; Fireworks lists it but 404s | https://thinkingmachines.ai/news/introducing-inkling/ | Supported 2026-12-11 via OpenRouter (Modal, NVFP4 checkpoint). First Thinking Machines model; 975B MoE (41B active), Apache 2.0, controllable reasoning effort. |
| Z.ai (Zhipu) | GLM-5.4 | 2026-12-02 | yes via OpenRouter | https://openrouter.ai/z-ai/glm-5.4 | Not supported. Native vision. Date is the OpenRouter listing; not yet on Z.ai's release page. |
| Z.ai (Zhipu) (open weights) | GLM-5.3-Flash | 2026-08-26 | yes (OpenRouter; Fireworks `glm-5p3-flash`) | https://docs.z.ai/release-notes/new-released | Not supported. 320B total / 18B active. |
| Z.ai (Zhipu) (open weights) | GLM-5.3 | 2026-08-18 | yes (OpenRouter; Fireworks `glm-5p3`) | https://docs.z.ai/release-notes/new-released | Not supported. |
| Z.ai (Zhipu) (open weights) | GLM-5.2 | 2026-06-16 | yes via OpenRouter | https://docs.z.ai/release-notes/new-released | Not supported. |
| Z.ai (Zhipu) (open weights) | GLM-5.1 | 2026-04-07 | yes via OpenRouter | https://docs.z.ai/release-notes/new-released | Not supported. |
| Z.ai (Zhipu) (open weights) | GLM-5 | 2026-02-12 | yes via OpenRouter | https://docs.z.ai/release-notes/new-released | Not supported. |
| Z.ai (Zhipu) (open weights) | GLM-4.7 | 2025-12-22 | yes via OpenRouter | https://docs.z.ai/release-notes/new-released | Not supported. |
| Z.ai (Zhipu) (open weights) | GLM-4.6 | 2025-09-30 | yes via OpenRouter | https://docs.z.ai/release-notes/new-released | Not supported. Fireworks `glm-4p6` 404. |
| Z.ai (Zhipu) (open weights) | GLM-4.5 | 2025-07-28 | yes via OpenRouter | https://z.ai/blog/glm-4.5 | Not supported. |
| MiniMax (open weights) | MiniMax M4 | 2026-12-03 | OpenRouter: provisional hosts only (excluded by default account settings) | https://platform.minimax.io/docs/release-notes/models | Not supported. Open-weight flagship (2.74T total / 66B active per OpenRouter). |
| MiniMax (open weights) | MiniMax M3.1 Flash | 2026-10-19 | yes (OpenRouter; Fireworks `minimax-m3p1-flash`) | https://www.minimax.io/blog/minimax-m31f | Not supported. |
| MiniMax (open weights) | MiniMax M3 | 2026-06-01 | yes (OpenRouter; Fireworks `minimax-m3`) | https://www.minimax.io/blog/minimax-m3 | Not supported. 428B MoE, 1M context; weights published after launch. |
| MiniMax (open weights) | MiniMax M2.7 | 2026-03-18 | yes via OpenRouter | https://platform.minimax.io/docs/release-notes/models | Not supported. |
| MiniMax (open weights) | MiniMax M2.5 | 2026-02 | yes via OpenRouter | https://platform.minimax.io/docs/release-notes/models | Not supported. |
| MiniMax (open weights) | MiniMax M2.1 | 2025-12-22 | unverified (not on OpenRouter) | https://www.minimax.io/news/minimax-m21 | Not supported. |
| MiniMax (open weights) | MiniMax M2 | 2025-10-27 | unverified (not on OpenRouter) | https://www.minimax.io/news/minimax-m2 | Not supported. |
| Tencent (open weights) | Hy4 Flash | 2026-11-16 | yes (OpenRouter; Fireworks `hy4-flash`) | https://openrouter.ai/tencent/hy4-flash | Not supported. Second-most tokens on OpenRouter in Nov 2026. Date is the OpenRouter listing. |
| Tencent | Hy4 | 2026-11-04 | yes via OpenRouter | https://www.tencent.com/tencent-releases-and-open-sources-ten | Not supported. Weights and system card announced to follow. |
| Tencent (open weights) | Hy4 Preview | 2026-08-28 | unverified (not on OpenRouter) | https://huggingface.co/tencent/Hy4-Preview | Not supported. 770B MoE (49B active), Apache 2.0. |
| Tencent (open weights) | Hy3 | 2026-07-06 | yes via OpenRouter (Tencent) | https://ai-tldr.dev/releases/tencent-hunyuan-hy3/ | Not supported. 295B MoE (21B active), Apache 2.0; preview in April. |
| NVIDIA (open weights) | Nemotron 3.5 Super VL | 2026-10-15 | yes via OpenRouter | https://openrouter.ai/nvidia/nemotron-3.5-super-vl | Not supported. 120B MoE (12B active). Date is the OpenRouter listing. |
| NVIDIA (open weights) | Nemotron 3.5 Lightning | 2026-08-11 | yes (OpenRouter; Fireworks `nemotron-lightning-3p5-30b-a3b`) | https://openrouter.ai/nvidia/nemotron-3.5-lightning | Not supported. 30B MoE (3B active). Date is the OpenRouter listing (Fireworks 2026-08-07). |
| NVIDIA (open weights) | Nemotron 3 Ultra (550B-A55B) | 2026-06-04 | yes via OpenRouter (DeepInfra); Fireworks 503 overloaded at check | https://build.nvidia.com/nvidia/nemotron-3-ultra-550b-a55b/modelcard | Not supported. OpenMDW license. |
| NVIDIA (open weights) | Nemotron 3 Nano | 2025-12 | yes via OpenRouter (`nemotron-3-nano-30b-a3b`) | https://nvidianews.nvidia.com/news/nvidia-debuts-nemotron-3-family-of-open-models | Not supported. Nemotron 3 family announcement. |
| Xiaomi (open weights) | MiMo-V2.6 Pro | 2026-09-21 | yes via OpenRouter | https://epoch.ai/models/mimo-v2-6-pro | Not supported. MIT license; >1T parameters. |
| Xiaomi (open weights) | MiMo-V2.6 Flash | 2026-09-21 | yes via OpenRouter | https://technode.com/2026/09/22/xiaomi-open-sources-mimo-v2-6-models-after-scaling-reinforcement-learning/ | Not supported. |
