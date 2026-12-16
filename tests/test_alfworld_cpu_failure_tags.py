"""Synthetic tests for the conservative rule-based ALFWorld failure tags."""
import json
import pathlib

import pytest

from tools.alfworld_cpu.failure_tags import DEFAULT_STEP_LIMIT, LOOP_THRESHOLD, tag_failure


def test_format_tag_is_only_for_missing_or_unreadable_actions():
    assert tag_failure("put an apple on table", ["None"]) == ["format"]
    assert tag_failure("put an apple on table", ["<think>reasoning only</think>"]) == ["format"]


def test_readable_but_disallowed_action_has_a_separate_tag():
    goal = "put an apple on table"
    action = "take apple 1 from table 1"
    observations = [{"admissible_actions": ["look", "go to table 1"]}]
    assert tag_failure(goal, [action], observations=observations) == ["inadmissible_action"]


def test_admissibility_is_not_checked_without_the_allowed_action_list():
    goal = "put an apple on table"
    action = "take apple 1 from table 1"
    # Without the per-step list, the command is readable but its admissibility is unknown.
    assert tag_failure(goal, [action]) == []
    assert tag_failure(goal, [action], observations=[{}]) == []


def test_admissibility_is_checked_when_the_list_is_explicitly_empty():
    goal = "put an apple on table"
    action = "take apple 1 from table 1"
    assert tag_failure(goal, [action], observations=[{"admissible_actions": []}]) == [
        "inadmissible_action"
    ]


def test_adjective_form_transform_skipped_before_goal_receptacle_placement():
    goal = "put a cool egg in microwave"
    actions = ["take egg 1 from table 1", "move egg 1 to microwave 1"]
    assert tag_failure(goal, actions) == ["skipped_transform"]


def test_intermediate_appliance_placement_before_transform_is_not_skipped():
    goal = "heat some tomato and put it in sidetable"
    actions = [
        "take tomato 1 from countertop 1",
        "move tomato 1 to microwave 1",
        "heat tomato 1 with microwave 1",
        "move tomato 1 to sidetable 1",
    ]
    assert "skipped_transform" not in tag_failure(goal, actions)


def test_wrong_receptacle_does_not_count_as_goal_placement():
    goal = "put a cool egg in microwave"
    actions = [
        "take egg 1 from table 1",
        "move egg 1 to sidetable 1",
        "cool egg 1 with fridge 1",
    ]
    assert "skipped_transform" not in tag_failure(goal, actions)


def test_transform_before_first_placement_is_not_tagged():
    goal = "put a cool egg in microwave"
    actions = [
        "take egg 1 from table 1",
        "cool egg 1 with fridge 1",
        "move egg 1 to microwave 1",
    ]
    assert "skipped_transform" not in tag_failure(goal, actions)


def test_later_transform_does_not_hide_an_earlier_untransformed_placement():
    goal = "put a cool egg in microwave"
    actions = [
        "take egg 1 from table 1",
        "move egg 1 to microwave 1",
        "cool egg 1 with fridge 1",
    ]
    assert "skipped_transform" in tag_failure(goal, actions)


def test_verb_form_transform_goal_is_recognised():
    goal = "cool some egg and put it in microwave"
    actions = ["take egg 1 from table 1", "move egg 1 to microwave 1"]
    assert tag_failure(goal, actions) == ["skipped_transform"]


def test_desklamp_requires_an_attempted_use_and_use_while_holding_target():
    look_goal = "look at alarmclock under the desklamp"
    examine_goal = "examine the alarmclock with the desklamp"
    valid_walkthrough = [
        "take alarmclock 1 from desk 1",
        "go to desk 1",
        "use desklamp 1",
    ]
    never_used = [
        "take alarmclock 1 from desk 1",
        "examine alarmclock 1",
    ]
    lamp_before_take_only = [
        "use desklamp 1",
        "take alarmclock 1 from desk 1",
        "examine alarmclock 1",
    ]
    lamp_after_dropping_target = [
        "take alarmclock 1 from desk 1",
        "move alarmclock 1 to countertop 1",
        "use desklamp 1",
    ]

    assert tag_failure(look_goal, valid_walkthrough) == []
    assert tag_failure(look_goal, never_used) == []
    assert tag_failure(look_goal, lamp_before_take_only) == ["desklamp_procedure"]
    assert tag_failure(examine_goal, never_used) == []
    assert tag_failure(examine_goal, valid_walkthrough) == []
    assert tag_failure(examine_goal, lamp_after_dropping_target) == ["desklamp_procedure"]

def test_search_exhausted_uses_fixed_default_or_declared_step_limit():
    goal = "put a cellphone on desk"
    actions = ["go to cabinet 1", "open cabinet 1", "go to cabinet 2"]
    assert tag_failure(goal, actions, observations={"step_limit": 3}) == ["search_exhausted"]
    assert "search_exhausted" not in tag_failure(
        goal,
        actions + ["take cellphone 1 from cabinet 2"],
        observations={"step_limit": 3},
    )

def test_search_exhausted_accepts_step_limit_with_per_step_observations():
    goal = "put a cellphone on desk"
    actions = [f"go to cabinet {index}" for index in range(20)]
    observations = [{"admissible_actions": [action]} for action in actions]
    assert tag_failure(goal, actions, observations, step_limit=20) == ["search_exhausted"]
    assert "search_exhausted" not in tag_failure(goal, actions, observations, step_limit=21)


def test_two_object_bookkeeping_counts_only_goal_receptacle():
    goal = "put two pens in desk"
    one_placed = [
        "take pen 1 from drawer 1",
        "move pen 1 to desk 1",
    ]
    both_placed = [
        "take pen 1 from drawer 1",
        "move pen 1 to desk 1",
        "take pen 2 from drawer 1",
        "move pen 2 to desk 1",
    ]
    one_in_wrong_place_and_one_in_goal = [
        "take pen 1 from drawer 1",
        "move pen 1 to countertop 1",
        "take pen 2 from drawer 1",
        "move pen 2 to desk 1",
    ]
    assert tag_failure(goal, one_placed) == ["two_object_bookkeeping"]
    assert "two_object_bookkeeping" not in tag_failure(goal, both_placed)
    assert tag_failure(goal, one_in_wrong_place_and_one_in_goal) == ["two_object_bookkeeping"]



def test_plural_goal_objects_match_singular_action_names():
    goal = "put two tomatoes on countertop"
    one_placed = [
        "take tomato 1 from fridge 1",
        "move tomato 1 to countertop 1",
    ]
    assert tag_failure(goal, one_placed) == ["two_object_bookkeeping"]

def test_loop_threshold_is_fixed_and_consecutive():
    goal = "put a mug on table"
    loop = ["go to cabinet 1"] * LOOP_THRESHOLD
    almost = ["go to cabinet 1"] * (LOOP_THRESHOLD - 1)
    assert tag_failure(goal, loop) == ["loop"]
    assert "loop" not in tag_failure(goal, almost)


def test_correct_non_looping_episode_has_no_tags():
    actions = [
        "go to table 1",
        "take apple 1 from table 1",
        "go to countertop 1",
        "move apple 1 to countertop 1",
    ]
    assert tag_failure("put an apple on countertop", actions) == []


def test_invalid_arguments_fail_clearly():
    with pytest.raises(TypeError):
        tag_failure(None, [])
    with pytest.raises(TypeError):
        tag_failure("goal", "not a sequence")



@pytest.mark.parametrize(
    "goal, placement",
    [
        ("put a cool egg in microwave", "put egg 1 in microwave 1"),
        ("put a cool egg in microwave", "put egg 1 in/on microwave 1"),
        ("put a cool egg on sidetable", "put egg 1 on sidetable 1"),
    ],
)
def test_legacy_put_in_on_placement_forms_are_recognised(goal, placement):
    actions = ["take egg 1 from table 1", placement]
    assert "skipped_transform" in tag_failure(goal, actions)


def test_search_exhausted_default_limit_parses_unarticled_alarmclock():
    """The leading 'a' in alarmclock is part of the object, not an optional article."""
    goal = "put alarmclock on table"
    exhausted_actions = [f"go to cabinet {index}" for index in range(DEFAULT_STEP_LIMIT)]
    assert tag_failure(goal, exhausted_actions) == ["search_exhausted"]

    completed_search_actions = [
        "take alarmclock 1 from cabinet 1",
        *[f"go to cabinet {index}" for index in range(DEFAULT_STEP_LIMIT - 1)],
    ]
    assert "search_exhausted" not in tag_failure(goal, completed_search_actions)


def test_transform_verb_goal_parses_unarticled_alarmclock():
    goal = "heat alarmclock and put it in microwave"
    skipped = [
        "take alarmclock 1 from table 1",
        "put alarmclock 1 in microwave 1",
    ]
    transformed = [
        "take alarmclock 1 from table 1",
        "heat alarmclock 1 with microwave 1",
        "put alarmclock 1 in microwave 1",
    ]
    assert "skipped_transform" in tag_failure(goal, skipped)
    assert "skipped_transform" not in tag_failure(goal, transformed)



def test_recorded_real_alfworld_desklamp_order_replay():
    fixture_path = pathlib.Path(__file__).parent / "fixtures" / "alfworld" / "desklamp-order-replay.json"
    evidence = json.loads(fixture_path.read_text(encoding="utf-8"))
    goal = evidence["goal"]

    lamp_first = evidence["lamp_before_pickup"]
    assert lamp_first["complete"] is True
    assert lamp_first["won"] is False
    assert lamp_first["done"] is False
    assert tag_failure(goal, lamp_first["actions"]) == ["desklamp_procedure"]

    official = evidence["official_walkthrough"]
    assert official["complete"] is True
    assert official["won"] is True
    assert official["done"] is True
    assert tag_failure(goal, official["actions"]) == []
