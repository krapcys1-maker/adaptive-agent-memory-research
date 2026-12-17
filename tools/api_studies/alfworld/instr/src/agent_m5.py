"""M5 agent: acceptance test of the experience_memory 0.1.0 package (certified commit 7ec35fa4) in the lab loop.

One batch of (unit, task, arm, seed) jobs -> one JSONL of results, exactly like the V6 agent (src/agent.py of the
parent instrument, imported here UNCHANGED; its prompts, sampling, parser, counters and game loop are reused).

Arms (catalogue of the child program):
- none:              V6 code, AdaMEM no-memory prompt (unchanged).
- placebo:           V6 code, neutral filler token-matched with the agent's tokenizer (vLLM /tokenize) to the V6
                     retrieved_task block of the same (task, seed) - which is the block the package arm shows.
- experience_memory: the PACKAGE API instead of instrument code: ExperienceMemory(bank).for_task(goal, query_id=task,
                     query_family=<task directory>, seed) and prompt_suffix(block), with the same V6 bank (data/bank.jsonl,
                     via experience_memory.alfworld.from_lab_record) and the same rule (two most goal-similar walkthroughs).
retrieved_task, retrieved_steps and retrieved_plan are NOT in the catalogue (refused). Positive-control jobs
({"control": "positive"}) and the scripted arms of the lab's sensitivity step run through the V6 agent unchanged.

Provenance control (before any episode, in the main process and in every worker):
- vendor/VENDOR.lock.json must exist (written by the lab's preparation step, instrument/prepare.json, from
  `git show 7ec35fa4:<path>`), pin the certified name/version/commit, and every vendored file must hash to the lock;
- the imported `experience_memory` module must be the vendored one (vendor/experience_memory) with __version__ 0.1.0.
Any failure stops the batch (no record is written).

Live-loop parity (every episode): the sha256 of the prompt sent at every step is compared with the prompt the V6
instrument renders for the reference arm (experience_memory -> V6 retrieved_task; placebo/none -> the V6 arm itself,
equal by construction). Results go to metrics: prompt_sha256, reference_prompt_sha256 (step 1), prompts_sha256
(digest of all step hashes), prompt_parity_steps, prompt_parity_mismatch_steps (arm contract: = 0), sources_parity.
Record fields: those of the V6 record (unit, arm, seed, solved, control, memory_sources, actions, metrics, evidence)
plus package_execution {name, version, commit, artifact_sha256, calls, arm} in every experience_memory record.
"""
from __future__ import annotations

import sys

sys.dont_write_bytecode = True

import argparse  # noqa: E402
import hashlib  # noqa: E402
import importlib  # noqa: E402
import json  # noqa: E402
import os  # noqa: E402
import time  # noqa: E402
from multiprocessing import Pool  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
BASE = os.path.dirname(HERE) if os.path.isdir(os.path.join(os.path.dirname(HERE), "instrument")) else HERE
sys.path.insert(0, HERE)
import agent  # noqa: E402  (the V6 agent of the parent instrument, unchanged)
import check_pool_m5 as pool  # noqa: E402

PACKAGE_NAME = "experience_memory"
PACKAGE_VERSION = "0.1.0"
CERT_COMMIT = "7ec35fa441153c8b7b6d64c0c9fa74ec60486101"
PACKAGE_ARM = "experience_memory"
REFERENCE_ARM = {"experience_memory": "retrieved_task", "placebo": "placebo", "none": "none"}
SCRIPTED = ("scripted_expert", "scripted_null")


class ProvenanceError(RuntimeError):
    pass


def sha256_text(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def artifact_digest(files: dict) -> str:
    """Same definition as src/prepare_m5.py: sha256 of the sorted sha256sum-style manifest."""
    return hashlib.sha256("".join(f"{files[p]}  {p}\n" for p in sorted(files)).encode()).hexdigest()


def vendored_digests(base: str = BASE) -> dict:
    root = os.path.join(base, "vendor", PACKAGE_NAME)
    out = {}
    for dirpath, dirnames, filenames in os.walk(root):
        dirnames[:] = sorted(d for d in dirnames if d != "__pycache__")
        for name in sorted(filenames):
            full = os.path.join(dirpath, name)
            rel = os.path.relpath(full, os.path.join(base, "vendor")).replace(os.sep, "/")
            with open(full, "rb") as f:
                out[rel] = hashlib.sha256(f.read()).hexdigest()
    return out


def verify_vendor(base: str = BASE) -> dict:
    """The lock written by the preparation step, checked against the vendored bytes. Raises ProvenanceError."""
    path = os.path.join(base, "vendor", "VENDOR.lock.json")
    if not os.path.isfile(path):
        raise ProvenanceError("vendor/VENDOR.lock.json is missing: the lab's preparation step "
                              "(instrument/prepare.json) has not run on this copy")
    lock = json.load(open(path, encoding="utf-8"))
    pkg = lock.get("package") or {}
    if (pkg.get("name"), pkg.get("version"), pkg.get("commit")) != (PACKAGE_NAME, PACKAGE_VERSION, CERT_COMMIT):
        raise ProvenanceError(f"the lock pins {pkg}, not the certified {PACKAGE_NAME} {PACKAGE_VERSION} {CERT_COMMIT}")
    if lock.get("byte_equal_to_commit") is not True:
        raise ProvenanceError("the lock does not record byte equality with the certified commit")
    have, want = vendored_digests(base), lock.get("files") or {}
    if set(have) != set(want):
        raise ProvenanceError(f"vendored files {sorted(have)} differ from the lock {sorted(want)}")
    bad = sorted(p for p in have if have[p] != want[p])
    if bad:
        raise ProvenanceError(f"vendored files changed after the lock: {bad}")
    if artifact_digest(have) != lock.get("artifact_sha256"):
        raise ProvenanceError("artifact digest differs from the lock")
    return lock


def load_package(base: str = BASE, lock: dict | None = None):
    """Import the vendored package and check that it is the vendored one."""
    vendor = os.path.realpath(os.path.join(base, "vendor"))
    pkg_dir = os.path.join(vendor, PACKAGE_NAME)
    loaded = sys.modules.get(PACKAGE_NAME)
    if loaded is not None and not os.path.realpath(getattr(loaded, "__file__", "")).startswith(pkg_dir + os.sep):
        raise ProvenanceError(f"another {PACKAGE_NAME} is already imported: {getattr(loaded, '__file__', None)}")
    if vendor not in [os.path.realpath(p) for p in sys.path if p]:
        sys.path.insert(0, vendor)
    em = importlib.import_module(PACKAGE_NAME)
    importlib.import_module(PACKAGE_NAME + ".alfworld")
    if not os.path.realpath(em.__file__).startswith(pkg_dir + os.sep):
        raise ProvenanceError(f"{PACKAGE_NAME} was imported from {em.__file__}, not from the vendored copy")
    if em.__version__ != PACKAGE_VERSION or (lock and lock["package"]["version"] != em.__version__):
        raise ProvenanceError(f"{PACKAGE_NAME} version {em.__version__} is not {PACKAGE_VERSION}")
    return em


# state of one worker process
EM = None
LOCK: dict = {}
MEMORY = None


def init_worker(data_root, bank_path, pilot_path, held_ids=(), held_families=(), base=BASE):
    """V6 init (bank, data root, pilot) + provenance check + the package's bank and memory over the same bank."""
    global EM, LOCK, MEMORY
    agent.init(data_root, bank_path, pilot_path)
    LOCK = verify_vendor(base)
    EM = load_package(base, LOCK)
    bank = EM.ExperienceBank((EM.alfworld.from_lab_record(b) for b in agent.BANK),
                             held_out_ids=list(held_ids), held_out_families=list(held_families))
    MEMORY = EM.ExperienceMemory(bank)  # V5B defaults = the measured rule: k = 2, goal Jaccard, walkthrough_v5b


def package_execution(calls: int) -> dict:
    return {"name": PACKAGE_NAME, "version": EM.__version__, "commit": LOCK["package"]["commit"],
            "artifact_sha256": LOCK["artifact_sha256"], "calls": calls, "arm": PACKAGE_ARM}


def _reminder() -> str:
    return agent.FORMAT_REMINDER if agent.CFG["format_reminder"] else ""


def select_block(task: str, goal: str, arm: str, seed: int) -> dict:
    """The block of one episode: the suffix sent, the V6 reference suffix and the V6 block metrics."""
    agent.BLOCK_INFO.clear()
    if arm == "none":
        suffix = agent.ACTION_INSTR + _reminder()
        return {"suffix": suffix, "ref_suffix": suffix, "sources": [], "memory_tokens": 0, "calls": 0,
                "sources_parity": None, "excluded": None,
                "block": {"matched_block_tokens": None, "block_length_diff": None, "content_tokens": None}}
    if arm == "placebo":
        block, sources = agent.choose_memory(task, goal, "placebo", seed, agent.BANK)
        binfo = dict(agent.BLOCK_INFO)
        suffix = agent.MEMORY_WRAPPER.format(retrieved_exp=block) + _reminder()
        mem = agent.count_tokens(agent.MEMORY_WRAPPER.format(retrieved_exp=block))
        matched = agent.count_tokens(agent.MEMORY_WRAPPER.format(retrieved_exp=binfo["target_block"]))
        return {"suffix": suffix, "ref_suffix": suffix, "sources": sources, "memory_tokens": mem, "calls": 0,
                "sources_parity": None, "excluded": None,
                "block": {"matched_block_tokens": matched, "block_length_diff": round(mem / matched - 1, 4),
                          "content_tokens": 0}}
    if arm != PACKAGE_ARM:
        raise ValueError(f"arm {arm} is not in the M5 catalogue")
    # package API (the measured configuration), then the V6 reference rendering of the same rule
    shown = MEMORY.for_task(goal, query_id=task, query_family=pool.family_of(task), seed=seed)
    suffix = EM.prompt_suffix(shown.block, format_reminder=agent.CFG["format_reminder"])
    calls = 2
    ref_block, ref_sources = agent.choose_memory(task, goal, REFERENCE_ARM[arm], seed, agent.BANK)
    agent.BLOCK_INFO.clear()
    ref_suffix = agent.MEMORY_WRAPPER.format(retrieved_exp=ref_block) + _reminder()
    text = shown.block.text
    ref_wrapped = agent.MEMORY_WRAPPER.format(retrieved_exp=ref_block)
    matched = agent.count_tokens(ref_wrapped)
    if text:
        wrapped = EM.MEMORY_WRAPPER.format(retrieved_exp=text)
        mem = matched if wrapped == ref_wrapped else agent.count_tokens(wrapped)
        content = agent.count_tokens(text)
    else:
        mem, content = 0, 0
    return {"suffix": suffix, "ref_suffix": ref_suffix, "sources": list(shown.block.item_ids),
            "memory_tokens": mem, "calls": calls,
            "sources_parity": int(list(shown.block.item_ids) == list(ref_sources)),
            "excluded": len(shown.retrieval.excluded_ids),
            "block": {"matched_block_tokens": matched, "block_length_diff": round(mem / matched - 1, 4),
                      "content_tokens": content}}


def make_env(task: str):
    """The V6 game environment (tests replace this function)."""
    import textworld
    import textworld.gym
    from alfworld.agents.environment.alfred_tw_env import AlfredDemangler, AlfredInfos
    game = os.path.join(agent.DATA_ROOT, *task.split("/"), "game.tw-pddl")
    infos = textworld.EnvInfos(won=True, admissible_commands=True)
    env_id = textworld.gym.register_game(game, infos, max_episode_steps=agent.CFG["max_steps"],
                                         wrappers=[AlfredDemangler(), AlfredInfos])
    return textworld.gym.make(env_id)


def parity_metrics(sent: list, ref: list, ref_arm: str) -> dict:
    return {"reference_arm": ref_arm,
            "prompt_sha256": sent[0] if sent else None,
            "reference_prompt_sha256": ref[0] if ref else None,
            "prompts_sha256": hashlib.sha256("".join(sent).encode()).hexdigest() if sent else None,
            "prompt_parity_steps": len(sent),
            "prompt_parity_mismatch_steps": sum(a != b for a, b in zip(sent, ref)) + abs(len(sent) - len(ref))}


def delegated_episode(job: dict) -> dict:
    """Positive-control and scripted jobs: the V6 episode unchanged; the prompts it sends are hashed."""
    hashes, orig = [], agent.chat

    def recording_chat(prompt, seed):
        hashes.append(sha256_text(prompt))
        return orig(prompt, seed)

    agent.chat = recording_chat
    try:
        r = agent.episode(job)
    finally:
        agent.chat = orig
    if "metrics" in r:
        r["metrics"].update(parity_metrics(hashes, hashes, "v6_code"))
    return r


def episode(job: dict) -> dict:
    task, arm, seed = job["task"], job["arm"], int(job["seed"])
    if job.get("control") == "positive" or arm in SCRIPTED:
        return delegated_episode(job)
    t0 = time.time()
    env = make_env(task)
    try:
        obs, info = env.reset()
        obs0 = obs.split("\n\n", 1)[-1] if "Your task is to" in obs.split("\n\n", 1)[-1] else obs
        goal = agent.goal_of(obs)
        agent.MISMATCH_INFO.clear()
        sel = select_block(task, goal, arm, seed)
        suffix, ref_suffix, sources = sel["suffix"], sel["ref_suffix"], sel["sources"]
        sent_h, ref_h = [], []
        hist, tokens, invalid, won, cur = [], 0, 0, False, obs0
        no_tag, bad_samples, empty_retries = 0, [], 0
        truncated, untagged_nt = 0, 0
        limit = float(os.environ.get("LADDER_EPISODE_TIMEOUT", "5400"))
        for step in range(agent.CFG["max_steps"]):
            if time.time() - t0 > limit:
                raise TimeoutError(f"episode over {limit:.0f} s at step {step}")
            adm = "\n ".join(f"'{s}'" for s in info["admissible_commands"] if s != "help")
            if step == 0:
                p = agent.TEMPLATE_NO_HIS.format(current_observation=cur, admissible_actions=adm)
            else:
                recent = hist[-agent.CFG["history_length"]:]
                start = len(hist) - len(recent)
                ah = "\n".join(f"[Observation {start + j + 1}: '{o}', Action {start + j + 1}: '{a}']"
                               for j, (o, a) in enumerate(recent))
                p = agent.TEMPLATE.format(task_description=goal, step_count=len(hist), history_length=len(recent),
                                          action_history=ah, current_step=len(hist) + 1, current_observation=cur,
                                          admissible_actions=adm)
            prompt = p + suffix
            sent_h.append(sha256_text(prompt))
            ref_h.append(sha256_text(p + ref_suffix))
            text, used, n_empty, finish = agent.chat(prompt, agent._h(job["unit"], arm, seed, step) % (2 ** 31))
            tokens += used
            empty_retries += n_empty
            c = agent.classify_answer(text, finish)
            truncated += c["truncated"]
            untagged_nt += c["untagged_not_truncated"]
            action, ok = agent.parse_action(text, info["admissible_commands"])
            invalid += (not ok)
            if not ok:
                no_tag += ("<action>" not in text)
                if len(bad_samples) < 3:
                    bad_samples.append(text[-160:])
            hist.append((cur, action))
            cur, _r, done, info = env.step(action)
            won = won or bool(info["won"])
            if done:
                break
        rec = {"unit": job["unit"], "arm": arm, "seed": seed, "solved": bool(won),
               "memory_sources": sources,
               "actions": [a for _, a in hist],
               "metrics": {"memory_tokens": sel["memory_tokens"], "tokens": tokens, "steps": len(hist),
                           "invalid_actions": invalid, "invalid_no_action_tag": no_tag,
                           "truncated": truncated, "untagged_not_truncated": untagged_nt,
                           **agent.similarity_metrics(goal, sources, agent.BANK),
                           "mismatched_pool": None, "mismatched_length_diff": None, "overlap_with_retrieved": None,
                           **sel["block"], "plan_digit_count": None, "steps_observation_count": None,
                           "invalid_samples": bad_samples, "empty_retries": empty_retries,
                           "seconds": round(time.time() - t0, 1),
                           "temperature": agent.CFG["temperature"], "max_tokens": agent.CFG["max_tokens"],
                           "min_tokens": agent.CFG["min_tokens"], "format_reminder": agent.CFG["format_reminder"],
                           "max_steps": agent.CFG["max_steps"], "model": agent.CFG["model"],
                           **parity_metrics(sent_h, ref_h, REFERENCE_ARM[arm]),
                           "sources_parity": sel["sources_parity"], "package_excluded_items": sel["excluded"]},
               "evidence": (f"goal: {goal} | won: {won} | last: " +
                            " ; ".join(f"{a} -> {' '.join(o.split())[:60]}" for o, a in
                                       list(zip([h[0] for h in hist[1:]] + [cur], [h[1] for h in hist]))[-4:]))[:500]}
        if arm == PACKAGE_ARM:
            rec["package_execution"] = package_execution(sel["calls"])
        return rec
    except Exception as e:  # missing result -> the lab retries; never report a fake 'solved'
        return {"unit": job["unit"], "arm": arm, "seed": seed, "error": repr(e)[:300]}
    finally:
        env.close()


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--batch", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--data-root", default=os.path.expanduser("~/test-a-feasibility/alfworld_data/json_2.1.1"))
    ap.add_argument("--bank", default=os.path.join(BASE, "data", "bank.jsonl"))
    ap.add_argument("--parallel", type=int, default=24)
    ap.add_argument("--pilot-walkthroughs", default=os.path.join(BASE, "data", "pilot_walkthroughs.jsonl"))
    ap.add_argument("--min-tokens", type=int, default=None)
    a = ap.parse_args(argv)
    if a.min_tokens is not None:
        agent.CFG["min_tokens"] = a.min_tokens
        os.environ["LADDER_MIN_TOKENS"] = str(a.min_tokens)
    jobs = [json.loads(line) for line in open(a.batch, encoding="utf-8") if line.strip()]
    probs = pool.check_jobs(jobs, pool.load_reference(BASE))
    if probs:
        sys.exit("refusing the batch: " + "; ".join(probs[:5]) + (f" (+{len(probs) - 5})" if len(probs) > 5 else ""))
    try:
        verify_vendor(BASE)
    except ProvenanceError as e:
        sys.exit(f"refusing the batch: {e}")
    held_ids = sorted({j["task"] for j in jobs})
    held_fams = sorted({pool.family_of(t) for t in held_ids})
    with Pool(a.parallel, initializer=init_worker,
              initargs=(a.data_root, a.bank, a.pilot_walkthroughs, held_ids, held_fams, BASE)) as p, \
            open(a.out, "a", encoding="utf-8") as f:
        for r in p.imap_unordered(episode, jobs):
            if "error" in r:
                print("episode error", r, file=sys.stderr, flush=True)
                continue
            f.write(json.dumps(r) + "\n")
            f.flush()
            os.fsync(f.fileno())


if __name__ == "__main__":
    main()
