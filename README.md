# jar-break

**Export your Claude conversations by borrowing the desktop app's session cookies.**

Claude's web interface doesn't offer a bulk export. If you're on a plan without API access — or you simply want your conversation history as portable JSON — jar-break reaches into the Claude desktop app's cookie jar, authenticates as *you*, and pulls every thread down to disk.

No API key needed. Just a logged-in Claude desktop app on Windows.

---

## How it works

1. **Cookie extraction** — Finds the Claude desktop app's Chromium cookie database, decrypts it (AES-GCM v10/v11 via DPAPI), and pulls your `claude.ai` session cookies. If the DB is locked, it briefly stops and restarts Claude desktop automatically.
2. **Session impersonation** — Uses `curl_cffi` to build a browser-fingerprinted session with your cookies — no bot detection, no API key.
3. **Conversation download** — Hits the same endpoints the Claude web UI uses to fetch your full conversation history, messages and all.
4. **Context extraction** *(optional)* — Feeds each conversation through the Claude API to produce structured JSON context profiles. This step *does* require an Anthropic API key.

## Quick start

```bash
# Clone and install
git clone https://github.com/dirkdd/jar-break.git
cd jar-break
pip install -r requirements.txt

# List all your conversations
python -m jar_break discover

# Download everything
python -m jar_break download

# Download specific threads
python -m jar_break download --ids <uuid-1> <uuid-2>
```

Your conversations land in `./jar_break_export/` as individual JSON files.

## Optional: context extraction

If you have an Anthropic API key and want structured context profiles:

```bash
pip install anthropic
export ANTHROPIC_API_KEY=sk-ant-...

# Quick extraction (concise summaries)
python -m jar_break extract

# Deep extraction with domain-specific schemas
python -m jar_break extract --variant "master+voice_ai+product"
```

Available domain extensions: `voice_ai`, `product`, `graph`, `brand`, `infra`

## Requirements

- **Windows** with the Claude desktop app installed and logged in
- **Python 3.10+**
- Core deps: `curl_cffi`, `pycryptodome`, `pywin32`
- Optional: `anthropic` (only for context extraction)

## CLI reference

| Command | Description |
|---------|-------------|
| `discover` | List all conversations and save an index file |
| `download` | Download all (or specific) conversations as raw JSON |
| `download --ids UUID ...` | Download only the specified conversations |
| `download --force` | Re-download even if files already exist |
| `extract` | Extract structured context profiles (needs API key) |
| `extract --variant quick` | Short-form extraction (default) |
| `extract --variant master+product` | Full extraction with product domain schema |

## As a Claude Code skill

Drop the contents of `.claude/skills/conversation-export.md` into your Claude Code skills directory to let Claude drive the export for you interactively.

## Why "jar-break"?

Cookie jar + jailbreak. You're reaching into the cookie jar to free your own data from an account that doesn't give you an export button.

## License

MIT
