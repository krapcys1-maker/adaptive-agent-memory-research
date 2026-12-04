"""Deterministic EnterpriseOps datasets, isolated gym sessions and verifier replay."""

from contextlib import closing
import dataclasses
import hashlib
import json
from pathlib import Path
import sqlite3
import uuid
import zipfile

import httpx
import pyarrow.parquet as pq

DOMAINS = ("calendar", "drive", "email", "teams")
UPSTREAM = "271f2c357f763376997dfd16807fcde2474ae41b"
DATASET = "c8e538eae8a6205294f0a86675fefdc1fac408f6"
IMAGE_DIGESTS = {
    "calendar": "994c5421a6dd065861bc7f813a177f6d408875e9df60fe8d012959bc4510da02",
    "drive": "3475962fcf6da7675e194dbf138de01fa3e96134a302ad47316e4111a5e63f32",
    "email": "69c2081fe4ab0962b86233f9fb52b307b8ad0019f6746ba64ce75851036201cd",
    "teams": "602655e46f6501885540c36dc9b12114cb173c75063d7f25c17ed0652695fa78",
}


def sha(data):
    return hashlib.sha256(data).hexdigest()


def json_bytes(data):
    return json.dumps(data, ensure_ascii=True, separators=(",", ":"), sort_keys=True).encode()


@dataclasses.dataclass
class Task:
    id: str
    domain: str
    system_prompt: str
    user_prompt: str
    tools: tuple[str, ...]
    seed_path: str
    seed_sha256: str
    context: dict
    checks: list[dict]


class Corpus:
    def __init__(self, source):
        self.root = Path(source)
        self.zip_path = self.root / f"EnterpriseOps-Gym-{UPSTREAM}" / "gym_dbs.zip"
        self.tasks = {}
        self.hashes = {"seed_zip": sha(self.zip_path.read_bytes())}
        with zipfile.ZipFile(self.zip_path) as archive:
            members = set(archive.namelist())
            seed_hashes = {}
            for domain in DOMAINS:
                table = self.root / f"plus_10_tools-{domain}.parquet"
                self.hashes[domain] = sha(table.read_bytes())
                for row in pq.read_table(table).to_pylist():
                    # One upstream Teams row names a tool absent from the pinned image.
                    if domain == "teams" and "remove_channel_member" in row["selected_tools"]:
                        continue
                    checks = json.loads(row["verifiers"])
                    gyms = json.loads(row["gym_servers_config"])
                    if len(gyms) != 1 or not checks or any(
                        check["verifier_type"] != "database_state" for check in checks
                    ):
                        continue
                    seed = gyms[0]["seed_database_file"].replace("\\", "/")
                    if seed not in members:
                        raise KeyError(f"Missing seed for {row['task_id']}")
                    if seed not in seed_hashes:
                        seed_hashes[seed] = sha(archive.read(seed))
                    task = Task(
                        row["task_id"], domain, row["system_prompt"], row["user_prompt"],
                        tuple(dict.fromkeys(row["selected_tools"])), seed, seed_hashes[seed],
                        gyms[0].get("context", {}), checks,
                    )
                    if task.id in self.tasks:
                        raise ValueError(f"Duplicate task ID {task.id}")
                    self.tasks[task.id] = task

    def seed_sql(self, task):
        with zipfile.ZipFile(self.zip_path) as archive:
            return archive.read(task.seed_path).decode("utf-8-sig")


class InstrumentError(RuntimeError):
    pass


class Gym:
    def __init__(self, url, task):
        if not url.startswith("http://127.0.0.1:"):
            raise ValueError("The benchmark gym must be on loopback")
        self.task = task
        self.client = httpx.Client(base_url=url, timeout=45, trust_env=False)
        self.db = f"aamr_{uuid.uuid4().hex}"
        self.headers = {
            k if k.lower().startswith("x-") else "x-" + k.replace("_", "-"): str(v)
            for k, v in task.context.items()
        }
        self.headers["x-database-id"] = self.db
        self.headers["Accept"] = "application/json, text/event-stream"
        self.request_id = 0

    def _request(self, method, path, **kwargs):
        response = self.client.request(method, path, headers=self.headers, **kwargs)
        if response.is_error:
            raise InstrumentError(f"Gym {path} HTTP {response.status_code}")
        return response

    def seed(self, source_sql):
        result = self._request("POST", "/api/seed-database", json={
            "database_id": self.db, "name": self.db, "description": "AAMR episode",
            "sql_content": source_sql,
        }).json()
        if result.get("success") is False:
            raise InstrumentError("Gym rejected the seed")
        self.rpc("initialize", {
            "protocolVersion": "2024-11-05", "capabilities": {},
            "clientInfo": {"name": "aamr-enterpriseops", "version": "1"},
        })
        self._request("POST", "/mcp", json={
            "jsonrpc": "2.0", "method": "notifications/initialized",
        })

    def rpc(self, method, params=None):
        self.request_id += 1
        response = self._request("POST", "/mcp", json={
            "jsonrpc": "2.0", "id": self.request_id, "method": method, "params": params or {},
        })
        if response.headers.get("mcp-session-id"):
            self.headers["mcp-session-id"] = response.headers["mcp-session-id"]
        if "text/event-stream" in response.headers.get("content-type", ""):
            events = [json.loads(line[5:]) for line in response.text.splitlines() if line.startswith("data:")]
            result = next((event for event in events if event.get("id") == self.request_id), {})
        else:
            result = response.json()
        if "result" not in result:
            raise InstrumentError(f"Gym MCP failed at {method}")
        return result["result"]

    def tools(self):
        found = {tool["name"]: tool for tool in self.rpc("tools/list")["tools"]}
        missing = set(self.task.tools) - found.keys()
        if missing:
            raise InstrumentError(f"Missing upstream agent tools: {', '.join(sorted(missing))}")
        return [
            {
                "name": name, "description": found[name].get("description") or "",
                "input_schema": found[name]["inputSchema"],
            }
            for name in sorted(self.task.tools)
        ]

    def call(self, name, arguments):
        return self.rpc("tools/call", {"name": name, "arguments": arguments})

    def sql(self, query):
        body = self._request("POST", "/api/sql-runner", json={
            "database_id": self.db, "query": query,
        }).json()
        if body.get("success") is False:
            raise InstrumentError("Official SQL verifier could not run")
        rows = body.get("data", body.get("rows"))
        if not isinstance(rows, list):
            raise InstrumentError("Unexpected official SQL verifier shape")
        return rows

    def snapshot(self):
        response = self._request("GET", "/api/download-db-file")
        if not response.content.startswith(b"SQLite format 3\x00"):
            raise InstrumentError("Downloaded database is not SQLite")
        return response.content

    def close(self):
        try:
            self._request("DELETE", "/api/delete-database", json={"database_id": self.db})
        finally:
            self.client.close()


def value_from_rows(rows):
    if len(rows) != 1:
        return rows
    row = rows[0]
    return next(iter(row.values())) if len(row) == 1 else row


def verify_rows(rows, check):
    value = value_from_rows(rows)
    expected = check.get("expected_value")
    comparator = check.get("comparison_type", "equals")
    try:
        if comparator == "equals":
            return value == expected
        if comparator == "greater_than":
            return value > expected
        if comparator == "less_than":
            return value < expected
        if comparator == "contains":
            return expected in str(value)
    except TypeError:
        return False
    raise InstrumentError("Unknown upstream SQL comparison")


def evaluate(gym, task, output):
    output.parent.mkdir(parents=True, exist_ok=True)
    data = gym.snapshot()
    output.write_bytes(data)
    scores = []
    with closing(sqlite3.connect(output.resolve().as_uri() + "?mode=ro", uri=True)) as db:
        db.row_factory = sqlite3.Row
        for number, item in enumerate(task.checks):
            check = item["validation_config"]
            query = check["query"]
            if not query.lstrip().lower().startswith(("select", "with")):
                raise InstrumentError("Expected a read-only verifier query")
            official = verify_rows(gym.sql(query), check)
            try:
                local = [dict(row) for row in db.execute(query)]
            except sqlite3.Error as error:
                raise InstrumentError("SQLite verifier replay failed") from error
            replay = verify_rows(local, check)
            if official != replay:
                raise InstrumentError("Official verifier and SQLite replay disagree")
            scores.append({"index": number, "passed": replay})
    return all(check["passed"] for check in scores), scores, sha(data)


