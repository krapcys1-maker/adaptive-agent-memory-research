"""Run the recorded actions of two B07 games again in ALFWorld and print how the environment answered.

The published records keep the actions, not every reply. Section 6 needs the replies for B07 L45 and L57.
Needs `alfworld` and its train games (ALFWORLD_DATA). CPU only, under a minute:
    python paper/preprint-1/scripts/replay_two_object_games.py > paper/preprint-1/derived/replay_two_object_games.txt
"""
import json
import os
from pathlib import Path

import textworld
import textworld.gym
from alfworld.agents.environment.alfred_tw_env import AlfredDemangler, AlfredInfos

CELL = Path(__file__).resolve().parents[3] / "data/contrib/placebo-v4-B07-r1-mt8-fr0"
GAMES = Path(os.environ["ALFWORLD_DATA"]) / "json_2.1.1"


def main(lines=(45, 57)):
    jobs = [json.loads(x) for x in (CELL / "batch.jsonl").read_text(encoding="utf-8").splitlines()]
    task = {(j["unit"], j["arm"], j["seed"]): j["task"] for j in jobs}
    rows = (CELL / "records.jsonl").read_text(encoding="utf-8").splitlines()
    for line in lines:
        row = json.loads(rows[line - 1])
        name = task[row["unit"], row["arm"], row["seed"]]
        env = textworld.gym.make(textworld.gym.register_game(
            str(GAMES / name / "game.tw-pddl"), textworld.EnvInfos(won=True, admissible_commands=True),
            max_episode_steps=50, wrappers=[AlfredDemangler(), AlfredInfos]))
        env.reset()
        print(f"B07 L{line} {name.split('/')[1]} (recorded solved: {row['solved']})")
        for step, action in enumerate(row["actions"], 1):
            reply, _, _, info = env.step(action)
            if action.split()[0] in ("take", "move", "inventory", "examine"):
                print(f"  {step:2d}  {action}  ->  {' '.join(reply.split())}")
        print(f"  replayed solved: {info['won']}")
        env.close()


if __name__ == "__main__":
    main()
