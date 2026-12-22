"""Yeni worktree'ye ana klasörün bağımlılık klasörlerini bağlama (isteğe bağlı): `node_modules`, `.venv`, `venv`.

Kopyalama yok, bağlantı var (Windows'ta junction: yönetici izni istemez). Yalnız git'in yok saydığı, ana klasörde gerçek
klasör olan ve worktree'de bulunmayan yollar bağlanır; hiçbir şeyin üstüne yazılmaz. İçinden ana klasörün kaynağına
dönen bağlantı/düzenlenebilir kurulum varsa atlanır: worktree sessizce ana klasörün kodunu çalıştırırdı.
Silme akışı (`worktrees.remove_worktree`) bağlantıları önce ayırır, hedefe dokunmaz. Yol loglanmaz.
"""

import contextlib
import os
from dataclasses import dataclass, field
from pathlib import Path

from .. import paths
from . import worktrees as wt
from .status import GitError

NAMES = frozenset({"node_modules", ".venv", "venv"})
MAX_DEPTH = 3  # kök, `ui/`, `packages/web/`
MAX_ENTRIES = 40_000
MAX_LINKS = 20


@dataclass
class LinkOutcome:
    linked: list[str] = field(default_factory=list)  # köke göreli, "/" ayraçlı
    skipped: list[str] = field(default_factory=list)  # ana klasörün koduna bağlı ya da bağlanamadı


def candidates(main: str) -> list[str]:
    """Ana klasördeki bağımlılık klasörleri (göreli yol). Bağlantıların, gizli klasörlerin ve adayların içine inilmez."""
    out: list[str] = []
    stack = [("", 0)]
    seen = 0
    while stack:
        rel, depth = stack.pop()
        try:
            with os.scandir(os.path.join(main, rel)) as it:
                entries = sorted(it, key=lambda e: e.name)
        except OSError:
            continue
        for e in entries:
            seen += 1
            if seen > MAX_ENTRIES:
                return sorted(out)
            if e.is_symlink() or e.is_junction() or not e.is_dir(follow_symlinks=False):
                continue
            child = f"{rel}/{e.name}" if rel else e.name
            if e.name.lower() in NAMES:
                out.append(child)
            elif not e.name.startswith(".") and depth + 1 < MAX_DEPTH and not os.path.lexists(os.path.join(e.path, ".git")):
                stack.append((child, depth + 1))
    return sorted(out)


def _ignored(folder: str, rel: str) -> bool:
    try:
        wt._g(folder, "check-ignore", "-q", "--", rel + "/")
        return True
    except GitError:  # çıkış 1: yok sayılmıyor
        return False


def _in_main(target: str, main: str, dep: str) -> bool:
    """Hedef ana klasörün içinde ama bağımlılık klasörünün dışında mı?"""
    real = paths.real_path(target)
    return wt.is_inside(real, paths.real_path(main)) and not wt.is_inside(real, paths.real_path(dep))


def _points_back(main: str, dep: str) -> bool:
    """node_modules'te çalışma alanı (workspace) bağlantısı ya da venv'de düzenlenebilir kurulum var mı? Okunamazsa var say."""
    try:
        if os.path.basename(dep).lower() == "node_modules":
            with os.scandir(dep) as it:
                top = list(it)
            for e in top:
                if e.is_symlink() or e.is_junction():
                    if _in_main(e.path, main, dep):
                        return True
                elif e.name.startswith("@") and e.is_dir():
                    with os.scandir(e.path) as it2:
                        if any((x.is_symlink() or x.is_junction()) and _in_main(x.path, main, dep) for x in it2):
                            return True
            return False
        sites = [Path(dep, "Lib", "site-packages"), *Path(dep, "lib").glob("python*/site-packages")]
        root = os.path.normcase(paths.real_path(main))
        for site in sites:
            if not site.is_dir():
                continue
            for f in site.iterdir():
                low = f.name.lower()
                if low.endswith(".egg-link") or low.startswith("__editable__"):
                    return True
                if low.endswith(".pth") and root in os.path.normcase(f.read_text("utf-8", errors="replace")):
                    return True
        return False
    except OSError:
        return True


def _make_link(target: str, link: str) -> None:
    if os.name == "nt":
        import _winapi  # type: ignore[import-not-found]

        _winapi.CreateJunction(target, link)
    else:
        os.symlink(target, link, target_is_directory=True)


def link_dependencies(root: str, dest: str) -> LinkOutcome:
    """Engelleyici. Hata worktree'yi bozmaz: bağlanamayan klasör `skipped`e düşer. Kaynak, deponun ana klasörüdür."""
    out = LinkOutcome()
    main = wt.parse_z(wt._g(root, "worktree", "list", "--porcelain", "-z"))[0].path
    for rel in candidates(main):
        target, link = os.path.join(main, *rel.split("/")), os.path.join(dest, *rel.split("/"))
        if os.path.lexists(link) or not os.path.isdir(os.path.dirname(link)):
            continue  # worktree'de zaten var ya da üst klasör bu dalda yok
        if not _ignored(main, rel) or not _ignored(dest, rel):
            continue
        if len(out.linked) >= MAX_LINKS or _points_back(main, target):
            out.skipped.append(rel)
            continue
        try:
            _make_link(target, link)
        except OSError:
            out.skipped.append(rel)
            continue
        try:  # git bağlantıyı dosya sayarsa (`node_modules/` deseni) worktree kirli görünür ve silinemezdi: geri al
            clean = not wt._g(dest, "status", "--porcelain", "--", rel).strip()
        except GitError:
            clean = False
        if clean:
            out.linked.append(rel)
        else:
            with contextlib.suppress(OSError):
                wt._drop_link(link)
            out.skipped.append(rel)
    return out
