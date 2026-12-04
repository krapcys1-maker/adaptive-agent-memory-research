# ENTOPS-MEM-1 — procedural transfer in EnterpriseOps-Gym

Status: frozen when registered. Decision requested by the maintainer on 2026-12-04.

## Question

Does a successful workflow from a different initial database increase completion when its
task text is related to the current request, relative to a less related successful workflow
with a similar prompt budget? Does the retrieved workflow also improve on the same actor
without a note? This evaluates a specific cross-task retrieval policy on a public subset.
It does not establish sealed confirmation or reproduce scores from other harnesses.

## Dataset and instrument

- ServiceNow EnterpriseOps-Gym, the dataset revision and four image digests in plan.json.
  Calendar, Drive, Email and Teams, in the official plus_10_tools configuration.
  Only tasks with a single local gym and deterministic database-state checks qualify. Exclude
  the one Teams row that names remove_channel_member, which the pinned image does not expose.
- From the pinned dataset, assign three Calendar seed snapshots and 12 tasks to feasibility.
  The source bank and evaluation candidates use other snapshots. Assign membership by the
  frozen deterministic algorithm, before any model result. Check SHA-256 of seed bytes across
  all three partitions. Use only a newly seeded database for each episode/arm. The partition
  leaves 78 source tasks and 141 possible evaluation tasks.
- Claude Haiku 5.5, native Messages tool calls, low effort, thinking disabled, no explicit
  caching, 28 model turns and up to 1,024 output tokens per turn. Fixed system suffix and
  official per-task catalog, with model-facing tool outputs capped at 12,000 characters.
  No model judge, no model fallback and no invisible generation retries.
- The gym SQL runner and local SQLite must agree on every official predicate. An episode
  succeeds exactly when all predicates pass on the final state. A clean seed that already
  passes all predicates is an instrument error. Provider and instrument errors are missing.
- Separately attempt local GPU feasibility on the same 12 tasks using the installed
  Qwen3.5 9B Q4 model served by Ollama, with its native tool format and one worker. This is a
  separate descriptive baseline with different model and service, and gates no Haiku result.

## Stopping and spending

The 12 Calendar episodes use no notes. Proceed to source capture only if all 12 are scored,
2 to 10 succeed, and cost from the 12 projects to at most USD 20 for 78 source episodes
and up to three runs on every one of the 141 test candidates. A failed gate ends this version.
The independent stage caps are USD 3 for feasibility, USD 5 for source capture, and USD 17
for the paired trial, at most USD 25 total. Book conservative per-call reservations before
dispatch. Report settled usage and any billed uncertainty. Hosted stages use the existing
approved Anthropic scope and this owner's explicit approval of the conditional trial.

## Workflow notes and pairs

Use each successful source episode's first eight distinct operations in order, rendered as
tool and parameter names. Record neither argument values, responses, nor dataset answers
in notes. The ranking uses weighted word overlap of public request text within a domain.
For each target, choose the highest-ranked eligible source note, and one with at least
0.06 lower similarity and similar length and step count. Retain only operations exposed by
the target tool catalog in both notes. Eligibility requires at least two operations from each
of two distinct successful source tasks. Before any target run, freeze the source outcomes,
candidate eligibility and both note texts; run at least 80 eligible tasks across at least
10 initial snapshots and three domains, or stop this version as coverage-limited. Within each
task, run no note, retrieved note, and mismatched note in a fixed pseudorandom order.
Pad the shorter of the two notes at a fixed placement. Audit residual first-request token
differences from actual usage and report them. A mean absolute gap over 12 input tokens is an
instrument concern that blocks a positive transfer interpretation.

## Analysis

- Primary contrast is retrieved minus mismatched, on tasks scored under all three conditions.
  Report paired gain/loss counts, denominators, and a 95% interval by resampling initial
  database clusters within domain (10,000 bootstrap samples, seed 20261204). Record the same
  analysis for retrieved minus none and mismatched minus none as secondary, with no early look.
- Report tools rejected, format errors, truncated observations, turn limits and missing
  episodes by arm. The instrument gate requires at least 95% complete triples and an absolute
  difference of at most 3 percentage points in format-error/turn rate between noted arms.
- A practical positive result requires a primary gain of at least 10 percentage points,
  a lower confidence bound above zero, and positive estimated gain over no note, after the
  instrument gate. A primary interval wholly inside ±10 points supports a small effect on
  this sample; a reliable loss of at least 10 points is adverse. Other valid readings are
  inconclusive. The descriptive pilot gets no transfer verdict.
- Preserve episode outcomes, terminal reasons, tool usage, receipts, and SQLite checksums in
  the lab. Export the protocol, aggregated results, registry decision and artifact hashes.
  No database snapshots, traces, or operational secrets leave the lab.

## Sources

- [Benchmark and scoring code](https://github.com/ServiceNow/EnterpriseOps-Gym/tree/271f2c357f763376997dfd16807fcde2474ae41b)
- [Pinned public dataset](https://huggingface.co/datasets/ServiceNow-AI/EnterpriseOps-Gym/tree/c8e538eae8a6205294f0a86675fefdc1fac408f6)
- [Adjacent Skills result and transfer limitations](https://arxiv.org/html/2611.01386v1)


Local data and implementation are fixed by freeze.json. The owner decision is recorded in
[issue 307](https://github.com/krapcys1-maker/adaptive-agent-memory-research/issues/307).
