"""CPU tests of the ALFWorld ladder arms: no GPU, no model, no ALFWorld install (token counts are faked)."""
import hashlib
import json
import importlib.util
import pathlib

import pytest

LADDER_DIR = pathlib.Path(__file__).resolve().parents[1] / "tools" / "alfworld_ladder"
SPEC = importlib.util.spec_from_file_location("ladder_agent", LADDER_DIR / "agent.py")
agent = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(agent)


def entry(task, goal, n_steps=5):
    return {"task": task, "family": task.split("/")[1], "type": task.split("/")[1].split("-")[0],
            "goal": goal, "initial_observation": f"You are in a room.\n\nYour task is to: {goal}.",
            "steps": [{"action": f"go to shelf {i}", "observation": f"You arrive at shelf {i}. On it you see a cd."}
                      for i in range(n_steps)]}


@pytest.fixture()
def bank(monkeypatch):
    monkeypatch.setattr(agent, "count_tokens", lambda text: len(text.split()))
    b = [entry(f"train/pick_and_place_simple-CD-None-Shelf-{i}/trial_1", f"put a cd in shelf", 4 + i % 3)
         for i in range(5)]
    b += [entry(f"train/pick_heat_then_place_in_recep-Egg-None-Fridge-{i}/trial_1", "put a hot egg in fridge")
          for i in range(5)]
    return b


TASK = "valid_seen/pick_heat_then_place_in_recep-Egg-None-Fridge-99/trial_9"


def test_none_has_no_block(bank):
    assert agent.choose_memory(TASK, "heat some egg and put it in fridge", "none", 0, bank) == (None, [])



def test_random_bank_and_retrieval_both_exclude_evaluated_task_and_report_overlap(bank):
    # Even if the evaluated game is present in the bank, neither arm may retrieve itself.
    goal = "heat some egg and put it in fridge"
    evaluated = entry(TASK, goal)
    mixed_bank = [bank[0], bank[5], evaluated]
    agent._ITEM_TOKENS.clear()
    target, retrieved_sources = agent.choose_memory(TASK, goal, "retrieved_task", 7, mixed_bank)
    first = agent.choose_memory(TASK, goal, "random_bank", 7, mixed_bank)
    info = dict(agent.RANDOM_BANK_INFO)
    second = agent.choose_memory(TASK, goal, "random_bank", 7, mixed_bank)

    assert first == second
    assert len(first[1]) == agent.CFG["k"]
    assert set(retrieved_sources) == {bank[0]["task"], bank[5]["task"]}
    assert set(first[1]) == {bank[0]["task"], bank[5]["task"]}
    assert TASK not in retrieved_sources and TASK not in first[1]
    target_tokens = agent.count_tokens(agent.MEMORY_WRAPPER.format(retrieved_exp=target))
    random_tokens = agent.count_tokens(agent.MEMORY_WRAPPER.format(retrieved_exp=first[0]))
    assert info["random_bank_token_diff"] == random_tokens - target_tokens
    assert info["random_bank_candidates"] == 1
    assert info["overlap_with_retrieved"] == len(set(first[1]) & set(retrieved_sources))
    expected_helper_hash = hashlib.sha256((LADDER_DIR / "random_bank.py").read_bytes()).hexdigest()
    assert info["random_bank_helper_sha256"] == expected_helper_hash


def test_random_bank_token_matching_selects_best_of_multiple_candidates(monkeypatch, bank):
    eligible_bank = [item for item in bank if item["task"] != TASK]
    candidates = ((0, 1), (2, 3), (4, 5))
    target_block = "retrieved target walkthrough"
    target_prompt = agent.MEMORY_WRAPPER.format(retrieved_exp=target_block)
    rendered = [agent.render(item) for item in eligible_bank]
    blocks = [agent.wrap([rendered[index] for index in candidate]) for candidate in candidates]
    candidate_prompts = [agent.MEMORY_WRAPPER.format(retrieved_exp=block) for block in blocks]
    candidate_lengths = tuple(len(prompt) for prompt in candidate_prompts)

    class FakeHelper:
        def seeded_candidate_indices(self, bank_size, **kwargs):
            assert bank_size == len(eligible_bank)
            return candidates

        def closest_length_positions(self, lengths, target_length, *, limit):
            assert tuple(lengths) == candidate_lengths
            assert target_length == len(target_prompt)
            assert limit == len(candidates)
            return (0, 1, 2)

    token_counts = {target_prompt: 100}
    token_counts.update(dict(zip(candidate_prompts, (70, 99, 120))))

    def fake_count_tokens(prompt):
        if prompt not in token_counts:
            raise AssertionError(f"unexpected tokenizer input: {prompt[:80]!r}")
        return token_counts[prompt]

    monkeypatch.setattr(agent, "_load_random_bank_helper", lambda: (FakeHelper(), "a" * 64))
    monkeypatch.setattr(agent, "count_tokens", fake_count_tokens)

    selected_block, selected_sources = agent.random_bank_items(
        TASK, 17, bank, target_block, retrieved_sources=[eligible_bank[2]["task"]]
    )
    info = dict(agent.RANDOM_BANK_INFO)

    assert selected_block == blocks[1]
    assert selected_sources == [eligible_bank[2]["task"], eligible_bank[3]["task"]]
    assert info["random_bank_candidates"] == 3
    assert info["random_bank_token_checks"] == 3
    assert info["random_bank_target_tokens"] == 100
    assert info["random_bank_memory_tokens"] == 99
    assert info["random_bank_token_diff"] == -1
    assert info["random_bank_length_diff"] == -0.01
    assert info["random_bank_helper_sha256"] == "a" * 64
    assert info["overlap_with_retrieved"] == 1


def test_random_bank_helper_executes_the_hashed_bytes_once(monkeypatch, tmp_path):
    helper_path = tmp_path / "random_bank.py"
    original_bytes = b"HELPER_VALUE = 'first version'" + bytes([10])
    helper_path.write_bytes(original_bytes)
    monkeypatch.setattr(agent, "HERE", str(tmp_path))
    monkeypatch.setattr(agent, "_RANDOM_BANK_HELPER", None)
    monkeypatch.setattr(agent, "_RANDOM_BANK_HELPER_SHA256", None)

    module, helper_sha256 = agent._load_random_bank_helper()
    assert helper_sha256 == hashlib.sha256(original_bytes).hexdigest()
    assert module.HELPER_VALUE == "first version"

    helper_path.write_bytes(b"HELPER_VALUE = 'changed on disk'" + bytes([10]))
    reused_module, reused_sha256 = agent._load_random_bank_helper()
    assert reused_module is module
    assert reused_sha256 == helper_sha256
    assert reused_module.HELPER_VALUE == "first version"


def test_episode_memory_tokens_reuse_random_bank_measurement(monkeypatch):
    def unexpected_tokenizer_call(_text):
        raise AssertionError("episode should reuse random_bank's measured token count")
    monkeypatch.setattr(agent, "count_tokens", unexpected_tokenizer_call)
    assert agent.selected_memory_tokens("a measured block", {"random_bank_memory_tokens": 501}) == 501
    assert agent.selected_memory_tokens(None, {}) == 0


def test_random_bank_is_part_of_the_batch_arm_catalogue():
    assert "random_bank" in agent.ARMS

def test_retrieved_task_returns_k_sources_and_is_deterministic(bank):
    a = agent.choose_memory(TASK, "heat some egg and put it in fridge", "retrieved_task", 0, bank)
    b = agent.choose_memory(TASK, "heat some egg and put it in fridge", "retrieved_task", 0, bank)
    assert a == b and len(a[1]) == agent.CFG["k"]
    assert all("Egg" in s for s in a[1])


def test_random_same_type_is_deterministic_and_stays_in_type(bank):
    goal = "heat some egg and put it in fridge"
    evaluated = entry(TASK, goal)
    mixed_bank = [*bank, evaluated]

    first = agent.choose_memory(TASK, goal, "random_same_type", 3, mixed_bank)
    first_info = dict(agent.RANDOM_SAME_TYPE_INFO)
    second = agent.choose_memory(TASK, goal, "random_same_type", 3, mixed_bank)
    second_info = dict(agent.RANDOM_SAME_TYPE_INFO)

    assert first == second
    assert first_info == second_info
    assert len(first[1]) == agent.CFG["k"]
    assert TASK not in first[1]
    assert all("pick_heat_then_place_in_recep" in source for source in first[1])
    target, retrieved_sources = agent.choose_memory(TASK, goal, "retrieved_task", 3, mixed_bank)
    target_tokens = agent.count_tokens(agent.MEMORY_WRAPPER.format(retrieved_exp=target))
    random_tokens = agent.count_tokens(agent.MEMORY_WRAPPER.format(retrieved_exp=first[0]))
    assert first_info["random_same_type_token_diff"] == random_tokens - target_tokens
    assert first_info["random_same_type_token_diff"] == first_info["random_same_type_memory_tokens"] - target_tokens
    assert first_info["random_same_type_overlap_with_retrieved"] == len(set(first[1]) & set(retrieved_sources))


def test_random_same_type_budget_matching_selects_closest_shortlisted_pair(monkeypatch):
    pool = [
        entry(
            f"train/pick_heat_then_place_in_recep-Egg-None-Fridge-{index}/trial_1",
            f"heat egg and put it in fridge variant {index}",
            n_steps=2 + index,
        )
        for index in range(5)
    ]
    seed = 17
    target_block = "retrieved target walkthrough"
    target_prompt = agent.MEMORY_WRAPPER.format(retrieved_exp=target_block)

    helper, _ = agent._load_random_bank_helper()
    candidates = helper.seeded_candidate_indices(
        len(pool), task=TASK, seed=agent._random_same_type_seed(TASK, seed), k=agent.CFG["k"],
        candidate_count=agent.RANDOM_SAME_TYPE_CANDIDATES,
    )
    rendered = [agent.render(item) for item in pool]
    blocks = [agent.wrap([rendered[index] for index in candidate]) for candidate in candidates]
    candidate_prompts = [agent.MEMORY_WRAPPER.format(retrieved_exp=block) for block in blocks]
    shortlist = helper.closest_length_positions(
        [len(prompt) for prompt in candidate_prompts],
        len(target_prompt),
        limit=min(agent.RANDOM_SAME_TYPE_TOKEN_CHECKS, len(candidate_prompts)),
    )
    assert len(shortlist) > 1

    selected_position = shortlist[-1]
    token_counts = {target_prompt: 100}
    for position in shortlist:
        token_counts[candidate_prompts[position]] = 140 + position
    token_counts[candidate_prompts[selected_position]] = 99

    def fake_count_tokens(prompt):
        if prompt not in token_counts:
            raise AssertionError(f"unexpected tokenizer input: {prompt[:80]!r}")
        return token_counts[prompt]

    monkeypatch.setattr(agent, "count_tokens", fake_count_tokens)
    selected_block, selected_sources = agent.random_same_type_items(TASK, seed, pool, target_block)
    info = dict(agent.RANDOM_SAME_TYPE_INFO)

    assert selected_block == blocks[selected_position]
    assert selected_sources == [pool[index]["task"] for index in candidates[selected_position]]
    assert info["random_same_type_candidates"] == len(candidates)
    assert info["random_same_type_token_checks"] == len(shortlist)
    assert info["random_same_type_target_tokens"] == 100
    assert info["random_same_type_memory_tokens"] == 99
    assert info["random_same_type_token_diff"] == -1
    assert info["random_same_type_length_diff"] == -0.01



def test_random_same_type_excludes_exact_retrieved_pair(monkeypatch):
    pool = [
        entry(
            f"train/pick_heat_then_place_in_recep-Egg-None-Fridge-{index}/trial_1",
            f"heat egg and put it in fridge variant {index}",
            n_steps=2 + index,
        )
        for index in range(5)
    ]
    seed = 23
    target_block = "retrieved target walkthrough"
    target_prompt = agent.MEMORY_WRAPPER.format(retrieved_exp=target_block)

    helper, _ = agent._load_random_bank_helper()
    all_candidates = helper.seeded_candidate_indices(
        len(pool), task=TASK, seed=agent._random_same_type_seed(TASK, seed), k=agent.CFG["k"],
        candidate_count=agent.RANDOM_SAME_TYPE_CANDIDATES,
    )
    all_blocks = [
        agent.wrap([agent.render(pool[index]) for index in candidate])
        for candidate in all_candidates
    ]
    all_prompts = [
        agent.MEMORY_WRAPPER.format(retrieved_exp=block)
        for block in all_blocks
    ]
    shortlist = helper.closest_length_positions(
        [len(prompt) for prompt in all_prompts],
        len(target_prompt),
        limit=min(agent.RANDOM_SAME_TYPE_TOKEN_CHECKS, len(all_prompts)),
    )
    assert shortlist
    excluded_position = shortlist[0]
    retrieved_sources = [pool[index]["task"] for index in all_candidates[excluded_position]]
    excluded_prompt = all_prompts[excluded_position]

    remaining_candidates = [
        candidate
        for candidate in all_candidates
        if {pool[index]["task"] for index in candidate} != set(retrieved_sources)
    ]
    assert len(remaining_candidates) == len(all_candidates) - 1
    allowed_prompts = {
        agent.MEMORY_WRAPPER.format(
            retrieved_exp=agent.wrap([agent.render(pool[index]) for index in candidate])
        )
        for candidate in remaining_candidates
    }

    def fake_count_tokens(prompt):
        assert prompt != excluded_prompt, "the exact retrieved pair must not be tokenized as a candidate"
        if prompt == target_prompt:
            return 100
        assert prompt in allowed_prompts, f"unexpected tokenizer input: {prompt[:80]!r}"
        return 140

    monkeypatch.setattr(agent, "count_tokens", fake_count_tokens)
    selected_block, selected_sources = agent.random_same_type_items(
        TASK, seed, pool, target_block, retrieved_sources
    )
    info = dict(agent.RANDOM_SAME_TYPE_INFO)

    assert set(selected_sources) != set(retrieved_sources)
    assert selected_block != all_blocks[excluded_position]
    assert info["random_same_type_candidates"] == len(remaining_candidates)
    assert info["random_same_type_overlap_with_retrieved"] == len(
        set(selected_sources) & set(retrieved_sources)
    )



def test_random_same_type_requires_an_alternative_to_the_retrieved_pair(monkeypatch):
    pool = [
        entry(
            f"train/pick_heat_then_place_in_recep-Egg-None-Fridge-{index}/trial_1",
            f"heat egg and put it in fridge variant {index}",
        )
        for index in range(2)
    ]
    retrieved_sources = [item["task"] for item in pool]

    def unexpected_tokenizer_call(_text):
        raise AssertionError("there is no candidate to tokenize after exact-pair exclusion")

    monkeypatch.setattr(agent, "count_tokens", unexpected_tokenizer_call)
    with pytest.raises(ValueError, match="no alternative pair after excluding the retrieved pair"):
        agent.random_same_type_items(
            TASK, 31, pool, "retrieved target walkthrough", retrieved_sources
        )


def test_episode_memory_tokens_reuse_random_same_type_measurement(monkeypatch):
    def unexpected_tokenizer_call(_text):
        raise AssertionError("episode should reuse random_same_type measured token count")

    monkeypatch.setattr(agent, "count_tokens", unexpected_tokenizer_call)
    assert agent.selected_memory_tokens(
        "a measured block", {}, {"random_same_type_memory_tokens": 501}
    ) == 501


def test_placebo_matches_memory_length_and_reports_no_source(bank):
    goal = "heat some egg and put it in fridge"
    mem, _ = agent.choose_memory(TASK, goal, "retrieved_task", 0, bank)
    pla, src = agent.choose_memory(TASK, goal, "placebo", 0, bank)
    assert src == []
    n_mem, n_pla = agent.count_tokens(mem), agent.count_tokens(pla)
    assert abs(n_pla - n_mem) <= 12, (n_mem, n_pla)
    assert "Retrieved Item 0:" in pla and "Retrieved Item 1:" in pla
    for word in ("egg", "fridge", "shelf", "heat", "microwave", "go to"):
        assert word not in pla.lower()


def test_parse_action_maps_case_and_rejects_unknown():
    adm = ["go to shelf 1", "take cd 1 from shelf 1"]
    assert agent.parse_action("<think>x</think><action>Go to shelf 1</action>", adm) == ("go to shelf 1", True)
    assert agent.parse_action("<action>fly away</action>", adm) == ("fly away", False)
    assert agent.parse_action("no tags", adm) == ("None", False)


def test_server_failure_is_an_error_not_an_unsolved_step(monkeypatch):
    def down(*a, **k):
        raise ConnectionRefusedError("server down")
    monkeypatch.setattr(agent.urllib.request, "urlopen", down)
    monkeypatch.setattr(agent.time, "sleep", lambda s: None)
    with pytest.raises(agent.ServerError):
        agent.chat("prompt", 1)


def test_empty_answers_are_retried_and_counted(monkeypatch):
    import io
    import json as _json

    class R(io.BytesIO):
        def __enter__(self):
            return self

        def __exit__(self, *a):
            return False

    body = {"choices": [{"message": {"content": ""}}], "usage": {"prompt_tokens": 1, "completion_tokens": 0}}
    monkeypatch.setattr(agent.urllib.request, "urlopen", lambda *a, **k: R(_json.dumps(body).encode()))
    assert agent.chat("prompt", 1) == ("", 0, 4, None)


def test_chat_returns_finish_reason(monkeypatch):
    import io
    import json as _json

    class R(io.BytesIO):
        def __enter__(self):
            return self

        def __exit__(self, *a):
            return False

    body = {"choices": [{"message": {"content": "<action>look</action>"}, "finish_reason": "length"}],
            "usage": {"prompt_tokens": 3, "completion_tokens": 2}}
    monkeypatch.setattr(agent.urllib.request, "urlopen", lambda *a, **k: R(_json.dumps(body).encode()))
    assert agent.chat("prompt", 1) == ("<action>look</action>", 5, 0, "length")


@pytest.mark.parametrize("text,finish,expected", [
    ("<think>x</think><action>go to shelf 1</action>", "stop", (0, 0)),   # well formed
    ("<action>fly away</action>", "stop", (0, 0)),                         # tagged but not admissible: not a format error
    ("reasoning without any tag", "stop", (0, 1)),                         # missing tag
    ("</action>\ntake plate 1\n</action>", "stop", (0, 1)),                # malformed: closing tag used as opening
    ("long deliberation cut in the middle of a sente", "length", (1, 0)),  # truncated: behaviour, not format
    ("", None, (0, 1)),                                                    # empty after all retries
])
def test_classify_answer(text, finish, expected):
    c = agent.classify_answer(text, finish)
    assert (c["truncated"], c["untagged_not_truncated"]) == expected


def test_mismatched_type_is_other_type_length_matched_and_deterministic(bank):
    bank = bank + [entry(f"train/pick_two_obj_and_place-Pen-None-Desk-{i}/trial_1", "put two pen in desk", 3 + i % 5)
                   for i in range(12)]
    goal = "heat some egg and put it in fridge"
    mem, _ = agent.choose_memory(TASK, goal, "retrieved_task", 0, bank)
    a = agent.choose_memory(TASK, goal, "mismatched_type", 0, bank)
    assert a == agent.choose_memory(TASK, goal, "mismatched_type", 0, bank)
    block, src = a
    assert len(src) == 2 and not any("pick_heat" in s for s in src)
    n_mem, n_mis = agent.count_tokens(mem), agent.count_tokens(block)
    assert abs(n_mis - n_mem) <= 0.15 * n_mem, (n_mem, n_mis)


def test_similarity_metrics(bank):
    goal = "heat some egg and put it in fridge"
    _, src = agent.choose_memory(TASK, goal, "retrieved_task", 0, bank)
    m = agent.similarity_metrics(goal, src, bank)
    assert m["top1_similarity"] > 0 and m["memory_similarity"] == m["top1_similarity"]
    assert agent.similarity_metrics(goal, [], bank)["memory_similarity"] is None


def test_mismatched_type_stays_in_least_similar_half_and_avoids_retrieved(bank):
    bank = bank + [entry(f"train/pick_two_obj_and_place-Pen-None-Desk-{i}/trial_1", "put two pen in desk", 3 + i % 5)
                   for i in range(30)]
    # an other-type entry that is very similar to the goal must never be shown
    bank = bank + [entry("train/pick_cool_then_place_in_recep-Egg-None-Fridge-7/trial_1", "cool some egg and put it in fridge")]
    goal = "heat some egg and put it in fridge"
    _, ret = agent.choose_memory(TASK, goal, "retrieved_task", 1, bank)
    blk, src = agent.choose_memory(TASK, goal, "mismatched_type", 1, bank)
    info = dict(agent.MISMATCH_INFO)
    other = sorted((b for b in bank if b["type"] != "pick_heat_then_place_in_recep" and b["task"] not in ret),
                   key=lambda b: (agent.jaccard(goal, b["goal"]), b["task"]))
    half = {b["task"] for b in other[:max(20, len(other) // 2)]}
    assert set(src) <= half and not set(src) & set(ret)
    assert "train/pick_cool_then_place_in_recep-Egg-None-Fridge-7/trial_1" not in src
    assert info["mismatched_pool"] in ("quarter", "half") and info["overlap_with_retrieved"] == 0
    assert isinstance(info["mismatched_length_diff"], float)


def test_format_reminder_is_on_by_default_and_identical_text():
    assert agent.CFG["format_reminder"] is True
    assert "<action>" in agent.FORMAT_REMINDER and agent.FORMAT_REMINDER.startswith(chr(10))


def test_positive_control_oracle_and_placebo(bank):
    goal = "heat some egg and put it in fridge"
    agent.PILOT.clear()
    agent.PILOT[TASK] = entry(TASK, goal, 6)
    try:
        oracle, src = agent.choose_memory(TASK, goal, "oracle_self", 0, bank, control=True)
        assert src[0] == TASK and len(src) == 2 and agent.render(agent.PILOT[TASK]) in oracle
        pla, psrc = agent.choose_memory(TASK, goal, "placebo", 0, bank, control=True)
        assert psrc == [] and abs(agent.count_tokens(pla) - agent.count_tokens(oracle)) <= 12
        with pytest.raises(ValueError):
            agent.choose_memory(TASK, goal, "retrieved_task", 0, bank, control=True)
        # outside a control job the oracle arm does not exist
        with pytest.raises((ValueError, KeyError)):
            agent.choose_memory(TASK, goal, "oracle_self", 0, bank, control=False)
    finally:
        agent.PILOT.clear()


def test_control_arms_are_not_program_arms():
    assert not set(agent.CONTROL_ARMS) & set(agent.ARMS)



def test_published_pools_do_not_overlap_the_bank_by_task_or_family():
    """The self-exclusion rule must be a no-op for every currently published pool."""
    bank_path = LADDER_DIR / "data" / "bank.jsonl"
    pools_path = LADDER_DIR / "contrib" / "pools.json"
    bank = [
        json.loads(line)
        for line in bank_path.read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]
    pools = json.loads(pools_path.read_text(encoding="utf-8"))
    bank_tasks = {item["task"] for item in bank}
    bank_families = {item["family"] for item in bank}

    published_pools = {
        pool_name: definition
        for pool_name, definition in pools.items()
        if not pool_name.startswith("_")
        and isinstance(definition, dict)
        and isinstance(definition.get("blocks"), dict)
    }
    assert published_pools, "contrib/pools.json contains no published block pools"

    for pool_name, definition in published_pools.items():
        for block_name, games in definition["blocks"].items():
            pool_tasks = set(games)
            pool_families = {game.split("/", 2)[1] for game in games}
            assert not (pool_tasks & bank_tasks), (pool_name, block_name, sorted(pool_tasks & bank_tasks))
            assert not (pool_families & bank_families), (
                pool_name, block_name, sorted(pool_families & bank_families)
            )


def test_oracle_self_positive_control_keeps_its_self_memory_and_excludes_bank_duplicate(bank):
    """The opt-in positive control keeps its pilot walkthrough while retrieval excludes a duplicate bank task."""
    goal = "heat some egg and put it in fridge"
    pilot = entry(TASK, goal, 6)
    evaluated_bank_copy = entry(TASK, goal, 3)
    mixed_bank = [evaluated_bank_copy, *bank]
    agent.PILOT.clear()
    agent.PILOT[TASK] = pilot
    try:
        block, sources = agent.choose_memory(TASK, goal, "oracle_self", 0, mixed_bank, control=True)
        assert sources[0] == TASK
        assert TASK not in sources[1:]
        retrieved_entry = next(item for item in mixed_bank if item["task"] == sources[1])
        expected = agent.wrap([agent.render(pilot), agent.render(retrieved_entry)])
        assert block == expected
        assert agent.render(pilot) in block
    finally:
        agent.PILOT.clear()
