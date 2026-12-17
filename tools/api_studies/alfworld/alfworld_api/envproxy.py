"""Windows side of the ALFWorld game: one ``env_server.py`` process in WSL (CPU only) per worker thread.

Command (no model server, no GPU, no API key):
    wsl.exe -d <distro> -e bash -c "cd ~/test-a-feasibility && CUDA_VISIBLE_DEVICES= exec nice -n 10 \
        .venv/bin/python <instrument>/alfworld_api/env_server.py --data-root ~/test-a-feasibility/alfworld_data/json_2.1.1"
The child environment is the parent's minus the API key and every ``AAMR_*`` variable, with ``WSLENV`` emptied, so
nothing of the batch contract crosses into WSL. Every request has a timeout; a dead or silent server is killed and the
episode becomes an error (the lab retries it), never a result.
"""
from __future__ import annotations

import json
import os
import queue
import subprocess
import threading
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DISTRO = "Ubuntu"
WSL_HOME_DIR = "~/test-a-feasibility"
WSL_PYTHON = ".venv/bin/python"
DATA_ROOT = "~/test-a-feasibility/alfworld_data/json_2.1.1"
NICE = 10
OP_TIMEOUT_S = 180.0
SECRET_ENV = ("ANTHROPIC_API_KEY",)


class EnvError(RuntimeError):
    """The game server failed: the episode is an error, never a result."""


def wsl_path(p: str | Path) -> str:
    """A Windows path with a drive letter -> the same path under /mnt in WSL (no spaces allowed: the path goes into a fixed bash command line)."""
    s = Path(p).resolve().as_posix()
    if len(s) < 3 or s[1] != ":" or " " in s or "'" in s or '"' in s:
        raise EnvError(f"path not usable in WSL: {s}")
    return f"/mnt/{s[0].lower()}{s[2:]}"


def server_argv(distro: str = DISTRO) -> list[str]:
    server = wsl_path(ROOT / "alfworld_api" / "env_server.py")
    cmd = (f"cd {WSL_HOME_DIR} && CUDA_VISIBLE_DEVICES= exec nice -n {NICE} {WSL_PYTHON} {server} "
           f"--data-root {DATA_ROOT}")
    return ["wsl.exe", "-d", distro, "-e", "bash", "-c", cmd]


def child_env(environ=None) -> dict:
    env = dict(os.environ if environ is None else environ)
    for k in list(env):
        if k in SECRET_ENV or k.upper().startswith("AAMR_") or k.upper() in SECRET_ENV:
            env.pop(k)
    env["WSLENV"] = ""
    return env


class EnvProxy:
    """One game server. ``argv`` is replaceable for tests (e.g. a local Python running env_server with a fake game)."""

    def __init__(self, argv: list[str] | None = None, timeout_s: float = OP_TIMEOUT_S, environ=None):
        self.argv = list(argv or server_argv())
        self.timeout_s = timeout_s
        self.environ = environ
        self.proc: subprocess.Popen | None = None
        self.q: queue.Queue = queue.Queue()
        self.lock = threading.Lock()

    def _start(self) -> None:
        flags = getattr(subprocess, "CREATE_NO_WINDOW", 0) | getattr(subprocess, "BELOW_NORMAL_PRIORITY_CLASS", 0)
        self.proc = subprocess.Popen(self.argv, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                     stderr=subprocess.DEVNULL, env=child_env(self.environ), text=True,
                                     encoding="utf-8", errors="replace", bufsize=1, creationflags=flags)
        self.q = queue.Queue()
        t = threading.Thread(target=self._read, args=(self.proc, self.q), daemon=True)
        t.start()

    @staticmethod
    def _read(proc, q) -> None:
        try:
            for line in proc.stdout:
                q.put(line)
        finally:
            q.put(None)

    def _call(self, req: dict) -> dict:
        with self.lock:
            if self.proc is None or self.proc.poll() is not None:
                self._start()
            try:
                self.proc.stdin.write(json.dumps(req) + "\n")
                self.proc.stdin.flush()
            except OSError as e:
                self.kill()
                raise EnvError(f"game server not writable: {type(e).__name__}") from None
            while True:
                try:
                    line = self.q.get(timeout=self.timeout_s)
                except queue.Empty:
                    self.kill()
                    raise EnvError(f"game server silent for {self.timeout_s:.0f} s on {req.get('op')}") from None
                if line is None:
                    self.kill()
                    raise EnvError("game server exited")
                try:
                    rep = json.loads(line)
                except ValueError:
                    continue                      # not a protocol line (should not happen: stdout is reserved)
                if not isinstance(rep, dict):
                    continue
                if not rep.get("ok"):
                    raise EnvError(f"game server: {rep.get('error')}"[:300])
                return rep

    def reset(self, task: str) -> dict:
        return self._call({"op": "reset", "task": task})

    def step(self, action: str) -> dict:
        return self._call({"op": "step", "action": action})

    def kill(self) -> None:
        p, self.proc = self.proc, None
        if p is not None and p.poll() is None:
            try:
                p.kill()
            except OSError:
                pass

    def close(self) -> None:
        if self.proc is not None and self.proc.poll() is None:
            try:
                with self.lock:
                    self.proc.stdin.write(json.dumps({"op": "close"}) + "\n")
                    self.proc.stdin.flush()
                self.proc.wait(timeout=20)
            except (OSError, subprocess.TimeoutExpired):
                pass
        self.kill()
