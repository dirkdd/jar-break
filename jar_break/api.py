"""
Claude.ai web API helpers — session management, org discovery, and conversation access.
"""

import sys
from curl_cffi import requests


def create_session(cookies: dict) -> requests.Session:
    """Build an impersonated browser session with the extracted cookies."""
    s = requests.Session(impersonate="chrome")
    s.headers.update({
        "Accept": "application/json",
        "Accept-Language": "en-US,en;q=0.9",
        "Referer": "https://claude.ai/",
        "Origin": "https://claude.ai",
    })
    for name, val in cookies.items():
        s.cookies.set(name, val, domain=".claude.ai")
    return s


def get_org_id(session: requests.Session, cookies: dict) -> str:
    """Resolve the user's organization UUID."""
    last_active = cookies.get("lastActiveOrg", "").strip()

    resp = session.get("https://claude.ai/api/organizations", timeout=30)
    resp.raise_for_status()
    orgs = resp.json()
    if not orgs:
        sys.exit("[ERROR] No organizations found — are you still logged in?")

    if last_active:
        for org in orgs:
            oid = org.get("uuid") or org.get("id")
            if oid == last_active:
                print(f"  Org: {org.get('name', '?')} ({oid})")
                return oid

    org = orgs[0]
    org_id = org.get("uuid") or org.get("id") or list(org.values())[0]
    print(f"  Org: {org.get('name', '?')} ({org_id})")
    return org_id


def list_conversations(session: requests.Session, org_id: str) -> list[dict]:
    """Fetch all conversations from the user's account (paginated)."""
    all_convs = []
    cursor = None

    while True:
        url = (
            f"https://claude.ai/api/organizations/{org_id}"
            f"/chat_conversations"
        )
        params = {}
        if cursor:
            params["cursor"] = cursor

        resp = session.get(url, params=params, timeout=60)
        resp.raise_for_status()
        data = resp.json()

        # The API may return a list directly or a paginated wrapper
        if isinstance(data, list):
            all_convs.extend(data)
            break  # no pagination when a flat list is returned
        elif isinstance(data, dict):
            convs = data.get("chat_conversations", data.get("conversations", []))
            all_convs.extend(convs)
            cursor = data.get("cursor") or data.get("next_cursor")
            if not cursor or not convs:
                break
        else:
            break

    return all_convs


def fetch_conversation(session: requests.Session, org_id: str, conv_id: str) -> dict:
    """Download a single conversation by UUID (includes full message history)."""
    url = (
        f"https://claude.ai/api/organizations/{org_id}"
        f"/chat_conversations/{conv_id}"
    )
    resp = session.get(url, timeout=60)
    if resp.status_code == 404:
        return {"error": "not_found", "conv_id": conv_id}
    resp.raise_for_status()
    return resp.json()
