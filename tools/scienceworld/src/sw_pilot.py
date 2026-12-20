r"""Pilot of #182: is Qwen3-4B above the floor on ScienceWorld, and a first look at walkthroughs there.

    python sw_pilot.py pick    --dev runs/dev.jsonl --bank runs/train.jsonl --out runs/pilot_units.jsonl \
                               [--per-type 1] [--seeds 0]
    python sw_pilot.py run     --units runs/pilot_units.jsonl --bank runs/train.jsonl --out runs/pilot.jsonl \
                               --server http://127.0.0.1:8001 [--arms none placebo mismatched retrieved_task] [--seeds 0]
    python sw_pilot.py summary --results runs/pilot.jsonl [--out runs/pilot.md]

`runs/train.jsonl` and `runs/dev.jsonl` are the outputs of `sw_tools.py survey`. `run` needs scienceworld==1.2.3,
Java and a vLLM server of the model (see README.md); `pick` and `summary` need neither.

`pick` takes, for each task type, the `dev` variations whose gold path both replays solved and that no model has played
before (sciworld.PLAYED_BEFORE), ordered by a sha256 of (PICK_SALT, task, variation), and keeps the first
`--per-type` for which no walkthrough the memory would show at any of `--seeds` has exactly the actions of the
variation's gold path. The rule uses no model output. `run` refuses units checked against another bank or other seeds.

Arms (the block is chosen once per episode and shown at every step, as in the lab's ALFWorld runner):

- none: no block;
- retrieved_task: the two `train` walkthroughs whose goal is most similar to this variation's goal (experience_memory,
  k = 2, goal Jaccard, walkthrough_v5b format), under a token budget (MEMORY_TOKEN_BUDGET): the lower-ranked
  walkthrough is dropped whole if the block is over it, and both if the first alone is over it (then the prompt is the
  no-memory prompt);
- placebo: neutral filler in the same layout, token-matched to the retrieved_task block of the same variation and seed
  (the filler arm of #182);
- mismatched: real `train` walkthroughs of another ScienceWorld topic (sciworld.TOPIC), as many as the retrieved_task
  block shows and about as long (the rule of the lab's ALFWorld runner, `mismatched_items`; see mismatched_block).
  The format of a walkthrough without its content: the placebo changed the answer format in the pilot.

Each row counts the invalid moves that name an action (not the "None" of an untagged answer), how many of them are
exactly an action of a walkthrough the episode was shown, and how many are exactly an action of the walkthroughs
retrieved_task shows for the same variation and seed. The last count is taken in every arm, so in the arms that do not
see those walkthroughs it is the chance level.

`summary` gives the per-arm results, split by two-choice task types (sciworld.TWO_CHOICE: a lucky pick can win) and by
ExpRAG difficulty, with the mean best score next to success; the none arm's verdict (floor, middle or ceiling, by
VERDICT); the copied invalid moves; and, marked as exploratory, paired differences between the arms on the same
variations and seeds.
"""
from __future__ import annotations

import argparse
import collections
import gzip
import hashlib
import itertools
import json
import sys
import time
import urllib.error
import urllib.request
from concurrent.futures import ProcessPoolExecutor, as_completed
from dataclasses import dataclass
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import sciworld as W  # noqa: E402
import sw_tools as T  # noqa: E402

em = W.em

MODEL = "Qwen/Qwen3-4B-Instruct-2507-FP8"
MODEL_REVISION = "8591804019c8b22094c3b5b4454e0edc05dffc98"
ARMS = ("none", "placebo", "mismatched", "retrieved_task")
PICK_SALT = "aamr-182-scienceworld-pilot"

# Sampling and prompt as the lab's ALFWorld runner (tools/alfworld_ladder/agent.py, V5B); memory budget is new here.
CFG = {
    "temperature": 0.7,
    "max_tokens": 2048,
    "min_tokens": 8,
    "format_reminder": True,
    "history_length": 50,
    "k": 2,
    "memory_token_budget": 16000,   # with --max-model-len 40960: block + 50 steps of history + answer fit
    "episode_timeout": 5400,
}
MEMORY_TOKEN_BUDGET = CFG["memory_token_budget"]
# The library's placebo stops at 399 filler lines (about 3,300 tokens of Qwen3, enough for ALFWorld). ScienceWorld
# blocks reach the 16,000-token budget, so the filler may grow to 3,000 lines (about 25,000 tokens). The rule is
# otherwise the same.
PLACEBO_MAX_LINES = 3000

# ExpRAG (Palmeira Ferraz et al. 2026, arXiv 2603.18272), appendix B.6, Table 7: steps per ScienceWorld task, set from
# the steps of the rule-based expert; every other task has 50. An episode not solved within its budget is a failure.
STEP_BUDGETS = {
    "mendelian-genetics-known-plant": 150, "mendelian-genetics-unknown-plant": 150, "boil": 120, "freeze": 90,
    "grow-fruit": 80, "change-the-state-of-matter-of": 70, "inclined-plane-determine-angle": 70,
    "inclined-plane-friction-unnamed-surfaces": 70, "melt": 70,
}
DEFAULT_BUDGET = 50

# Verdict on the none arm's success rate s: floor if s < 0.10, ceiling if s > 0.85, else middle.
VERDICT = (0.10, 0.85)

# The mismatched arm, as `mismatched_items` in tools/alfworld_ladder/agent.py: a set of walkthroughs within 3% of the
# retrieved_task block's tokens is close enough; the least similar quarter (at least 20 walkthroughs) is searched
# first, then the least similar half.
MISMATCH_TOL = 0.03
MISMATCH_MIN_POOL = 20
MISMATCH_MAX_ITEMS = 8       # ScienceWorld only: see mismatched_block

# Exploratory paired differences in the summary, (arm, minus arm).
COMPARISONS = (("retrieved_task", "none"), ("retrieved_task", "placebo"), ("retrieved_task", "mismatched"),
               ("mismatched", "placebo"), ("placebo", "none"))

# AdaMEM's ALFWorld templates (yunx-z/AdaMEM, Apache-2.0), as the lab uses them, with three changes for ScienceWorld:
# the environment's name; the task in both templates, because ScienceWorld's first observation does not contain it;
# and the game's action forms for the episode in place of ALFWorld's admissible actions of the step.
TEMPLATE_NO_HIS = """
You are an expert agent operating in the ScienceWorld environment. Your task is to: {task_description}
Your current observation is: {current_observation}
Your action forms are: [{action_forms}], where OBJ is an object and LOC is a location. Focusing on the wrong object ends the task.
"""
TEMPLATE = """
You are an expert agent operating in the ScienceWorld environment. Your task is to: {task_description}
Prior to this step, you have already taken {step_count} step(s). Below are the most recent {history_length} observations and the corresponding actions you took: {action_history}
You are now at step {current_step} and your current observation is: {current_observation}
Your action forms are: [{action_forms}], where OBJ is an object and LOC is a location. Focusing on the wrong object ends the task.
"""
# The game lists "go OBJ" and "teleport OBJ"; its gold paths write "go to <room>" and the parser takes "teleport to".
FORM_TEXT = {"go OBJ": "go to LOC", "teleport OBJ": "teleport to LOC"}


def budget(task: str) -> int:
    return STEP_BUDGETS.get(task, DEFAULT_BUDGET)


def _h(*parts) -> int:
    return int(hashlib.sha256("|".join(map(str, parts)).encode()).hexdigest()[:12], 16)


def forms_text(forms) -> str:
    return "\n ".join(f"'{FORM_TEXT.get(f, f)}'" for f in forms)


def history_of(start: W.Start, moves: list) -> list:
    """(observation before the action, action) for every step so far."""
    before = [start.observation] + [m.turn.observation for m in moves[:-1]]
    return [(o, m.turn.action) for o, m in zip(before, moves)]


def build_prompt(start: W.Start, moves: list, observation: str, forms, block: em.MemoryBlock | None, *,
                 history_length: int = CFG["history_length"], format_reminder: bool = CFG["format_reminder"]) -> str:
    """The prompt of one step: the template, then the memory wrapper (or the plain action instruction), then the
    format reminder, as `experience_memory.prompt_suffix`."""
    if not moves:
        head = TEMPLATE_NO_HIS.format(task_description=start.goal, current_observation=observation,
                                      action_forms=forms_text(forms))
    else:
        hist = history_of(start, moves)
        recent = hist[-history_length:]
        first = len(hist) - len(recent)
        lines = "\n".join(f"[Observation {first + j + 1}: '{o}', Action {first + j + 1}: '{a}']"
                          for j, (o, a) in enumerate(recent))
        head = TEMPLATE.format(task_description=start.goal, step_count=len(hist), history_length=len(recent),
                               action_history=lines, current_step=len(hist) + 1, current_observation=observation,
                               action_forms=forms_text(forms))
    return head + em.prompt_suffix(block, format_reminder=format_reminder)


# --- model server -----------------------------------------------------------------------------------------------
class ServerError(RuntimeError):
    """The server failed on every attempt: the episode is an error (run again), never an unsolved result."""


@dataclass(frozen=True)
class Reply:
    text: str
    prompt_tokens: int
    completion_tokens: int
    empty_retries: int
    finish_reason: str | None


class Server:
    """A vLLM OpenAI-compatible server: chat as the lab's ALFWorld runner, token counts from /tokenize."""

    def __init__(self, base_url: str, model: str = MODEL, cfg: dict | None = None, retry_wait: float = 5.0) -> None:
        self.base_url, self.model, self.cfg, self.retry_wait = base_url.rstrip("/"), model, dict(cfg or CFG), retry_wait

    def _post(self, path: str, body: dict, timeout: float) -> dict:
        req = urllib.request.Request(self.base_url + path, method="POST", data=json.dumps(body).encode(),
                                     headers={"Content-Type": "application/json"})
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return json.load(r)

    def models(self) -> list:
        with urllib.request.urlopen(self.base_url + "/v1/models", timeout=30) as r:
            return [m["id"] for m in json.load(r)["data"]]

    def count_tokens(self, text: str) -> int:
        return int(self._post("/tokenize", {"model": self.model, "prompt": text}, 60)["count"])

    def chat(self, prompt: str, seed: int) -> Reply:
        """Empty answers are retried with a new seed and counted. An empty reply is returned only if every attempt
        answered and all four answers were empty; if any attempt failed, ServerError, so that a server outage never
        counts as an untagged step."""
        body = {"model": self.model, "messages": [{"role": "user", "content": prompt}],
                "temperature": self.cfg["temperature"], "max_tokens": self.cfg["max_tokens"],
                "min_tokens": self.cfg["min_tokens"], "seed": seed}
        empty, last = 0, None
        for attempt in range(4):
            try:
                j = self._post("/v1/chat/completions", body, 600)
                text = j["choices"][0]["message"]["content"] or ""
                if text.strip():
                    u = j["usage"]
                    return Reply(text, u["prompt_tokens"], u["completion_tokens"], empty,
                                 j["choices"][0].get("finish_reason"))
                empty += 1
                body["seed"] = seed + 7919 * (attempt + 1)
            except (urllib.error.URLError, OSError, KeyError, ValueError) as e:
                last = e
                time.sleep(self.retry_wait * (attempt + 1))
        if last is not None:
            raise ServerError(f"model server failed {4 - empty} of 4 times ({empty} empty answers): {last!r}"[:300])
        return Reply("", 0, 0, empty, None)


# --- memory -----------------------------------------------------------------------------------------------------
def load_bank(rows) -> em.ExperienceBank:
    """The train walkthroughs of a survey that both replays solved. Any other split is refused."""
    items = []
    for r in rows:
        if r["split"] != "train" or "item" not in r:
            raise ValueError(f"{r['task']}/{r['variation']} is a {r['split']} variation; only train walkthroughs")
        if all(r["solved"]):
            items.append(em.Trajectory.from_dict(r["item"]))
    return em.ExperienceBank(items)


def make_memory(bank: em.ExperienceBank, count_tokens, cfg: dict | None = None) -> em.ExperienceMemory:
    c = cfg or CFG
    return em.ExperienceMemory(bank, k=c["k"], token_budget=c["memory_token_budget"], count_tokens=count_tokens)


def _cache(memory: em.ExperienceMemory, name: str) -> dict:
    return memory.__dict__.setdefault(name, {})


def bank_item(memory: em.ExperienceMemory, item_id: str) -> em.Trajectory:
    items = _cache(memory, "_items_by_id")
    if not items:
        items.update((it.item_id, it) for it in memory.bank)
    return items[item_id]


def item_tokens(memory: em.ExperienceMemory, item: em.Trajectory) -> int:
    """Tokens of one rendered walkthrough, counted once per memory."""
    counts = _cache(memory, "_item_tokens")
    if item.item_id not in counts:
        counts[item.item_id] = memory.count_tokens(memory.formatter.render_item(item))
    return counts[item.item_id]


def retrieved(memory: em.ExperienceMemory, start: W.Start, seed: int) -> em.Shown:
    qid = f"{start.task}/{start.variation}"
    return memory.for_task(start.goal, query_id=qid, query_family=qid, seed=seed)


def _closest_set(tokens: list, n: int, want: int, layout: int, budget, tie, refused) -> tuple | None:
    """(difference, tie, indices) of the set of `n` pool walkthroughs whose estimated block (their token counts plus
    the layout's) is closest to `want`, or None. One or two: every set is scored. Three or more: the n - 1
    walkthroughs closest to an even share of `want`, then the one that brings the total closest to it."""
    best = None
    if n <= 2:
        combos = itertools.combinations(range(len(tokens)), n)
    else:
        share = (want - layout) / n
        order = sorted(range(len(tokens)), key=lambda i: (abs(tokens[i] - share), tie((i,))))
        fixed = tuple(order[:n - 1])
        combos = (tuple(sorted(fixed + (i,))) for i in order[n - 1:])
    for combo in combos:
        estimate = sum(tokens[i] for i in combo) + layout
        if budget is not None and estimate > budget:
            continue
        diff = abs(estimate - want)
        if best is not None and diff > best[0]:
            continue
        if combo in refused:
            continue
        key = (diff, tie(combo), combo)
        if best is None or key[:2] < best[:2]:
            best = key
    return best


def mismatched_block(memory: em.ExperienceMemory, start: W.Start, target: em.MemoryBlock, seed: int) -> tuple:
    """Real walkthroughs of other topics in the layout of `target` (the retrieved_task block of the same variation and
    seed) and about its length: `mismatched_items` of the lab's ALFWorld runner, with ScienceWorld's topics
    (sciworld.TOPIC) in place of ALFWorld's task types, and one change for walkthrough lengths.

    None if `target` shows nothing (then the prompt is the no-memory prompt, as for the other arms). Candidates: the
    bank's walkthroughs of other topics, ordered by goal similarity to this variation (goal Jaccard), lowest first,
    then by id. As in ALFWorld: as many walkthroughs as `target` shows; every set of the least similar quarter (at
    least MISMATCH_MIN_POOL) is scored by its estimated token count (its walkthroughs' counts plus the layout's)
    against `target`; if none is within MISMATCH_TOL, the least similar half. The change: ScienceWorld's walkthroughs
    differ in length from topic to topic far more than ALFWorld's (a lifespan walkthrough is about 150 tokens, an
    inclined-plane one up to 20,000), so if no set of that size in the half is within MISMATCH_TOL either, sets of 1 to
    MISMATCH_MAX_ITEMS walkthroughs from the half are tried, and the closest is used (among those within MISMATCH_TOL,
    the one whose size is nearest to `target`'s). Length goes before the number of walkthroughs, because the filler's
    length is what the placebo matches and what can change the answer format. The pool never goes beyond the least
    similar half, so the walkthroughs stay unrelated; the real difference is logged. No block over the memory's token
    budget is used. Ties are broken by a sha256 of (variation, seed, ids)."""
    n = len(target.item_ids)
    want = target.n_tokens if target.n_tokens is not None else memory.count_tokens(target.text)
    record = {"shown": [], "matched_to": list(target.item_ids), "dropped_for_budget": list(target.dropped_ids),
              "topics": [], "pool": None, "block_tokens": 0, "target_tokens": want if n else 0, "length_diff": None}
    if n == 0:
        return None, record
    if memory.count_tokens is None:
        raise ValueError("the mismatched arm needs count_tokens (the tokenizer of the model under test)")
    topic = W.TOPIC[start.task]
    other = sorted((it for it in memory.bank if W.TOPIC.get(it.task_type) != topic),
                   key=lambda it: (em.goal_jaccard(start.goal, it.goal), it.item_id))
    if len(other) < n:
        raise ValueError(f"the mismatched arm needs {n} walkthroughs of other topics; the bank has {len(other)}")
    fmt, budget, unit = memory.formatter, memory.token_budget, f"{start.task}/{start.variation}"
    pools = {"quarter": other[:max(MISMATCH_MIN_POOL, len(other) // 4)],
             "half": other[:max(MISMATCH_MIN_POOL, len(other) // 2)]}
    tokens = [item_tokens(memory, it) for it in pools["half"]]
    one = memory.count_tokens("x")
    layouts = {}

    def layout(size: int) -> int:
        if size not in layouts:
            layouts[size] = memory.count_tokens(fmt.wrap(["x"] * size)) - size * one
        return layouts[size]

    def tie(combo) -> int:
        return _h(unit, seed, "mismatched", *(pools["half"][i].item_id for i in combo))

    refused: set = set()
    while True:
        found, level = None, None
        for level in ("quarter", "half"):
            size = len(pools[level])
            found = _closest_set(tokens[:size], n, want, layout(n), budget, tie, refused)
            if found is not None and found[0] <= MISMATCH_TOL * want:
                break
        if found is None or found[0] > MISMATCH_TOL * want:
            level, tried = "half, other sizes", [] if found is None else [(found, n)]
            for size in range(1, min(MISMATCH_MAX_ITEMS, len(tokens)) + 1):
                if size != n:
                    other_size = _closest_set(tokens, size, want, layout(size), budget, tie, refused)
                    if other_size is not None:
                        tried.append((other_size, size))
            if not tried:
                return None, record                  # no set of other topics fits the budget
            close = MISMATCH_TOL * want              # within it, the size nearest to n; beyond it, the closest
            found, size = min(tried, key=lambda t: (t[0][0] > close, abs(t[1] - n) if t[0][0] <= close else 0,
                                                    t[0][:2]))
            if size == n:
                level = "half"
        items = [pools["half"][i] for i in found[2]]
        text = fmt.wrap([fmt.render_item(it) for it in items])
        tokens_now = memory.count_tokens(text)
        if budget is None or tokens_now <= budget:
            break
        refused.add(found[2])                        # the estimate was under the budget, the real count is not
    block = em.MemoryBlock(text=text, item_ids=tuple(it.item_id for it in items), formatter=fmt.name,
                           n_tokens=tokens_now, target_tokens=want)
    record.update({"shown": list(block.item_ids), "topics": [W.TOPIC[it.task_type] for it in items], "pool": level,
                   "block_tokens": tokens_now, "length_diff": round((tokens_now - want) / max(1, want), 4)})
    return block, record


def choose_memory(memory: em.ExperienceMemory, start: W.Start, arm: str, seed: int) -> tuple:
    """The block of the episode (None for the none arm) and what to log about it."""
    if arm == "none":
        return None, {}
    if arm not in ARMS:
        raise ValueError(f"unknown arm {arm!r}; known: {ARMS}")
    shown = retrieved(memory, start, seed)
    record = shown.log_record()
    if arm == "retrieved_task":
        return (shown.block if shown.block.text else None), record
    if arm == "mismatched":
        return mismatched_block(memory, start, shown.block, seed)
    placebo = em.placebo_block(shown.block, memory.count_tokens, formatter=memory.formatter,
                               max_lines=PLACEBO_MAX_LINES)
    return (placebo if placebo.text else None), {
        "matched_to": record["shown"], "dropped_for_budget": record["dropped_for_budget"],
        "block_tokens": placebo.n_tokens, "target_tokens": placebo.target_tokens}


def walkthrough_actions(memory: em.ExperienceMemory, item_ids) -> set:
    """Every action of the given walkthroughs of the bank, as written there."""
    return {step.action for i in item_ids for step in bank_item(memory, i).steps}


# --- episodes ---------------------------------------------------------------------------------------------------
def run_episode(game: W.Game, server, memory: em.ExperienceMemory, job: dict, cfg: dict | None = None) -> tuple:
    """One episode of one (task, variation, arm, seed). Returns the result row and the transcript."""
    c = cfg or CFG
    task, variation, arm, seed = job["task"], int(job["variation"]), job["arm"], int(job["seed"])
    unit, t0 = f"{task}/{variation}", time.time()
    state: dict = {"block": None, "memory": {}, "forms": [], "replies": [], "own": set(), "reference": set()}

    def answer(start, moves, observation):
        if time.time() - t0 > c["episode_timeout"]:
            raise TimeoutError(f"episode over {c['episode_timeout']} s at step {len(moves)}")
        if not moves:
            if start.split != "dev":
                raise ValueError(f"{unit} is a {start.split} variation; the pilot runs dev variations only")
            state["block"], state["memory"] = choose_memory(memory, start, arm, seed)
            state["forms"] = game.action_forms()
            state["own"] = walkthrough_actions(memory, state["block"].item_ids if state["block"] else ())
            state["reference"] = walkthrough_actions(memory, retrieved(memory, start, seed).block.item_ids)
        prompt = build_prompt(start, moves, observation, state["forms"], state["block"],
                              history_length=c["history_length"], format_reminder=c["format_reminder"])
        reply = server.chat(prompt, _h(unit, arm, seed, len(moves)) % (2 ** 31))
        state["replies"].append(reply)
        return reply.text

    ep = W.play(game, task, variation, answer, budget(task))
    replies, turns = state["replies"], [m.turn for m in ep.moves]
    named = [t for t in turns if t.invalid and t.action != "None"]
    row = {"unit": unit, "task": task, "variation": variation, "split": ep.start.split, "preset": ep.start.preset,
           "difficulty": ep.start.difficulty, "arm": arm, "seed": seed, "end": ep.end, "success": ep.success,
           "score": ep.score, "best_score": best_of({"scores": [t.score for t in turns]}), **ep.counts(),
           "invalid_named": len(named), "invalid_copied": sum(t.action in state["own"] for t in named),
           "invalid_copied_retrieved": sum(t.action in state["reference"] for t in named),
           "max_steps": budget(task), "gold_steps": job.get("gold_steps"),
           "truncated": sum(r.finish_reason == "length" for r in replies),
           "empty_retries": sum(r.empty_retries for r in replies),
           "prompt_tokens_max": max((r.prompt_tokens for r in replies), default=0),
           "tokens": sum(r.prompt_tokens + r.completion_tokens for r in replies),
           "memory": state["memory"], "actions": [t.action for t in turns], "scores": [t.score for t in turns],
           "seconds": round(time.time() - t0, 1), "bank": job.get("bank"),
           "settings": {"model": getattr(server, "model", None), "model_revision": job.get("model_revision"),
                        "scienceworld": W.VERSION, **{k: c[k] for k in sorted(c)}}}
    transcript = {"unit": unit, "arm": arm, "seed": seed, "description": ep.start.description,
                  "observation": ep.start.observation, "forms": state["forms"],
                  "steps": [{"answer": m.answer, "action": m.turn.action, "observation": m.turn.observation,
                             "score": m.turn.score, "chosen": m.turn.chosen} for m in ep.moves]}
    return row, transcript


# --- pick -------------------------------------------------------------------------------------------------------
def bank_id(bank: em.ExperienceBank) -> str:
    """A fingerprint of the bank's items, with their whole content, in bank order. Retrieval breaks ties in bank order,
    so another bank (even one walkthrough more) can show other walkthroughs, and a walkthrough with the same id but
    other actions shows other text."""
    return hashlib.sha256("\n".join(json.dumps(item.to_dict(), sort_keys=True) for item in bank).encode()).hexdigest()[:16]


def best_of(row: dict) -> float:
    """The best score of an episode: the largest of the starting score 0 and the scores after each step, so that a game
    that ends on its first action with a wrong focus (score -100) counts 0, not -100. Read from `scores`, so rows of
    earlier versions of this file, which left out the starting score, are counted the same way."""
    return max((0, *row["scores"])) if "scores" in row else max(0, row["best_score"])


def copied_at(memory: em.ExperienceMemory, actions: dict, row: dict, seeds) -> list:
    """The seeds at which one of the walkthroughs retrieved for this dev row (before any token budget, which can only
    drop walkthroughs) has exactly the actions of its gold path. `actions`: item id -> the walkthrough's actions."""
    qid = f"{row['task']}/{row['variation']}"
    return [s for s in seeds
            if any(actions[i] == row["actions"]
                   for i in memory.for_task(row["goal"], query_id=qid, query_family=qid, seed=s).block.item_ids)]


def played_before(task: str, variation: int) -> bool:
    return variation in W.PLAYED_BEFORE.get(task, {}).get("dev", ())


def pick(dev_rows, bank: em.ExperienceBank, per_type: int = 1, seeds=(0,), salt: str = PICK_SALT) -> list:
    """`per_type` dev variations of every task type, by the sha256 order, among those both gold replays solved and
    no model has played before, skipping any whose shown walkthroughs (at any of `seeds`) copy its gold path. The rows
    must come from one survey: one version and preset, each variation once."""
    seeds = sorted(set(seeds))
    checked = {"bank": bank_id(bank), "seeds": seeds}
    memory = em.ExperienceMemory(bank, k=CFG["k"])
    actions = {item.item_id: [step.action for step in item.steps] for item in bank}
    by = collections.defaultdict(list)
    for r in dev_rows:
        if r["split"] != "dev":
            raise ValueError(f"{r['task']}/{r['variation']} is a {r['split']} variation; pick takes dev rows only")
        by[r["task"]].append(r)
    if dev_rows:
        settings = {k: dev_rows[0].get(k) for k in T.SETTINGS}
        why = T.problem(dev_rows, "dev rows", "dev", settings)
        if why is None and settings["scienceworld"] != W.VERSION:
            why = f"dev rows of ScienceWorld {settings['scienceworld']}, not {W.VERSION}"
        if why:
            raise ValueError(why)
    units = []
    for task in sorted(by):
        good = [r for r in by[task] if all(r["solved"]) and not played_before(task, r["variation"])]
        good.sort(key=lambda r: hashlib.sha256(f"{salt}|{task}|{r['variation']}".encode()).hexdigest())
        kept, skipped = [], []
        for r in good:
            if len(kept) == per_type:
                break
            (skipped if copied_at(memory, actions, r, seeds) else kept).append(r)
        for r in kept:
            units.append({"task": task, "variation": r["variation"], "split": "dev", "preset": r["preset"],
                          "difficulty": W.DIFFICULTY[task], "max_steps": budget(task), "gold_steps": r["steps"],
                          "dev_variations": len(by[task]), "gold_solved": len(good),
                          "played_before": sum(played_before(task, x["variation"]) for x in by[task]),
                          "skipped_copies": [x["variation"] for x in skipped], "copy_checked": checked})
    return units


# --- summary ----------------------------------------------------------------------------------------------------
def verdict(rate: float, cut=VERDICT) -> str:
    return "floor" if rate < cut[0] else ("ceiling" if rate > cut[1] else "middle")


def _mean(xs) -> float:
    xs = list(xs)
    return sum(xs) / len(xs) if xs else float("nan")


def _rate(rs) -> str:
    return f"{sum(r['success'] for r in rs)}/{len(rs)} = {_mean(r['success'] for r in rs):.3f}" if rs else "-"


def _best(rs) -> str:
    return f"{_mean(best_of(r) for r in rs):.1f}" if rs else "-"


def kind(task: str) -> str:
    return "two-choice" if task in W.TWO_CHOICE else "other"


def run_of(row: dict) -> tuple:
    """What makes rows comparable: the settings (model, revision, ScienceWorld version, sampling), the preset and the
    bank's fingerprint."""
    return json.dumps(row.get("settings"), sort_keys=True), row.get("preset"), row.get("bank")


def summarize(rows: list) -> str:
    runs = {run_of(r) for r in rows}
    if len(runs) > 1:
        raise ValueError(f"the rows come from {len(runs)} runs with other settings, presets or banks; "
                         "summarize each run on its own")
    out = []
    arms = [a for a in ARMS if any(r["arm"] == a for r in rows)]
    by_arm = {a: [r for r in rows if r["arm"] == a] for a in arms}
    out.append("## Per arm\n")
    out.append("| arm | episodes | solved | success | mean score | mean best score | mean steps | invalid share | "
               "untagged share | ended early | step limit |")
    out.append("|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|")
    for a in arms:
        rs = by_arm[a]
        steps = sum(r["steps"] for r in rs)
        out.append(f"| {a} | {len(rs)} | {sum(r['success'] for r in rs)} | {_mean(r['success'] for r in rs):.3f} | "
                   f"{_mean(r['score'] for r in rs):.1f} | {_mean(best_of(r) for r in rs):.1f} | "
                   f"{_mean(r['steps'] for r in rs):.1f} | {sum(r['invalid'] for r in rs) / max(1, steps):.3f} | "
                   f"{sum(r['untagged'] for r in rs) / max(1, steps):.3f} | "
                   f"{sum(r['end'] == 'ended' for r in rs)} | {sum(r['end'] == 'step_limit' for r in rs)} |")
    out.append("\n## Two-choice and other task types\n")
    out.append(f"Two-choice: the {len(W.TWO_CHOICE)} task types that end with a pick between two boxes or two inclined "
               "planes (sciworld.TWO_CHOICE). A right pick scores 100 whether or not the measurement was done.\n")
    out.append("| arm | two-choice: solved | two-choice: mean best score | other: solved | other: mean best score |")
    out.append("|---|---:|---:|---:|---:|")
    for a in arms:
        two = [r for r in by_arm[a] if kind(r["task"]) == "two-choice"]
        rest = [r for r in by_arm[a] if kind(r["task"]) == "other"]
        out.append(f"| {a} | {_rate(two)} | {_best(two)} | {_rate(rest)} | {_best(rest)} |")
    out.append("\n## By ExpRAG difficulty (task-type grouping, not the `easy` preset)\n")
    out.append("| arm | easy: solved | easy: mean best score | hard: solved | hard: mean best score |")
    out.append("|---|---:|---:|---:|---:|")
    for a in arms:
        cells = []
        for d in ("easy", "hard"):
            rs = [r for r in by_arm[a] if r["difficulty"] == d]
            cells += [_rate(rs), _best(rs)]
        out.append(f"| {a} | " + " | ".join(cells) + " |")
    if "none" in by_arm:
        rs = by_arm["none"]
        rate = _mean(r["success"] for r in rs)
        rest = [r for r in rs if kind(r["task"]) == "other"]
        out.append(f"\n## Verdict (none arm only)\n\nsuccess {_rate(rs)}: **{verdict(rate)}** (floor below "
                   f"{VERDICT[0]}, ceiling above {VERDICT[1]}). Without the two-choice task types: {_rate(rest)}.")
    if any("invalid_named" in r for r in rows):
        out.append("\n## Invalid moves that copy a walkthrough\n")
        out.append("Invalid moves that name an action (not the \"None\" of an untagged answer), and how many of them are "
                   "exactly an action of a walkthrough: of the block the episode was shown, and of the two "
                   "walkthroughs retrieved_task shows for the same variation and seed. In the arms that do not see "
                   "those two, the second count is the chance level.\n")
        out.append("| arm | invalid moves naming an action | copy a shown walkthrough | games | copy the retrieved "
                   "walkthroughs | games |")
        out.append("|---|---:|---:|---:|---:|---:|")
        for a in arms:
            rs = [r for r in by_arm[a] if "invalid_named" in r]
            if not rs:                                   # rows written before these counts existed
                out.append(f"| {a} | - | - | - | - | - |")
                continue
            out.append(f"| {a} | {sum(r['invalid_named'] for r in rs)} | {sum(r['invalid_copied'] for r in rs)} | "
                       f"{sum(r['invalid_copied'] > 0 for r in rs)} | "
                       f"{sum(r['invalid_copied_retrieved'] for r in rs)} | "
                       f"{sum(r['invalid_copied_retrieved'] > 0 for r in rs)} |")
    pairs_of = {}
    for arm, other in COMPARISONS:
        if arm in by_arm and other in by_arm:
            key = {(r["unit"], r["seed"]): r for r in by_arm[arm]}
            pairs_of[(arm, other)] = [(key[(r["unit"], r["seed"])], r) for r in by_arm[other]
                                      if (r["unit"], r["seed"]) in key]
    if pairs_of:
        out.append("\n## Paired differences: exploratory, a first look (no interval, no verdict)\n")
        out.append("| comparison | task types | pairs | success difference | mean score difference | "
                   "mean best score difference |")
        out.append("|---|---|---:|---:|---:|---:|")
        for (arm, other), pairs in pairs_of.items():
            for scope in ("all", "two-choice", "other"):
                ps = [(x, y) for x, y in pairs if scope == "all" or kind(x["task"]) == scope]
                if not ps:
                    continue
                out.append(f"| {arm} - {other} | {scope} | {len(ps)} | "
                           f"{_mean(int(x['success']) - int(y['success']) for x, y in ps):+.3f} | "
                           f"{_mean(x['score'] - y['score'] for x, y in ps):+.1f} | "
                           f"{_mean(best_of(x) - best_of(y) for x, y in ps):+.1f} |")
    out.append("\n## Per variation\n")
    out.append("Gold steps: the length of the variation's gold path in 1.2.3. It can be over the step budget, because the "
               "gold path measures temperatures or watches the inclined plane one step at a time, where `wait` skips "
               "ahead.\n")
    out.append("| variation | difficulty | preset | max steps | gold steps | arm | seed | end | score | steps | invalid | "
               "memory shown (train) | block tokens |")
    out.append("|---|---|---|---:|---:|---|---:|---|---:|---:|---:|---|---:|")
    order = {a: i for i, a in enumerate(ARMS)}
    for r in sorted(rows, key=lambda r: (r["task"], r["variation"], r["seed"], order.get(r["arm"], 9))):
        mem = r.get("memory") or {}
        shown, matched = mem.get("shown", []), mem.get("matched_to", [])
        if r["arm"] == "retrieved_task":
            label = ", ".join(shown)
        elif r["arm"] == "placebo" and matched:
            label = f"filler for {', '.join(matched)}"
        elif r["arm"] == "mismatched" and shown:
            label = f"{', '.join(shown)} (other topics, for {', '.join(matched)})"
        else:
            label = ""
        out.append(f"| {r['unit']} | {r['difficulty']} | {r['preset']} | {r['max_steps']} | {r.get('gold_steps', '')} "
                   f"| {r['arm']} | {r['seed']} "
                   f"| {r['end']} | {r['score']} | {r['steps']} | {r['invalid']} | {label} | "
                   f"{mem.get('block_tokens', 0) or 0} |")
    return "\n".join(out) + "\n"


# --- command line -----------------------------------------------------------------------------------------------
def read(path) -> list:
    return [json.loads(line) for line in Path(path).read_text(encoding="utf-8").splitlines() if line.strip()]


_W: dict = {}


def _init(bank_path: str, server_url: str, model: str, preset: str, cfg: dict) -> None:
    _W["game"] = W.open_game(preset=preset)
    _W["server"] = Server(server_url, model, cfg)
    _W["memory"] = make_memory(load_bank(read(bank_path)), _W["server"].count_tokens, cfg)
    _W["cfg"], _W["preset"] = cfg, preset


def _work(job: dict) -> dict:
    try:
        row, transcript = run_episode(_W["game"], _W["server"], _W["memory"], job, _W["cfg"])
        return {"row": row, "transcript": transcript}
    except Exception as e:  # an error is never a result: it is reported and the job runs again next time
        try:
            _W["game"].close()
        except Exception:
            pass
        _W["game"] = W.open_game(preset=_W["preset"])  # a fresh game for the next job of this worker
        return {"error": f"{job['task']}/{job['variation']} {job['arm']} seed {job['seed']}: {e!r}"[:400]}


def repeated(name: str, values: list) -> str | None:
    """A refusal if a value is given twice: the same episode would be played and counted twice."""
    twice = sorted({v for v in values if values.count(v) > 1}, key=str)
    return f"refusing: {name} {', '.join(map(str, twice))} given more than once" if twice else None


def cmd_pick(a) -> int:
    why = repeated("seed", a.seeds)
    if why:
        print(why)
        return 2
    bank_rows = read(a.bank)
    dev_rows = read(a.dev)
    if dev_rows:
        why = T.problem(bank_rows, a.bank, "train", {k: dev_rows[0].get(k) for k in T.SETTINGS})
        if why:
            print(f"refusing: {why}")
            return 2
    units = pick(dev_rows, load_bank(bank_rows), a.per_type, a.seeds)
    Path(a.out).write_text("".join(json.dumps(u) + "\n" for u in units), encoding="utf-8", newline="\n")
    print("| variation | difficulty | preset | max steps | gold steps | gold-solved dev variations | played before | "
          "skipped as copied |")
    print("|---|---|---|---:|---:|---:|---:|---|")
    for u in units:
        print(f"| {u['task']}/{u['variation']} | {u['difficulty']} | {u['preset']} | {u['max_steps']} | "
              f"{u['gold_steps']} | {u['gold_solved']} of {u['dev_variations']} | {u['played_before']} | "
              f"{', '.join(map(str, u['skipped_copies'])) or '-'} |")
    if units:
        print(f"copy check: bank {units[0]['copy_checked']['bank']}, seeds {units[0]['copy_checked']['seeds']}")
    return 0


def cmd_run(a) -> int:
    for name, values in (("seed", a.seeds), ("arm", a.arms)):
        why = repeated(name, values)
        if why:
            print(why)
            return 2
    units = read(a.units)
    for u in units:
        if u["split"] != "dev":
            print(f"refusing: {u['task']}/{u['variation']} is a {u['split']} variation")
            return 2
        if u["preset"] != a.preset:
            print(f"refusing: {u['task']}/{u['variation']} was picked with preset {u['preset']!r}, not {a.preset!r}")
            return 2
        if played_before(u["task"], u["variation"]):
            print(f"refusing: {u['task']}/{u['variation']} was played by a model before (sciworld.PLAYED_BEFORE)")
            return 2
    bank_rows = read(a.bank)
    why = T.problem(bank_rows, a.bank, "train", {"scienceworld": W.VERSION, "preset": a.preset})
    if why:
        print(f"refusing: {why}")
        return 2
    fingerprint = bank_id(load_bank(bank_rows))
    for u in units:
        checked = u.get("copy_checked") or {}
        if checked.get("bank") != fingerprint or not set(a.seeds) <= set(checked.get("seeds", ())):
            print(f"refusing: {u['task']}/{u['variation']} was checked for copied walkthroughs with bank "
                  f"{checked.get('bank')} and seeds {checked.get('seeds')}, not bank {fingerprint} and seeds {a.seeds}; "
                  "run pick again with this bank and these seeds")
            return 2
    cfg = dict(CFG)
    out = Path(a.out)
    old = read(out) if out.exists() else []
    want = run_of({"settings": {"model": a.model, "model_revision": a.model_revision, "scienceworld": W.VERSION,
                                **{k: cfg[k] for k in sorted(cfg)}}, "preset": a.preset, "bank": fingerprint})
    for r in old:
        if run_of(r) != want:
            print(f"refusing: {out} already holds {r['unit']} {r['arm']} seed {r['seed']} played with other settings, "
                  f"preset or bank ({run_of(r)}, not {want}); write this run to another file")
            return 2
    server = Server(a.server, a.model, cfg)
    if a.model not in server.models():
        print(f"refusing: the server at {a.server} does not serve {a.model}")
        return 2
    done = {(r["unit"], r["arm"], r["seed"]) for r in old}
    jobs = [{"task": u["task"], "variation": u["variation"], "arm": arm, "seed": s, "model_revision": a.model_revision,
             "gold_steps": u.get("gold_steps"), "bank": fingerprint}
            for u in units for s in a.seeds for arm in a.arms
            if (f"{u['task']}/{u['variation']}", arm, s) not in done]
    print(f"{len(units)} variations x {len(a.arms)} arms x {len(a.seeds)} seeds; {len(done)} done, {len(jobs)} to run",
          flush=True)
    errors, n, t0 = 0, 0, time.time()
    with ProcessPoolExecutor(a.workers, initializer=_init,
                             initargs=(a.bank, a.server, a.model, a.preset, cfg)) as pool, \
            open(out, "a", encoding="utf-8", newline="\n") as f:
        futures = [pool.submit(_work, j) for j in jobs]
        for fut in as_completed(futures):
            res = fut.result()
            if "error" in res:
                errors += 1
                print("episode error:", res["error"], file=sys.stderr, flush=True)
                continue
            f.write(json.dumps(res["row"]) + "\n")
            f.flush()
            if a.transcripts:
                with gzip.open(a.transcripts, "at", encoding="utf-8") as g:
                    g.write(json.dumps(res["transcript"]) + "\n")
            n += 1
            print(f"{n}/{len(jobs)} {res['row']['unit']} {res['row']['arm']} in {time.time() - t0:.0f} s", flush=True)
    print(f"done: {n} episodes, {errors} errors (run again to retry them)")
    return 0 if errors == 0 else 3


def cmd_summary(a) -> int:
    try:
        text = summarize(read(a.results))
    except ValueError as e:
        print(f"refusing: {e}")
        return 2
    if a.out:
        Path(a.out).write_text(text, encoding="utf-8", newline="\n")
    print(text, end="")
    return 0


def main(argv=None) -> int:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = p.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("pick")
    s.add_argument("--dev", required=True)
    s.add_argument("--out", required=True)
    s.add_argument("--bank", required=True, help="train survey rows, the same file `run` will get")
    s.add_argument("--per-type", type=int, default=1)
    s.add_argument("--seeds", nargs="+", type=int, default=[0], help="the seeds `run` will use")
    r = sub.add_parser("run")
    r.add_argument("--units", required=True)
    r.add_argument("--bank", required=True, help="train survey rows (sw_tools.py survey --split train)")
    r.add_argument("--out", required=True)
    r.add_argument("--server", required=True)
    r.add_argument("--model", default=MODEL)
    r.add_argument("--model-revision", default=MODEL_REVISION)
    r.add_argument("--preset", choices=sorted(W.PRESETS), default="easy")
    r.add_argument("--arms", nargs="+", choices=ARMS, default=list(ARMS))
    r.add_argument("--seeds", nargs="+", type=int, default=[0])
    r.add_argument("--workers", type=int, default=8)
    r.add_argument("--transcripts", help="also append every episode's answers and observations here (.jsonl.gz)")
    m = sub.add_parser("summary")
    m.add_argument("--results", required=True)
    m.add_argument("--out")
    a = p.parse_args(argv)
    return {"pick": cmd_pick, "run": cmd_run, "summary": cmd_summary}[a.cmd](a)


if __name__ == "__main__":
    sys.exit(main())
