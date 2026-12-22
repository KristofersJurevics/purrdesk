"""`terminal.commands`: sohbet kutusundaki "/" önerileri için kullanıcının kendi komutları (salt okunur).

Claude: klasördeki ve hesaptaki `.claude/commands/*.md` ile `.claude/skills/<ad>/SKILL.md`. Codex: `prompts/*.md`
(`/prompts:<ad>`). Yalnız ad, tek satır açıklama ve argüman ipucu döner; dosyanın gövdesi arayüze gitmez, hiçbiri
loglanmaz. İstemci yol yollamaz: klasör ve hesap terminalin kaydından gelir. Alt klasördeki komutların çağrı adı
araç sürümüne göre değiştiği için önerilmez.
"""

import asyncio
import re
from pathlib import Path
from typing import Any

from . import protocol as p
from .account_info import claude_config_dir, codex_home
from .ws_control import ControlError

MAX_ITEMS = 200
MAX_ENTRIES = 1000  # klasör başına bakılan girdi
HEAD_BYTES = 4096
MAX_TEXT = 160
_NAME = re.compile(r"[^\W_][\w.-]{0,63}")
_KEY = re.compile(r"([A-Za-z][\w-]*):[ \t]*(.*)")


def _line(text: str) -> str:
    clean = "".join(c if c.isprintable() else " " for c in text)
    return " ".join(clean.split())[:MAX_TEXT]


def _head(path: Path) -> tuple[dict[str, str], str] | None:
    """Ön bölümün düz alanları ve gövdenin ilk satırı. Aracın kendisi gevşek okuduğu için sıkı YAML aranmaz."""
    try:
        if not path.is_file():
            return None
        with path.open("rb") as f:
            text = f.read(HEAD_BYTES).decode("utf-8-sig", errors="replace")
    except OSError:
        return None
    lines = text.splitlines()
    fields: dict[str, str] = {}
    body = 0
    if lines and lines[0].strip() == "---":
        end = next((i for i, ln in enumerate(lines[1:], 1) if ln.strip() == "---"), len(lines))
        key = ""
        for ln in lines[1:end]:
            if m := _KEY.fullmatch(ln.rstrip()):
                key, value = m[1].lower(), m[2].strip()
                quoted = len(value) > 1 and value[0] == value[-1] and value[0] in "\"'"
                fields[key] = "" if re.fullmatch(r"[|>][-+]?", value) else value[1:-1] if quoted else value
            elif key and ln[:1] in " \t":  # çok satırlı değer
                fields[key] = f"{fields[key]} {ln.strip()}".strip()
        body = end + 1
    first = next((ln.strip().lstrip("#").strip() for ln in lines[body:] if ln.strip()), "")
    return fields, first


def _entries(folder: Path) -> list[Path]:
    out: list[Path] = []
    try:
        for i, e in enumerate(folder.iterdir()):
            if i >= MAX_ENTRIES:
                break
            out.append(e)
    except OSError:
        return []
    return sorted(out, key=lambda e: e.name.lower())


def _items(folder: Path, scope: p.SlashScope, prefix: str, *, skills: bool) -> list[p.SlashItem]:
    out = []
    for e in _entries(folder):
        if not skills and e.suffix.lower() != ".md":
            continue
        name = e.name if skills else e.stem
        if not _NAME.fullmatch(name) or (got := _head(e / "SKILL.md" if skills else e)) is None:
            continue
        fields, first = got
        if fields.get("user-invocable", "").lower() == "false":
            continue
        out.append(p.SlashItem(cmd=f"/{prefix}{name}", scope=scope, description=_line(fields.get("description") or first),
                               args=_line(fields.get("argument-hint", ""))))
    return out


def collect(provider: str, cwd: Path, account: Any, home: Path | None = None) -> list[p.SlashItem]:
    """Engelleyici. Aynı ad birden çok yerdeyse klasördeki öne geçer."""
    if provider == "codex":
        found = _items(codex_home(account, home) / "prompts", "user", "prompts:", skills=False)
    elif provider == "claude":
        user = claude_config_dir(account, home)
        found = [i for base, scope in ((cwd / ".claude", "project"), (user, "user"))
                 for i in (*_items(base / "commands", scope, "", skills=False), *_items(base / "skills", scope, "", skills=True))]
    else:
        return []
    seen: dict[str, p.SlashItem] = {}
    for i in found:
        seen.setdefault(i.cmd.lower(), i)
    return list(seen.values())[:MAX_ITEMS]


def setup_slash_commands(app: Any) -> None:
    st = app.state

    async def commands(params: p.TerminalFocusParams) -> p.SlashItems:
        term = st.terminals.terminals.get(params.id)
        if term is None:
            raise ControlError("not_found", "terminal yok")
        account = next((a for a in getattr(st.config, "accounts", ()) if a.id == term.account_id), None)
        provider = term.profile.split("-", 1)[0]
        return p.SlashItems(items=await asyncio.to_thread(collect, provider, Path(term.cwd), account, st.terminals.home))

    st.hub.register("terminal.commands", commands)
