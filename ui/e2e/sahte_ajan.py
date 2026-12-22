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
HOME = Path(os.environ.get("CLAUDE_CONFIG_DIR") or Path.home() / ".claude")
LOG = HOME / "projects" / re.sub(r"[^A-Za-z0-9]", "-", CWD) / f"{SID}.jsonl"
CODEX = sys.argv[1:] == ["codex"]
if CODEX:
    days = Path(os.environ.get("CODEX_HOME") or Path.home() / ".codex") / "sessions"
    LOG = next(days.rglob(f"rollout-*-{SID}.jsonl"), days / time.strftime("%Y/%m/%d") / f"rollout-{time.strftime('%Y-%m-%dT%H-%M-%S')}-{SID}.jsonl")
INFO = json.loads(Path(os.environ["SINAMA_DAEMON_JSON"]).read_text("utf-8"))


def say(text: str) -> None:
    sys.stdout.buffer.write((text + "\r\n").encode("utf-8"))
    sys.stdout.buffer.flush()


def hook(name: str, **extra: object) -> None:
    if CODEX:  # Codex hook yollamaz; durumu döküm dosyasından okunur
        return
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


def codex_row(kind: str, payload: dict) -> None:
    LOG.parent.mkdir(parents=True, exist_ok=True)
    now = datetime.datetime.now(datetime.UTC).isoformat().replace("+00:00", "Z")
    with LOG.open("a", encoding="utf-8") as f:
        f.write(json.dumps({"timestamp": now, "type": kind, "payload": payload}, ensure_ascii=False) + "\n")


def codex_turn(prompt: str) -> None:
    if not LOG.exists():  # Codex dosyayı ilk istemde açar
        codex_row("session_meta", {"id": SID, "cwd": CWD, "cli_version": "0.50"})
    codex_row("event_msg", {"type": "task_started"})
    codex_row("response_item", {"type": "message", "role": "user", "content": [{"type": "input_text", "text": prompt}]})
    codex_row("event_msg", {"type": "user_message", "message": prompt})
    say("ISTEM " + ascii(prompt))
    time.sleep(0.5)
    answer = f"Yanıt: {prompt}"
    codex_row("response_item", {"type": "message", "role": "assistant", "content": [{"type": "output_text", "text": answer}]})
    codex_row("event_msg", {"type": "agent_message", "message": answer})
    codex_row("event_msg", {"type": "task_complete"})
    say("YANIT " + ascii(prompt))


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


def replay() -> None:
    """Sürdürülen oturumda Claude Code eski konuşmayı ekrana yeniden basar."""
    for row in LOG.read_text("utf-8").splitlines() if LOG.exists() else []:
        content = json.loads(row)["message"]["content"]
        say("ESKI " + (content if isinstance(content, str) else content[0]["text"]).replace("\n", " "))


def turn(prompt: str) -> None:
    write("user", prompt)
    hook("UserPromptSubmit", prompt=prompt)
    say("ISTEM " + ascii(prompt))
    if "izin" in prompt:
        ask()
    time.sleep(3 if "yavas" in prompt else 0.5)
    answer = "You've hit your limit · resets 3pm" if "limit" in prompt else f"Yanıt: {prompt}"
    write("assistant", [{"type": "text", "text": answer}], id=str(uuid.uuid4()), model="claude-sahte", type="message",
          stop_reason="end_turn", usage={"input_tokens": 10, "output_tokens": 5})
    say("YANIT " + ascii(prompt))
    if "limit" in prompt:
        say(answer)
    hook("Stop")


hook("SessionStart", source="resume" if os.environ.get("MASA_RESUME_ID") else "startup")
if os.environ.get("MASA_RESUME_ID") and not CODEX:
    replay()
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
                (codex_turn if CODEX else turn)(line)
            line = ""
        elif part[0] != "\x1b":
            line += part
