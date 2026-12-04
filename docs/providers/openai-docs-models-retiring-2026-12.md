# OpenAI model pages: retiring batch (fetched 2026-12-04)

Fetched verbatim with `curl -sL https://developers.openai.com/api/docs/models/<id>.md`. All four shut down 2026-12-11 (per GET /v1/models/{id} shutdown_date and the deprecations page).

---

# o3-pro

> For the complete documentation index, see [llms.txt](/llms.txt). Markdown versions of documentation pages are available by appending `.md` to the page URL.

> Version of o3 with more compute for better responses

Model ID: `o3-pro`

Status: Deprecated

The o-series of models are trained with reinforcement learning to think 
before they answer and perform complex reasoning. The o3-pro model uses more 
compute to think harder and provide consistently better answers.

o3-pro is available in the [Responses API only](/api/docs/api-reference/responses)
to enable support for multi-turn model interactions before responding to API 
requests, and other advanced API features in the future. Since o3-pro is designed 
to tackle tough problems, some requests may take several minutes to finish. 
To avoid timeouts, try using [background mode](/api/docs/guides/background).

## Model details

- Default snapshot: `o3-pro-2025-06-10`
- Input modalities: text, image
- Output modalities: text
- 200,000 context window
- 100,000 max output tokens
- Jun 01, 2024 knowledge cutoff
- Reasoning token support

## Pricing

Pricing is based on the number of tokens used, or other metrics based on the model type. For tool-specific models, like search and computer use, there’s a fee per tool call. See details in the [pricing page](/api/docs/pricing).

### Text tokens

| Metric | Price | Unit |
| --- | ---: | --- |
| Input | $20 | 1M tokens |
| Output | $80 | 1M tokens |

## Endpoints

| Endpoint | Route | Support |
| --- | --- | --- |
| Live | `v1/live/sessions` | Not supported |
| Chat Completions | `v1/chat/completions` | Not supported |
| Responses | `v1/responses` | Supported |
| Realtime | `v1/realtime` | Not supported |
| Realtime translation | `v1/realtime/translations` | Not supported |
| Realtime transcription | `v1/realtime/transcription_sessions` | Not supported |
| Assistants | `v1/assistants` | Not supported |
| Batch | `v1/batch` | Supported |
| Fine-tuning | `v1/fine-tuning` | Not supported |
| Embeddings | `v1/embeddings` | Not supported |
| Image generation | `v1/images/generations` | Not supported |
| Videos | `v1/videos` | Not supported |
| Image edit | `v1/images/edits` | Not supported |
| Speech generation | `v1/audio/speech` | Not supported |
| Transcription | `v1/audio/transcriptions` | Not supported |
| Translation | `v1/audio/translations` | Not supported |
| Moderation | `v1/moderations` | Not supported |
| Completions (legacy) | `v1/completions` | Not supported |

## Supported features

- structured_outputs
- function_calling
- image_input

## Supported tools

Tools supported by this model when using the Responses API.

- function_calling
- file_search
- image_generation
- mcp
- web_search

## Quick comparison

| Model | Input | Cached input | Output |
| --- | ---: | ---: | ---: |
| o3-pro | $20 | - | $80 |
| o3 | $2 | $0.5 | $8 |
| o3-mini | $1.1 | $0.55 | $4.4 |

## Snapshots

Snapshots let you lock in a specific version of the model so that performance and behavior remain consistent. Below is a list of all available snapshots and aliases for o3-pro.

- `o3-pro-2025-06-10` — Deprecated

## Rate limits

Rate limits ensure fair and reliable access to the API by placing specific caps on requests, tokens, audio duration, or other usage within a given time period. Your usage tier determines how high these limits are set and automatically increases as you send more requests and spend more on the API.

### default

| Tier | RPM | TPM | Batch queue limit |
| --- | ---: | ---: | ---: |
| Build | 5,000 | 450,000 | 1,350,000 |
| Launch | 10,000 | 2,000,000 | 200,000,000 |
| Grow | 10,000 | 30,000,000 | 5,000,000,000 |

---

# GPT-5 pro

> For the complete documentation index, see [llms.txt](/llms.txt). Markdown versions of documentation pages are available by appending `.md` to the page URL.

> Version of GPT-5 that produces smarter and more precise responses

Model ID: `gpt-5-pro`

Status: Deprecated

GPT-5 pro uses more compute to think harder and provide consistently better answers.

 GPT-5 pro is available in the [Responses API only](/api/docs/api-reference/responses)
 to enable support for multi-turn model interactions before responding to API
 requests, and other advanced API features in the future. Since GPT-5 pro is designed
 to tackle tough problems, some requests may take several minutes to finish.
 To avoid timeouts, try using [background mode](/api/docs/guides/background). 
 As our most advanced reasoning model, GPT-5 pro defaults to (and only supports) `reasoning.effort: high`.
 GPT-5 pro does not support code interpreter.

## Model details

- Default snapshot: `gpt-5-pro-2025-10-06`
- Input modalities: text, image
- Output modalities: text
- 400,000 context window
- 272,000 max output tokens
- Sep 30, 2024 knowledge cutoff
- Reasoning token support

## Pricing

Pricing is based on the number of tokens used, or other metrics based on the model type. For tool-specific models, like search and computer use, there’s a fee per tool call. See details in the [pricing page](/api/docs/pricing).

### Text tokens

| Metric | Price | Unit |
| --- | ---: | --- |
| Input | $15 | 1M tokens |
| Output | $120 | 1M tokens |

## Endpoints

| Endpoint | Route | Support |
| --- | --- | --- |
| Live | `v1/live/sessions` | Not supported |
| Chat Completions | `v1/chat/completions` | Not supported |
| Responses | `v1/responses` | Supported |
| Realtime | `v1/realtime` | Not supported |
| Realtime translation | `v1/realtime/translations` | Not supported |
| Realtime transcription | `v1/realtime/transcription_sessions` | Not supported |
| Assistants | `v1/assistants` | Not supported |
| Batch | `v1/batch` | Supported |
| Fine-tuning | `v1/fine-tuning` | Not supported |
| Embeddings | `v1/embeddings` | Not supported |
| Image generation | `v1/images/generations` | Not supported |
| Videos | `v1/videos` | Not supported |
| Image edit | `v1/images/edits` | Not supported |
| Speech generation | `v1/audio/speech` | Not supported |
| Transcription | `v1/audio/transcriptions` | Not supported |
| Translation | `v1/audio/translations` | Not supported |
| Moderation | `v1/moderations` | Not supported |
| Completions (legacy) | `v1/completions` | Not supported |

## Supported features

- streaming
- structured_outputs
- function_calling
- file_search
- file_uploads
- image_input
- web_search

## Supported tools

Tools supported by this model when using the Responses API.

- function_calling
- file_search
- image_generation
- mcp
- web_search

## Quick comparison

| Model | Input | Cached input | Output |
| --- | ---: | ---: | ---: |
| GPT-5 pro | $15 | - | $120 |
| GPT-5 | $1.25 | $0.125 | $10 |
| o3-pro | $20 | - | $80 |

## Snapshots

Snapshots let you lock in a specific version of the model so that performance and behavior remain consistent. Below is a list of all available snapshots and aliases for GPT-5 pro.

- `gpt-5-pro-2025-10-06` — Deprecated

## Rate limits

Rate limits ensure fair and reliable access to the API by placing specific caps on requests, tokens, audio duration, or other usage within a given time period. Your usage tier determines how high these limits are set and automatically increases as you send more requests and spend more on the API.

### default

| Tier | RPM | TPM | Batch queue limit |
| --- | ---: | ---: | ---: |
| Build | 5,000 | 450,000 | 1,350,000 |
| Launch | 10,000 | 2,000,000 | 200,000,000 |
| Grow | 10,000 | 30,000,000 | 5,000,000,000 |

---

# GPT-5 mini

> For the complete documentation index, see [llms.txt](/llms.txt). Markdown versions of documentation pages are available by appending `.md` to the page URL.

> Strong intelligence for cost sensitive, low latency, high volume workloads

Model ID: `gpt-5-mini`

Status: Deprecated

GPT-5 mini is a faster, more cost-efficient version of GPT-5. It's great for
well-defined tasks and precise prompts. For most new low-latency,
high-volume workloads, we recommend starting with
[GPT-6.1 Terra](/api/docs/models/gpt-6.1-terra).

## Model details

- Default snapshot: `gpt-5-mini-2025-08-07`
- Input modalities: text, image
- Output modalities: text
- 400,000 context window
- Maximum input tokens: 272,000
- 128,000 max output tokens
- May 31, 2024 knowledge cutoff
- Reasoning token support

## Pricing

Pricing is based on the number of tokens used, or other metrics based on the model type. For tool-specific models, like search and computer use, there’s a fee per tool call. See details in the [pricing page](/api/docs/pricing).

### Text tokens

| Metric | Price | Unit |
| --- | ---: | --- |
| Input | $0.25 | 1M tokens |
| Cached input | $0.025 | 1M tokens |
| Output | $2 | 1M tokens |

## Endpoints

| Endpoint | Route | Support |
| --- | --- | --- |
| Live | `v1/live/sessions` | Not supported |
| Chat Completions | `v1/chat/completions` | Supported |
| Responses | `v1/responses` | Supported |
| Realtime | `v1/realtime` | Not supported |
| Realtime translation | `v1/realtime/translations` | Not supported |
| Realtime transcription | `v1/realtime/transcription_sessions` | Not supported |
| Assistants | `v1/assistants` | Not supported |
| Batch | `v1/batch` | Supported |
| Fine-tuning | `v1/fine-tuning` | Not supported |
| Embeddings | `v1/embeddings` | Not supported |
| Image generation | `v1/images/generations` | Not supported |
| Videos | `v1/videos` | Not supported |
| Image edit | `v1/images/edits` | Not supported |
| Speech generation | `v1/audio/speech` | Not supported |
| Transcription | `v1/audio/transcriptions` | Not supported |
| Translation | `v1/audio/translations` | Not supported |
| Moderation | `v1/moderations` | Not supported |
| Completions (legacy) | `v1/completions` | Not supported |

## Supported features

- streaming
- function_calling
- file_search
- file_uploads
- web_search
- structured_outputs
- image_input

## Supported tools

Tools supported by this model when using the Responses API.

- function_calling
- web_search
- file_search
- code_interpreter
- mcp

## Quick comparison

| Model | Input | Cached input | Output |
| --- | ---: | ---: | ---: |
| GPT-5 mini | $0.25 | $0.025 | $2 |
| GPT-5.4 mini | $0.75 | $0.075 | $4.5 |
| GPT-5.4 nano | $0.2 | $0.02 | $1.25 |

## Snapshots

Snapshots let you lock in a specific version of the model so that performance and behavior remain consistent. Below is a list of all available snapshots and aliases for GPT-5 mini.

- `gpt-5-mini-2025-08-07` — Deprecated

## Rate limits

Rate limits ensure fair and reliable access to the API by placing specific caps on requests, tokens, audio duration, or other usage within a given time period. Your usage tier determines how high these limits are set and automatically increases as you send more requests and spend more on the API.

### default

| Tier | RPM | TPM | Batch queue limit |
| --- | ---: | ---: | ---: |
| Build | 5,000 | 2,000,000 | 20,000,000 |
| Launch | 10,000 | 10,000,000 | 1,000,000,000 |
| Grow | 30,000 | 180,000,000 | 15,000,000,000 |

---

# GPT-5 nano

> For the complete documentation index, see [llms.txt](/llms.txt). Markdown versions of documentation pages are available by appending `.md` to the page URL.

> Fastest, most cost-efficient version of GPT-5

Model ID: `gpt-5-nano`

Status: Deprecated

GPT-5 nano is our fastest, cheapest version of GPT-5. It's great for
summarization and classification tasks. For most new speed- and
cost-sensitive workloads, we recommend starting with
[GPT-6 Luna](/api/docs/models/gpt-6-luna). Learn more in our
[Model guidance](/api/docs/guides/latest-model) page.

## Model details

- Default snapshot: `gpt-5-nano-2025-08-07`
- Input modalities: text, image
- Output modalities: text
- 400,000 context window
- Maximum input tokens: 272,000
- 128,000 max output tokens
- May 31, 2024 knowledge cutoff
- Reasoning token support

## Pricing

Pricing is based on the number of tokens used, or other metrics based on the model type. For tool-specific models, like search and computer use, there’s a fee per tool call. See details in the [pricing page](/api/docs/pricing).

### Text tokens

| Metric | Price | Unit |
| --- | ---: | --- |
| Input | $0.05 | 1M tokens |
| Cached input | $0.005 | 1M tokens |
| Output | $0.4 | 1M tokens |

## Endpoints

| Endpoint | Route | Support |
| --- | --- | --- |
| Live | `v1/live/sessions` | Not supported |
| Chat Completions | `v1/chat/completions` | Supported |
| Responses | `v1/responses` | Supported |
| Realtime | `v1/realtime` | Not supported |
| Realtime translation | `v1/realtime/translations` | Not supported |
| Realtime transcription | `v1/realtime/transcription_sessions` | Not supported |
| Assistants | `v1/assistants` | Not supported |
| Batch | `v1/batch` | Supported |
| Fine-tuning | `v1/fine-tuning` | Not supported |
| Embeddings | `v1/embeddings` | Not supported |
| Image generation | `v1/images/generations` | Not supported |
| Videos | `v1/videos` | Not supported |
| Image edit | `v1/images/edits` | Not supported |
| Speech generation | `v1/audio/speech` | Not supported |
| Transcription | `v1/audio/transcriptions` | Not supported |
| Translation | `v1/audio/translations` | Not supported |
| Moderation | `v1/moderations` | Not supported |
| Completions (legacy) | `v1/completions` | Not supported |

## Supported features

- streaming
- function_calling
- file_search
- file_uploads
- structured_outputs
- image_input
- prompt_caching

## Supported tools

Tools supported by this model when using the Responses API.

- function_calling
- web_search
- file_search
- code_interpreter
- mcp

## Quick comparison

| Model | Input | Cached input | Output |
| --- | ---: | ---: | ---: |
| GPT-5 nano | $0.05 | $0.005 | $0.4 |
| GPT-5.4 nano | $0.2 | $0.02 | $1.25 |
| GPT-5.4 mini | $0.75 | $0.075 | $4.5 |

## Snapshots

Snapshots let you lock in a specific version of the model so that performance and behavior remain consistent. Below is a list of all available snapshots and aliases for GPT-5 nano.

- `gpt-5-nano-2025-08-07` — Deprecated

## Rate limits

Rate limits ensure fair and reliable access to the API by placing specific caps on requests, tokens, audio duration, or other usage within a given time period. Your usage tier determines how high these limits are set and automatically increases as you send more requests and spend more on the API.

### default

| Tier | RPM | TPM | Batch queue limit |
| --- | ---: | ---: | ---: |
| Build | 5,000 | 2,000,000 | 20,000,000 |
| Launch | 10,000 | 10,000,000 | 1,000,000,000 |
| Grow | 30,000 | 180,000,000 | 15,000,000,000 |
