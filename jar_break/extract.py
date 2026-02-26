"""
Context extraction — feed raw conversation JSON through Claude to produce
structured context profiles.

Requires an Anthropic API key (ANTHROPIC_API_KEY env var).
"""

import os
import re
import json
import time
from pathlib import Path

from .prompts import build_prompt

DEFAULT_MODEL = "claude-sonnet-4-6"


def conversation_to_text(data: dict) -> str:
    """Convert raw claude.ai conversation JSON to plain text transcript."""
    lines = []
    title = (
        data.get("name")
        or data.get("title")
        or data.get("_meta", {}).get("slug", "Unknown")
    )
    lines.append(f"# Conversation: {title}\n")

    messages = data.get("chat_messages") or data.get("messages") or []

    for msg in messages:
        sender = msg.get("sender") or msg.get("role") or "unknown"
        role = "Human" if sender in ("human", "user") else "Assistant"
        content = msg.get("content") or []

        if isinstance(content, str):
            text = content
        elif isinstance(content, list):
            parts = []
            for block in content:
                if isinstance(block, dict):
                    if block.get("type") == "text":
                        parts.append(block.get("text", ""))
                    elif block.get("type") == "tool_use":
                        parts.append(f"[Tool: {block.get('name')}]")
                    elif block.get("type") == "tool_result":
                        rc = block.get("content", "")
                        if isinstance(rc, list):
                            for item in rc:
                                if isinstance(item, dict) and item.get("type") == "text":
                                    parts.append(f"[Tool result: {item.get('text', '')[:500]}]")
                        else:
                            parts.append(f"[Tool result: {str(rc)[:500]}]")
                elif isinstance(block, str):
                    parts.append(block)
            text = "\n".join(p for p in parts if p.strip())
        else:
            text = str(content)

        if text.strip():
            lines.append(f"\n--- {role} ---\n{text.strip()}")

    return "\n".join(lines)


def extract_json_from_response(text: str) -> dict:
    """Pull JSON out of Claude's response (handles markdown fences)."""
    fenced = re.search(r"```(?:json)?\s*([\s\S]+?)\s*```", text)
    if fenced:
        text = fenced.group(1)

    start = text.find("{")
    end = text.rfind("}") + 1
    if start >= 0 and end > start:
        try:
            return json.loads(text[start:end])
        except json.JSONDecodeError:
            pass

    return {"raw_text": text, "parse_error": "Could not extract valid JSON"}


def run_extraction(
    slug: str,
    conversation_text: str,
    variant: str = "master",
    model: str = DEFAULT_MODEL,
) -> dict:
    """Call the Claude API with the appropriate extraction prompt."""
    import anthropic

    client = anthropic.Anthropic()
    prompt = build_prompt(variant)

    system = (
        "You are a context extraction specialist. "
        "Analyze conversation transcripts and extract structured JSON context profiles. "
        "Output ONLY valid JSON — no markdown, no explanation, no preamble."
    )

    response = client.messages.create(
        model=model,
        max_tokens=8192,
        system=system,
        messages=[{
            "role": "user",
            "content": f"{prompt}\n\nHere is the full conversation transcript:\n\n{conversation_text}",
        }],
    )

    raw_text = response.content[0].text if response.content else ""
    return extract_json_from_response(raw_text)


def extract_all(
    raw_dir: Path,
    context_dir: Path,
    variant: str = "quick",
    model: str = DEFAULT_MODEL,
):
    """Process every raw JSON file in raw_dir and write context profiles."""
    raw_files = sorted(raw_dir.glob("*.json"))
    raw_files = [f for f in raw_files if not f.name.startswith("_")]

    if not raw_files:
        print("[ERROR] No conversation JSON files found.")
        return

    context_dir.mkdir(parents=True, exist_ok=True)
    print(f"Processing {len(raw_files)} conversations...\n")

    success = 0
    failed = []

    for i, raw_path in enumerate(raw_files, 1):
        slug = raw_path.stem
        out_path = context_dir / f"{slug}_context.json"

        if out_path.exists():
            print(f"[{i:02d}/{len(raw_files)}] SKIP  {slug}")
            success += 1
            continue

        try:
            data = json.loads(raw_path.read_text(encoding="utf-8"))
            meta = data.get("_meta", {})
            file_variant = meta.get("variant", variant)

            if data.get("error") == "not_found":
                print(f"[{i:02d}/{len(raw_files)}] SKIP  {slug}  (not found)")
                continue

            print(
                f"[{i:02d}/{len(raw_files)}] EXTRACT  {slug}  "
                f"(variant: {file_variant})",
                end="", flush=True,
            )

            conv_text = conversation_to_text(data)
            print(f"  [{len(conv_text):,} chars]", end="", flush=True)

            result = run_extraction(slug, conv_text, file_variant, model)
            result["_extraction_meta"] = {
                "slug": slug,
                "variant": file_variant,
                "tier": meta.get("tier", ""),
                "conv_id": meta.get("conv_id", ""),
                "source_char_count": len(conv_text),
            }

            out_path.write_text(
                json.dumps(result, indent=2, ensure_ascii=False),
                encoding="utf-8",
            )
            print("  OK")
            success += 1

        except Exception as e:
            if "rate" in str(e).lower():
                print(f"  RATE LIMITED — waiting 60s")
                time.sleep(60)
            else:
                print(f"  ERROR: {e}")
            failed.append(slug)

        time.sleep(2)  # polite pacing

    print(f"\nExtracted: {success}/{len(raw_files)}")
    if failed:
        print(f"Failed ({len(failed)}): {', '.join(failed)}")
        print("Re-run to retry failed items.")
    print(f"\nContext profiles: {context_dir}")
