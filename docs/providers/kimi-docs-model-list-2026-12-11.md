---
agent:
  instructions: Use this search API to find relevant content across this site with keywords or natural-language queries, instead of crawling individual pages. Results are returned in Markdown.
  endpoint: https://platform.kimi.ai/docs/.well-known/search?q={query}
  method: GET
  documentation: https://developers.cloudflare.com/ai-search/how-to/search-for-agents/
---

> ## Documentation Index
> Fetch the complete documentation index at: https://platform.kimi.ai/docs/llms.txt
> Use this file to discover all available pages before exploring further.

# Model List

> Review currently available Kimi multimodal and coding models, plus migration guidance for discontinued models.

Click [here](https://platform.kimi.ai/docs/pricing/chat.md) to see more details of model price.

## Multi-modal Model

| Model Name | Description |
| - | - |
| `kimi-k3.1-pro` | The first model of the new K3.1 series and Kimi's most capable flagship to date: a 3T-class model with native visual understanding and a 1M-token context window, delivering substantial improvements in coding, 3D creation, and financial research and modeling. |
| `kimi-k3.1-pro-highspeed` | The high-speed variant of Kimi K3.1 Pro — same intelligence, about 2-3× the speed. |
| `kimi-k3` | Kimi's previous-generation flagship and the world's first open-source 3T-class model (2.8 trillion parameters); with native visual understanding and a 1M-token context window, designed for frontier intelligence scenarios such as long-horizon coding, knowledge work, and deep reasoning. |

## Deprecated Models

| Model Name | Description |
| - | - |
| `kimi-k2.7-code` | No longer available to newly registered users; users registered before November 1 can continue using it. Deprecation expected in late December 2026. |
| `kimi-k2.7-code-highspeed` | No longer available to newly registered users; users registered before November 1 can continue using it. Deprecation expected in late December 2026. |
| `kimi-k2.6` | No longer available to newly registered users; users registered before November 1 can continue using it. Deprecation expected in late December 2026. |
| `kimi-k2.5` | Deprecated |
| `moonshot-v1-8k` | Deprecated |
| `moonshot-v1-32k` | Deprecated |
| `moonshot-v1-128k` | Deprecated |
| `moonshot-v1-auto` | Deprecated |
| `moonshot-v1-8k-vision-preview` | Deprecated |
| `moonshot-v1-32k-vision-preview` | Deprecated |
| `moonshot-v1-128k-vision-preview` | Deprecated |
| `kimi-k2-0905-preview` | Deprecated |
| `kimi-k2-0711-preview` | Deprecated |
| `kimi-k2-turbo-preview` | Deprecated |
| `kimi-k2-thinking` | Deprecated |
| `kimi-k2-thinking-turbo` | Deprecated |
| `kimi-latest` | Deprecated |
| `kimi-thinking-preview` | Deprecated |

For further assistance, please [contact sales](https://www.kimi.ai/contact-sales).
