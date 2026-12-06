# Convert #297 comparator reports into Rung 0 annotations

This adapter converts the per-unit CSV and JSON summary emitted by the accepted
tools/alfworld_cpu/compare_units.py implementation into the existing
aamr.rung0-flips.v1 input accepted by rung0_flips.py.

It is standard-library Python and CPU-only. It does not run ALFWorld, call a
model, use a GPU, access the network, or modify the comparator, viewer, accepted
Rung 0 contract, or frozen evidence.

## Reproduce the synthetic example

Run these commands from the repository root. The output paths must not already
exist; exclusive creation prevents accidental replacement of an earlier result.

    python tools/alfworld_cpu/convert_rung0_flips.py tests/fixtures/rung0-comparator/sidecar.json --output /tmp/rung0-input.json --provenance-output /tmp/rung0-input.provenance.json
    python tools/alfworld_cpu/rung0_flips.py /tmp/rung0-input.json
    python -m unittest discover -s tests -p 'test_convert_rung0_flips.py' -v

The fixture is wholly synthetic. Its expected annotation and provenance files
are checked byte-for-byte. Passing these tests demonstrates conversion and
validation behavior only; it is not ALFWorld evidence, a #172 run, a calibration
result, or evidence that any declared run actually executed.

## Pinned comparator format

The comparator summary currently has no schema/version field. The converter
therefore accepts only this exact source identity and output layout:

- Repository: krapcys1-maker/adaptive-agent-memory-research
- Commit: 6118a13255a69366b6493b6dc91181f9d0fd49c6
- Path: tools/alfworld_cpu/compare_units.py
- Git blob: bc40912d67b5da5aa5be7c6ddbddeec8b5956ae7

The commit and blob pin the comparator implementation whose summary keys and
CSV column order are validated below. The converter rejects an unrecognized
summary field set, CSV header/order, interpretation string, malformed row,
changed report hash, or inconsistent summary counts/flags. It does not guess a
future format. A later comparator change needs a separately reviewed adapter
version and fixture; do not silently update these pins.

The comparator's input_sha256, optional repeat_sha256, and manifest_sha256
identify its original input files. Its per-unit output CSV is a different file
and has no output digest in the summary. Consequently, the sidecar binds the
actual report CSV and summary files with their own SHA-256 values, and repeats
the three comparator input digests so they can be checked against the summary.
The converter cannot independently re-hash original input CSVs that are not
supplied to it; those source hashes remain comparator claims preserved for
audit, not independently reverified inputs.

## Required sidecar

The converter takes one JSON sidecar. The synthetic
tests/fixtures/rung0-comparator/sidecar.json is the complete, executable
example. Its top-level fields are:

- schema: exactly aamr.rung0-comparator-sidecar.v1.
- comparator: exact repository, commit_sha, path, and blob_sha values shown
  above.
- cohort: a stable id, split (valid_seen only), a descriptive manifest_path,
  and manifest_json. manifest_json is the exact UTF-8 text whose bytes were
  hashed by the comparator for --manifest; the decoded JSON array supplies the
  full unit roster. Its byte hash must match every report's manifest_sha256.
- configuration and candidate_configuration: the complete configuration
  objects. Each must contain exactly model, revision, runtime, seed_scope,
  protocol_sha256, and a nonempty settings object. The converter computes both
  digests using the canonicalization already used by the accepted Rung 0
  contract: sorted keys, compact separators, ASCII JSON, then SHA-256. It
  rejects equal digests.
- arms: the exact comparator baseline and candidate arm names.
- rung0_arm: whether the baseline-configuration observations came from the
  comparator's baseline or candidate arm. The other arm is the candidate
  configuration. This mapping is explicit; it is never inferred from names.
- repeats: exactly three reference runs. Each record declares its actual id,
  seed, execution_block, and source object containing report_id and slot. The
  id must match the run ID explicitly mapped in that report slot, and seed must
  match the comparator summary. The converter adds the already-pinned cohort ID
  and baseline configuration digest required by aamr.rung0-flips.v1.
- reports: each record names a report CSV and summary path relative to the
  sidecar directory; their expected sha256 values; the comparator's input_sha256,
  repeat_sha256 (or null), and manifest_sha256; and an explicit runs map for
  both primary and repeat slots. Each slot maps the comparator's two arm roles
  to baseline_run_id and candidate_run_id. Use null for the repeat mapping only
  when the comparator summary has no repeat.
- comparison_source: the report_id and slot whose paired outcomes form the
  final baseline/candidate comparison.
- independence_documented and independence_ref: explicit design metadata
  passed into the accepted contract. A boolean declaration is not proof of
  statistical independence; that remains a methodological review question.

Run IDs, config pins, cohort identity, source slots, seeds, and execution blocks
must come from an auditable source outside the comparator summary. Do not make
up IDs, infer them from filenames, or fill missing metadata from a nearby run.
A report slot can be referenced by a reference-repeat record only when its
explicit run ID, arm, and seed agree. The comparison slot is validated against
the same mapping. A baseline comparison run may be one of the three reference
repeats (in which case the existing contract checks the paired outcomes agree)
or a separate baseline run (in which case the existing contract counts that
observation separately).

## Validation and output

The converter fails closed on duplicate JSON keys, unknown fields, unpinned
comparator identity, report hash mismatch, incomplete manifest coverage,
duplicate units/run IDs/seeds, ambiguous run mappings, conflicting reuse of a
run ID, mixed cycles, unsupported CSV layouts, malformed or blank outcomes,
wrong outcome labels, incorrect repeat-disagreement flags, and summary counts
that do not recompute from the CSV. It does not convert an absent row, blank,
null, malformed value, or unknown status into 0.

The first output is only the existing aamr.rung0-flips.v1 annotation input;
rung0_flips.py and its contract are not reimplemented or modified. The second
output, aamr.rung0-comparator-provenance.v1, preserves source report paths and
hashes, comparator input hashes, manifest digest, arm names, source commit/blob,
run IDs, seeds, and cycles. Cycles and arm names are kept in this companion
record because the accepted annotation schema has no fields for them.

All report CSVs and summaries, sidecar paths, and declarations are validated
locally. A valid conversion proves internal consistency with the declared
sidecar and pinned report format. It does not establish that the declared run
IDs/configurations match an external scheduler, that the sidecar is truthful,
or that execution independence holds. Retain the original source files and
sidecar with the provenance output for later review.
