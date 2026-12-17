"""ALFWorld game server of the ALFWorld API instrument: runs INSIDE WSL (CPU only), one process per worker thread.

Started by ``envproxy.EnvProxy`` as ``nice -n 10 <WSL venv python> env_server.py --data-root <json_2.1.1>``; speaks
JSON lines on stdin/stdout (one request -> one reply), nothing else is printed on stdout:

    {"op": "reset", "task": "train/<family>/<trial>"} -> {"ok": true, "obs": ..., "admissible": [...], "won": false}
    {"op": "step", "action": "<text>"}                 -> {"ok": true, "obs": ..., "admissible": [...], "won": b, "done": b}
    {"op": "close"}                                     -> {"ok": true}   (then the process exits)
    any failure                                         -> {"ok": false, "error": "..."}

The game is the V6 game exactly (``agent.episode`` of the V6 instrument): ``textworld.gym.register_game(game.tw-pddl,
EnvInfos(won, admissible_commands), max_episode_steps=50, wrappers=[AlfredDemangler(), AlfredInfos])``. Only games of
the ``train`` split are served (``valid_unseen`` is never used; ``valid_seen`` is not part of this instrument).

No model, no network, no GPU: ``CUDA_VISIBLE_DEVICES`` is emptied before any import, and this file imports nothing
but the standard library, textworld and alfworld's environment wrappers. The API key never reaches this process.
"""
import os

os.environ["CUDA_VISIBLE_DEVICES"] = ""          # before any import that could see a GPU

import argparse  # noqa: E402
import json  # noqa: E402
import sys  # noqa: E402

MAX_STEPS = 50
SPLITS = ("train",)


def _game_path(data_root, task):
    parts = str(task).split("/")
    if len(parts) != 3 or parts[0] not in SPLITS or any(p in ("", ".", "..") for p in parts):
        raise ValueError(f"refusing task {task!r}: only {SPLITS} games train/<family>/<trial>")
    path = os.path.join(data_root, *parts, "game.tw-pddl")
    if not os.path.isfile(path):
        raise FileNotFoundError(f"no game file for {task}")
    return path


class Game:
    def __init__(self, data_root):
        self.data_root = data_root
        self.env = None

    def close(self):
        if self.env is not None:
            try:
                self.env.close()
            finally:
                self.env = None

    def reset(self, task):
        import textworld
        import textworld.gym
        from alfworld.agents.environment.alfred_tw_env import AlfredDemangler, AlfredInfos
        self.close()
        game = _game_path(self.data_root, task)
        infos = textworld.EnvInfos(won=True, admissible_commands=True)
        env_id = textworld.gym.register_game(game, infos, max_episode_steps=MAX_STEPS,
                                             wrappers=[AlfredDemangler(), AlfredInfos])
        self.env = textworld.gym.make(env_id)
        obs, info = self.env.reset()
        return {"obs": obs, "admissible": list(info["admissible_commands"]), "won": bool(info.get("won"))}

    def step(self, action):
        if self.env is None:
            raise RuntimeError("step before reset")
        obs, _r, done, info = self.env.step(str(action))
        return {"obs": obs, "admissible": list(info["admissible_commands"]), "won": bool(info["won"]),
                "done": bool(done)}


def serve(data_root, inp=sys.stdin, out=sys.stdout):
    game = Game(data_root)
    try:
        for line in inp:
            if not line.strip():
                continue
            try:
                req = json.loads(line)
                op = req.get("op")
                if op == "reset":
                    rep = game.reset(req["task"])
                elif op == "step":
                    rep = game.step(req["action"])
                elif op == "close":
                    out.write(json.dumps({"ok": True}) + "\n")
                    out.flush()
                    return 0
                else:
                    raise ValueError(f"unknown op {op!r}")
                rep["ok"] = True
            except Exception as e:  # noqa: BLE001 - every failure is a reply, the caller decides
                rep = {"ok": False, "error": f"{type(e).__name__}: {e}"[:400]}
            out.write(json.dumps(rep) + "\n")
            out.flush()
    finally:
        game.close()
    return 0


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--data-root", required=True)
    a = ap.parse_args(argv)
    # textworld/alfworld may print to stdout: keep the protocol stream clean (everything else goes to stderr)
    proto = os.fdopen(os.dup(sys.stdout.fileno()), "w", encoding="utf-8", buffering=1)
    os.dup2(sys.stderr.fileno(), sys.stdout.fileno())
    return serve(os.path.expanduser(a.data_root), sys.stdin, proto)


if __name__ == "__main__":
    sys.exit(main())
