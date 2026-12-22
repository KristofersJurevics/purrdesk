"""Çalışma klasöründen proje bulma: proje klasörünün içi ya da projenin (klasör dışında duran) git worktree'si.

Worktree'deki oturumlar ana projeye sayılır: yoksa geçmişte projesiz görünür ve yanlış klasörde sürdürülürdü. Eşleme
worktree'nin `.git` dosyasından yapılır (git çalıştırılmaz); klasör silinmişse uygulamanın kendi
`<kod kökü>/.worktrees/<proje>/<dal>` düzeni kullanılır.
"""

import os
from collections.abc import Callable
from pathlib import Path, PurePath

from .git.worktree_create import CONTAINER, _tag, slug

MAX_DEPTH = 40


def _norm(path: str | Path) -> str:
    return str(Path(path)).lower().rstrip("\\/")


def _within(target: str, folder: str) -> bool:
    return target == folder or target.startswith((folder + "\\", folder + "/"))


def _is_local(path: str) -> bool:
    return os.path.isabs(path) and not path.startswith(("\\\\", "//"))


def worktree_main(cwd: str) -> str | None:
    """Bağlı bir worktree'nin içindeki klasörün ana klasördeki karşılığı; worktree değilse ya da okunamazsa None."""
    if not _is_local(cwd):  # ağ yoluna yalnız ad çözmek için gidilmez
        return None
    here = PurePath(os.path.normpath(cwd))
    for base in (here, *list(here.parents)[:MAX_DEPTH]):
        dot = os.path.join(base, ".git")
        try:
            if os.path.isdir(dot):
                return None  # ana klasör ya da ayrı bir depo
            with open(dot, encoding="utf-8", errors="strict") as f:
                text = f.read(4096)
        except FileNotFoundError:
            continue
        except (OSError, ValueError):
            return None
        if not text.startswith("gitdir:"):
            return None
        gitdir = PurePath(os.path.normpath(os.path.join(base, text.split("\n", 1)[0][7:].strip())))
        if gitdir.parent.name != "worktrees" or gitdir.parent.parent.name != ".git":  # alt modül ya da çıplak depo
            return None
        return str(PurePath(gitdir.parent.parent.parent, here.relative_to(base)))
    return None


def container_parts(cwd: str) -> tuple[str, str] | None:
    """`(kod kökü, proje klasör adı)`: uygulamanın oluşturduğu worktree yolundan; değilse None."""
    parts = PurePath(cwd).parts
    for i in range(1, len(parts) - 2):
        if parts[i].lower() == CONTAINER:
            return str(PurePath(*parts[:i])), parts[i + 1].lower()
    return None


def project_matcher(folders: Callable[[], dict[str, Path]]) -> Callable[[str], str | None]:
    """cwd → görünür projenin kimliği (en uzun klasör öneki; yoksa worktree'nin ana projesi).

    Aynı klasör iki yazılışla gelebilir (junction, subst, 8.3 kısa ad): düz karşılaştırma tutmazsa gerçek yollara bakılır."""
    real_of: dict[str, str] = {}  # proje klasörü → gerçek yolu; her aramada diske gidilmez

    def real(path: str) -> str:
        return _norm(os.path.realpath(path)) if _is_local(path) else _norm(path)

    def inside(cwd: str, table: dict[str, str]) -> str | None:
        target = _norm(cwd)
        best = max((pid for pid, f in table.items() if _within(target, f)), key=lambda pid: len(table[pid]), default=None)
        return best

    def match(cwd: str) -> str | None:
        try:
            table = {pid: _norm(folder) for pid, folder in folders().items()}
            if (hit := inside(cwd, table)) is not None or not table:
                return hit
            main = worktree_main(cwd)
            if main is not None and (hit := inside(main, table)) is not None:
                return hit
            by_real = {pid: real_of[f] if f in real_of else real_of.setdefault(f, real(f)) for pid, f in table.items()}
            if (hit := inside(real(main or cwd), by_real)) is not None:
                return hit
            for path, dirs in ((cwd, table), (os.path.realpath(cwd) if _is_local(cwd) else cwd, by_real)):  # klasör silinmiş
                if (own := container_parts(path)) is None:
                    continue
                root, name = _norm(own[0]), own[1]
                hit = next((pid for pid, f in dirs.items()
                            if _within(f, root) and name in (s := slug(pid), f"{s}-{_tag(pid)}")), None)
                if hit is not None:
                    return hit
            return None
        except (OSError, ValueError):
            return None
    return match
