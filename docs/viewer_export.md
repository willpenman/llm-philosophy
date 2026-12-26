# Viewer export

`python -m scripts.export_viewer [--out DIR]` turns `responses/` into the files the viewer site is built from. It reads
only this repo and makes no API calls. The code is `src/viewer_export.py`; each provider's adapter reads its own payloads.

- `index.json`: `source` (archive commit, export time), `puzzles` (id, current name, text, version, domain, and tags; not the notes), `models` (every
  model in the registry, with or without responses), and `responses` (every run, without the prompt, thinking, and answer texts).
- `responses/<run_id>.json`: one run in full.
- `baselines.json`: `prompts`, and `responses`: every baseline run in full, with the texts. See "Baselines" below.

The export needs no provider SDKs or keys, but it does need the `tokenizers` package (below 1.0, which removed `decode`): Inkling 2 Mini Base's prompts are
stored as token IDs. The first run downloads that tokenizer (26 MB) into `tmp/tokenizers/`.

Every stored run is exported, refusals and cut-off ones included. Commentary should refer to `run_id`, which never changes.
`schema_version` goes up when a field changes meaning or is removed.

## Model fields
Each entry is its line in `docs/model_registry.json` (fields in `docs/model_release_registry.md`) plus:
- `response_count`: runs in the archive.
- `supported`: our runner knows how to call it. `callable`: it's supported and not shut down.
- `max_output_tokens`, `input_usd_per_million`, `output_usd_per_million`: null for unsupported models.

`status` says whether anyone still serves the model; it's as of the entry's `checked` date. For a `gone` model,
`unreachable_at` lists each place we looked, with the date and result.

## Response fields
- `puzzle`: `id` never changes, so group and address puzzles by it. `name` and `title` are the puzzle's current ones, even if it was renamed after the run; `version` is the one that ran.
- `condition_id`, `k`, `k_total`: runs with the same model, puzzle, and request share a `condition_id`; `k` numbers them
  and `k_total` counts them. A cut-off run has `k: null` and isn't counted.
- `model`: `open_weights`; `kind` is `chat` or `base`. A base model's answer is a raw continuation, which can include
  special tokens or text that looks like thinking.
- `inference`: who ran the model. `by_maker` is false for a third-party host; `via` is the service we went through
  (OpenRouter or Tinker), null for a direct call to the host; `endpoint` and `precision` come from the pinned OpenRouter endpoint (null when it doesn't say).
- `status.kind`: always set, and all the viewer needs to go by (`finish_reason` is the provider's raw value, for reference):
  - `complete`: the model ended its answer. A model that declines in its own words is here too; only the text shows it.
  - `length_limit`: it ran out of output tokens. `stopped_by` is `request_limit` (the limit we asked for) or `host`
    (the host stopped earlier than that). If thinking used it all, the answer is empty.
  - `blocked`: a filter refused or stopped it. `stopped_by` is `maker` or `host`; `detail` is the category. Any partial
    answer is kept. For a `host` block, the answer is the host's canned reply, not the model's.
  - `cut_off`: the connection or provider failed midway. Don't show it as the model's whole answer.
- `thinking.form`: `raw` (the model's own reasoning), `summary` (the maker's summary of it), `hidden` (it reasoned, but no
  text came back), `none`.
- `thinking.blocks`: `{title, text}` in order. OpenAI's and Google's summaries have one block per titled section. Raw
  reasoning and Claude's summaries are one untitled block. A block with no title and no text is reasoning the maker returned
  without a summary: GPT-6.2 Astra returns dozens per answer, some between readable ones. `block_count` and
  `empty_block_count` are in the index too. A `hidden` run may have no blocks, if only its token count shows it reasoned.
- `tokens`: `output` = `thinking` + `answer` for every provider. `thinking` and `answer` are null when the provider didn't
  report the split. On OpenRouter the split can be off by a few hundred tokens (some Inkling answers on Modal have fewer
  tokens than words); the total is what was billed.
- `seconds`: from sending the request to the end of the response. Puzzle runs before 2026-12-26 (UTC) also include any wait
  for a rate limit: usually seconds, but about 15 minutes for three GPT-5.4 Pro runs.
- `cost_usd`: `input` + `thinking` + `answer` = `total`, at the list prices stored with the run (`*_per_million`), so it
  ignores discounts. `thinking` and `answer` are null when the token split is.
- `settings`: null means we didn't set it, so the provider's default applied.
- `input.rendered`: the prompt as the model saw it, when we sent it as token IDs (Inkling 2 Mini Base).

## Baselines
Each run in `baselines.json` has `run_id`, `prompt` (its name in `prompts`), `model` (its id), and then the same fields as a
puzzle run from `inference` to `answer`, with the same meanings. There's no `condition_id` or `k`.

Runs before 2026-12-25 didn't store their request, timing, or prices, so for those:
- `settings` is null, meaning unknown, except on OpenAI, whose payloads repeat the effort and output limit.
- `seconds` is null, except on OpenAI, where it's OpenAI's own timing in whole seconds. `created_at` is when the response
  was saved, not when it was sent.
- `cost_usd` uses our price list for the API that ran it. On 2026-12-25 those prices matched the ones stored with puzzle
  runs on the same APIs.
- `input.system` is the one baseline system prompt there has been; `input.rendered` is null.

## When it fails
An unknown finish reason stops the export on purpose: decide what it means and add it to `STATUSES`. A model
with responses must be in the registry. A new adapter must implement `thinking_blocks` and `thinking_is_summary`, and
needs an entry in `HOST_NAMES` if it records its own name as the host.
