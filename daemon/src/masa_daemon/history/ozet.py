"""0.6.0 #13: deterministik yerel oturum özeti / devir kartı çıkarıcı.

Dış ağ, API anahtarı ya da LLM yoktur. Girdi son turlar (istem, araç adları, dosyalar, yanıt başı).
Alanlar:
- Hedef: ilk anlamlı kullanıcı istemi (yoksa oturum başlığı),
- Yapılanlar: son turların yanıt başları + araç kullanımı özeti,
- Dokunulan Dosyalar: son turlarda dokunulan benzersiz, özel olmayan yollar,
- Açık Karar: son turlardaki son soru cümlesi (yoksa boş),
- Sonraki Adım: yanıtsız son istem ya da son yanıt başı.

Gizlilik fail-closed: tüm metinler `loglama.maskele()` ve `sohbet.redact.mask_secrets()` süzgeçlerinden
geçer (önekli `.env` anahtarları dahil sır/token, `ozel/`, `.depolar` ve kodlu `--zel` yolları `***`);
özel dosya yolları listeye hiç girmez. Beklenmeyen girdi/hatada
istisna çağırana iletilir; çağıran özeti SAKLAMAZ.
"""

from __future__ import annotations

import re
from collections import Counter
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Iterable

from ..loglama import maskele
from ..sohbet.redact import mask_secrets
from .ingest import _contains_encoded_private, is_private_file_path

RECENT_TURNS = 8
MAX_DONE = 5
MAX_FILES = 12
MAX_GOAL = 160
MAX_LINE = 200
KEEP_REPLIES = 4

_WS = re.compile(r"\s+")
_QUESTION = re.compile(r"[^.!?…]*\?")
_TOKEN = re.compile(r"[^\s\"'<>|,;()\[\]{}]+")


@dataclass(frozen=True)
class SummaryTurn:
    """Özet çıkarımına giren tek tur (ham veritabanı satırından kurulur)."""

    prompt: str
    tools: tuple[str, ...]
    files: tuple[str, ...]
    reply_head: str


@dataclass(frozen=True)
class Ozet:
    goal: str
    done: tuple[str, ...]
    files: tuple[str, ...]
    open_decision: str
    next_step: str


def _ozel_kodlu_maskele(text: str, vault_name: str) -> str:
    """Serbest metindeki kodlu özel yol belirteçlerini (`-Users-x-vault--zel-a.txt`) `***` yapar."""
    def repl(m: re.Match[str]) -> str:
        token = m.group(0)
        core = token.rstrip(".,;:!?…")
        if core and (is_private_file_path(core, vault_name) or _contains_encoded_private(core)):
            return "***" + token[len(core):]
        return token
    return _TOKEN.sub(repl, text)


def _text(value: Any, vault_root: str | Path | None = None, vault_name: str = "") -> str:
    """Tek satırlık güvenli metin: sır + özel yol maskeleme sonrası boşlukları toparlar."""
    if value is None:
        return ""
    if not isinstance(value, str):
        value = str(value)
    masked = maskele(value, vault_root=vault_root)
    masked = mask_secrets(masked)
    masked = _ozel_kodlu_maskele(masked, vault_name)
    return _WS.sub(" ", masked).strip()


def _clip(text: str, limit: int) -> str:
    if limit <= 0:
        return ""
    if len(text) <= limit:
        return text
    if limit == 1:
        return "…"
    return text[: limit - 1].rstrip() + "…"


def _file(value: Any, vault_name: str, vault_root: str | Path | None) -> str:
    """Dosya yolu: özel/özel-benzeri (`ozel/`, `.depolar`, junction) ise tamamen düşer; maskele *** ise düşer."""
    if not isinstance(value, str) or not value.strip():
        return ""
    if is_private_file_path(value, vault_name):
        return ""
    cleaned = _text(value, vault_root, vault_name)
    if not cleaned or "***" in cleaned:
        return ""
    return _clip(cleaned, 400)


def _last_question(text: str) -> str:
    found = [m.group(0).strip() for m in _QUESTION.finditer(text) if m.group(0).strip(" ?.!…")]
    return found[-1] if found else ""


def ozet_cikar(
    turns: Iterable[SummaryTurn],
    *,
    title: str = "",
    vault_name: str = "",
    vault_root: str | Path | None = None,
) -> Ozet:
    """Son turlardan deterministik özet üretir. Girdi turlar `SummaryTurn` olmalıdır."""
    items = list(turns)
    for item in items:
        if not isinstance(item, SummaryTurn):
            raise TypeError("özet girdisi SummaryTurn olmalı")
    recent = items[-RECENT_TURNS:]

    goal = ""
    for item in items:
        candidate = _text(item.prompt, vault_root, vault_name)
        if candidate and candidate != "***":
            goal = candidate
            break
    if not goal:
        fallback = _text(title, vault_root, vault_name)
        if fallback and fallback != "***":
            goal = fallback
    goal = _clip(goal, MAX_GOAL)

    replies: list[str] = []
    for item in recent:
        reply = _text(item.reply_head, vault_root, vault_name)
        if not reply or reply == "***":
            continue
        reply = _clip(reply, MAX_LINE)  # önce kırp: liste kırpılmış hâlleri tutar, karşılaştırma da öyle olmalı
        if reply not in replies:
            replies.append(reply)
    done: list[str] = replies[-KEEP_REPLIES:] if len(replies) > KEEP_REPLIES else replies

    counts: Counter[str] = Counter()
    for item in recent:
        for raw_tool in item.tools:
            tool = _text(raw_tool, vault_root, vault_name)
            if tool and tool != "***":
                counts[tool] += 1
    if counts and len(done) < MAX_DONE:
        ordered = sorted(counts.items(), key=lambda kv: (-kv[1], kv[0].casefold()))
        parts = [f"{name}×{count}" if count > 1 else name for name, count in ordered]
        done.append(_clip("Araçlar: " + ", ".join(parts), MAX_LINE))

    files: list[str] = []
    seen: set[str] = set()
    for item in reversed(recent):
        for raw_file in item.files:
            path = _file(raw_file, vault_name, vault_root)
            if not path:
                continue
            key = path.casefold()
            if key in seen:
                continue
            seen.add(key)
            files.append(path)
            if len(files) >= MAX_FILES:
                break
        if len(files) >= MAX_FILES:
            break

    open_decision = ""
    for item in reversed(recent):
        reply = _text(item.reply_head, vault_root, vault_name)
        question = _last_question(reply)
        if question:
            open_decision = _clip(question, MAX_LINE)
            break
        prompt = _text(item.prompt, vault_root, vault_name)
        question = _last_question(prompt)
        if question:
            open_decision = _clip(question, MAX_LINE)
            break

    next_step = ""
    if recent:
        last = recent[-1]
        last_prompt = _text(last.prompt, vault_root, vault_name)
        last_reply = _text(last.reply_head, vault_root, vault_name)
        if not last_reply and last_prompt and last_prompt != "***":
            next_step = _clip(last_prompt, MAX_LINE)
        elif last_reply and last_reply != "***":
            next_step = _clip(last_reply, MAX_LINE)
        elif last_prompt and last_prompt != "***":
            next_step = _clip(last_prompt, MAX_LINE)
    if not next_step and goal:
        next_step = goal

    return Ozet(goal=goal, done=tuple(done), files=tuple(files), open_decision=open_decision, next_step=next_step)
