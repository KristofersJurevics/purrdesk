"""Codex oturum okuyucu iskeleti (P28): `~/.codex/sessions/**/*.jsonl` → (sağlayıcı, oturum, durum, cwd).

Codex bu makinede kurulu değil (17.11.2026); biçim Codex CLI'nin rollout dosyalarına göre yazıldı ve fixture ile
sınanır: ilk satır `{"type": "session_meta", "payload": {"id", "cwd"}}`, olaylar `{"type": "event_msg",
"payload": {"type": ...}}`. Klasör yoksa sessizce boş döner. İçerik okunmaz: yalnız tür alanları.
"""

import json
import logging
import os
import re
from collections.abc import Iterable
from pathlib import Path

from .. import protocol as p

LOG = logging.getLogger("masa.agents.codex")

ACTIVE_WINDOW_S = 30 * 60
STALE_S = 10 * 60
TAIL_BYTES = 64 * 1024
TAIL_MAX_BYTES = 2 * 1024 * 1024
_SESSION = re.compile(r"^[A-Za-z0-9_.:\-]{1,128}$")
EVENT_STATES: dict[str, p.AgentState] = {
    "task_started": "running",
    "user_message": "running",
    "agent_reasoning": "running",
    "exec_command_begin": "tool",
    "exec_command_end": "running",
    "patch_apply_begin": "tool",
    "patch_apply_end": "running",
    "exec_approval_request": "permission",
    "apply_patch_approval_request": "permission",
    "task_complete": "your_turn",
    "turn_aborted": "your_turn",
    "error": "error",
    "stream_error": "error",
}


def default_root() -> Path:
    return Path(os.environ.get("CODEX_HOME") or Path(os.path.expanduser("~")) / ".codex") / "sessions"


_HAM_META = re.compile(rb'^\{.{0,200}?"type"\s*:\s*"session_meta"\s*,\s*"payload"\s*:\s*\{(?P<govde>.{0,4096})', re.S)


def _ham_meta(head: bytes) -> tuple[str | None, str | None]:
    """Kesilmiş session_meta satırından yalnız payload'un `id` ve `cwd` alanlarını çıkarır."""
    m = _HAM_META.match(head)
    if not m:
        return None, None
    govde = m.group("govde")
    out: list[str | None] = []
    for alan in (b"id", b"cwd"):
        a = re.search(rb'"' + alan + rb'"\s*:\s*("(?:[^"\\]|\\.)*")', govde)
        try:
            out.append(json.loads(a.group(1)) if a else None)
        except ValueError:
            out.append(None)
    return out[0], out[1]


def _tail_state(tail: list[bytes]) -> p.AgentState | None:
    state: p.AgentState | None = None
    for line in tail:
        try:
            item = json.loads(line)
        except ValueError:
            continue  # yarım satır (kuyruk sınırı ya da yazılmakta)
        if isinstance(item, dict) and item.get("type") == "event_msg" and isinstance(item.get("payload"), dict):
            state = EVENT_STATES.get(item["payload"].get("type"), state)
    return state


def read_session(path: Path) -> tuple[str, p.AgentState, str | None] | None:
    """(oturum, durum, cwd) ya da kanıt yoksa None."""
    state: p.AgentState | None = None
    try:
        with path.open("rb") as fh:
            head = fh.readline(TAIL_BYTES)
            fh.seek(0, os.SEEK_END)
            size = fh.tell()
            # Uzun araç çıktısı kuyruğu tek başına doldurabilir: olay bulunamazsa daha geriye bakılır, yoksa çalışan
            # oturum "bitti" sayılıyordu.
            for span in (TAIL_BYTES, TAIL_MAX_BYTES):
                fh.seek(max(0, size - span))
                state = _tail_state(fh.read(span).splitlines())
                if state is not None or size <= span:
                    break
    except OSError:
        return None
    sid, cwd = None, None
    try:
        meta = json.loads(head)
        if isinstance(meta, dict) and meta.get("type") == "session_meta" and isinstance(meta.get("payload"), dict):
            sid, cwd = meta["payload"].get("id"), meta["payload"].get("cwd")
    except ValueError:
        # Yeni Codex sürümleri session_meta'ya talimat metnini de yazar; satır 64 KB'ı aşınca yarım kalıp
        # ayrıştırılamıyor ve oturum hiç görünmüyordu. Kimlik ve cwd satırın başında yer alır: oradan okunur.
        sid, cwd = _ham_meta(head)
    if not isinstance(sid, str) or not _SESSION.match(sid):
        return None
    if state is None:
        return None
    return sid, state, cwd if isinstance(cwd, str) else None


def scan_homes(now: float, homes: Iterable[Path]) -> list[tuple[str, str, p.AgentState, str | None, int]]:
    """Bütün Codex hesaplarının oturumları (her hesabın kendi CODEX_HOME'u var); aynı klasör bir kez okunur."""
    roots = {os.path.normcase(os.path.abspath(r)): r for r in (default_root(), *(h / "sessions" for h in homes))}
    return [x for r in roots.values() for x in scan_with_time(now, r)]


def scan(now: float, root: Path | None = None) -> list[tuple[str, str, p.AgentState, str | None]]:
    return [x[:4] for x in scan_with_time(now, root)]


def scan_with_time(now: float, root: Path | None = None) -> list[tuple[str, str, p.AgentState, str | None, int]]:
    """`scan` + son yazma zamanı (ms): oturumu Masa terminaline eşlemek için."""
    base = root or default_root()
    if not base.is_dir():
        return []
    out: list[tuple[str, str, p.AgentState, str | None, int]] = []
    for f in base.rglob("*.jsonl"):
        try:
            mtime = f.stat().st_mtime
        except OSError:
            continue
        if now - mtime > ACTIVE_WINDOW_S or (got := read_session(f)) is None:
            continue
        sid, state, cwd = got
        if state in ("running", "tool") and now - mtime > STALE_S:
            state = "ended"
        LOG.debug("Codex oturum durumu: %s", state, extra={"category": "agent", "diag_name": "codex.state"})
        if state == "error":
            LOG.warning("Codex oturum hatası", extra={"category": "agent", "diag_name": "codex.state",
                                                       "ok": False, "error_class": "codex_error"})
        out.append(("codex", sid, state, cwd, int(mtime * 1000)))
    return out
