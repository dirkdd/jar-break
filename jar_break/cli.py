"""
CLI entry point for jar-break.

Usage:
    python -m jar_break discover              # List all conversations
    python -m jar_break download              # Download all conversations
    python -m jar_break download --ids ID ...  # Download specific ones
    python -m jar_break extract               # Extract context profiles
"""

import argparse
import json
import sys
from pathlib import Path

from . import __version__
from .cookies import get_session_cookies
from .api import create_session, get_org_id, list_conversations, fetch_conversation


DEFAULT_OUTPUT = Path.cwd() / "jar_break_export"


def cmd_discover(args):
    """List all conversations in the account."""
    print("\n[1/2] Extracting session cookies...")
    cookies = get_session_cookies()
    session = create_session(cookies)

    print("\n[2/2] Fetching conversations...")
    org_id = get_org_id(session, cookies)
    convs = list_conversations(session, org_id)

    print(f"\nFound {len(convs)} conversations:\n")
    print(f"{'#':>4}  {'ID':36}  {'Messages':>8}  Title")
    print("-" * 100)
    for i, c in enumerate(convs, 1):
        cid = c.get("uuid") or c.get("id", "?")
        name = c.get("name") or c.get("title") or "(untitled)"
        msgs = len(c.get("chat_messages", c.get("messages", [])))
        # The list endpoint may not include messages; show "?" if 0
        msg_str = str(msgs) if msgs else "?"
        print(f"{i:4}  {cid}  {msg_str:>8}  {name[:60]}")

    # Save the index for reference
    out_dir = Path(args.output)
    out_dir.mkdir(parents=True, exist_ok=True)
    index_path = out_dir / "_conversation_index.json"
    index_data = []
    for c in convs:
        index_data.append({
            "id": c.get("uuid") or c.get("id"),
            "name": c.get("name") or c.get("title") or "(untitled)",
            "created_at": c.get("created_at", ""),
            "updated_at": c.get("updated_at", ""),
        })
    index_path.write_text(json.dumps(index_data, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"\nIndex saved to: {index_path}")


def cmd_download(args):
    """Download conversations as raw JSON."""
    print("\n[1/3] Extracting session cookies...")
    cookies = get_session_cookies()
    session = create_session(cookies)

    print("\n[2/3] Resolving organization...")
    org_id = get_org_id(session, cookies)

    # Determine which conversations to download
    if args.ids:
        targets = [{"id": cid.strip()} for cid in args.ids]
    else:
        print("\n  Discovering all conversations...")
        convs = list_conversations(session, org_id)
        targets = [
            {
                "id": c.get("uuid") or c.get("id"),
                "name": c.get("name") or c.get("title") or "(untitled)",
            }
            for c in convs
        ]
        print(f"  Found {len(targets)} conversations")

    out_dir = Path(args.output)
    out_dir.mkdir(parents=True, exist_ok=True)

    print(f"\n[3/3] Downloading {len(targets)} conversations...\n")
    manifest = {"org_id": org_id, "threads": []}
    ok = 0
    failed = []

    for i, t in enumerate(targets, 1):
        conv_id = t["id"]
        # Use name as filename slug if available, otherwise use the UUID
        raw_name = t.get("name") or conv_id
        slug = _slugify(raw_name, i)
        out_path = out_dir / f"{slug}.json"

        if out_path.exists() and not args.force:
            print(f"  [{i:03d}/{len(targets)}] SKIP  {slug}")
            manifest["threads"].append({"slug": slug, "status": "cached"})
            ok += 1
            continue

        try:
            print(f"  [{i:03d}/{len(targets)}] DL    {slug}  ...", end="", flush=True)
            data = fetch_conversation(session, org_id, conv_id)

            if "error" in data:
                print("  NOT FOUND")
                failed.append(slug)
                manifest["threads"].append({"slug": slug, "status": "not_found"})
                continue

            data["_meta"] = {"conv_id": conv_id, "slug": slug}
            out_path.write_text(
                json.dumps(data, indent=2, ensure_ascii=False), encoding="utf-8"
            )
            msg_count = len(data.get("chat_messages", data.get("messages", [])))
            print(f"  OK ({msg_count} msgs)")
            manifest["threads"].append({"slug": slug, "status": "ok", "messages": msg_count})
            ok += 1

        except Exception as e:
            print(f"  ERROR: {e}")
            failed.append(slug)
            manifest["threads"].append({"slug": slug, "status": "error", "error": str(e)})

    manifest_path = out_dir / "_manifest.json"
    manifest_path.write_text(json.dumps(manifest, indent=2), encoding="utf-8")

    print(f"\nDone: {ok}/{len(targets)} downloaded")
    if failed:
        print(f"Failed: {', '.join(failed)}")
    print(f"Output: {out_dir}\n")


def cmd_extract(args):
    """Run context extraction on downloaded conversations."""
    try:
        from .extract import extract_all
    except ImportError:
        sys.exit(
            "[ERROR] Context extraction requires the 'anthropic' package.\n"
            "Install it with: pip install anthropic\n"
            "And set your ANTHROPIC_API_KEY environment variable."
        )

    raw_dir = Path(args.output)
    if not raw_dir.exists():
        sys.exit(f"[ERROR] Raw conversation folder not found: {raw_dir}\nRun 'download' first.")

    context_dir = raw_dir.parent / "context_profiles"
    extract_all(raw_dir, context_dir, variant=args.variant, model=args.model)


def _slugify(name: str, index: int) -> str:
    """Convert a conversation title into a filesystem-safe slug."""
    import re
    slug = name.lower().strip()
    slug = re.sub(r"[^\w\s-]", "", slug)
    slug = re.sub(r"[\s_]+", "-", slug)
    slug = slug.strip("-")[:60]
    if not slug:
        slug = "conversation"
    return f"{index:03d}-{slug}"


def main():
    parser = argparse.ArgumentParser(
        prog="jar-break",
        description=(
            "Export your Claude conversations by borrowing the desktop app's cookies. "
            "No API key needed for downloading — just a logged-in Claude desktop app."
        ),
    )
    parser.add_argument(
        "--version", action="version", version=f"jar-break {__version__}"
    )

    sub = parser.add_subparsers(dest="command")

    # discover
    p_discover = sub.add_parser("discover", help="List all conversations in your account")
    p_discover.add_argument(
        "-o", "--output", default=str(DEFAULT_OUTPUT),
        help="Output directory (default: ./jar_break_export)"
    )

    # download
    p_download = sub.add_parser("download", help="Download conversations as raw JSON")
    p_download.add_argument(
        "--ids", nargs="+", metavar="UUID",
        help="Download specific conversation UUIDs (default: all)"
    )
    p_download.add_argument(
        "-o", "--output", default=str(DEFAULT_OUTPUT),
        help="Output directory (default: ./jar_break_export)"
    )
    p_download.add_argument(
        "--force", action="store_true",
        help="Re-download even if file already exists"
    )

    # extract
    p_extract = sub.add_parser(
        "extract",
        help="Extract structured context profiles (requires ANTHROPIC_API_KEY)"
    )
    p_extract.add_argument(
        "-o", "--output", default=str(DEFAULT_OUTPUT),
        help="Directory containing raw JSON files"
    )
    p_extract.add_argument(
        "--variant", default="quick",
        help="Extraction depth: 'quick' or 'master' or 'master+voice_ai+product' etc."
    )
    p_extract.add_argument(
        "--model", default="claude-sonnet-4-6",
        help="Claude model to use for extraction"
    )

    args = parser.parse_args()

    if args.command == "discover":
        cmd_discover(args)
    elif args.command == "download":
        cmd_download(args)
    elif args.command == "extract":
        cmd_extract(args)
    else:
        parser.print_help()


if __name__ == "__main__":
    main()
