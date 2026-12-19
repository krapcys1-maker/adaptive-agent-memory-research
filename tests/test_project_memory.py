from __future__ import annotations

import json
import tempfile
import threading
import time
import unittest
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from unittest.mock import patch

from tools.project_memory import cli
from tools.project_memory.memory_store import MemoryStore
from tools.project_memory.server import McpServer


class ProjectMemoryTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temporary = tempfile.TemporaryDirectory()
        self.root = Path(self.temporary.name)
        (self.root / "memory").mkdir()
        (self.root / "memory" / "CURRENT_STATE.md").write_text(
            "# State\nResearch temporal and emotional memory.", encoding="utf-8"
        )
        (self.root / "notes.md").write_text(
            "# Retrieval note\nLexical search is the initial baseline.", encoding="utf-8"
        )
        self.store = MemoryStore(self.root)

    def tearDown(self) -> None:
        self.temporary.cleanup()

    def test_add_search_and_provenance(self) -> None:
        event = self.store.add(
            kind="finding",
            title="Append-only evidence",
            summary="Immutable evidence protects provenance.",
            source_refs=["paper:example"],
            confidence="medium",
        )
        hits = self.store.search("immutable provenance")
        self.assertEqual(event["id"], hits[0]["id_or_path"])
        self.assertEqual("memory:finding", hits[0]["kind"])
        loaded = self.store.get(event["id"])
        self.assertTrue(loaded["is_active"])
        self.assertEqual(["paper:example"], loaded["event"]["source_refs"])

    def test_supersede_preserves_history_and_hides_old_record(self) -> None:
        old = self.store.add(
            kind="decision",
            title="Use vector-only retrieval",
            summary="Vector search is sufficient.",
        )
        new = self.store.supersede(
            memory_id=old["id"],
            reason="Lexical matches remain important.",
            summary="Use a lexical baseline before hybrid retrieval.",
        )
        self.assertFalse(self.store.get(old["id"])["is_active"])
        self.assertTrue(self.store.get(new["id"])["is_active"])
        self.assertEqual(old["id"], new["supersedes"])
        self.assertEqual(2, len(self.store.timeline()))
        self.assertFalse(any(hit["id_or_path"] == old["id"] for hit in self.store.search("vector")))

    def test_documents_and_context_are_indexed(self) -> None:
        hits = self.store.search("lexical baseline")
        self.assertTrue(any(hit["id_or_path"] == "notes.md" for hit in hits))
        context = self.store.context("emotional retrieval", char_budget=2000)
        self.assertTrue(context["context"].startswith("# State"))
        self.assertLessEqual(context["characters_used"], 2000)

    def test_long_state_summary_cannot_starve_retrieved_evidence(self) -> None:
        (self.root / "memory" / "CURRENT_STATE.md").write_text(
            "# State\n" + ("Temporal and emotional memory diagnostics. " * 2000),
            encoding="utf-8",
        )
        for index in range(6):
            (self.root / f"evidence-{index}.md").write_text(
                f"# Evidence {index}\nEmotional retrieval evidence number {index}.",
                encoding="utf-8",
            )
        self.store.rebuild_index()

        context = self.store.context("emotional retrieval", char_budget=4000)

        self.assertLessEqual(context["characters_used"], 4000)
        state = next(
            section
            for section in context["sections"]
            if section["id_or_path"] == "memory/CURRENT_STATE.md"
        )
        self.assertTrue(state["truncated"])
        self.assertLessEqual(state["characters"], int(4000 * context["state_share"]))

        retrieved = [
            section
            for section in context["sections"]
            if section["id_or_path"] != "memory/CURRENT_STATE.md"
        ]
        self.assertTrue(retrieved, "search hits must reach the bundle")
        self.assertTrue(
            all(section["characters"] > 0 for section in retrieved),
            "every retrieved section must receive part of the budget",
        )

    def test_truncated_sections_are_marked_rather_than_cut_silently(self) -> None:
        (self.root / "memory" / "CURRENT_STATE.md").write_text(
            "# State\n" + ("Consolidation and replay. " * 1000), encoding="utf-8"
        )
        self.store.rebuild_index()
        context = self.store.context("consolidation replay", char_budget=1000)
        self.assertIn("[truncated]", context["context"])

    def test_context_without_hits_still_returns_state(self) -> None:
        context = self.store.context("no matching terms whatsoever", char_budget=2000)
        self.assertTrue(context["context"].startswith("# State"))
        self.assertLessEqual(context["characters_used"], 2000)

    def test_status_exposes_head_and_canonical_digest(self) -> None:
        first = self.store.status()
        self.assertEqual(64, len(first["events_sha256"]))
        self.assertIn("git_head", first)

        unchanged = self.store.status()
        self.assertEqual(first["events_sha256"], unchanged["events_sha256"])

        self.store.add(
            kind="decision",
            title="Concurrent append",
            summary="A second agent appended an event.",
        )
        after = self.store.status()
        self.assertNotEqual(
            first["events_sha256"],
            after["events_sha256"],
            "an append must change the canonical digest so a stale reader can notice",
        )

    def test_glossary_expands_a_foreign_query_to_reach_english_records(self) -> None:
        """A question asked in one language must reach records written in another.

        PMLAB-XLANG-E1 measured Recall@10 of 0.156 for Polish queries against
        this English store, with 26 of 45 returning no candidates at all.
        """
        (self.root / "memory" / "glossary.json").write_text(
            json.dumps({"terms": {"pamieci": "memory", "wyszukiwanie": "retrieval"}}),
            encoding="utf-8",
        )
        (self.root / "note-en.md").write_text(
            "# Retrieval note\nLexical retrieval over durable memory.", encoding="utf-8"
        )
        store = MemoryStore(self.root)
        store.rebuild_index()

        self.assertEqual([], store.search("wyszukiwanie pamieci", expand=False))
        self.assertTrue(store.search("wyszukiwanie pamieci", expand=True))

    def test_expansion_leaves_a_query_without_glossary_terms_unchanged(self) -> None:
        (self.root / "memory" / "glossary.json").write_text(
            json.dumps({"terms": {"pamieci": "memory"}}), encoding="utf-8"
        )
        store = MemoryStore(self.root)
        self.assertEqual("lexical baseline", store.expand_query("lexical baseline"))

    def test_expansion_does_not_repeat_a_term_already_present(self) -> None:
        (self.root / "memory" / "glossary.json").write_text(
            json.dumps({"terms": {"pamieci": "memory"}}), encoding="utf-8"
        )
        store = MemoryStore(self.root)
        self.assertEqual("memory pamieci", store.expand_query("memory pamieci"))

    def test_a_missing_glossary_is_not_an_error(self) -> None:
        store = MemoryStore(self.root)
        self.assertEqual("wyszukiwanie", store.expand_query("wyszukiwanie"))
        self.assertIsInstance(store.search("lexical"), list)

    def test_generated_work_directories_are_not_indexed(self) -> None:
        for name in ("work", "primary-work"):
            generated = self.root / "data" / "lab" / "benchmark" / name
            generated.mkdir(parents=True)
            (generated / "duplicate.txt").write_text(
                "This generated corpus copy must not pollute durable project memory.", encoding="utf-8"
            )
        report = self.store.rebuild_index()
        self.assertEqual(2, report["documents"])
        self.assertFalse(any(hit["id_or_path"].endswith("duplicate.txt") for hit in self.store.search("generated corpus copy")))

    def test_top_level_tmp_is_not_indexed_but_nested_tmp_is(self) -> None:
        scratch = self.root / "tmp"
        scratch.mkdir()
        (scratch / "summary.json").write_text(
            '{"note": "Disposable scratch must not pollute durable project memory."}',
            encoding="utf-8",
        )
        nested = self.root / "data" / "lab" / "tmp"
        nested.mkdir(parents=True)
        (nested / "kept.txt").write_text(
            "Nested tmp research data must remain searchable.", encoding="utf-8"
        )
        report = self.store.rebuild_index()
        self.assertEqual(3, report["documents"])
        scratch_hits = self.store.search("Disposable scratch")
        self.assertFalse(any(hit["id_or_path"].startswith("tmp/") for hit in scratch_hits))
        nested_hits = self.store.search("Nested tmp research")
        self.assertTrue(any(hit["id_or_path"] == "data/lab/tmp/kept.txt" for hit in nested_hits))

    def test_malformed_event_is_reported_without_losing_valid_events(self) -> None:
        self.store.initialize()
        self.store.events_path.write_text(
            '{"id":"PM-valid","operation":"create","kind":"finding","title":"A","summary":"B"}\nnot-json\n',
            encoding="utf-8",
        )
        status = self.store.status()
        self.assertEqual(1, status["events"])
        self.assertEqual(1, len(status["event_errors"]))

    def test_concurrent_writers_do_not_lose_events(self) -> None:
        def write(number: int) -> str:
            event = MemoryStore(self.root).add(
                kind="session",
                title=f"Concurrent session {number}",
                summary=f"Writer {number} completed.",
            )
            return event["id"]

        with ThreadPoolExecutor(max_workers=4) as executor:
            identifiers = list(executor.map(write, range(12)))
        events, errors = self.store.load_events()
        self.assertEqual(12, len(events))
        self.assertEqual(12, len(set(identifiers)))
        self.assertEqual([], errors)
        self.assertEqual(12, self.store.status()["active_memories"])

    def test_concurrent_supersedes_of_one_record_leave_one_successor(self) -> None:
        """Every writer used to pass the is-active check before any of them took the lock."""
        from tools.project_memory.memory_store import MemoryError

        writers = 6
        for attempt in range(10):
            root = self.root / f"race-{attempt}"
            original = MemoryStore(root).add(kind="decision", title="T", summary="S")["id"]
            barrier = threading.Barrier(writers, timeout=10)

            def supersede(number: int) -> str | Exception:
                store = MemoryStore(root)
                barrier.wait()
                try:
                    return store.supersede(memory_id=original, reason=f"writer {number}")["id"]
                except MemoryError as exc:
                    return exc

            with ThreadPoolExecutor(max_workers=writers) as executor:
                outcomes = list(executor.map(supersede, range(writers)))

            succeeded = [outcome for outcome in outcomes if isinstance(outcome, str)]
            refused = [outcome for outcome in outcomes if isinstance(outcome, MemoryError)]
            events, errors = MemoryStore(root).load_events()
            targets = Counter(event["supersedes"] for event in events if event.get("supersedes"))
            self.assertEqual([], [target for target, count in targets.items() if count > 1])
            self.assertEqual(1, len(succeeded), f"attempt {attempt}: {outcomes}")
            self.assertEqual(writers - 1, len(refused), f"attempt {attempt}: {outcomes}")
            self.assertTrue(all("already superseded" in str(exc) for exc in refused))
            self.assertEqual([original, succeeded[0]], [event["id"] for event in events])
            self.assertEqual([], errors)

    def test_mcp_surface_and_tool_call(self) -> None:
        server = McpServer(self.store)
        listed = server.handle({"jsonrpc": "2.0", "id": 1, "method": "tools/list"})
        names = {tool["name"] for tool in listed["result"]["tools"]}
        self.assertIn("memory_search", names)
        response = server.handle(
            {
                "jsonrpc": "2.0",
                "id": 2,
                "method": "tools/call",
                "params": {"name": "memory_status", "arguments": {}},
            }
        )
        payload = json.loads(response["result"]["content"][0]["text"])
        self.assertFalse(payload["model_api_required"])

    def test_cli_forces_unicode_safe_output(self) -> None:
        class LegacyStream:
            def __init__(self) -> None:
                self.configuration: dict[str, str] = {}

            def reconfigure(self, **configuration: str) -> None:
                self.configuration = configuration

        stdout = LegacyStream()
        stderr = LegacyStream()
        with patch.object(cli.sys, "stdout", stdout), patch.object(cli.sys, "stderr", stderr):
            cli._configure_standard_streams()
        self.assertEqual({"encoding": "utf-8", "errors": "backslashreplace"}, stdout.configuration)
        self.assertEqual({"encoding": "utf-8", "errors": "backslashreplace"}, stderr.configuration)

    def test_superseded_records_never_appear_in_search(self) -> None:
        """The supersession filter is load-bearing and must survive any index change.

        PMLAB-STALE-E1 measured that a superseded memory and its replacement sit
        at the 99.5th percentile of corpus similarity, with two pairs at cosine
        exactly 1.000. Content cannot separate them, so this filter is the only
        thing preventing a stale record from being returned as the top result —
        6 of 9 were the nearest neighbour with the filter removed.
        """
        old = self.store.add(
            kind="finding",
            title="Bridge completed",
            summary="The public bridge run completed successfully.",
            source_refs=["docs/bridge.md"],
        )
        new = self.store.supersede(
            memory_id=old["id"],
            reason="The first run was invalidated by a framing defect.",
            title="Bridge completed",
            summary="The public bridge run completed after a framing repair.",
            source_refs=["docs/bridge.md"],
        )
        hits = {hit["id_or_path"] for hit in self.store.search("bridge completed", limit=50)}
        self.assertIn(new["id"], hits)
        self.assertNotIn(old["id"], hits, "a superseded record must never be searchable")
        self.assertIsNotNone(self.store.get(old["id"]), "it must still be reachable by exact id")
        self.assertFalse(self.store.get(old["id"])["is_active"])

    def test_a_live_writers_lock_is_never_stolen(self) -> None:
        """The previous rule broke any lock older than 120 seconds.

        That steals the lock from a writer that is merely slow — a paused agent,
        a machine under load, a debugger — and lets two writers append at once,
        which is exactly what the lock exists to prevent. See issue #28.
        """
        import os

        from tools.project_memory import memory_store

        lock = self.root / "memory" / ".events.lock"
        lock.parent.mkdir(parents=True, exist_ok=True)
        lock.write_text(
            json.dumps({"pid": os.getpid(), "host": memory_store.socket.gethostname(),
                        "acquired_at": "2020-01-01T00:00:00Z"}),
            encoding="utf-8",
        )
        # Ten minutes old: far past the 120-second rule that used to steal it,
        # and far short of the ceiling that applies regardless of owner.
        stale = time.time() - 600
        os.utime(lock, (stale, stale))
        self.assertEqual("", memory_store._breakable_reason(lock))

    def test_a_dead_owners_lock_is_recovered(self) -> None:
        from tools.project_memory import memory_store

        lock = self.root / "memory" / ".events.lock"
        lock.parent.mkdir(parents=True, exist_ok=True)
        lock.write_text(
            json.dumps({"pid": 999999, "host": memory_store.socket.gethostname(),
                        "acquired_at": "2020-01-01T00:00:00Z"}),
            encoding="utf-8",
        )
        self.assertIn("is gone", memory_store._breakable_reason(lock))

    def test_a_lock_held_on_another_host_is_not_broken_by_pid(self) -> None:
        """A remote process id means nothing here, as on a synced filesystem."""
        import os

        from tools.project_memory import memory_store

        lock = self.root / "memory" / ".events.lock"
        lock.parent.mkdir(parents=True, exist_ok=True)
        lock.write_text(
            json.dumps({"pid": os.getpid(), "host": "some-other-machine",
                        "acquired_at": "2020-01-01T00:00:00Z"}),
            encoding="utf-8",
        )
        self.assertEqual("", memory_store._breakable_reason(lock))

    def test_a_malformed_lock_survives_until_the_long_ceiling(self) -> None:
        import os

        from tools.project_memory import memory_store

        lock = self.root / "memory" / ".events.lock"
        lock.parent.mkdir(parents=True, exist_ok=True)
        lock.write_text("12345 not-json", encoding="utf-8")
        self.assertEqual("", memory_store._breakable_reason(lock))

        os.utime(lock, (0, 0))
        self.assertIn("ceiling", memory_store._breakable_reason(lock))

    def test_probing_a_process_does_not_signal_it(self) -> None:
        """On Windows os.kill(pid, 0) calls TerminateProcess and would kill it."""
        import os

        from tools.project_memory.memory_store import _process_is_alive

        self.assertTrue(_process_is_alive(os.getpid()))
        self.assertTrue(_process_is_alive(os.getpid()), "still alive after probing")
        self.assertFalse(_process_is_alive(999999))
        self.assertFalse(_process_is_alive(0))


class EvidenceProvenanceTests(unittest.TestCase):
    """An external audit (gpt raport, 2026-11-18): a finding without sources was accepted, and the
    verifier then flagged the immutable log for ever. The store must refuse it before writing."""

    def setUp(self) -> None:
        self.temporary = tempfile.TemporaryDirectory()
        self.root = Path(self.temporary.name)
        (self.root / "memory").mkdir()
        self.store = MemoryStore(self.root)
        self.store.initialize()

    def tearDown(self) -> None:
        self.temporary.cleanup()

    def log_bytes(self) -> bytes:
        path = self.root / "memory" / "events.jsonl"
        return path.read_bytes() if path.exists() else b""

    def test_evidence_kinds_match_the_verifier(self) -> None:
        import importlib.util

        script = Path(__file__).resolve().parents[1] / "scripts" / "verify_memory_integrity.py"
        spec = importlib.util.spec_from_file_location("verify_memory_integrity_for_test", script)
        verifier = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(verifier)
        from tools.project_memory import memory_store

        self.assertEqual(set(verifier.EVIDENCE_KINDS), set(memory_store.EVIDENCE_KINDS))

    def test_add_refuses_evidence_without_sources_and_writes_nothing(self) -> None:
        from tools.project_memory.memory_store import MemoryError

        before = self.log_bytes()
        for kind in ("finding", "failure"):
            for refs in (None, [], "", ["  "]):
                with self.assertRaises(MemoryError):
                    self.store.add(kind=kind, title="T", summary="S", source_refs=refs)
        self.assertEqual(before, self.log_bytes())
        self.store.add(kind="decision", title="A plan", summary="Intent needs no source.")
        self.store.add(kind="finding", title="T", summary="S", source_refs=["paper:x"])

    def test_supersede_refuses_to_drop_the_sources_of_evidence(self) -> None:
        from tools.project_memory.memory_store import MemoryError

        old = self.store.add(kind="finding", title="T", summary="S", source_refs=["paper:x"])
        before = self.log_bytes()
        with self.assertRaises(MemoryError):
            self.store.supersede(memory_id=old["id"], reason="drop the sources", source_refs=[])
        self.assertEqual(before, self.log_bytes())
        self.assertTrue(self.store.get(old["id"])["is_active"])
        new = self.store.supersede(memory_id=old["id"], reason="keeps the sources")
        self.assertEqual(["paper:x"], new["source_refs"])


    def _report_with_claims(self) -> tuple[dict, dict]:
        (self.root / "reports").mkdir()
        (self.root / "reports" / "pilot.md").write_text(
            "# Pilot report\nThe zephyr graph benefit was measured.", encoding="utf-8"
        )
        claim = self.store.add(
            kind="finding",
            title="Zephyr graph benefit",
            summary="The zephyr graph gives a retrieval benefit.",
            source_refs=["reports/pilot.md"],
        )
        other = self.store.add(
            kind="finding",
            title="Zephyr latency",
            summary="The zephyr index builds in two seconds.",
            source_refs=["reports/pilot.md"],
        )
        return claim, other

    def test_a_retracted_claim_surfaces_its_notice_on_the_cited_report(self) -> None:
        claim, other = self._report_with_claims()
        notice = self.store.supersede(
            memory_id=claim["id"],
            reason="The leakage control was insufficient.",
            title="Zephyr benefit was an artifact",
            summary="The zephyr graph benefit disappears without the leak.",
            status="retracted",
            supersession_kind="correction",
        )
        hits = self.store.search("measured", limit=1)
        self.assertEqual(["reports/pilot.md"], [h["id_or_path"] for h in hits])
        shown = hits[0]["notices"][0]
        self.assertEqual(notice["id"], shown["id"])
        self.assertEqual("retracted", shown["status"])
        self.assertEqual(claim["id"], shown["supersedes"])
        self.assertEqual("Zephyr graph benefit", shown["scope"])
        self.assertEqual("correction", shown["supersession_kind"])
        # An unrelated claim citing the same report is untouched.
        unrelated = [h for h in self.store.search("zephyr latency", limit=50) if h["id_or_path"] == other["id"]]
        self.assertEqual(1, len(unrelated))
        self.assertEqual([], unrelated[0].get("notices", []))
        # Direct lookups still show the history.
        self.assertFalse(self.store.get(claim["id"])["is_active"])
        self.assertEqual(claim["id"], self.store.get(notice["id"])["event"]["supersedes"])

    def test_an_ordinary_update_also_surfaces_on_the_cited_report(self) -> None:
        claim, _ = self._report_with_claims()
        update = self.store.supersede(
            memory_id=claim["id"],
            reason="Refined after a rerun.",
            summary="The zephyr graph benefit is smaller after a rerun.",
        )
        hit = next(
            h for h in self.store.search("zephyr pilot report", limit=50)
            if h["id_or_path"] == "reports/pilot.md"
        )
        self.assertEqual([update["id"]], [n["id"] for n in hit["notices"]])
        self.assertEqual("active", hit["notices"][0]["status"])

    def test_a_twice_corrected_claim_keeps_its_notice_on_the_first_versions_report(self) -> None:
        (self.root / "reports").mkdir()
        for name in ("first", "later"):
            (self.root / "reports" / f"{name}.md").write_text(
                f"# {name} report\nThe quasar bridge was measured.", encoding="utf-8"
            )
        first = self.store.add(
            kind="finding",
            title="Quasar bridge",
            summary="The quasar bridge helps.",
            source_refs=["reports/first.md"],
        )
        second = self.store.supersede(
            memory_id=first["id"],
            reason="First correction.",
            summary="The quasar bridge helps less.",
            source_refs=["reports/later.md"],
        )
        third = self.store.supersede(
            memory_id=second["id"],
            reason="Second correction.",
            summary="The quasar bridge does not help.",
            status="retracted",
            supersession_kind="correction",
        )
        hit = next(
            h for h in self.store.search("quasar bridge measured", limit=50)
            if h["id_or_path"] == "reports/first.md"
        )
        self.assertEqual([third["id"]], [n["id"] for n in hit["notices"]])
        # The notice still describes the directly replaced claim.
        self.assertEqual(second["id"], hit["notices"][0]["supersedes"])
        self.assertEqual("Quasar bridge", hit["notices"][0]["scope"])

    def test_a_report_without_a_correction_has_no_notices(self) -> None:
        self._report_with_claims()
        hit = next(
            h for h in self.store.search("zephyr pilot report", limit=50)
            if h["id_or_path"] == "reports/pilot.md"
        )
        self.assertEqual([], hit["notices"])


if __name__ == "__main__":
    unittest.main()
