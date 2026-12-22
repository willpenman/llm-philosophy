# Viewer export

`python -m scripts.export_viewer [--out DIR]` turns `responses/` into the files the viewer site is built from. It reads
only this repo and makes no API calls. The code is `src/viewer_export.py`; each provider's adapter reads its own payloads.

- `index.json`: `source` (archive commit, export time), `puzzles` (current text and version), `models` (maker, release and
  shutdown dates, whether we can still call it), and `responses` (every run, without the prompt, thinking, and answer texts).
- `responses/<run_id>.json`: one run in full.

Every stored run is exported, refusals and cut-off ones included. Commentary should refer to `run_id`, which never changes.
`schema_version` goes up when a field changes meaning or is removed.

## Response fields
- `condition_id`, `k`, `k_total`: runs with the same model, puzzle, and request share a `condition_id`; `k` numbers them
  and `k_total` counts them. A cut-off run has `k: null` and isn't counted.
- `model`: `open_weights`; `kind` is `chat` or `base`. A base model's answer is a raw continuation, which can include
  special tokens or text that looks like thinking.
- `inference`: who ran the model. `by_maker` is false for a third-party host; `via` is the service we went through
  (OpenRouter or Tinker), null for a direct call to the host; `endpoint` and `precision` come from the pinned OpenRouter endpoint (null when it doesn't say).
- `status.kind`:
  - `complete`: the model ended its answer. A model that declines in its own words is here too; only the text shows it.
    `finish_reason: null` here is an early Gemini record from before we kept the reason.
  - `length_limit`: it ran out of output tokens. `stopped_by` is `request_limit` (the limit we asked for) or `host`
    (the host stopped earlier than that). If thinking used it all, the answer is empty.
  - `blocked`: a filter refused or stopped it. `stopped_by` is `maker` or `host`; `detail` is the category. Any partial
    answer is kept. For a `host` block, the answer is the host's canned reply, not the model's.
  - `cut_off`: the connection or provider failed midway. Don't show it as the model's whole answer.
- `thinking.form`: `raw` (the model's own reasoning), `summary` (the maker's summary of it), `hidden` (it reasoned, but no
  text came back), `none`.
- `tokens.output` includes thinking for every provider. `tokens.thinking` is null when the provider didn't report it.
- `list_cost_usd` uses the list price stored with the run, so it ignores discounts.
- `settings`: null means we didn't set it, so the provider's default applied.
- `input.rendered`: the prompt as the model saw it, when we sent it as token IDs (Inkling 2 Mini Base).

## When it fails
An unknown finish reason stops the export on purpose: decide what it means and add it to `STATUSES`. A new maker needs
entries in `MAKERS` and, if its weights are public, `OPEN_WEIGHTS_MAKERS`. A new adapter must implement `thinking_text`
and `thinking_is_summary`.
