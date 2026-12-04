# Local trajectory viewer — draft for AAMR #169, part 2

Status: synthetic-fixture candidate for contract review; not ready to merge. No claim of compatibility with the lab's private logs.

## Run

From the repository root:

```sh
python tools/alfworld_cpu/view_trajectory.py tests/fixtures/aamr-viewer/synthetic.json
python tools/alfworld_cpu/view_trajectory.py tests/fixtures/aamr-viewer/synthetic.json --episode 1
python -m pytest -q tests/test_alfworld_view_trajectory.py
```

The viewer needs only the Python standard library. The test suite uses pytest. It reads a local JSON file and renders one episode, with no writes, network requests or model execution.

## Proposed contract

The root is a nonempty array of episode objects; each selected episode contains a `steps` array. The zero-based episode index defaults to 0. Each step has `curr_action`, a nonblank string, or a non-decision sentinel (`null` or the literal string `None`). Sentinels are omitted from the rendered decisions, but the original step numbering is preserved. The proposed **extension**, `shown_memory`, is an ordered array of strings. It is not asserted to be an existing AdaMEM field.

- An empty array records that no entries were shown.
- An absent or null field means unrecorded, not empty memory.
- A nonempty array displays the recorded entries in order, without inferring their identity, relevance or causal impact.
- Other fields, including prompt text, are ignored. The viewer does not infer entries from prompts.
- Invalid JSON, duplicate keys, nonfinite JSON constants, invalid indices and malformed selected episodes produce exit code 2 with no partial output. Unselected episodes are not structurally validated. Text is escaped for the terminal, including non-ASCII and control characters.

The public AdaMEM reader `calculate_trajectory_stats.py` uses a top-level array, `steps`, and `curr_action`, with mode-dependent prompt/response fields. Reference: https://github.com/yunx-z/AdaMEM/blob/4ea93e239f8dbec2fa6013a28bc8555419037e12/calculate_trajectory_stats.py . The fixture is invented for this candidate; no actual episode or private memory is used. AAMR issue: https://github.com/krapcys1-maker/adaptive-agent-memory-research/issues/169 . Scope proposal: https://github.com/krapcys1-maker/adaptive-agent-memory-research/issues/169#issuecomment-7409676602 .

## Evidence and limits

Local Python 3.13.5: 22 targeted pytest cases passed on 2026-12-04 on the prototype. The synthetic fixture produces four decisions, including explicit empty, two shown entries, missing and null memory cases, and a skipped non-decision sentinel. Tests include CLI errors, malformed input, multiple episodes, exact output, duplicate keys and terminal control escaping.

No complete project suite, private trajectory verification or cross-platform execution claimed. This is not a calibrated noise-floor detector, agent evaluator or new research result. AAMR part 1 and frozen evidence are unchanged. The schema must be agreed before marking this PR ready for review; larger-file resource handling and any actual AdaMEM memory-field adapter are outside this candidate. Implementation and documentation prepared with OpenAI GPT-6.2 assistance.
