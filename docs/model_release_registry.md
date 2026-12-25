# Model Release Registry

How the model registry works, and how its availability was checked.

## README landscape marks
`scripts/update_landscape.py` writes the README's "Model landscape" table from the registry (Will writes the rest of the README):
- **Bold**: we have responses from it.
- ~~Struck~~: `status` is `gone`, meaning we verified that it can't be reached.
- `*`: `status` is `restricted`.

## The data
`docs/model_registry.json` holds every notable model, one per line, newest first within each maker. It's the source for
release timing, availability, and references. The README's landscape table and the viewer's model list are both built from it.

- `id`: our id for a supported model, else the API id, else a slug of the name. `other_ids` when the row covers several.
- `name`, `maker`, `release_date` (YYYY-MM-DD, or YYYY-MM when only the month is known).
- `kind`: `chat` (post-trained) or `base`.
- `open_weights`: the weights can be downloaded, whatever the license (compared with Hugging Face 2026-12-22 for most makers).
- `status`:
  - `available`: something we could use still serves it, even if our runner doesn't support it.
  - `degraded`: still served somewhere we could use, but only at 4 bits, below the precision it was released in. We don't
    run these. A model released in a 4-bit format (gpt-oss, Kimi K2.x) isn't degraded by being served in it.
  - `limited`: still served, but only somewhere we can't or won't use (another cloud, a provisional host, or a host that
    drops reasoning).
  - `restricted`: never generally available through an API.
  - `gone`: verified unreachable. The maker retired it (its page, a 404, or a redirect to a newer model), and no other host we
    could use serves it. Check each API separately: Vertex often keeps a Gemini model that the Gemini API already redirects.
    If you haven't checked, use `unverified`. Record the checks in `unreachable_at`; tests require one at OpenRouter and one
    at the maker or, for open weights, at Hugging Face's hosts.
  - `unverified`: not checked, or the checks were inconclusive.
- `maker_end_date`: when the maker's own API stopped serving it, or has said it will. Another host may still have it.
- `availability`: which hosts serve it, in words. `checked`: the date of that information; "not probed" means it came from
  the maker's page or OpenRouter's listing, without a request.
- `unreachable_at`: for a `gone` model, where we looked, when, and what we found (`where`, `checked`, `result`); empty for the
  rest. `checked` is null for a few early checks made by hand without a date. "Not on Fireworks" is one entry here, never
  enough to call a model gone. `Hugging Face hosts` means every inference provider Hugging Face lists for the weights
  (`GET https://huggingface.co/api/models/<repo>?expand[]=inferenceProviderMapping`).
- `chart_name`: its name in the README table; null keeps it out.
- `source`: the release announcement, which the viewer links from the release date. Prefer a first-party one about that model: the
  maker's post, or else its model card. That isn't always possible; then use the maker's changelog, and a third party only as
  a last resort.
- `notes`: anything else worth knowing.

Whether we support a model, and whether it has responses, isn't stored here: that comes from the code and the archive.

To add or change a model, edit its line, then run `python -m scripts.update_landscape` to rewrite the README table.
`tests/test_model_registry.py` checks that the registry covers every supported model and that the table is current.

## How availability was checked
Availability last checked **2026-12-10**:
- Supported models: `python -m scripts.probe_models` (one tiny real request each).
- Other OpenAI, Anthropic, xAI, and Fireworks ids: one tiny raw request each. A 404 means gone. A 200 counts only if the payload's `model` matches: xAI answers retired ids with grok-4.3.
- Google: one tiny request each (after the AI Studio credits were topped up), plus the changelog. Mistral, DeepSeek, Qwen: the provider's changelog or deprecations page, since we have no keys for them.
- OpenRouter (one key, ~470 models across hosts incl. Azure, Amazon Bedrock, Google Vertex): one tiny request per slug on 2026-12-10, noting the host that served it. A 200 there doesn't prove which model answered, since the maker may redirect the id.
- Every `gone` model was rechecked on 2026-12-22 against OpenRouter's model list, the OpenAI, Anthropic, Google, and xAI model
  lists, Hugging Face's hosts (open weights), and for Gemini, Vertex's lifecycle page
  (https://docs.cloud.google.com/gemini/platform/models/model-versions). That moved Gemini 3.5 Flash, Gemini 3.7 Flash,
  and Qwen3 back to `available`. These were listings, not requests. Pin OpenRouter to `google-vertex` for the two Gemini models,
  because Google AI Studio redirects them.
- Six releases from 2026-12-14 to 2026-12-21 were added on 2026-12-22 from the makers' pages and OpenRouter's listing, without a request.
- Dates without a maker's changelog come from announcements or press; "(OpenRouter listing)" marks the date OpenRouter added the model (`GET https://openrouter.ai/api/v1/models` → `created`).
