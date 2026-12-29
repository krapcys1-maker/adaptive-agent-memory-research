# Project memory

This directory is the durable, provider-neutral memory of the research project. It works without an LLM API key.

## What is canonical

- `events.jsonl` is the append-only structured event stream.
- `CURRENT_STATE.md` is a small, human-reviewed orientation page.
- `records/` contains longer reviewed notes that should remain easy to read and diff.
- `templates/` defines recommended note shapes.

`memory/.index/project_memory.sqlite3` is generated and ignored by Git. Delete it at any time; `memory_rebuild_index` or the CLI rebuilds it from canonical files.

## Interfaces

The same Python core is exposed in two ways:

- MCP over local stdio for Codex, Claude Code, and other MCP clients;
- CLI for any agent that can run a shell command.

Examples:

```sh
python tools/project_memory/cli.py status
python tools/project_memory/cli.py verify
python tools/project_memory/cli.py verify --format json
python tools/project_memory/cli.py --root ANOTHER_PROJECT verify --format text
python tools/project_memory/cli.py search "emotional salience consolidation"
python tools/project_memory/cli.py context "compare memory candidates" --char-budget 8000
python tools/project_memory/cli.py add --kind finding --title "Short title" --summary "Durable claim" --source "paper DOI or repository path" --confidence medium
python tools/project_memory/cli.py supersede PM-YYYYMMDD-xxxxxxxx --reason "New evidence" --summary "Revised conclusion"
```

`verify` reuses the repository's integrity verifier on the selected root's
`memory/events.jsonl`. It is read-only and does not create/rebuild the SQLite
index or a missing log. Exit 0 means clean; exit 1 means a violation or missing
log. JSON format writes one JSON object to stdout, suitable for a pipeline.

## Set it up for your own project

The memory tool needs Python and nothing else: no `pip install`, no API key and no server to keep running. Clone this repository once, then run the second command in the folder of your own project:

```sh
git clone https://github.com/krapcys1-maker/adaptive-agent-memory-research ~/aamr
claude mcp add project-memory -- python ~/aamr/tools/project_memory/server.py --root .
```

The second command is for Claude Code. In another MCP client, register the same `python ... server.py --root .` as a local stdio server. The agent then has eight `memory_*` tools, among them search, add and supersede.

Without an MCP client, use the CLI from your project's folder. Keep `--root .`: without it, the CLI reads and writes the research log of this repository.

```sh
python ~/aamr/tools/project_memory/cli.py --root . add --kind decision --title "Use SQLite for the cache" --summary "Chose SQLite over Redis because the deployment target has no daemon." --source docs/adr/0003.md
python ~/aamr/tools/project_memory/cli.py --root . search "why sqlite"
```

Your records go to `memory/events.jsonl` in your project. The search index in `memory/.index/` can be rebuilt at any time, so add that folder to your `.gitignore`.

## Design boundaries

- This tool remembers the project; it is not the final experimental memory architecture.
- It performs lexical FTS5 retrieval, not embedding search. This is an intentional baseline.
- It does not summarize conversations automatically or call a model in the background.
- A model decides what to propose for storage, while the append-only record preserves reviewability.
- Sensitive data and raw private reasoning must never be stored.
