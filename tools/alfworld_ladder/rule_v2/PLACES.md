# Rule plus typical places (#404)

The plan, its review and the decision rule are in
[#404](https://github.com/krapcys1-maker/adaptive-agent-memory-research/issues/404).

`src/places_agent.py` runs the #404 test on the same 300 games. It adds two arms:

- `rule_places`: the frozen rule of the task type, then one sentence with the places;
- `places_only`: only that sentence.

The sentence is the same in both arms: "Places where the object named in the task was most often found in the expert
solutions, most frequent first: …". The list comes from `data/place_lists.json`, which `src/place_lists.py` builds
from the 350 V6 bank walkthroughs only. For each object type, the receptacle types it was taken from are ranked by the
number of walkthroughs that took it there. Ties go to the bank observations of that object in each type, then to the
name. The first three form the list. The two games whose object the bank never takes get no sentence. There,
`rule_places` shows the `type_rule` block and `places_only` the `placebo` block.

Both arms are padded with the V6 filler to the `retrieved_task` length. `places_agent.py` imports `rule_agent.py`
unchanged, and its `run` works like the one of `stale_agent.py`. The batch has both new arms with seeds 1 and 2 on
all 300 games. It also has `type_rule` on blocks 10 and 14 with both seeds, to check for drift against the #403 run
that gives the other arms.

```bash
cd tools/alfworld_ladder/rule_v2/src
python place_lists.py --out ../data/place_lists.json            # rebuilds the frozen lists byte for byte
python places_agent.py batch --out batch.jsonl                  # 1,280 jobs in block order
python places_agent.py run --batch batch.jsonl --out records.jsonl --data-root "$ALFWORLD_DATA/json_2.1.1" --prompt v6
python places_agent.py summary --records records.jsonl --base-records records-s1.jsonl records-s2.jsonl
```

`summary` applies the decision rule of the plan in #404 to seeds 1 and 2. The `--base-records` are the #403 records
of the same model. `tests/test_alfworld_ladder_places_404.py` (CPU only) checks:
- the lists against the bank;
- the order and ties;
- the shared sentence;
- the fallback for the two games;
- the length match;
- the decision rule.
