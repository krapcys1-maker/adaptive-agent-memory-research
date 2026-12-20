"""CPU tests of the #182 pilot runner (tools/scienceworld/src/sw_pilot.py): a fake game and a fake model server, no GPU,
no ScienceWorld install, no Java."""
import json
import pathlib
import sys

import pytest

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools" / "scienceworld" / "src"))
sys.path.insert(0, str(ROOT / "tests"))
import sciworld as W  # noqa: E402
import sw_pilot as P  # noqa: E402
from test_scienceworld_adapter import GOLD, FakeScienceWorld  # noqa: E402

em = W.em
TASK = "find-animal"
FORMS = ["activate OBJ", "focus on OBJ", "go OBJ", "look around", "move OBJ to OBJ", "pick up OBJ", "reset task",
         "teleport OBJ", "wait1"]


class Fake(FakeScienceWorld):
    def get_possible_actions(self):
        return list(FORMS)


class FakeServer:
    """Answers from a script; counts tokens as whitespace words."""

    model = P.MODEL

    def __init__(self, actions):
        self.actions, self.prompts, self.seeds = list(actions), [], []

    def chat(self, prompt, seed):
        self.prompts.append(prompt)
        self.seeds.append(seed)
        action = self.actions[len(self.prompts) - 1] if len(self.prompts) <= len(self.actions) else "wait1"
        return P.Reply(f"<think>ok</think><action>{action}</action>", len(prompt.split()), 5, 0, "stop")

    @staticmethod
    def count_tokens(text):
        return len(text.split())


def survey_row(game, variation, solved=(True, True)):
    item, _ = W.walkthrough(game, TASK, variation)
    row = {"task": TASK, "variation": variation, "split": item.metadata["split"], "preset": game.preset,
           "scienceworld": W.VERSION, "goal": item.goal, "steps": len(item.steps), "solved": list(solved)}
    if row["split"] == "train":
        row["item"] = item.to_dict()
    return row


@pytest.fixture
def game():
    return W.Game(Fake())


@pytest.fixture
def memory(game):
    bank = P.load_bank([survey_row(game, 0), survey_row(game, 1)])
    return P.make_memory(bank, FakeServer.count_tokens)


def job(arm, variation=2, seed=0):
    return {"task": TASK, "variation": variation, "arm": arm, "seed": seed, "model_revision": P.MODEL_REVISION,
            "gold_steps": 5}


# --- settings ---------------------------------------------------------------------------------------------------
def test_step_budgets_are_exprag_table_7():
    assert set(P.STEP_BUDGETS) <= set(W.TASKS)
    assert P.budget("mendelian-genetics-unknown-plant") == 150 and P.budget("boil") == 120
    assert P.budget("freeze") == 90 and P.budget("grow-fruit") == 80 and P.budget("melt") == 70
    assert P.budget(TASK) == 50 and P.budget("inclined-plane-friction-named-surfaces") == 50


def test_sampling_is_the_labs():
    assert (P.CFG["temperature"], P.CFG["max_tokens"], P.CFG["min_tokens"]) == (0.7, 2048, 8)
    assert P.CFG["history_length"] == 50 and P.CFG["k"] == 2 and P.CFG["format_reminder"]


# --- adapter additions ------------------------------------------------------------------------------------------
def test_action_forms_leave_out_reset_task(game):
    game.start(TASK, 2)
    assert "reset task" not in game.action_forms() and "teleport OBJ" in game.action_forms()
    text = P.forms_text(game.action_forms())
    assert "'go to LOC'" in text and "'teleport to LOC'" in text and "'focus on OBJ'" in text
    assert "go OBJ" not in text and "reset" not in text


def test_reset_task_is_blocked_and_counted(game):
    game.start(TASK, 2)
    game.step("teleport to outside")
    game.step("focus on dove")
    turn = game.step("Reset  Task")
    assert turn.blocked and turn.invalid and not turn.done and turn.score == 50
    assert turn.observation == W.BLOCKED_REPLY and "Reset  Task" not in game.backend.sent


# --- prompt -----------------------------------------------------------------------------------------------------
def test_first_prompt_has_the_task_observation_and_forms(game):
    start = game.start(TASK, 2)
    p = P.build_prompt(start, [], start.observation, game.action_forms(), None)
    assert f"Your task is to: {start.goal}\n" in p and f"Your current observation is: {start.observation}" in p
    assert "'teleport to LOC'" in p and "Prior to this step" not in p
    assert p.endswith(em.ACTION_INSTR + em.FORMAT_REMINDER) and "Retrieved Experiences" not in p


def test_history_pairs_each_action_with_the_observation_before_it(game):
    start = game.start(TASK, 2)
    moves = []
    for a in ("teleport to outside", "focus on dove", "pick up dove"):
        moves.append(W.Move(f"<action>{a}</action>", True, game.step(a)))
    p = P.build_prompt(start, moves, moves[-1].turn.observation, game.action_forms(), None)
    assert "already taken 3 step(s)" in p and "most recent 3 observations" in p and "now at step 4" in p
    assert f"[Observation 1: '{start.observation}', Action 1: 'teleport to outside']" in p
    assert "[Observation 2: 'You teleport to the outside.', Action 2: 'focus on dove']" in p
    assert "[Observation 3: 'You focus on the dove.', Action 3: 'pick up dove']" in p
    short = P.build_prompt(start, moves, moves[-1].turn.observation, game.action_forms(), None, history_length=2)
    assert "most recent 2 observations" in short and "Observation 1:" not in short and "Action 3: 'pick up dove'" in short


def test_memory_block_goes_in_the_wrapper(game, memory):
    start = game.start(TASK, 2)
    block, _ = P.choose_memory(memory, start, "retrieved_task", 0)
    p = P.build_prompt(start, [], start.observation, game.action_forms(), block)
    assert p.endswith(em.MEMORY_WRAPPER.format(retrieved_exp=block.text) + em.FORMAT_REMINDER)


# --- memory -----------------------------------------------------------------------------------------------------
def test_bank_takes_train_walkthroughs_solved_twice(game):
    bank = P.load_bank([survey_row(game, 0), survey_row(game, 1, solved=(True, False))])
    assert [it.item_id for it in bank] == [f"{TASK}/0"]
    with pytest.raises(ValueError, match="only train"):
        P.load_bank([survey_row(game, 2)])


def test_retrieved_and_placebo_blocks(game, memory):
    start = game.start(TASK, 2)
    assert P.choose_memory(memory, start, "none", 0) == (None, {})
    block, rec = P.choose_memory(memory, start, "retrieved_task", 0)
    assert sorted(block.item_ids) == [f"{TASK}/0", f"{TASK}/1"] and sorted(rec["shown"]) == sorted(block.item_ids)
    assert "focus on dove" in block.text
    filler, frec = P.choose_memory(memory, start, "placebo", 0)
    assert frec["matched_to"] == rec["shown"] and frec["target_tokens"] == FakeServer.count_tokens(block.text)
    assert abs(filler.n_tokens - frec["target_tokens"]) <= 12 and filler.item_ids == ()
    assert "dove" not in filler.text and "Retrieved Item 1:" in filler.text
    with pytest.raises(ValueError, match="unknown arm"):
        P.choose_memory(memory, start, "random_bank", 0)


def test_placebo_can_match_a_long_block():
    long = em.MemoryBlock(text=" ".join(["word"] * 9000), item_ids=("a", "b"), formatter="walkthrough_v5b")
    filler = em.placebo_block(long, FakeServer.count_tokens, max_lines=P.PLACEBO_MAX_LINES)
    assert abs(filler.n_tokens - 9000) <= 12


def test_a_block_over_the_budget_falls_back_to_no_memory(game):
    bank = P.load_bank([survey_row(game, 0), survey_row(game, 1)])
    small = P.make_memory(bank, FakeServer.count_tokens, dict(P.CFG, memory_token_budget=10))
    start = game.start(TASK, 2)
    block, rec = P.choose_memory(small, start, "retrieved_task", 0)
    assert block is None and rec["shown"] == [] and len(rec["dropped_for_budget"]) == 2
    assert P.choose_memory(small, start, "placebo", 0)[0] is None


def other_item(task, i, steps, goal=None):
    """A train walkthrough of another task type, `steps` steps long (word-count tokens grow with it)."""
    return em.Trajectory(item_id=f"{task}/{i}", goal=goal or f"heat the {task} sample number {i} on the stove",
                         task_type=task, family_id=f"{task}/{i}", initial_observation="This room is called the kitchen.",
                         steps=tuple(em.Step(f"wait{j}", "You wait.") for j in range(steps)))


def mixed_memory(game, extra, budget=16000):
    own = [W.walkthrough(game, TASK, v)[0] for v in (0, 1)]
    return em.ExperienceMemory(em.ExperienceBank(own + extra), k=2, token_budget=budget,
                               count_tokens=FakeServer.count_tokens)


def test_mismatched_block_shows_other_topics_of_the_same_length(game):
    extra = [other_item(t, i, n) for i, (t, n) in enumerate(
        [("boil", 3), ("melt", 9), ("use-thermometer", 14), ("grow-plant", 6), ("chemistry-mix", 2),
         ("find-plant", 8), ("find-living-thing", 7)])]           # find-* share find-animal's topic
    memory = mixed_memory(game, extra)
    start = game.start(TASK, 2)
    target = P.retrieved(memory, start, 0).block
    block, rec = P.choose_memory(memory, start, "mismatched", 0)
    assert len(block.item_ids) == len(target.item_ids) == 2
    assert all(W.TOPIC[i.split("/")[0]] != W.TOPIC[TASK] for i in block.item_ids)
    assert rec["shown"] == list(block.item_ids) and rec["matched_to"] == list(target.item_ids)
    assert rec["target_tokens"] == target.n_tokens and rec["block_tokens"] == FakeServer.count_tokens(block.text)
    assert block.n_tokens == rec["block_tokens"] and block.target_tokens == target.n_tokens
    assert "Retrieved Item 1:" in block.text and "dove" not in block.text
    allowed = [it for it in extra if W.TOPIC[it.task_type] != W.TOPIC[TASK]]
    fmt = memory.formatter
    closest = min(abs(FakeServer.count_tokens(fmt.wrap([fmt.render_item(a), fmt.render_item(b)])) - target.n_tokens)
                  for a, b in __import__("itertools").combinations(allowed, 2))
    assert abs(rec["block_tokens"] - target.n_tokens) == closest
    assert P.choose_memory(memory, start, "mismatched", 0) == (block, rec)


def test_mismatched_block_stays_in_the_least_similar_half(game):
    start = game.start(TASK, 2)
    goal = start.goal + " quickly"          # almost the task's goal, but below the task's own walkthroughs
    target = P.retrieved(mixed_memory(game, []), start, 0).block
    fmt = em.get_formatter()
    size = lambda items: FakeServer.count_tokens(fmt.wrap([fmt.render_item(it) for it in items]))
    # Two walkthroughs of another topic with almost the task's goal and the target's length, against 40 dissimilar
    # short ones.
    steps = next(n for n in range(200) if size([other_item("boil", 0, n, goal)] * 2) >= target.n_tokens)
    near = [other_item("boil", 100 + i, steps, goal=goal) for i in range(2)]
    far = [other_item("grow-plant", i, 1) for i in range(40)]
    assert abs(size(near) - target.n_tokens) < abs(size(far[:2]) - target.n_tokens)
    memory = mixed_memory(game, far + near)
    assert P.retrieved(memory, start, 0).block == target          # the task's own walkthroughs are still retrieved
    block, rec = P.choose_memory(memory, start, "mismatched", 0)
    assert set(block.item_ids) <= {it.item_id for it in far} and rec["pool"] == "half, other sizes"
    assert len(block.item_ids) == P.MISMATCH_MAX_ITEMS        # the short ones, as many as allowed, the closest found
    assert rec["length_diff"] == round((block.n_tokens - target.n_tokens) / target.n_tokens, 4)


def test_mismatched_block_changes_the_number_of_walkthroughs_only_for_the_length(game):
    start = game.start(TASK, 2)
    target = P.retrieved(mixed_memory(game, []), start, 0).block
    fmt = em.get_formatter()
    size = lambda items: FakeServer.count_tokens(fmt.wrap([fmt.render_item(it) for it in items]))
    quarter = next(n for n in range(200) if size([other_item("boil", 0, n)] * 4) >= target.n_tokens) - 1
    whole = next(n for n in range(400) if size([other_item("boil", 0, n)]) >= target.n_tokens)
    # Only walkthroughs of about a quarter of the target's length (goals of 0 to 6 more words, so that a set can come
    # within 3%): four of them.
    short = [other_item("boil", 10 * steps + i, steps, goal="heat the boil sample" + " now" * i)
             for steps in (quarter, quarter + 1) for i in range(7)]
    block, rec = P.choose_memory(mixed_memory(game, short), start, "mismatched", 0)
    assert len(block.item_ids) == 4 and abs(rec["length_diff"]) <= P.MISMATCH_TOL and rec["pool"] == "half, other sizes"
    # One walkthrough as long as the target, the others short: the long one alone.
    extra = [other_item("melt", 0, whole)] + [other_item("boil", i, 1) for i in range(5)]
    block, rec = P.choose_memory(mixed_memory(game, extra), start, "mismatched", 0)
    assert block.item_ids == ("melt/0",) and abs(rec["length_diff"]) <= P.MISMATCH_TOL
    # Two of half the length are there as well: two, as the target shows.
    half = next(n for n in range(300) if size([other_item("boil", 0, n)] * 2) >= target.n_tokens)
    extra += [other_item("freeze", i, half) for i in range(2)]
    block, rec = P.choose_memory(mixed_memory(game, extra), start, "mismatched", 0)
    assert len(block.item_ids) == 2 and rec["pool"] in ("quarter", "half") and abs(rec["length_diff"]) <= P.MISMATCH_TOL


def test_mismatched_block_keeps_to_the_budget_and_to_empty_targets(game):
    extra = [other_item("boil", i, n) for i, n in enumerate((1, 2, 30, 31, 32))]
    start = game.start(TASK, 2)
    target = P.retrieved(mixed_memory(game, extra), start, 0).block
    tight = mixed_memory(game, extra, budget=target.n_tokens)
    block, rec = P.choose_memory(tight, start, "mismatched", 0)
    assert block.n_tokens <= target.n_tokens == rec["target_tokens"]
    small = mixed_memory(game, extra, budget=10)
    assert P.choose_memory(small, start, "mismatched", 0) == (None, P.choose_memory(small, start, "mismatched", 0)[1])
    assert P.choose_memory(small, start, "mismatched", 0)[1]["shown"] == []
    with pytest.raises(ValueError, match="other topics"):
        P.choose_memory(mixed_memory(game, extra[:1]), start, "mismatched", 0)


# --- episodes ---------------------------------------------------------------------------------------------------
def test_episode_solved_with_walkthroughs(game, memory):
    server = FakeServer(GOLD)
    row, transcript = P.run_episode(game, server, memory, job("retrieved_task"))
    assert (row["end"], row["success"], row["score"], row["steps"], row["invalid"]) == ("solved", True, 100, 5, 0)
    assert row["split"] == "dev" and row["preset"] == "easy" and row["difficulty"] == "easy"
    assert row["max_steps"] == 50 and row["gold_steps"] == 5 and row["actions"] == GOLD[:5] and row["scores"][-1] == 100
    assert sorted(row["memory"]["shown"]) == [f"{TASK}/0", f"{TASK}/1"]
    assert row["settings"]["model_revision"] == P.MODEL_REVISION and row["settings"]["scienceworld"] == "1.2.3"
    assert all("Retrieved Experiences" in p and "Retrieved Item 1:" in p for p in server.prompts)
    assert len(transcript["steps"]) == 5 and "reset task" not in transcript["forms"]
    assert len(set(server.seeds)) == 5


def test_episode_without_memory_and_step_limit(game, memory):
    server = FakeServer(["look around"] * 60)
    row, _ = P.run_episode(game, server, memory, job("none"))
    assert (row["end"], row["success"], row["steps"], row["memory"]) == ("step_limit", False, 50, {})
    assert not any("Retrieved Experiences" in p for p in server.prompts)


def test_wrong_focus_ends_the_episode(game, memory):
    row, _ = P.run_episode(game, FakeServer(["teleport to outside", "focus on axe"]), memory, job("placebo"))
    assert (row["end"], row["success"], row["score"], row["steps"]) == ("ended", False, -100, 2)
    assert row["memory"]["matched_to"] and "shown" not in row["memory"]


class RawServer(FakeServer):
    """As FakeServer, but an answer given as ("raw", text) is sent without the action tags."""

    def chat(self, prompt, seed):
        reply = super().chat(prompt, seed)
        action = self.actions[len(self.prompts) - 1] if len(self.prompts) <= len(self.actions) else "wait1"
        return P.Reply(action[1], reply.prompt_tokens, 5, 0, "stop") if isinstance(action, tuple) else reply


def test_invalid_moves_that_copy_a_walkthrough_are_counted(game, memory):
    # "move dove to red box" is a walkthrough action, invalid in the hallway; "dance" is in no walkthrough; the raw
    # answer has no tag, so its action is "None" and it is left out.
    actions = ["move dove to red box", "move dove to red box", "dance", ("raw", "I am not sure")] + ["look around"] * 50
    rows = {arm: P.run_episode(game, RawServer(actions), memory, job(arm))[0] for arm in ("none", "retrieved_task")}
    for arm, row in rows.items():
        assert row["invalid"] == 4 and row["invalid_named"] == 3 and row["invalid_copied_retrieved"] == 2
    assert rows["retrieved_task"]["invalid_copied"] == 2 and rows["none"]["invalid_copied"] == 0


def test_seeds_depend_on_variation_arm_seed_and_step(game, memory):
    a, b = FakeServer(GOLD), FakeServer(GOLD)
    P.run_episode(game, a, memory, job("none"))
    P.run_episode(game, b, memory, job("placebo"))
    assert a.seeds != b.seeds and a.seeds[0] == P._h(f"{TASK}/2", "none", 0, 0) % (2 ** 31)


def test_episode_refuses_train_and_test_variations(game, memory):
    with pytest.raises(ValueError, match="dev variations only"):
        P.run_episode(game, FakeServer(GOLD), memory, job("none", variation=0))
    with pytest.raises(W.TestSplitError):
        P.run_episode(game, FakeServer(GOLD), memory, job("none", variation=3))


# --- server -----------------------------------------------------------------------------------------------------
def test_chat_retries_empty_answers_with_a_new_seed(monkeypatch):
    server, bodies = P.Server("http://x", retry_wait=0), []
    replies = iter([{"choices": [{"message": {"content": "  "}}]},
                    {"choices": [{"message": {"content": "<action>wait1</action>"}, "finish_reason": "stop"}],
                     "usage": {"prompt_tokens": 7, "completion_tokens": 3}}])
    monkeypatch.setattr(server, "_post", lambda path, body, timeout: (bodies.append(dict(body)), next(replies))[1])
    r = server.chat("hi", 11)
    assert (r.text, r.prompt_tokens, r.completion_tokens, r.empty_retries) == ("<action>wait1</action>", 7, 3, 1)
    assert [b["seed"] for b in bodies] == [11, 11 + 7919]
    assert bodies[0]["temperature"] == 0.7 and bodies[0]["max_tokens"] == 2048 and bodies[0]["min_tokens"] == 8


def test_chat_raises_when_the_server_is_down(monkeypatch):
    server = P.Server("http://x", retry_wait=0)

    def down(path, body, timeout):
        raise OSError("connection refused")
    monkeypatch.setattr(server, "_post", down)
    with pytest.raises(P.ServerError):
        server.chat("hi", 1)


def test_count_tokens_reads_the_tokenize_count(monkeypatch):
    server = P.Server("http://x")
    monkeypatch.setattr(server, "_post", lambda path, body, timeout: {"count": 42, "tokens": []})
    assert server.count_tokens("some text") == 42


# --- pick and summary -------------------------------------------------------------------------------------------
def dev_row(task, variation, solved=(True, True), steps=9, actions=("look around",)):
    return {"task": task, "variation": variation, "split": "dev", "preset": "easy", "scienceworld": W.VERSION,
            "goal": f"do {task}", "steps": steps, "solved": list(solved), "actions": list(actions)}


@pytest.fixture
def bank_rows(game):
    return [survey_row(game, 0), survey_row(game, 1)]   # both walkthroughs have the actions GOLD[:5]


@pytest.fixture
def bank(bank_rows):
    return P.load_bank(bank_rows)


def test_pick_is_fixed_and_skips_unsolved_gold_paths(bank):
    rows = [dev_row("boil", v) for v in (14, 15, 16)] + [dev_row(TASK, v, solved=(v != 151, True)) for v in (150, 151)]
    units = P.pick(rows, bank, per_type=1)
    assert [u["task"] for u in units] == ["boil", TASK] and units == P.pick(list(reversed(rows)), bank, per_type=1)
    assert units[1]["variation"] == 150 and units[1]["gold_solved"] == 1 and units[1]["dev_variations"] == 2
    assert units[0]["max_steps"] == 120 and units[0]["difficulty"] == "easy" and units[0]["preset"] == "easy"
    assert units[0]["copy_checked"] == {"bank": P.bank_id(bank), "seeds": [0]} and units[0]["skipped_copies"] == []
    assert len(P.pick(rows, bank, per_type=5)) == 4
    with pytest.raises(ValueError, match="dev rows only"):
        P.pick([dict(dev_row("boil", 20), split="test")], bank)
    with pytest.raises(ValueError, match="more than once"):
        P.pick(rows + rows[:1], bank)
    with pytest.raises(ValueError, match="played with"):
        P.pick(rows + [dict(dev_row("boil", 20), preset="none")], bank)
    with pytest.raises(ValueError, match="1.3.0"):
        P.pick([dict(r, scienceworld="1.3.0") for r in rows], bank)


def test_pick_skips_variations_whose_shown_walkthroughs_copy_the_gold_path(bank):
    copy = tuple(GOLD[:5])
    rows = [dev_row(TASK, 150, actions=copy), dev_row(TASK, 151, actions=copy), dev_row(TASK, 152)]
    units = P.pick(rows, bank, per_type=1, seeds=[1, 0])
    assert [u["variation"] for u in units] == [152] and set(units[0]["skipped_copies"]) <= {150, 151}
    assert units[0]["copy_checked"]["seeds"] == [0, 1]
    assert P.pick(rows[:2], bank, per_type=1) == []
    memory = em.ExperienceMemory(bank)
    actions = {i.item_id: [s.action for s in i.steps] for i in bank}
    assert P.copied_at(memory, actions, rows[0], [0, 1, 2]) == [0, 1, 2] and P.copied_at(memory, actions, rows[2], [0]) == []


def test_bank_id_follows_the_bank_and_its_order(bank_rows, bank):
    assert P.bank_id(bank) == P.bank_id(P.load_bank(bank_rows))
    assert P.bank_id(bank) != P.bank_id(P.load_bank(bank_rows[::-1]))
    assert P.bank_id(bank) != P.bank_id(P.load_bank(bank_rows[:1]))


def test_run_refuses_units_checked_with_another_bank_or_seeds(tmp_path, bank_rows, bank):
    units = tmp_path / "units.jsonl"
    units.write_text("".join(json.dumps(u) + "\n" for u in P.pick([dev_row(TASK, 152)], bank)))
    path = tmp_path / "bank.jsonl"
    args = ["run", "--units", str(units), "--bank", str(path), "--out", str(tmp_path / "o"),
            "--server", "http://127.0.0.1:9"]
    path.write_text("".join(json.dumps(r) + "\n" for r in bank_rows[:1]))
    assert P.main(args) == 2                                  # another bank
    path.write_text("".join(json.dumps(r) + "\n" for r in bank_rows))
    assert P.main(args + ["--seeds", "0", "1"]) == 2          # a seed that pick did not check
    with pytest.raises(OSError):                              # the checks pass; nothing listens on port 9
        P.main(args)


def test_pick_and_run_leave_out_variations_played_before(tmp_path, bank):
    task = "test-conductivity"
    units = P.pick([dev_row(task, v) for v in (610, 611, 613)], bank, per_type=3)
    assert [u["variation"] for u in units] == [611] and units[0]["played_before"] == 2
    path = tmp_path / "units.jsonl"
    path.write_text(json.dumps(dict(units[0], variation=610)) + "\n")
    assert P.main(["run", "--units", str(path), "--bank", "b", "--out", str(tmp_path / "o"),
                   "--server", "http://127.0.0.1:9"]) == 2


def test_played_before_is_nias_list():
    """72 test and 14 dev variations, each inside its split (the splits of 1.2.3 are runs of consecutive ids)."""
    assert sum(len(x["test"]) for x in W.PLAYED_BEFORE.values()) == 72
    assert sum(len(x["dev"]) for x in W.PLAYED_BEFORE.values()) == 14
    for task, split in W.PLAYED_BEFORE.items():
        n_train, n_dev, n_test = W.SPLIT_SIZES[task]
        assert all(n_train <= v < n_train + n_dev for v in split["dev"])
        assert all(n_train + n_dev <= v < n_train + n_dev + n_test for v in split["test"])


def result(unit, arm, success, score, seed=0, steps=10, invalid=1, difficulty="easy", shown=(), copied=(0, 0)):
    task, variation = unit.split("/")
    mem = {"none": {}, "retrieved_task": {"shown": list(shown), "block_tokens": 300},
           "placebo": {"matched_to": list(shown), "block_tokens": 301, "target_tokens": 300},
           "mismatched": {"shown": ["boil/9", "melt/4"], "matched_to": list(shown), "block_tokens": 302,
                          "target_tokens": 300}}[arm]
    return {"unit": unit, "task": task, "variation": int(variation), "arm": arm, "seed": seed, "success": success,
            "score": score, "best_score": max(score, 0), "steps": steps, "invalid": invalid, "untagged": 0,
            "end": "solved" if success else "step_limit", "difficulty": difficulty, "preset": "easy",
            "max_steps": 50, "gold_steps": 61, "memory": mem, "invalid_named": invalid,
            "invalid_copied": copied[0], "invalid_copied_retrieved": copied[1]}


def test_verdict_thresholds():
    assert P.verdict(0.0) == "floor" and P.verdict(0.099) == "floor" and P.verdict(0.10) == "middle"
    assert P.verdict(0.85) == "middle" and P.verdict(0.86) == "ceiling"


def test_summary_tables():
    rows = [result("boil/7", "none", False, 20, copied=(0, 1)),
            result("boil/7", "placebo", False, 25, shown=["boil/1", "melt/2"]),
            result("boil/7", "retrieved_task", True, 100, shown=["boil/1", "melt/2"], copied=(1, 1)),
            result("grow-fruit/70", "none", True, 100, difficulty="hard"),
            result("grow-fruit/70", "placebo", True, 100, difficulty="hard", shown=["grow-fruit/3"]),
            result("grow-fruit/70", "retrieved_task", True, 100, difficulty="hard", shown=["grow-fruit/3"]),
            result("use-thermometer/300", "none", True, 100, copied=(0, 2)),
            result("use-thermometer/300", "retrieved_task", False, 30, shown=["use-thermometer/1"], copied=(3, 3))]
    text = P.summarize(rows)
    assert "| none | 3 | 2 | 0.667 | 73.3 |" in text and "**middle**" in text
    assert "Without the two-choice task types: 1/2 = 0.500." in text
    assert "| none | 1/1 = 1.000 | 100.0 | 1/2 = 0.500 | 60.0 |" in text            # two-choice, other
    assert "| none | 1/2 = 0.500 | 60.0 | 1/1 = 1.000 | 100.0 |" in text            # easy, hard
    assert "| retrieved_task - none | all | 3 | +0.000 | +3.3 | +3.3 |" in text
    assert "| retrieved_task - none | two-choice | 1 | -1.000 | -70.0 | -70.0 |" in text
    assert "| retrieved_task - none | other | 2 | +0.500 | +40.0 | +40.0 |" in text
    assert "| retrieved_task - placebo | all | 2 | +0.500 | +37.5 | +37.5 |" in text
    assert "| placebo - none | other | 2 | +0.000 | +2.5 | +2.5 |" in text
    assert "retrieved_task - mismatched" not in text
    assert "| none | 3 | 0 | 0 | 3 | 2 |" in text and "| retrieved_task | 3 | 4 | 2 | 4 | 2 |" in text
    assert "| boil/7 | easy | easy | 50 | 61 | retrieved_task | 0 | solved | 100 | 10 | 1 | boil/1, melt/2 | 300 |" in text
    assert "filler for boil/1, melt/2 | 301 |" in text and "exploratory" in text


def test_summary_with_the_mismatched_arm_and_old_rows():
    rows = [result("boil/7", "placebo", False, 25, shown=["boil/1"]),
            result("boil/7", "mismatched", True, 100, shown=["boil/1"]),
            result("boil/7", "retrieved_task", True, 100, shown=["boil/1"])]
    text = P.summarize(rows)
    assert "| retrieved_task - mismatched | all | 1 | +0.000 | +0.0 | +0.0 |" in text
    assert "| mismatched - placebo | all | 1 | +1.000 | +75.0 | +75.0 |" in text
    assert "| boil/7 | easy | easy | 50 | 61 | mismatched | 0 | solved | 100 | 10 | 1 | boil/9, melt/4 (other topics, " \
           "for boil/1) | 302 |" in text
    old = [{k: v for k, v in r.items() if not k.startswith("invalid_")} | {"invalid": 1} for r in rows]
    assert "copy a walkthrough" not in P.summarize(old) and "| placebo | 1 |" in P.summarize(old)
    assert "| placebo | - | - | - | - | - |" in P.summarize(old[:1] + rows[1:])     # old and new rows together


def test_run_refuses_a_bank_of_other_settings(tmp_path, game):
    units = tmp_path / "units.jsonl"
    units.write_text(json.dumps({"task": TASK, "variation": 2, "split": "dev", "preset": "easy"}) + "\n")
    bank = tmp_path / "bank.jsonl"
    bank.write_text(json.dumps(dict(survey_row(game, 0), preset="none")) + "\n")
    assert P.main(["run", "--units", str(units), "--bank", str(bank), "--out", str(tmp_path / "o"),
                   "--server", "http://127.0.0.1:9"]) == 2


def test_run_refuses_units_outside_dev(tmp_path):
    units = tmp_path / "units.jsonl"
    units.write_text(json.dumps({"task": TASK, "variation": 0, "split": "train", "preset": "easy"}) + "\n")
    assert P.main(["run", "--units", str(units), "--bank", "b", "--out", str(tmp_path / "o"),
                   "--server", "http://127.0.0.1:9"]) == 2
    units.write_text(json.dumps({"task": TASK, "variation": 2, "split": "dev", "preset": "none"}) + "\n")
    assert P.main(["run", "--units", str(units), "--bank", "b", "--out", str(tmp_path / "o"),
                   "--server", "http://127.0.0.1:9"]) == 2


def test_pick_command_writes_units(tmp_path, capsys, bank_rows):
    dev = tmp_path / "dev.jsonl"
    dev.write_text("".join(json.dumps(dev_row("boil", v)) + "\n" for v in (14, 15)))
    bank = tmp_path / "bank.jsonl"
    bank.write_text("".join(json.dumps(r) + "\n" for r in bank_rows))
    args = ["pick", "--dev", str(dev), "--bank", str(bank), "--out", str(tmp_path / "units.jsonl")]
    assert P.main(args) == 0
    units = [json.loads(x) for x in (tmp_path / "units.jsonl").read_text().splitlines()]
    out = capsys.readouterr().out
    assert len(units) == 1 and f"| boil/{units[0]['variation']} | easy | easy | 120 | 9 | 2 of 2 | 0 | - |" in out
    bank.write_text("".join(json.dumps(dict(r, preset="none")) + "\n" for r in bank_rows))
    assert P.main(args) == 2                                  # a bank of other settings than the dev rows


def test_server_over_http():
    """The three endpoints the runner uses, over a real local HTTP connection, in vLLM's response format."""
    import http.server
    import threading

    seen = []

    class Handler(http.server.BaseHTTPRequestHandler):
        def log_message(self, *args):
            pass

        def reply(self, obj):
            data = json.dumps(obj).encode()
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)

        def do_GET(self):
            self.reply({"object": "list", "data": [{"id": P.MODEL, "object": "model"}]})

        def do_POST(self):
            body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
            seen.append((self.path, body))
            if self.path == "/tokenize":
                self.reply({"count": len(body["prompt"].split()), "max_model_len": 40960, "tokens": []})
            else:
                self.reply({"choices": [{"message": {"content": "<action>look around</action>"},
                                         "finish_reason": "stop"}],
                            "usage": {"prompt_tokens": 12, "completion_tokens": 4}})

    httpd = http.server.HTTPServer(("127.0.0.1", 0), Handler)
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    try:
        server = P.Server(f"http://127.0.0.1:{httpd.server_port}/", retry_wait=0)
        assert server.models() == [P.MODEL] and server.count_tokens("a b c") == 3
        r = server.chat("prompt", 5)
        assert (r.text, r.prompt_tokens, r.completion_tokens, r.finish_reason) == ("<action>look around</action>",
                                                                                    12, 4, "stop")
        path, body = seen[-1]
        assert path == "/v1/chat/completions" and body["messages"] == [{"role": "user", "content": "prompt"}]
        assert body["model"] == P.MODEL and body["seed"] == 5
    finally:
        httpd.shutdown()


# --- review of #473 ---------------------------------------------------------------------------------------------
class StartsOutside(Fake):
    """The fake game, but the agent starts next to the axe, so a wrong focus can be its first action."""

    def reset(self):
        observation, info = super().reset()
        self.room = "outside"
        return self.look(), info


def test_best_score_counts_the_starting_score(memory):
    """A game that ends on its first action with a wrong focus scores -100, but its best score is the starting 0."""
    row, _ = P.run_episode(W.Game(StartsOutside()), FakeServer(["focus on axe"]), memory, job("placebo"))
    assert (row["end"], row["score"], row["steps"], row["scores"], row["best_score"]) == ("ended", -100, 1, [-100], 0)
    assert P.best_of({"scores": [-100]}) == 0 and P.best_of({"scores": [25, -100]}) == 25
    assert P.best_of({"best_score": -100}) == 0                # an old row without `scores`


def test_summary_reads_the_best_score_from_the_scores():
    old = dict(result("boil/18", "placebo", False, -100), best_score=-100, scores=[-100])   # as an earlier runner wrote
    rows = [old, result("boil/18", "none", False, -100), result("melt/4", "placebo", True, 100),
            result("melt/4", "none", True, 100)]
    rows[1]["best_score"] = -100
    text = P.summarize(rows)
    line = next(x for x in text.splitlines() if x.startswith("| placebo |"))
    assert "| 50.0 |" in line and "-50.0" not in line


def test_summary_refuses_rows_of_different_runs(tmp_path, capsys):
    a = dict(result("boil/18", "none", False, 0), settings={"model": "m1"}, bank="b1")
    for other in (dict(a, settings={"model": "m2"}), dict(a, preset="none"), dict(a, bank="b2")):
        with pytest.raises(ValueError, match="2 runs"):
            P.summarize([a, dict(other, arm="placebo")])
    path = tmp_path / "rows.jsonl"
    path.write_text(json.dumps(a) + "\n" + json.dumps(dict(a, arm="placebo", bank="b2")) + "\n")
    assert P.main(["summary", "--results", str(path)]) == 2 and "refusing" in capsys.readouterr().out


def test_rows_carry_the_banks_fingerprint(game, memory):
    row, _ = P.run_episode(game, FakeServer(GOLD), memory, dict(job("none"), bank="abc"))
    assert row["bank"] == "abc"


def test_run_resumes_only_a_file_of_the_same_settings_preset_and_bank(tmp_path, bank_rows, bank):
    units = tmp_path / "units.jsonl"
    units.write_text("".join(json.dumps(u) + "\n" for u in P.pick([dev_row(TASK, 152)], bank)))
    path = tmp_path / "bank.jsonl"
    path.write_text("".join(json.dumps(r) + "\n" for r in bank_rows))
    out = tmp_path / "o.jsonl"
    args = ["run", "--units", str(units), "--bank", str(path), "--out", str(out), "--server", "http://127.0.0.1:9"]
    same = {"unit": f"{TASK}/152", "arm": "none", "seed": 0, "preset": "easy", "bank": P.bank_id(bank),
            "settings": {"model": P.MODEL, "model_revision": P.MODEL_REVISION, "scienceworld": W.VERSION, **P.CFG}}
    for other in (dict(same, settings=dict(same["settings"], model="Qwen/Qwen3.5-9B")), dict(same, preset="none"),
                  dict(same, bank="0" * 16), {k: v for k, v in same.items() if k != "bank"}):
        out.write_text(json.dumps(other) + "\n")
        assert P.main(args) == 2
    out.write_text(json.dumps(same) + "\n")
    with pytest.raises(OSError):                              # the check passes; nothing listens on port 9
        P.main(args)


def test_bank_id_covers_the_walkthroughs_content(bank_rows, bank):
    changed = json.loads(json.dumps(bank_rows))
    changed[0]["item"]["steps"][0]["action"] = "look around"
    other = P.load_bank(changed)
    assert [i.item_id for i in other] == [i.item_id for i in bank] and P.bank_id(other) != P.bank_id(bank)


def test_repeated_seeds_and_arms_are_refused(tmp_path, capsys):
    assert P.main(["pick", "--dev", "d", "--bank", "b", "--out", str(tmp_path / "u"), "--seeds", "0", "0"]) == 2
    run = ["run", "--units", "u", "--bank", "b", "--out", str(tmp_path / "o"), "--server", "http://127.0.0.1:9"]
    assert P.main(run + ["--seeds", "0", "1", "0"]) == 2
    assert P.main(run + ["--arms", "none", "placebo", "none"]) == 2
    assert capsys.readouterr().out.count("given more than once") == 3


def test_chat_raises_when_an_empty_answer_is_followed_by_failures(monkeypatch):
    server = P.Server("http://x", retry_wait=0)
    calls = []

    def post(path, body, timeout):
        calls.append(body["seed"])
        if len(calls) == 1:
            return {"choices": [{"message": {"content": ""}}]}
        raise OSError("connection refused")
    monkeypatch.setattr(server, "_post", post)
    with pytest.raises(P.ServerError, match="3 of 4"):
        server.chat("hi", 1)
    assert len(calls) == 4


def test_chat_returns_an_empty_reply_only_after_four_empty_answers(monkeypatch):
    server = P.Server("http://x", retry_wait=0)
    monkeypatch.setattr(server, "_post", lambda path, body, timeout: {"choices": [{"message": {"content": " "}}]})
    r = server.chat("hi", 1)
    assert (r.text, r.empty_retries, r.finish_reason) == ("", 4, None)
