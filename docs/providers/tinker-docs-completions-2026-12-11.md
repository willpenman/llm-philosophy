# Completions

`POST /completions` continues a prompt exactly as you send it. Use it for checkpoints of pretrained base models, plain text continuation, and prompts that you turn into token IDs yourself (see the [Rendering tutorial](https://tinker-docs.thinkingmachines.ai/tutorials/core-concepts/rendering/index.md)).

The examples use the `client`, `BASE_URL`, and `MODEL` from the [Overview](https://tinker-docs.thinkingmachines.ai/tinker/reference/openai/overview/#using-the-openai-client):

```py
response = client.completions.create(
    model=MODEL,
    prompt="The capital of France is",
    max_tokens=50,
)
print(response.choices[0].text)
```

## Token IDs in and out

Send token IDs as `prompt`, and set `return_token_ids` to get the generated token IDs back. With token IDs in and out, you can send the sampled tokens into the next prompt without tokenizing the text again.

```py
response = client.completions.create(
    model=MODEL,
    prompt=tokens,  # token IDs from the model's tokenizer
    max_tokens=50,
    extra_body={"return_token_ids": True},
)
choice = response.choices[0]
print(choice.token_ids)         # the generated token IDs
print(choice.prompt_token_ids)  # the prompt token IDs
```

## Images

To send images, use `prompt_chunks` instead of `prompt`. It holds the prompt in order, as token parts and image parts. The token part before each image must end with the model's image start token, and the token part after it must start with the image end token. For example, Inkling 2 uses `<|content_image|>` and `<|end_message|>`. Otherwise the request returns a `400` error. Each image is a base64 data URL of a PNG, JPEG, GIF, or WebP image. Animated WebP images are not supported, and only the first frame of a GIF is used. The models that take images are in [Features](https://tinker-docs.thinkingmachines.ai/tinker/serving/features/#images).

The OpenAI SDK has no `prompt_chunks` argument, so this example sends the JSON with `httpx`:

```py
from os import getenv

import httpx

body = {
    "model": MODEL,
    "prompt_chunks": [
        {"type": "tokens", "tokens": before_image},  # ends with the image start token
        {"type": "image_url", "image_url": {"url": "data:image/png;base64,..."}},
        {"type": "tokens", "tokens": after_image},  # starts with the image end token, then the rest of the prompt
    ],
    "max_tokens": 100,
}
response = httpx.post(
    f"{BASE_URL}/completions",
    headers={"Authorization": f"Bearer {getenv('TINKER_API_KEY')}"},
    json=body,
)
print(response.json()["choices"][0]["text"])
```

With `prompt_chunks`, the response has no `prompt_token_ids`, because image positions have no token IDs.

## Limits and errors

- **Error format.** Errors use the OpenAI shape, `{"error": {"message": ..., "type": ..., "param": ..., "code": ...}}`, so the OpenAI SDK raises its usual exceptions.

## API reference

### *POST* **/completions**

Continue a prompt.

**Parameters:**

- **model** (*string*, required) – The model to sample. Its form depends on the base URL; see the [Overview](https://tinker-docs.thinkingmachines.ai/tinker/reference/openai/overview/index.md).
- **prompt** (*string | array of integers*) – One prompt, as text or as token IDs. Set `prompt` or `prompt_chunks`, not both. The server tokenizes text with the model's tokenizer, and uses token IDs as they are. An array that holds one prompt also works. More than one prompt returns HTTP 400.
- **prompt_chunks** (*array*) – A prompt with images: token parts `{"type": "tokens", "tokens": [...]}` and image parts `{"type": "image_url", "image_url": {"url": "..."}}`, in prompt order. Not with `prompt`: "Exactly one of prompt and prompt_chunks must be set". See [Images](#completions-images). Tinker extension.
- **max_tokens** (*integer*, optional, minimum: `1`) – The maximum number of tokens to generate. When unset, generation can run to the end of the model's context.
- **temperature**, **stream**, **stream_options**, **stop**, **stop_token_ids**, **top_p**, **top_k**, **seed** – Same as for [`/chat/completions`](https://tinker-docs.thinkingmachines.ai/tinker/reference/openai/chat-completions/#chat-completions-request).
- **return_token_ids** (*boolean*, default: `false`) – Also return `token_ids` and `prompt_token_ids` on each choice, so you can send the sampled tokens back in the next prompt. Tinker extension.
- **logprobs** (*integer*, optional, range: `[0, 20]`) – Return the log probability of each generated token. At each position, also return this many of the most likely tokens, plus the generated token.

**Accepted but ignored:** `echo` (the response does not repeat the prompt), `best_of`, `suffix`, `logit_bias`, `presence_penalty`, `frequency_penalty`, `user`, and unknown fields at the top level and in nested objects.

**Returns:**

- A [completion object](#completion-object). With `stream`, a series of completion objects, each with the next piece of text.

**Example request:**

```py
response = client.completions.create(
    model=MODEL,
    prompt="The capital of France is",
    max_tokens=50,
)
print(response.choices[0].text)
```

**Example response:**

```json
{
  "id": "cmpl-8d2b4e7f",
  "object": "text_completion",
  "created": 1794500000,
  "model": "<model>",
  "choices": [
    {
      "index": 0,
      "text": " Paris. It is also the largest city in France.",
      "finish_reason": "stop",
      "logprobs": null
    }
  ],
  "usage": {
    "prompt_tokens": 5,
    "completion_tokens": 11,
    "total_tokens": 16,
    "prompt_tokens_details": {"cached_tokens": 0}
  }
}
```

### **Completion object**

The response of a [`/completions`](#post-completions) request.

**Fields:**

- **id**, **created**, **model**, **usage** – Same as in the [chat completion object](https://tinker-docs.thinkingmachines.ai/tinker/reference/openai/chat-completions/#chat-completion-object).
- **object** (*string*) – Always `"text_completion"`.
- **choices** (*array*) – A list with one item, the generated text. The item has:
  - **index** (*integer*) – Always `0`.
  - **text** (*string*) – The generated text.
  - **finish_reason** (*string*) – Why generation stopped: `"stop"` or `"length"`.
  - **logprobs** (*object | null*) – When `logprobs` is set: `tokens`, `token_logprobs`, `top_logprobs`, and `text_offset`.
  - **token_ids** (*array of integers*) – When `return_token_ids` is `true`: the generated token IDs.
  - **prompt_token_ids** (*array of integers*) – When `return_token_ids` is `true`: the prompt token IDs. When streaming, only the first chunk has it. Not returned for a `prompt_chunks` prompt.

**Not returned:** `system_fingerprint`.
