"""Uçtan uca sınamanın sahte ajanı: Claude Code gibi ham VT girdisi okur, hook yollar ve oturum dökümünü yazar.

Yalnız ui/e2e/uctan-uca.spec.ts kullanır; gerçek ajanın yerine geçmez, ağda yalnız sınamanın kendi daemon'una gider."""

import ctypes
import datetime
import json
import os
import re
import sys
import time
import urllib.request
import uuid
from pathlib import Path

K = ctypes.windll.kernel32
K.GetStdHandle.restype = ctypes.c_void_p
IN = ctypes.c_void_p(K.GetStdHandle(-10))
K.SetConsoleMode(IN, 0x0200)  # yalnız VT girdisi: satır düzenleme, yankı ve Ctrl+C işleme yok
SID = os.environ.get("MASA_RESUME_ID") or str(uuid.uuid4())
CWD = os.getcwd()
LOG = Path.home() / ".claude" / "projects" / re.sub(r"[^A-Za-z0-9]", "-", CWD) / f"{SID}.jsonl"
INFO = json.loads(Path(os.environ["SINAMA_DAEMON_JSON"]).read_text("utf-8"))


def say(text: str) -> None:
    sys.stdout.buffer.write((text + "\r\n").encode("utf-8"))
    sys.stdout.buffer.flush()


def hook(name: str, **extra: object) -> None:
    body = {"hook_event_name": name, "session_id": SID, "cwd": CWD, "transcript_path": str(LOG), **extra}
    req = urllib.request.Request(f"http://127.0.0.1:{INFO['port']}/hook/claude", json.dumps(body).encode(), {
        "Content-Type": "application/json", "X-Masa-Token": INFO["token"],
        "X-Masa-Terminal-Id": os.environ.get("MASA_TERMINAL_ID", ""), "X-Masa-Launch-Id": os.environ.get("MASA_LAUNCH_ID", ""),
        "X-Masa-Project-Id": os.environ.get("MASA_PROJECT_ID", "")})
    urllib.request.urlopen(req, timeout=5).read()


def write(role: str, content: object, **message: object) -> None:
    LOG.parent.mkdir(parents=True, exist_ok=True)
    row = {"type": role, "uuid": str(uuid.uuid4()), "parentUuid": None, "sessionId": SID, "cwd": CWD, "version": "2.0.0",
           "timestamp": datetime.datetime.now(datetime.UTC).isoformat().replace("+00:00", "Z"),
           "message": {"role": role, "content": content, **message}}
    with LOG.open("a", encoding="utf-8") as f:
        f.write(json.dumps(row, ensure_ascii=False) + "\n")


def read() -> str:
    buf, n = ctypes.create_unicode_buffer(8192), ctypes.c_uint32()
    K.ReadConsoleW(IN, buf, 8191, ctypes.byref(n), None)
    return buf[:n.value]


def ask() -> None:
    """Claude Code'un izin sorusu: tek tuşla (1) yanıtlanır."""
    hook("PreToolUse", tool_name="Bash", tool_input={"command": "git status"}, tool_use_id="arac-1")
    hook("PermissionRequest", tool_name="Bash", tool_input={"command": "git status"})
    say("IZIN?")
    while "1" not in read():
        pass
    hook("PostToolUse", tool_name="Bash", tool_input={"command": "git status"}, tool_use_id="arac-1")
    say("IZINLI")


def turn(prompt: str) -> None:
    write("user", prompt)
    hook("UserPromptSubmit", prompt=prompt)
    say("ISTEM " + ascii(prompt))
    if "izin" in prompt:
        ask()
    time.sleep(3 if "yavas" in prompt else 0.5)
    write("assistant", [{"type": "text", "text": f"Yanıt: {prompt}"}], id=str(uuid.uuid4()), model="claude-sahte", type="message",
          stop_reason="end_turn", usage={"input_tokens": 10, "output_tokens": 5})
    say("YANIT " + ascii(prompt))
    hook("Stop")


hook("SessionStart", source="resume" if os.environ.get("MASA_RESUME_ID") else "startup")
say(("SURDU " if os.environ.get("MASA_RESUME_ID") else "HAZIR ") + SID)
line = ""
while True:
    got = read()
    got = re.sub(r"\x1b\[[IO]|\x1b\[[?>]?[0-9;]*[cnR]", "", got)
    for part in re.findall(r"\x1b\[200~|\x1b\[201~|\x1b\r|\x1bv|\x1b|\r|[^\x1b\r]+", got):
        if part == "\x1b\r":
            line += "\n"
            say("YENISATIR")
        elif part == "\x1bv":
            say("GORSEL")
        elif part == "\r":
            if line.strip() == "/exit":
                hook("SessionEnd", reason="prompt_input_exit")
                sys.exit(0)
            if line.strip():
                turn(line)
            line = ""
        elif part[0] != "\x1b":
            line += part
