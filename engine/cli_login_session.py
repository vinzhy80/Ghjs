#!/usr/bin/env python3
"""Sesi login interaktif CLI (PTY) headless untuk Android.

Menjalankan binary CLI (Antigravity) di bawah PTY, menangkap URL OAuth Google
dari output, menulis state ke config/cli_login_state.json, dan meneruskan kode
otorisasi yang ditempel pengguna (config/cli_login_code.txt) ke stdin proses
sampai login selesai atau timeout tegas 3 menit.
"""

import os
import sys

# Cegah engine/ membayangi modul stdlib 'operator' SEBELUM import stdlib lain.
_SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
if sys.path and sys.path[0] == _SCRIPT_DIR:
    sys.path.pop(0)
_ROOT_DIR = os.path.dirname(_SCRIPT_DIR)
if _ROOT_DIR not in sys.path:
    sys.path.append(_ROOT_DIR)

import argparse
import json
import pty
import re
import select
import subprocess
import time

from engine import provider_config as pc

ANSI_RE = re.compile(r"\x1B\[[0-9;?]*[ -/]*[@-~]")
URL_RE = re.compile(r"https?://[^\s'\"<>)]+")


def strip_ansi(text):
    return ANSI_RE.sub("", text or "")


def write_state(payload):
    path = pc.cli_login_state_path()
    try:
        os.makedirs(os.path.dirname(path), exist_ok=True)
        tmp = path + ".tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(payload, f, indent=2, ensure_ascii=False)
        os.replace(tmp, path)
    except Exception:
        pass


def read_code():
    path = pc.cli_login_code_path()
    try:
        with open(path, "r", encoding="utf-8") as f:
            value = f.read().strip()
        os.remove(path)
        return value
    except Exception:
        return ""


def mark_auth_marker():
    try:
        home = os.environ.get("HOME") or os.path.expanduser("~")
        marker = os.path.join(home, ".antigravity_auth_ok")
        with open(marker, "w", encoding="utf-8") as f:
            f.write(str(int(time.time())))
    except Exception:
        pass


def main():
    parser = argparse.ArgumentParser(prog="cli_login_session.py")
    parser.add_argument("--provider", default="antigravity")
    parser.add_argument("--timeout", type=int, default=pc.CLI_LOGIN_SESSION_TIMEOUT_SECONDS)
    parser.add_argument("--session-id", default="")
    args = parser.parse_args()

    provider = (args.provider or "antigravity").lower()
    binary = pc.cli_binary_path(provider)
    session_id = args.session_id or "login_%d" % int(time.time() * 1000)
    state = {
        "provider": provider,
        "session_id": session_id,
        "state": "starting",
        "url": "",
        "error": "",
        "detail": "Menjalankan sesi login CLI",
        "started_at": time.time(),
        "updated_at": time.time(),
    }
    write_state(state)
    if not binary:
        state.update({"state": "failed", "error": "Binary CLI %s tidak terpasang" % provider})
        write_state(state)
        return 1

    login_args = pc.cli_login_args(provider)
    master, slave = pty.openpty()
    env = os.environ.copy()
    env.pop("ANTIGRAVITY_SAFECLIS_SOURCE", None)
    env["TERM"] = "xterm-256color"
    env["HOME"] = os.environ.get("HOME") or os.path.expanduser("~")
    env["PYTHONUNBUFFERED"] = "1"
    try:
        proc = subprocess.Popen(
            [binary] + login_args,
            stdin=slave,
            stdout=slave,
            stderr=slave,
            close_fds=True,
            env=env,
            cwd=_ROOT_DIR,
        )
    except Exception as exc:
        os.close(master)
        os.close(slave)
        state.update({"state": "failed", "error": "Gagal menjalankan CLI: %s" % exc})
        write_state(state)
        return 1
    os.close(slave)

    deadline = time.time() + max(10, int(args.timeout))
    buffer = ""
    output_tail = ""
    url = ""
    code_sent = ""
    last_write = 0.0
    state.update({"state": "awaiting_url"})
    write_state(state)

    while True:
        now = time.time()
        if proc.poll() is not None:
            break
        if now > deadline:
            state.update({
                "state": "timeout",
                "error": "Login tidak selesai dalam %d detik" % int(args.timeout),
            })
            try:
                proc.terminate()
            except Exception:
                pass
            write_state(state)
            break

        try:
            ready, _, _ = select.select([master], [], [], 0.2)
        except Exception:
            ready = []
        if master in ready:
            try:
                chunk = os.read(master, 4096)
            except OSError:
                chunk = b""
            if chunk:
                text = strip_ansi(chunk.decode("utf-8", "ignore"))
                buffer += text
                output_tail = (output_tail + text)[-1200:]
                if not url:
                    found = URL_RE.search(buffer)
                    if found:
                        url = found.group(0).rstrip(".,);")
                        state.update({
                            "state": "awaiting_code",
                            "url": url,
                            "detail": "Tempel kode otorisasi dari halaman login",
                            "updated_at": now,
                        })
                        write_state(state)
                        last_write = now
                elif now - last_write > 2:
                    last_write = now
                    state["updated_at"] = now
                    write_state(state)

        pending = read_code()
        if pending and pending != code_sent:
            code_sent = pending
            try:
                os.write(master, (pending + "\n").encode("utf-8"))
            except OSError:
                pass
            state.update({
                "state": "verifying",
                "detail": "Mengirim kode otorisasi ke CLI",
                "updated_at": time.time(),
            })
            write_state(state)

    try:
        while True:
            chunk = os.read(master, 4096)
            if not chunk:
                break
            output_tail = (output_tail + strip_ansi(chunk.decode("utf-8", "ignore")))[-1200:]
    except OSError:
        pass
    try:
        os.close(master)
    except OSError:
        pass

    rc = proc.returncode if proc.returncode is not None else 1
    lowered = output_tail.lower()
    if rc == 0 or "logged in" in lowered or "login successful" in lowered:
        state.update({"state": "success", "error": "", "detail": "Login berhasil"})
        mark_auth_marker()
    elif state.get("state") == "timeout":
        pass
    else:
        state.update({
            "state": "failed",
            "error": (output_tail.strip()[-400:] or "CLI keluar dengan kode %s" % rc),
        })
    state["updated_at"] = time.time()
    write_state(state)
    return 0 if state.get("state") == "success" else 1


if __name__ == "__main__":
    raise SystemExit(main())
