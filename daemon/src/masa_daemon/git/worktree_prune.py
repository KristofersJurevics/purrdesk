"""Klasörü diskte olmayan worktree kayıtlarını temizleme. Klasör hiçbir durumda silinmez; yalnız `git worktree prune`.

Kayıt silinince HEAD, reflog ve indeks de gider. Bu yüzden klasörün gerçekten silindiği kesin değilse (çıkarılmış
sürücü, ağ paylaşımı, erişim hatası) ya da kayıtta başka yerde olmayan iş varsa (dala bağlı olmayan commit, hazırlanmış
değişiklik, alt modül deposu) kayıt korunur. `prune` tek tek seçim yapamaz: korunacaklar işlem süresince
`git worktree lock` ile kilitlenir ve deneme çalıştırması tam olarak beklenen kayıtları vermezse hiçbir şey yapılmaz.
"""

import ctypes
import logging
import os
import re
import subprocess
from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field
from pathlib import Path

from . import status as gs
from . import worktrees as wt
from .status import GitError
from .worktree_create import git_write, raw_list

LOG = logging.getLogger("masa.worktree")
PRUNE_TIMEOUT_S = 15
LOCK_REASON = "Purrdesk: temizlik sırasında korunuyor"
_PRUNED = re.compile(r"^Removing worktrees/([^:]+): ", re.M)


@dataclass
class Kept:
    id: str
    branch: str | None
    reason: str


@dataclass
class Outcome:
    removed: int = 0
    kept: list[Kept] = field(default_factory=list)
    still_locked: bool = False


def _fixed_drive(path: str) -> bool:
    """Yalnız sabit disk: çıkarılabilir ya da ağ sürücüsünde klasör sadece takılı değil olabilir."""
    drive = os.path.splitdrive(path)[0]
    if len(drive) != 2 or drive[1] != ":":
        return False  # ağ yolu (\\sunucu\paylaşım) ya da sürücüsüz
    return ctypes.windll.kernel32.GetDriveTypeW(drive + "\\") == 3  # DRIVE_FIXED


def surely_gone(path: str) -> bool:
    """Klasör silinmiş mi. Var olan en yakın üst klasör okunabiliyorsa ve sürücü sabitse evet; kuşkuda hayır."""
    for p in (Path(path), *Path(path).parents):
        try:
            os.lstat(p)
        except (FileNotFoundError, NotADirectoryError):
            continue
        except OSError:
            return False
        # klasörün kendisi duruyor (ör. yalnız `.git` dosyası silinmiş) ya da üstteki bağlantının hedefi yok
        return p != Path(path) and os.path.isdir(p) and _fixed_drive(path)
    return False


def _admin_dirs(root: str) -> dict[str, Path]:
    """Worktree yolu (norm) -> `.git/worktrees/<ad>` klasörü."""
    common = wt._g(root, "rev-parse", "--path-format=absolute", "--git-common-dir").strip()
    base = Path(common) / "worktrees"
    out: dict[str, Path] = {}
    if not base.is_dir():
        return out
    for d in base.iterdir():
        try:
            link = (d / "gitdir").read_text("utf-8").strip()
        except (OSError, UnicodeDecodeError):
            continue
        if link:
            out[wt.norm((d / link).parent)] = d  # mutlak yol `d /` ile kendisi kalır; göreli olan d'ye göredir
    return out


def _loss(root: str, raw: wt.Raw, admin: Path | None) -> str | None:
    """Kayıtla birlikte kaybolacak iş (korunma nedeni); None = güvenle silinebilir. Okunamıyorsa korunur."""
    if admin is None or not raw.head or set(raw.head) == {"0"}:
        return "unknown"
    if (admin / "modules").exists():
        return "submodule"
    try:
        if not wt._g(root, "for-each-ref", "--count=1", f"--contains={raw.head}", "--format=%(refname)").strip():
            return "unreachable"
        if (admin / "index").exists():
            r = gs._run([*gs.GIT_CMD, "--no-optional-locks", "--git-dir", str(admin), "diff-index", "--cached",
                         "--quiet", "HEAD", "--"])
            if r.returncode != 0:
                return "staged" if r.returncode == 1 else "unknown"
    except (GitError, OSError, subprocess.TimeoutExpired):
        return "unknown"
    return None


def _would_prune(root: str) -> set[str]:
    r = gs._run([*gs.GIT_CMD, "-c", "core.quotepath=false", "-C", root, "worktree", "prune", "--dry-run", "--verbose"],
                PRUNE_TIMEOUT_S)
    if r.returncode != 0:
        raise GitError(f"git çıkış kodu {r.returncode}")
    return set(_PRUNED.findall((r.stdout + r.stderr).decode("utf-8", errors="replace")))


def prune_missing(root: str, wanted: set[str], in_use: Callable[[str, str], bool]) -> Outcome:
    """`wanted`: kullanıcının onayladığı kimlikler; başkası silinmez. Engelleyici, servis kilidi altında çağır."""
    out = Outcome()
    raws = raw_list(root)[1:]
    admins = _admin_dirs(root)
    ids = {wt.norm(r.path): gs._worktree_id(r.path) for r in raws}

    def verdict(r: wt.Raw) -> str | None:
        wid = ids[wt.norm(r.path)]
        if r.locked:
            return "locked"
        if not surely_gone(r.path):
            return "present"
        if in_use(wid, r.path):
            return "terminal"
        return _loss(root, r, admins.get(wt.norm(r.path)))

    chosen = [r for r in raws if ids[wt.norm(r.path)] in wanted]
    with ThreadPoolExecutor(max_workers=wt.CONCURRENCY) as ex:
        verdicts = list(ex.map(verdict, chosen))
    safe: dict[str, wt.Raw] = {}
    for r, why in zip(chosen, verdicts):
        if why is None:
            safe[admins[wt.norm(r.path)].name] = r
        else:
            out.kept.append(Kept(ids[wt.norm(r.path)], None if r.detached else r.branch, why))
    if not safe:
        return out

    by_name = {d.name: path for path, d in admins.items()}
    raw_paths = {wt.norm(r.path): r.path for r in raws}
    locked: list[str] = []
    try:
        for name in _would_prune(root) - set(safe):
            path = raw_paths.get(by_name.get(name, ""))
            if path is None:  # git'in listelemediği bozuk kayıt: ne olduğu bilinmiyor, onu da silecek işlem yapılmaz
                raise GitError("tanınmayan bir kayıt var, temizlik yapılmadı")
            git_write(root, "worktree", "lock", "--reason", LOCK_REASON, "--", path, timeout=gs.TIMEOUT_S)
            locked.append(path)
        if _would_prune(root) != set(safe) or not all(surely_gone(r.path) for r in safe.values()):
            raise GitError("kayıtlar bu sırada değişti, temizlik yapılmadı")
        git_write(root, "worktree", "prune", timeout=PRUNE_TIMEOUT_S)
        out.removed = len(set(safe) - {d.name for d in _admin_dirs(root).values()})
    finally:
        for path in locked:
            try:
                git_write(root, "worktree", "unlock", "--", path, timeout=gs.TIMEOUT_S)
            except GitError:
                out.still_locked = True
                LOG.warning("worktree kaydının geçici kilidi kaldırılamadı")
    return out
