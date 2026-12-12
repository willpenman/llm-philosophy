# Get Started

Tinker Serving takes OpenAI- and Anthropic-compatible requests at `https://serving.thinkingmachines.dev`. Any client that lets you set the base URL works, including the OpenAI and Anthropic SDKs. To send your first request, set up your account, train a checkpoint, and call it with the `model` string below.

## Preparation

### Addendum

Accept the [Tinker Serving Addendum](https://tinker.thinkingmachines.ai/?accept=tinker_serving_addendum).

### Billing

Set up payment info in [Billing](https://tinker.thinkingmachines.ai/billing/), and see [Models & Pricing](https://tinker-docs.thinkingmachines.ai/tinker/models/models_and_pricing/#serving-beta) for serving rates.

### Authentication

Create an API key in the [Tinker Console](https://tinker.thinkingmachines.ai/keys?new_key=true) and set it as the `TINKER_API_KEY` environment variable:

```bash
export TINKER_API_KEY=<your-api-key>
```

### Train a checkpoint

Train a checkpoint on a model that has a [serving model ID](https://tinker-docs.thinkingmachines.ai/tinker/models/models_and_pricing/#serving-beta). Save the weights with `save_weights_for_sampler`. Tinker Serving serves a checkpoint only after its session is finished, and the session finishes when the `with` block exits (see [Checkpoint Eligibility](https://tinker-docs.thinkingmachines.ai/tinker/serving/core-concepts/checkpoint-eligibility/index.md)).

```bash
uv add tinker tml-renderers torch
```

```python
import tinker
from tml_renderers import renderers

with tinker.ServiceClient() as service_client:
    training_client = service_client.create_lora_training_client(
        base_model="thinkingmachines/Inkling-2-Small:peft:262144"
    ).result()

    # One training step on one sentence. Replace this with your own training loop.
    renderer = renderers.Inkling2()
    tokens = renderer.tokenizer.encode_ordinary("The capital of France is Paris.")
    datum = tinker.Datum(
        model_input=tinker.ModelInput.from_ints(tokens[:-1]),
        loss_fn_inputs={"target_tokens": tokens[1:], "weights": [1.0] * (len(tokens) - 1)},
    )
    training_client.forward_backward([datum], "cross_entropy").result()
    training_client.optim_step(tinker.AdamParams(learning_rate=1e-4)).result()

    saved = training_client.save_weights_for_sampler(name="my-first-checkpoint").result()
    print(saved.path)  # tinker://…/sampler_weights/my-first-checkpoint
```

For a full training loop, see the [training quickstart](https://tinker-docs.thinkingmachines.ai/tinker/quickstart/#training) and use a serving compatible model. Keep the checkpoint path to transition to serving!

## Base URLs

| API                  | Base URL                                                  | Routes                                                |
| -------------------- | --------------------------------------------------------- | ----------------------------------------------------- |
| OpenAI-compatible    | `https://serving.thinkingmachines.dev/prod/oai/api/v1`    | `POST /chat/completions`, `POST /completions`         |
| Anthropic-compatible | `https://serving.thinkingmachines.dev/prod/anthropic/api` | `POST /v1/messages`, `POST /v1/messages/count_tokens` |

Send your API key as `Authorization: Bearer <key>` or `X-Api-Key: <key>`. Both APIs accept both headers.

## The `model` string

Set `model` to the serving model ID and your checkpoint path, separated by a semicolon:

```text
thinkingmachines/Inkling-2-Small:peft:262144:serving;tinker://…/sampler_weights/my-first-checkpoint
```

- The serving model ID picks the model and the context length (`262144` is 256K). See [Models & Pricing](https://tinker-docs.thinkingmachines.ai/tinker/models/models_and_pricing/#serving-beta) for every ID.
- The checkpoint must be a LoRA of the same model, saved with `save_weights_for_sampler`, from a finished training session. See [Checkpoint Eligibility](https://tinker-docs.thinkingmachines.ai/tinker/serving/core-concepts/checkpoint-eligibility/index.md).
- A serving model ID works only on `serving.thinkingmachines.dev`.
- To sample a base model instead, set `model` to the serving model ID on its own.

## Send a request

Replace `CHECKPOINT_PATH` with the path that your training script printed.

Install the OpenAI Python SDK:

```bash
uv add openai
```

```python
import os

from openai import OpenAI

SERVING_MODEL_ID = "thinkingmachines/Inkling-2-Small:peft:262144:serving"
CHECKPOINT_PATH = "tinker://…/sampler_weights/my-first-checkpoint"

client = OpenAI(
    base_url="https://serving.thinkingmachines.dev/prod/oai/api/v1",
    api_key=os.environ["TINKER_API_KEY"],
)

response = client.chat.completions.create(
    model=f"{SERVING_MODEL_ID};{CHECKPOINT_PATH}",
    messages=[{"role": "user", "content": "What is 17 * 23?"}],
)
print(response.choices[0].message.content)
```

The script prints the model's reply (for example, `391`).

The same request with `curl` and the OpenAI-compatible API:

```bash
curl https://serving.thinkingmachines.dev/prod/oai/api/v1/chat/completions \
  -H "Authorization: Bearer $TINKER_API_KEY" \
  -H "Content-Type: application/json" \
  -d '{
    "model": "thinkingmachines/Inkling-2-Small:peft:262144:serving;tinker://…/sampler_weights/my-first-checkpoint",
    "messages": [{"role": "user", "content": "What is 17 * 23?"}]
  }'
```

Install the Anthropic Python SDK:

```bash
uv add anthropic
```

```python
import os

from anthropic import Anthropic

SERVING_MODEL_ID = "thinkingmachines/Inkling-2-Small:peft:262144:serving"
CHECKPOINT_PATH = "tinker://…/sampler_weights/my-first-checkpoint"

client = Anthropic(
    base_url="https://serving.thinkingmachines.dev/prod/anthropic/api",
    api_key=os.environ["TINKER_API_KEY"],
)

response = client.messages.create(
    model=f"{SERVING_MODEL_ID};{CHECKPOINT_PATH}",
    max_tokens=1024,
    messages=[{"role": "user", "content": "What is 17 * 23?"}],
)

# The reply starts with a `thinking` block. Print only the text.
for block in response.content:
    if block.type == "text":
        print(block.text)
```

The script prints the model's reply (for example, `391`).

Install the Inference SDK, and `tml-renderers` to turn the chat into tokens:

```bash
uv add tml-inference tml-renderers torch
```

```python
import asyncio

from tml_inference import InferenceClient
from tml_inference.framework import ModelIdentifier
from tml_inference.generate import (
    GenerateInput,
    GenerateParams,
    GeneratePrompt,
    PromptChunk,
    StopCondition,
)
from tml_renderers import chat, renderers

SERVING_MODEL_ID = "thinkingmachines/Inkling-2-Small:peft:262144:serving"
CHECKPOINT_PATH = "tinker://…/sampler_weights/my-first-checkpoint"


async def main() -> None:
    renderer = renderers.Inkling2()
    messages = chat.OpenAIMessage.from_openai_chat_dicts(
        [{"role": "user", "content": "What is 17 * 23?"}]
    )
    spans, parser = renderer.render_for_completion(messages)

    handle = InferenceClient().generate(
        GenerateInput(
            model=ModelIdentifier.from_weights_path(CHECKPOINT_PATH, base_model=SERVING_MODEL_ID),
            prompt=GeneratePrompt.from_chunks(
                [PromptChunk.from_token_ids(span.span.tokens) for span in spans]
            ),
            generation_params=GenerateParams(
                max_tokens=1024,
                stop=StopCondition.from_stop_sequences(renderer.stop()),
            ),
        )
    )
    completed = await handle.generation_complete()
    result = parser.parse_tokens(completed.output.tokens.to_list())
    print(chat.OpenAIMessage.to_openai_chat_dicts(chat.OpenAIMessage.from_messages(result.messages)))


asyncio.run(main())
```

The script prints the model's reply as a chat message, with the answer (for example, `391`) in `content`. See [Get Started with `tml-inference`](https://tinker-docs.thinkingmachines.ai/tinker/serving/inference-sdk/quickstart/index.md) for streaming.

## Next steps

- [Features](https://tinker-docs.thinkingmachines.ai/tinker/serving/features/index.md): reasoning effort, tool calling, images, and structured output.
- [Reliability](https://tinker-docs.thinkingmachines.ai/tinker/serving/reliability/index.md): uptime and status.
- [OpenAI-Compatible APIs](https://tinker-docs.thinkingmachines.ai/tinker/reference/openai/overview/index.md) and [Anthropic-Compatible API](https://tinker-docs.thinkingmachines.ai/tinker/reference/anthropic/index.md): request and response formats.
- Use the token-level Python SDK: [Inference SDK](https://tinker-docs.thinkingmachines.ai/tinker/serving/inference-sdk/overview/index.md)
