---
name: conversation-export
description: Export Claude conversations from the desktop app's cookie jar
user_invocable: true
trigger: When the user wants to export, download, backup, or extract their Claude conversation history
---

# Claude Conversation Export (jar-break)

You have access to the `jar-break` tool for exporting Claude conversations from the desktop app.

## Prerequisites

The user must have:
- The Claude desktop app installed and logged in (Windows)
- Python 3.10+ with `curl_cffi`, `pycryptodome`, `pywin32` installed
- (Optional) `anthropic` package + `ANTHROPIC_API_KEY` for context extraction

## Workflow

### Step 1: Discover conversations

Run the discover command to see what's available:

```bash
python -m jar_break discover
```

This lists all conversations in the account and saves an index to `jar_break_export/_conversation_index.json`. Show the user the list and ask which conversations they want to download.

### Step 2: Download conversations

Download all conversations or specific ones:

```bash
# Download everything
python -m jar_break download

# Download specific ones by UUID
python -m jar_break download --ids <uuid-1> <uuid-2>
```

The script will:
- Briefly stop Claude desktop to copy the cookie database (it restarts automatically)
- Authenticate using the session cookies
- Save each conversation as a JSON file in `jar_break_export/`
- Skip files that already exist (use `--force` to re-download)

### Step 3: Extract context (optional)

If the user wants structured context profiles and has an Anthropic API key:

```bash
python -m jar_break extract --variant quick
```

Variant options:
- `quick` — concise key-decisions summary (default)
- `master` — comprehensive extraction with full schema
- `master+voice_ai` — adds voice AI domain schema
- `master+product` — adds product architecture schema
- `master+graph` — adds graph database schema
- `master+brand` — adds brand/creative schema
- `master+infra` — adds infrastructure schema
- Combine multiple: `master+product+graph+infra`

## Important notes

- The cookie extraction only works on Windows (Electron + DPAPI)
- Claude desktop will be briefly stopped and restarted during cookie extraction
- Downloaded files are plain JSON — the same format the Claude web UI uses
- The `_manifest.json` file tracks download status across runs
- Context extraction costs API credits (one call per conversation)

## Troubleshooting

- **"Could not find cookie database"** — Make sure the Claude desktop app is installed (not just Claude Code CLI)
- **"No organizations found"** — The session may have expired; re-login to Claude desktop
- **Files are locked** — Close any programs that might have the export directory open
- **Rate limited during extraction** — The script waits 60s and continues; re-run to retry failed items
