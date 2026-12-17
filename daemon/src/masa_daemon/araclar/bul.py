"""Dış araç algısı: fastsh, Obscura, pmd. Yol sırası: `[araclar] <ad>` (dosya ya da klasör) → `[araclar] klasor` →
PATH → bilinen konum (fastsh: `%LOCALAPPDATA%\\fastsh`). Kişisel yol koda gömülmez; ayar `masa.local.toml`'dadır.

Sürüm `--version` ile (gizli, zaman aşımında süreç ağacı öldürülür; detect.run_version). pmd'nin sürüm bayrağı yok:
dosya varsa "kurulu", sürüm bilinmiyor.
"""

from __future__ import annotations

import os
import shutil
import sys
from collections.abc import Callable
from pathlib import Path
from typing import Any

from ..setup import detect as det
from ..terminal.yalitim import sir_mi

TOOLS: tuple[str, ...] = ("fastsh", "obscura", "pmd")
LABELS = {"fastsh": "fastsh", "obscura": "Obscura", "pmd": "Portable Markdown (pmd)"}
URLS = {
    "fastsh": "https://github.com/QwinkleTee/fastsh/releases",
    "obscura": "https://github.com/h4ckf0r0day/obscura/releases",
    "pmd": "https://github.com/portable-markdown/pmd-rs",
}
# Bundan eski sürüm "eski" sayılır (Masa'nın kullandığı bayraklar bu sürümlerde denendi).
MIN_VERSION: dict[str, tuple[int, int, int] | None] = {"fastsh": (1, 4, 0), "obscura": (0, 2, 9), "pmd": None}
NO_VERSION_FLAG = frozenset({"pmd"})


def exe_name(name: str) -> str:
    return f"{name}.exe" if sys.platform == "win32" else name


ENV_DROP = ("MASA_TOKEN", "MASA_HOOK_URL", "OBSCURA_ALLOW_PRIVATE_NETWORK")  # sonuncusu: SSRF korumasını açık tut


def scrub_env(env: dict[str, str]) -> dict[str, str]:
    """Yasaklı ve sır görünümlü ortam değişkenlerini çıkarır. Windows'ta adlar harf duyarsızdır
    (`obscura_allow_private_network` de etkili olur), bu yüzden eşleşme büyük harfe çevrilerek yapılır.
    Her zaman ortam son hâline geldikten sonra çağrılmalı."""
    drop = {n.upper() for n in ENV_DROP}
    return {k: v for k, v in env.items() if k.upper() not in drop and not sir_mi(k, v, None)}


def is_network_path(raw: str) -> bool:
    """UNC, cihaz/extended yol (iki ters eğik çizgi ile başlayan her biçim; eğik çizgiler karışık olsa da) ya da NUL.
    Bunlar `is_file()` / `resolve()` sırasında SMB bağlantısı (kimlik sızıntısı, donma) açar ya da vault denetimini atlatır."""
    return "\x00" in raw or raw.strip().replace("/", "\\").startswith("\\\\")


def _expand(value: str) -> Path | None:
    """Ortam değişkenleri ayar yüklenirken bir kez genişletildi (ikinci genişletme `%X%` adlı klasörü bozar).
    UNC/ağ yolu reddedilir (bkz. `is_network_path`)."""
    v = value.strip()
    if is_network_path(v):
        return None
    return Path(v)


def _only_exe(p: Path) -> Path | None:
    """Yalnız .exe (Windows): .cmd/.bat cmd.exe ile çalışır ve yoldaki & | gibi karakterler komut olarak yorumlanabilir."""
    return None if sys.platform == "win32" and p.suffix.lower() != ".exe" else p


def _as_exe(raw: str, name: str) -> Path | None:
    """Ayardaki yol: klasörse içindeki `<ad>.exe`, dosyaysa kendisi. Boş/var olmayan yol None."""
    if not raw.strip():
        return None
    p = _expand(raw)
    if p is None:
        return None
    if p.is_dir():
        p = p / exe_name(name)
    p = _only_exe(p)
    return p if p is not None and p.is_file() else None


def configured(name: str, araclar: Any) -> str:
    paths = getattr(araclar, "paths", None) or {}
    value = paths.get(name, "")
    return value if isinstance(value, str) else ""


def candidates(name: str, araclar: Any = None, *, which_fn: Callable[[str], str | None] | None = None) -> list[Path]:
    """Var olan aday yollar (tekrarsız, öncelik sırasıyla). Açık yol verildiyse yalnız o denenir (yanlış yolda sessizce
    PATH'tekine düşmek kullanıcıyı yanıltır)."""
    if name not in TOOLS:
        raise ValueError(f"desteklenmeyen araç: {name!r}")
    explicit = configured(name, araclar)
    if explicit.strip():
        p = _as_exe(explicit, name)
        return [p] if p else []
    out: list[Path] = []
    klasor = getattr(araclar, "klasor", "") or ""
    known: list[Path | None] = [_as_exe(klasor, name) if klasor else None]
    found = (which_fn or shutil.which)(name)
    known.append(_only_exe(Path(found)) if found and not is_network_path(found) else None)
    local = os.environ.get("LOCALAPPDATA")
    if name == "fastsh" and local:
        known.append(Path(local) / "fastsh" / exe_name("fastsh"))
    for p in known:
        if p is not None and p.is_file() and p not in out:
            out.append(p)
    return out


def resolve_path(name: str, araclar: Any = None) -> Path | None:
    """Çalıştırmadan ilk aday (yapılandırma yükleme anında kullanılır)."""
    c = candidates(name, araclar)
    return c[0] if c else None


def forget_versions(name: str, araclar: Any = None) -> None:
    """"Yeniden algıla": bu aracın önbellekteki sürüm/zaman aşımı sonucunu sil (tek AV gecikmesi 10 dk kilitlemesin)."""
    with det._CACHE_LOCK:
        for p in candidates(name, araclar):
            det._CACHE.pop(str(p), None)


def detect(name: str, araclar: Any = None, *, version_fn: Callable[[Path], str | None] | None = None,
           which_fn: Callable[[str], str | None] | None = None) -> dict[str, Any]:
    """{name, label, state: yok|kurulu|eski|dogrulanamadi|yol_hatali, version, path, url, min_version}."""
    base: dict[str, Any] = {"name": name, "label": LABELS[name], "url": URLS[name], "version": None, "path": None,
                            "min_version": ".".join(map(str, MIN_VERSION[name])) if MIN_VERSION[name] else None}
    paths = candidates(name, araclar, which_fn=which_fn)
    if not paths:
        return {**base, "state": "yol_hatali" if configured(name, araclar).strip() else "yok"}
    if name in NO_VERSION_FLAG:
        return {**base, "state": "kurulu", "path": str(paths[0])}
    for p in paths:
        version = (version_fn or det.run_version)(p)
        if version is None:
            continue
        need = MIN_VERSION[name]
        parsed = det.parse_version(version)
        if parsed is None:
            continue
        old = need is not None and parsed < need
        return {**base, "state": "eski" if old else "kurulu", "version": version, "path": str(p)}
    # Dosya var ama `--version` yanıt vermedi ya da ayrıştırılamadı: yarım/bozuk kurulum olabilir.
    return {**base, "state": "dogrulanamadi", "path": str(paths[0])}


def usable(info: dict[str, Any]) -> Path | None:
    """Çalıştırılabilir sayılan araç yolu (kurulu ya da eski; eskiyse işlem yine denenir, arayüz uyarır)."""
    return Path(info["path"]) if info.get("state") in ("kurulu", "eski") and info.get("path") else None
