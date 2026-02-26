"""
Cookie extraction from the Claude desktop app's Chromium profile.

Supports Windows only (Electron + DPAPI / AES-GCM v10/v11 encrypted cookies).
"""

import os
import sys
import json
import sqlite3
import shutil
import base64
import tempfile
import subprocess
import time
from pathlib import Path


# ── Locate the cookie DB ─────────────────────────────────────────────────────

def find_claude_cookie_db():
    """Search common Electron profile locations for the Claude app cookie file."""
    appdata_roaming = Path(os.environ.get("APPDATA", ""))
    appdata_local = Path(os.environ.get("LOCALAPPDATA", ""))

    candidates = []
    for base in [appdata_roaming, appdata_local]:
        for app_name in ["Claude", "claude"]:
            app_dir = base / app_name
            if app_dir.exists():
                for sub in ["Network", "", "Default", "Profile 1"]:
                    cookie_path = (app_dir / sub / "Cookies") if sub else (app_dir / "Cookies")
                    if cookie_path.exists():
                        candidates.append((app_dir, cookie_path))
    return candidates


# ── Process management ────────────────────────────────────────────────────────

def _stop_claude_desktop() -> list[str]:
    """Stop Claude desktop processes (not CLI). Returns exe paths for restart."""
    try:
        result = subprocess.run(
            ["powershell", "-Command",
             "Get-Process Claude -ErrorAction SilentlyContinue | "
             "Where-Object { $_.Path -and $_.Path -notlike '*\\.local\\*' } | "
             "Select-Object -ExpandProperty Path -Unique"],
            capture_output=True, text=True, timeout=10
        )
        exe_paths = [p.strip() for p in result.stdout.strip().splitlines() if p.strip()]
    except Exception:
        exe_paths = []

    subprocess.run(
        ["powershell", "-Command",
         "Get-Process Claude -ErrorAction SilentlyContinue | "
         "Where-Object { $_.Path -and $_.Path -notlike '*\\.local\\*' } | "
         "Stop-Process -Force"],
        capture_output=True, timeout=15
    )
    time.sleep(1)
    return exe_paths


def _start_claude_desktop(exe_paths: list[str]):
    """Restart Claude desktop from previously captured exe paths."""
    for exe in exe_paths:
        if Path(exe).exists():
            try:
                subprocess.Popen([exe], creationflags=0x00000008)  # DETACHED_PROCESS
                print(f"  Restarted: {exe}")
            except Exception as e:
                print(f"  [warn] Could not restart {exe}: {e}")
            return
    try:
        subprocess.Popen(
            ["powershell", "-Command", "Start-Process 'claude:' -ErrorAction SilentlyContinue"],
            creationflags=0x00000008
        )
    except Exception:
        print("  [warn] Could not auto-restart Claude desktop. Please reopen it manually.")


# ── Decryption ────────────────────────────────────────────────────────────────

def get_chromium_encryption_key(app_dir: Path):
    """Extract AES key from Chromium Local State (v10 cookies)."""
    local_state = app_dir / "Local State"
    if not local_state.exists():
        return None
    try:
        import win32crypt
        state = json.loads(local_state.read_text(encoding="utf-8"))
        encrypted_key_b64 = state.get("os_crypt", {}).get("encrypted_key", "")
        if not encrypted_key_b64:
            return None
        encrypted_key = base64.b64decode(encrypted_key_b64)
        encrypted_key = encrypted_key[5:]  # strip "DPAPI" prefix
        key = win32crypt.CryptUnprotectData(encrypted_key, None, None, None, 0)[1]
        return key
    except Exception as e:
        print(f"  [warn] Could not get Chromium AES key: {e}")
        return None


def decrypt_cookie_value(encrypted_value: bytes, aes_key=None):
    """Decrypt a Chromium cookie value (v10/v11 AES-GCM or legacy DPAPI)."""
    if not encrypted_value:
        return ""
    try:
        if encrypted_value[:3] in (b"v10", b"v11") and aes_key:
            from Crypto.Cipher import AES
            iv = encrypted_value[3:15]
            payload = encrypted_value[15:-16]
            tag = encrypted_value[-16:]
            cipher = AES.new(aes_key, AES.MODE_GCM, nonce=iv)
            decrypted = cipher.decrypt_and_verify(payload, tag)
            # Newer Chromium (Electron 30+) adds a 32-byte SHA-256 binding hash
            if len(decrypted) > 32:
                decrypted = decrypted[32:]
            return decrypted.decode("utf-8", errors="replace")
    except Exception:
        pass

    try:
        import win32crypt
        return win32crypt.CryptUnprotectData(
            encrypted_value, None, None, None, 0
        )[1].decode("utf-8", errors="replace")
    except Exception:
        pass

    return ""


# ── Cookie DB access ─────────────────────────────────────────────────────────

def _copy_cookie_db(cookie_db: Path) -> Path:
    """Copy the cookie DB to a temp file, stopping Claude desktop if locked."""
    tmp = tempfile.NamedTemporaryFile(delete=False, suffix=".db")
    tmp.close()

    try:
        shutil.copy2(str(cookie_db), tmp.name)
        return Path(tmp.name)
    except PermissionError:
        pass

    print("  Cookie DB is locked by Claude desktop. Temporarily stopping it...")
    exe_paths = _stop_claude_desktop()

    try:
        shutil.copy2(str(cookie_db), tmp.name)
    except PermissionError:
        time.sleep(2)
        shutil.copy2(str(cookie_db), tmp.name)

    print("  Cookie DB copied. Restarting Claude desktop...")
    _start_claude_desktop(exe_paths)

    return Path(tmp.name)


def extract_cookies_from_db(cookie_db: Path, aes_key=None) -> dict:
    """Return {name: value} dict for all claude.ai cookies."""
    tmp_path = _copy_cookie_db(cookie_db)

    cookies = {}
    try:
        conn = sqlite3.connect(str(tmp_path))
        cur = conn.cursor()
        try:
            cur.execute(
                "SELECT name, encrypted_value FROM cookies "
                "WHERE host_key LIKE '%claude.ai%'"
            )
        except sqlite3.OperationalError:
            cur.execute(
                "SELECT name, value FROM cookies "
                "WHERE host_key LIKE '%claude.ai%'"
            )
        for name, enc_val in cur.fetchall():
            if isinstance(enc_val, bytes):
                val = decrypt_cookie_value(enc_val, aes_key)
            else:
                val = enc_val or ""
            if val:
                cookies[name] = val
        conn.close()
    finally:
        os.unlink(str(tmp_path))

    return cookies


# ── Public entry point ────────────────────────────────────────────────────────

def get_session_cookies() -> dict:
    """Try all candidate locations and return the first working cookie set."""
    candidates = find_claude_cookie_db()
    if not candidates:
        sys.exit(
            "\n[ERROR] Could not find Claude desktop cookie database.\n"
            "Make sure the Claude desktop app is installed and you have "
            "logged in at least once.\n"
        )

    for app_dir, cookie_path in candidates:
        print(f"  Trying: {cookie_path}")
        aes_key = get_chromium_encryption_key(app_dir)
        cookies = extract_cookies_from_db(cookie_path, aes_key)
        if cookies:
            print(f"  Found {len(cookies)} claude.ai cookies")
            return cookies

    sys.exit(
        "\n[ERROR] Found cookie database(s) but could not extract any "
        "claude.ai cookies.\n"
        "The Claude desktop app may use a non-standard profile location.\n"
    )
