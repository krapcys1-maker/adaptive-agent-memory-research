"""CPU tests of the ScienceWorld adapter (tools/scienceworld): no GPU, no model, no ScienceWorld install, no Java.

A scripted fake game gives the replies of ScienceWorld 1.2.3 for one small task. A recorded gold episode of the real
game (tests/fixtures/scienceworld/, Apache-2.0, see NOTICE) checks the readings on real text."""
import json
import pathlib
import subprocess
import sys
import types

import pytest

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools" / "scienceworld" / "src"))
import sciworld as W  # noqa: E402

em = W.em
RECORDED = json.loads((ROOT / "tests" / "fixtures" / "scienceworld" / "find-animal-train-3.json").read_text("utf-8"))
DESCRIPTION = ("Your task is to find a(n) animal. First, focus on the thing. Then, move it to the red box in the "
               "kitchen.")
GOLD = ["teleport to outside", "focus on dove", "pick up dove", "teleport to kitchen", "move dove to red box",
        "look around"]     # the real gold paths also go on after the task is done


class FakeScienceWorld:
    """The methods of scienceworld.ScienceWorldEnv that the adapter calls, with the game's own replies."""

    def __init__(self, flip_options=False):
        self.loads, self.sent, self.flip, self.gold = [], [], flip_options, False

    def load(self, taskName, variationIdx=0, simplificationStr="", generateGoldPath=False):
        self.loads.append((taskName, variationIdx, simplificationStr, generateGoldPath))
        self.gold = generateGoldPath

    def reset(self):
        self.room, self.score, self.done, self.inventory, self.focus, self.pending = "hallway", 0, False, set(), None, None
        return self.look(), {"score": 0}

    def look(self):
        things = {"hallway": "a picture", "outside": "a dove\n\tan axe", "kitchen": "a red box"}[self.room]
        return f"This room is called the {self.room}. In it, you see: \n\tthe agent\n\t{things}\n"

    def get_task_description(self):
        return DESCRIPTION

    def get_variations_train(self):
        return [0, 1]

    def get_variations_dev(self):
        return [2]

    def get_variations_test(self):
        return [3]

    def get_gold_action_sequence(self):
        return list(GOLD) if self.gold else ["ERROR: Gold path was not generated.  Set `generateGoldPath` flag ..."]

    def close(self):
        pass

    def reply(self, obs, score=None, done=False):
        if score is not None:
            self.score = score
        self.done = self.done or done
        return obs, 0, self.done, {"score": self.score}

    def step(self, action):
        self.sent.append(action)
        if self.pending is not None:
            options, self.pending = self.pending, None
            if action.isdigit() and int(action) < len(options):
                return self.step(options[int(action)].split(" (")[0])
            return self.reply("Unknown action.  Type 'help' for a list of actions, and 'objects' for a list of possible "
                              "object referents. ")
        if action == "look around":
            return self.reply(self.look())
        if action.startswith("teleport to ") and action[12:] in ("hallway", "outside", "kitchen"):
            self.room = action[12:]
            return self.reply(f"You teleport to the {self.room}.")
        if action == "pick up thing" and self.room == "outside":
            self.pending = ["pick up dove (in outside)", "pick up axe (in outside)"]
            if self.flip:
                self.pending.reverse()
            lines = "".join(f"{i}:\t{o}\n" for i, o in enumerate(self.pending))
            return self.reply("Ambiguous request: Please enter the number for the action you intended (or blank to "
                              f"cancel):\n{lines}")
        if action == "focus on dove" and self.room == "outside":
            self.focus = "dove"
            return self.reply("You focus on the dove.", 50)
        if action == "focus on axe" and self.room == "outside":
            return self.reply("You focus on the axe.", -100, True)
        if action.startswith("pick up ") and self.room == "outside" and action[8:] in ("dove", "axe"):
            self.inventory.add(action[8:])
            return self.reply(f"You move the {action[8:]} to the inventory.")
        if action == "move dove to red box" and self.room == "kitchen" and "dove" in self.inventory:
            return self.reply("You move the dove to the red box.", 100 if self.focus == "dove" else self.score,
                              self.focus == "dove")
        return self.reply("No known action matches that input.")


class Recorded:
    """Plays back the recorded gold episode of the real game; any other action fails the test."""

    def __init__(self):
        self.i = 0

    def load(self, taskName, variationIdx=0, simplificationStr="", generateGoldPath=False):
        assert (taskName, simplificationStr) == (RECORDED["task"], RECORDED["preset"])

    def reset(self):
        self.i = 0
        return RECORDED["observation"], {"score": 0}

    def get_task_description(self):
        return RECORDED["description"]

    def get_variations_train(self):
        return list(range(150))

    def get_variations_dev(self):
        return list(range(150, 225))

    def get_variations_test(self):
        return list(range(225, 300))

    def get_gold_action_sequence(self):
        return list(RECORDED["gold"])

    def step(self, action):
        s = RECORDED["steps"][self.i]
        assert action == s["action"]
        self.i += 1
        return s["observation"], 0, s["done"], {"score": s["score"]}

    def close(self):
        pass


def answers(*texts):
    it = iter(texts)
    return lambda start, moves, observation: next(it)


def tagged(action):
    return f"<think>...</think>\n<action>{action}</action>"


# --- the task table -------------------------------------------------------------------------------------------------
def test_task_table_is_scienceworld_1_2_3():
    sizes = W.SPLIT_SIZES.values()
    assert len(W.TASKS) == 30
    assert sum(map(sum, sizes)) == 7207
    assert [sum(s[i] for s in sizes) for i in range(3)] == [3592, 1796, 1819]


def test_topics_are_scienceworlds_numbering():
    assert set(W.TOPIC) == set(W.TASKS)
    sizes = [sum(v == t for v in W.TOPIC.values()) for t in range(1, 11)]
    assert sizes == [4, 3, 4, 4, 2, 3, 3, 2, 3, 2]
    assert W.TOPIC["boil"] == W.TOPIC["melt"] != W.TOPIC["use-thermometer"]
    assert W.TOPIC["mendelian-genetics-known-plant"] == 10 and W.TOPIC["inclined-plane-determine-angle"] == 9


def test_two_choice_task_types():
    assert W.TWO_CHOICE <= set(W.TASKS) and len(W.TWO_CHOICE) == 10
    assert sum(W.SPLIT_SIZES[t][1] for t in W.TWO_CHOICE) == 1272      # of the 1,796 dev variations (#182)
    assert "use-thermometer" in W.TWO_CHOICE and "find-animal" not in W.TWO_CHOICE and "boil" not in W.TWO_CHOICE


def test_exprag_difficulty_is_its_own_field():
    assert sorted(W.DIFFICULTY.values()).count("hard") == 13 and len(W.DIFFICULTY) == 30
    assert W.DIFFICULTY["boil"] == "easy" and W.DIFFICULTY["grow-plant"] == "hard"
    start = W.Game(FakeScienceWorld(), preset="none").start("find-animal", 0)
    assert (start.preset, start.difficulty) == ("none", "easy")


@pytest.mark.parametrize("preset, string", [("easy", "easy"), ("none", "")])
def test_preset_reaches_the_game(preset, string):
    fake = FakeScienceWorld()
    W.Game(fake, preset=preset).start("find-animal", 1)
    assert fake.loads[-1] == ("find-animal", 1, string, False)


def test_unknown_preset_is_refused():
    with pytest.raises(ValueError):
        W.Game(FakeScienceWorld(), preset="hard")


# --- start, step and splits -----------------------------------------------------------------------------------------
def test_start_reads_goal_room_and_split():
    start = W.Game(FakeScienceWorld()).start("find-animal", 2)
    assert start.split == "dev"
    assert start.goal == "find a(n) animal. First, focus on the thing. Then, move it to the red box in the kitchen"
    assert W.room_of(start.observation) == "hallway"


def test_test_variations_need_allow_test():
    with pytest.raises(W.TestSplitError):
        W.Game(FakeScienceWorld()).start("find-animal", 3)
    assert W.Game(FakeScienceWorld(), allow_test=True).start("find-animal", 3).split == "test"


def test_unknown_variation_is_refused():
    with pytest.raises(ValueError):
        W.Game(FakeScienceWorld()).start("find-animal", 9)


def test_splits_refuse_a_game_whose_variation_0_is_not_train():
    fake = FakeScienceWorld()
    fake.get_variations_train = lambda: [5]
    with pytest.raises(RuntimeError):
        W.Game(fake).splits("find-animal")


def test_step_reads_score_done_and_invalid():
    game = W.Game(FakeScienceWorld())
    with pytest.raises(RuntimeError):
        game.step("look around")
    game.start("find-animal", 0)
    bad = game.step("fly to the moon")
    assert bad.invalid and not bad.done and bad.score == 0
    assert game.step("teleport to outside").observation == "You teleport to the outside."
    good = game.step("focus on dove")
    assert (good.score, good.done, good.invalid) == (50, False, False)


def test_ambiguous_choice_does_not_depend_on_option_order():
    chosen = []
    for flip in (False, True):
        fake = FakeScienceWorld(flip_options=flip)
        game = W.Game(fake)
        game.start("find-animal", 0)
        game.step("teleport to outside")
        turn = game.step("pick up thing")
        assert turn.ambiguous and not turn.invalid
        chosen.append((turn.chosen, turn.observation))
    assert chosen[0] == chosen[1] == ("pick up axe (in outside)", "You move the axe to the inventory.")


def test_an_episode_cannot_go_on_after_the_game_ends_it():
    game = W.Game(FakeScienceWorld())
    game.start("find-animal", 0)
    game.step("teleport to outside")
    assert game.step("focus on axe").done
    with pytest.raises(RuntimeError):
        game.step("look around")


# --- episodes -------------------------------------------------------------------------------------------------------
def test_play_solved():
    ep = W.play(W.Game(FakeScienceWorld()), "find-animal", 0, answers(*map(tagged, GOLD)), max_steps=50)
    assert ep.end == "solved" and ep.success and ep.score == 100
    assert ep.counts() == {"steps": 5, "invalid": 0, "untagged": 0, "ambiguous": 0, "blocked": 0}


def test_play_wrong_focus_ends_the_episode():
    ep = W.play(W.Game(FakeScienceWorld()), "find-animal", 0,
                answers(tagged("teleport to outside"), tagged("focus on axe")), max_steps=50)
    assert (ep.end, ep.success, ep.score, len(ep.moves)) == ("ended", False, -100, 2)


def test_play_step_limit_counts_answers():
    ep = W.play(W.Game(FakeScienceWorld()), "find-animal", 0, lambda s, m, o: tagged("look around"), max_steps=7)
    assert (ep.end, len(ep.moves), ep.score) == ("step_limit", 7, 0)
    with pytest.raises(ValueError):
        W.play(W.Game(FakeScienceWorld()), "find-animal", 0, lambda s, m, o: "", max_steps=0)


def test_untagged_answer_is_an_invalid_step():
    ep = W.play(W.Game(FakeScienceWorld()), "find-animal", 0, lambda s, m, o: "I would look around.", max_steps=3)
    assert ep.counts() == {"steps": 3, "invalid": 3, "untagged": 3, "ambiguous": 0, "blocked": 0}
    assert {m.turn.action for m in ep.moves} == {"None"}


def test_answer_sees_the_history_and_the_current_observation():
    seen = []

    def answer(start, moves, observation):
        seen.append((len(moves), W.room_of(observation)))
        return tagged(["teleport to outside", "look around", "look around"][len(moves)])
    W.play(W.Game(FakeScienceWorld()), "find-animal", 0, answer, max_steps=3)
    assert seen == [(0, "hallway"), (1, "outside"), (2, "outside")]


def test_parse_action():
    assert W.parse_action("<action>a</action> then <action> 'look around' </action>") == ("look around", True)
    assert W.parse_action("<action></action>") == ("None", True)
    assert W.parse_action("look around") == ("None", False)


# --- walkthroughs ---------------------------------------------------------------------------------------------------
def test_walkthrough_stops_where_the_game_ends_it():
    item, turns = W.walkthrough(W.Game(FakeScienceWorld()), "find-animal", 1)
    assert [s.action for s in item.steps] == GOLD[:5] and turns[-1].score == 100
    assert item.success and not item.is_test
    assert (item.item_id, item.family_id, item.task_type) == ("find-animal/1", "find-animal/1", "find-animal")
    assert item.metadata["split"] == "train" and item.metadata["preset"] == "easy"
    assert len(em.ExperienceBank([item])) == 1


def test_only_train_walkthroughs_enter_a_bank():
    item, _ = W.walkthrough(W.Game(FakeScienceWorld()), "find-animal", 2)
    assert item.is_test and item.metadata["split"] == "dev"
    with pytest.raises(em.LeakageError):
        em.ExperienceBank([item])


def test_a_gold_path_needs_gold_true():
    game = W.Game(FakeScienceWorld())
    game.start("find-animal", 0)
    with pytest.raises(RuntimeError):
        game.gold_actions()


def test_walkthroughs_work_with_the_measured_memory():
    game = W.Game(FakeScienceWorld())
    bank = em.ExperienceBank([W.walkthrough(game, "find-animal", v)[0] for v in (0, 1)])
    query = game.start("find-animal", 2)
    shown = em.ExperienceMemory(bank).for_task(query.goal, query_id="find-animal/2", query_family="find-animal/2")
    assert sorted(shown.block.item_ids) == ["find-animal/0", "find-animal/1"]
    assert shown.block.text.startswith("Retrieved Item 0:\nTask: find a(n) animal.")
    assert "[Observation 2: 'You teleport to the outside.', Action 2: 'focus on dove']" in shown.block.text
    assert "kitchen" in shown.block.text and "kitchen" not in W.mask_rooms(shown.block.text)


def test_walkthrough_rooms():
    item, _ = W.walkthrough(W.Game(FakeScienceWorld()), "find-animal", 0)
    assert W.walkthrough_rooms(item) == ("hallway", "outside", "kitchen")


# --- the recorded game ----------------------------------------------------------------------------------------------
def test_recorded_episode_reads_like_the_real_game():
    item, turns = W.walkthrough(W.Game(Recorded()), RECORDED["task"], RECORDED["variation"])
    assert item.success and item.metadata["score"] == 100 and len(turns) == len(RECORDED["steps"])
    assert [t.score for t in turns] == [s["score"] for s in RECORDED["steps"]]
    assert W.walkthrough_rooms(item) == ("outside", "kitchen")   # "This outside location is called the outside."
    assert item.goal.startswith("find a(n) animal. First, focus on the thing.")
    assert not any(t.invalid or t.ambiguous for t in turns)


# --- rooms ----------------------------------------------------------------------------------------------------------
def test_room_names_are_masked_as_whole_words():
    text = ("You move to the living room. A door to the Kitchen (that is open). This outside location is called the "
            "outside. a bedroomware shop")
    assert W.mask_rooms(text) == ("You move to the P. A door to the P (that is open). This P location is called "
                                  "the P. a bedroomware shop")
    assert W.room_of("You teleport to the art studio.") == "art studio"
    assert W.room_of("You move to the garage.") is None
    assert W.rooms_visited("This room is called the hallway.", ["You move to the kitchen.", "The door is open.",
                                                                "You move to the hallway."]) == ("hallway", "kitchen")


def test_options_of():
    obs = "Ambiguous request: Please enter ...:\n0:\tpick up soap (in kitchen)\n1:\tpick up air (in kitchen)\n"
    assert W.options_of(obs) == [(0, "pick up soap (in kitchen)"), (1, "pick up air (in kitchen)")]


# --- the real game ----------------------------------------------------------------------------------------------------
def test_open_game_refuses_another_version(monkeypatch):
    fake = types.ModuleType("scienceworld")
    fake.__version__ = "1.3.0"
    fake.ScienceWorldEnv = lambda *a, **k: FakeScienceWorld()
    monkeypatch.setitem(sys.modules, "scienceworld", fake)
    with pytest.raises(RuntimeError):
        W.open_game()
    fake.__version__ = W.VERSION
    assert W.open_game(preset="none").preset == "none"


# --- the CPU checks -------------------------------------------------------------------------------------------------
sys.path.insert(0, str(ROOT / "tools" / "scienceworld" / "src"))
import sw_tools  # noqa: E402


class ShiftingScienceWorld(FakeScienceWorld):
    """Like the 1.2.3 game: every other load lists the hallway's objects in another order and has a gold path of its
    own (here one more `look around` at the start)."""

    def load(self, taskName, variationIdx=0, simplificationStr="", generateGoldPath=False):
        super().load(taskName, variationIdx, simplificationStr, generateGoldPath)
        self.odd = sum(1 for x in self.loads if x[3]) % 2 == 0

    def look(self):
        text = super().look()
        return text.replace("\ta picture", "\ta lamp\n\ta picture") if self.room == "hallway" and self.odd else text

    def get_gold_action_sequence(self):
        gold = super().get_gold_action_sequence()
        return ["look around"] + gold if self.gold and self.odd else gold


def survey_row(game, variation, solved=(True, True), preset="easy"):
    item, _ = W.walkthrough(game, "find-animal", variation)
    row = {"task": "find-animal", "variation": variation, "split": item.metadata["split"], "preset": preset,
           "scienceworld": W.VERSION, "goal": item.goal, "solved": list(solved),
           "rooms": list(W.walkthrough_rooms(item)), "actions": [s.action for s in item.steps]}
    if row["split"] == "train":
        row["item"] = item.to_dict()
    return row


def write(path, rows):
    path.write_text("".join(json.dumps(r) + "\n" for r in rows))
    return str(path)


def overlap_files(tmp_path, train_preset="easy", dev_preset="easy"):
    game = W.Game(FakeScienceWorld())
    train = [survey_row(game, 0, preset=train_preset), survey_row(game, 1, preset=train_preset)]
    dev = [survey_row(game, 2, preset=dev_preset),
           dict(survey_row(game, 2, preset=dev_preset), variation=5, solved=[True, False]),
           dict(survey_row(game, 2, preset=dev_preset), variation=6, rooms=["hallway"])]
    return write(tmp_path / "train.jsonl", train), write(tmp_path / "dev.jsonl", dev)


def test_overlap_counts_rooms_and_leaks(tmp_path, capsys):
    train, dev = overlap_files(tmp_path)
    assert sw_tools.main(["overlap", "--train", train, "--dev", dev, "--out", str(tmp_path / "o" / "overlap.jsonl")]) == 0
    rows = [json.loads(x) for x in (tmp_path / "o" / "overlap.jsonl").read_text().splitlines()]
    assert len(rows) == 2 and rows[0]["need"] == ["kitchen", "outside"] and rows[0]["all_rooms_shown"]
    assert rows[0]["leak"] and rows[0]["same_type"] == 2   # the fake game has one gold path for every variation
    assert rows[1]["need"] == [] and not rows[1]["all_rooms_shown"]   # a variation needing no other room is not counted
    assert "| find-animal | easy | 3 | 1 | 1 | 1 | 2 | 2 |" in capsys.readouterr().out


def test_overlap_refuses_mixed_settings_repeats_and_its_own_inputs(tmp_path):
    train, dev = overlap_files(tmp_path, dev_preset="none")
    assert sw_tools.main(["overlap", "--train", train, "--dev", dev]) == 2
    train, dev = overlap_files(tmp_path)
    rows = sw_tools.read(dev)
    write(tmp_path / "twice.jsonl", rows + rows[:1])
    assert sw_tools.main(["overlap", "--train", train, "--dev", str(tmp_path / "twice.jsonl")]) == 2
    write(tmp_path / "old.jsonl", [{k: v for k, v in r.items() if k != "scienceworld"} for r in sw_tools.read(train)])
    assert sw_tools.main(["overlap", "--train", str(tmp_path / "old.jsonl"), "--dev", dev]) == 2
    before = pathlib.Path(train).read_bytes()
    for out in (train, dev):
        assert sw_tools.main(["overlap", "--train", train, "--dev", dev, "--out", out]) == 2
    assert pathlib.Path(train).read_bytes() == before


def test_overlap_refuses_symlink_to_input(tmp_path):
    train, dev = overlap_files(tmp_path)
    link = tmp_path / "link.jsonl"
    try:
        link.symlink_to(train)
    except (OSError, NotImplementedError):
        pytest.skip("this platform or account cannot create symbolic links")
    assert sw_tools.main(["overlap", "--train", train, "--dev", dev, "--out", str(link)]) == 2


@pytest.mark.parametrize("preset", [None, "unknown"])
def test_overlap_refuses_even_matching_invalid_presets(tmp_path, preset):
    train, dev = overlap_files(tmp_path, preset, preset)
    if preset is None:
        for path in (train, dev):
            rows = sw_tools.read(path)
            for row in rows:
                del row["preset"]
            write(pathlib.Path(path), rows)
    assert sw_tools.main(["overlap", "--train", train, "--dev", dev]) == 2


def test_survey_reads_each_load_once_before_stepping(monkeypatch):
    fake = FakeScienceWorld()
    reads = []

    def gold():
        reads.append((sum(load[-1] for load in fake.loads), len(fake.sent)))
        return list(GOLD)

    monkeypatch.setattr(fake, "get_gold_action_sequence", gold)
    monkeypatch.setattr(sw_tools, "_GAME", W.Game(fake))
    row = sw_tools.survey_one(("find-animal", 0))
    assert reads == [(1, 0), (2, 5)]   # first path to play, second load's own path for comparison only
    assert row["actions"] == GOLD[:-1] and row["gold_same"]   # compare even the unplayed final action


def test_survey_replays_one_gold_path_in_two_fresh_loads(monkeypatch):
    fake = ShiftingScienceWorld()
    monkeypatch.setattr(sw_tools, "_GAME", W.Game(fake))
    row = sw_tools.survey_one(("find-animal", 0))
    assert [x for x in fake.loads if x[3]] == [("find-animal", 0, "easy", True)] * 2   # two fresh loads, gold read in each
    assert len(fake.sent) == 10 and fake.sent[:5] == fake.sent[5:] == row["actions"] == GOLD[:5]
    # the second load replays the first load's path, not its own (which starts with one more `look around`)
    assert row["solved"] == [True, True] and row["score"] == [100, 100]
    assert not row["gold_same"] and not row["same"]   # the first observations differ, so the text is not the same
    assert (row["preset"], row["scienceworld"]) == ("easy", W.VERSION) and "item" in row


def test_survey_same_text_needs_the_same_first_observation(monkeypatch):
    monkeypatch.setattr(sw_tools, "_GAME", W.Game(FakeScienceWorld()))
    row = sw_tools.survey_one(("find-animal", 2))
    assert row["same"] and row["gold_same"] and row["split"] == "dev" and "item" not in row
    item, turns = W.walkthrough(W.Game(FakeScienceWorld()), "find-animal", 0)
    moved = em.Trajectory.from_dict(dict(item.to_dict(), initial_observation=item.initial_observation + " "))
    other_goal = em.Trajectory.from_dict(dict(item.to_dict(), goal=item.goal + "!"))
    assert len({sw_tools.digest(x, turns) for x in (item, moved, other_goal)}) == 3


def test_survey_refuses_test_variations_and_repeated_tasks():
    assert sw_tools.main(["survey", "--split", "test", "--out", "unused.jsonl"]) == 2
    assert sw_tools.main(["survey", "--split", "dev", "--out", "unused.jsonl", "--tasks", "find-animal",
                          "find-animal"]) == 2
    assert sw_tools.main(["survey", "--split", "dev", "--out", "unused.jsonl", "--tasks", "find-animal",
                          "--tasks", "find-animal"]) == 2   # a repeated flag adds to the list
    with pytest.raises(SystemExit):
        sw_tools.main(["survey", "--split", "dev", "--out", "unused.jsonl", "--tasks", "find-bird"])


def test_survey_resume_checks_settings_and_repeats(tmp_path, monkeypatch, capsys):
    monkeypatch.setattr(W, "open_game", lambda preset="easy", allow_test=False: W.Game(FakeScienceWorld(), preset=preset))
    monkeypatch.setattr(sw_tools, "_GAME", W.Game(FakeScienceWorld()))
    out = tmp_path / "runs" / "dev.jsonl"
    out.parent.mkdir()
    row = sw_tools.survey_one(("find-animal", 2))
    args = ["survey", "--split", "dev", "--out", str(out), "--tasks", "find-animal"]
    write(out, [row])
    assert sw_tools.main(args) == 0 and "1 already in" in capsys.readouterr().out   # same settings: nothing left to do
    assert sw_tools.main(args + ["--preset", "none"]) == 2
    write(out, [dict(row, scienceworld="1.3.0")])
    assert sw_tools.main(args) == 2
    write(out, [row, row])
    assert sw_tools.main(args) == 2
    write(out, [dict(row, split="train")])
    assert sw_tools.main(args) == 2


def test_survey_keeps_distinct_tasks_across_flags(monkeypatch):
    monkeypatch.setattr(sw_tools, "cmd_survey", lambda a: a.tasks)
    tasks = sw_tools.main(["survey", "--split", "dev", "--out", "unused.jsonl", "--tasks", "find-animal",
                           "--tasks", "find-plant"])
    assert tasks == ["find-animal", "find-plant"]


def test_survey_excludes_another_process_before_resume(tmp_path, monkeypatch):
    out = tmp_path / "dev.jsonl"
    write(out, [{"split": "train"}])   # a distinct refusal if the second process reaches resume
    args = ["survey", "--split", "dev", "--out", str(out), "--tasks", "find-animal"]
    read = sw_tools.read
    refusals = []

    def read_while_contended(path):
        other = subprocess.run([sys.executable, sw_tools.__file__, *args], capture_output=True, text=True, timeout=30)
        assert other.returncode == 2
        refusals.append(other.stdout)
        return read(path)

    monkeypatch.setattr(sw_tools, "read", read_while_contended)
    assert sw_tools.main(args) == 2
    assert len(refusals) == 1 and "refusing: survey lock" in refusals[0]
    assert "dev.jsonl.lock" in refusals[0]
    assert read(out) == [{"split": "train"}]
    assert list(tmp_path.iterdir()) == [out]   # released even on a refused resume


def test_survey_releases_lock_on_read_error(tmp_path, monkeypatch):
    out = tmp_path / "dev.jsonl"
    read = sw_tools.read

    def read_locked(path):
        assert (tmp_path / "dev.jsonl.lock").is_file()
        return read(path)

    monkeypatch.setattr(sw_tools, "read", read_locked)
    out.write_text("{", encoding="utf-8")
    with pytest.raises(json.JSONDecodeError):
        sw_tools.main(["survey", "--split", "dev", "--out", str(out)])
    assert list(tmp_path.iterdir()) == [out]
