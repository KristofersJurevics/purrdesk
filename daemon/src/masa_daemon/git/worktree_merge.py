"""Worktree dalını ana klasörün dalına birleştirir (`git merge`) ya da ana dalı worktree'ye alır; yalnız kullanıcı onayıyla.

İki taraf da temiz değilse, ana klasörde yarım bir git işlemi varsa ya da birleştirme çakışacaksa başlamaz. Yarıda
kalan birleştirme yalnız bizim başlattığımız kesinse `git merge --abort` ile geri alınır; `reset`, `--force`, `stash`
ve push yoktur. Kullanıcının terminalde yazacağı `git merge` ile aynıdır: deponun kendi kancaları da çalışır.
Yol istemciden gelmez; dosya adı ve dal adı loglanmaz.
"""

import contextlib
import os
import subprocess
import tempfile
from dataclasses import dataclass, field

from . import status as gs
from . import worktree_view as wv
from . import worktrees as wt
from .status import GitError
from .worktree_create import GitTimeout, Refused

MERGE_TIMEOUT_S = 60
# Bunlardan biri varsa ana klasörde kullanıcının yarım bıraktığı bir işlem vardır.
_IN_PROGRESS = ("MERGE_HEAD", "CHERRY_PICK_HEAD", "REVERT_HEAD", "rebase-merge", "rebase-apply", "BISECT_LOG")


@dataclass
class MergeOut:
    commits: int  # ana dala gelen commit sayısı
    base: str


class Conflict(Refused):
    def __init__(self, files: list[str]) -> None:
        super().__init__("conflict")
        self.files = files


@dataclass
class _State:
    head: str
    busy: list[str] = field(default_factory=list)
    dirty: bool = False


def _git(folder: str, *args: str, timeout: float) -> str:
    """Kancaları kapatmayan yazma çağrısı (yalnız birleştirme ve geri alma için)."""
    try:
        r = gs._run([*gs.GIT_CMD, "-c", "core.quotepath=false", "-C", folder, *args], timeout)
    except subprocess.TimeoutExpired as e:
        raise GitTimeout("git zaman aşımı") from e
    except OSError as e:
        raise GitError(f"git çalıştırılamadı: {type(e).__name__}") from e
    if r.returncode != 0:
        text = (r.stderr.strip() or r.stdout.strip()).decode("utf-8", errors="replace")
        if "index.lock" in text:  # son satır kilidi elle silmeyi önerir; o an başka bir git (ör. ajan) çalışıyor olabilir
            raise GitError("index.lock: another git process is running, try again")
        raise GitError(text.splitlines()[-1][:300] if text else f"git çıkış kodu {r.returncode}")
    return r.stdout.decode("utf-8", errors="replace")


def _state(main: str) -> _State:
    head = wt._g(main, "rev-parse", "--verify", "HEAD").strip()
    busy = []
    for name in _IN_PROGRESS:
        path = wt._g(main, "rev-parse", "--git-path", name).strip()
        if os.path.lexists(os.path.join(main, path)):
            busy.append(name)
    # İzlenmeyen dosyalar engel değil: git, üstüne yazacaksa birleştirmeye zaten başlamaz.
    dirty = bool(wt._g(main, "status", "--porcelain=v1", "-uno", "--ignore-submodules=dirty").strip())
    return _State(head, busy, dirty)


def _conflicts(main: str, base_sha: str, tip: str) -> list[str] | None:
    with tempfile.TemporaryDirectory(prefix="masa-birlestirme-", ignore_cleanup_errors=True) as scratch:
        env = wv._merge_env(main, scratch)
        return None if env is None else wv._merge_conflicts(main, base_sha, env, tip)


def _roll_back(main: str, before: str) -> bool:
    """Bizim başlattığımız birleştirmeyi geri alır. True: ana klasör başladığı commit'te ve temiz."""
    with contextlib.suppress(GitError):
        now = _state(main)
        if now.head == before and "MERGE_HEAD" in now.busy:
            _git(main, "merge", "--abort", timeout=MERGE_TIMEOUT_S)
            now = _state(main)
        return now.head == before and not now.busy and not now.dirty
    return False


def merge_branch(main: str, main_branch: str, path: str | None, branch: str) -> MergeOut:
    """`branch`i `main` klasöründeki `main_branch`e birleştirir. `path`: temiz olması gereken kaynak klasör (None: bakılmaz).
    Engelleyici: iş parçacığında ve servis kilidi altında çağır. Ret: Refused (çakışmada Conflict)."""
    try:
        if wt._g(main, "symbolic-ref", "--quiet", "HEAD").strip() != f"refs/heads/{main_branch}":
            raise Refused("changed")
        before = _state(main)
        if before.busy:
            raise Refused("main_busy")
        if before.dirty:
            raise Refused("main_dirty")
        if path is not None and wt._g(path, "status", "--porcelain=v1").strip():
            raise Refused("dirty")
        tip = wt._g(main, "rev-parse", "--verify", f"refs/heads/{branch}^{{commit}}").strip()
        commits = int(wt._g(main, "rev-list", "--count", f"{before.head}..{tip}").strip())
        if commits == 0:
            raise Refused("nothing")
        files = _conflicts(main, before.head, tip)
    except (GitError, ValueError) as e:
        raise Refused("failed", str(e) if isinstance(e, GitError) else None) from e
    if files:
        raise Conflict(files)
    try:
        # Tam ad verilir (aynı adlı etiketle karışmasın); ileti bu yüzden elle yazılır, git tam adı iletiye koyardı.
        _git(main, "merge", "--no-edit", "--no-autostash", "--commit", "--no-squash",
             "-m", f"Merge branch '{branch}'" + ("" if path is not None else f" into {main_branch}"), f"refs/heads/{branch}", timeout=MERGE_TIMEOUT_S)
    except GitError as e:
        names: list[str] = []
        with contextlib.suppress(GitError):  # önizleme yapılamadıysa (eski git) çakışma ancak burada görülür
            out = wt._g(main, "diff", "--name-only", "--diff-filter=U", "-z")
            names = [n for n in out.split("\0") if n][:wv.MAX_CONFLICTS]
        clean = _roll_back(main, before.head)
        if names and clean:
            raise Conflict(names) from e
        if isinstance(e, GitTimeout):
            raise Refused("timeout" if clean else "timeout_partial") from e
        raise Refused("failed" if clean else "failed_partial", str(e)) from e
    try:
        wt._g(main, "merge-base", "--is-ancestor", tip, "HEAD")
    except GitError as e:
        raise Refused("failed_partial") from e
    return MergeOut(commits, main_branch)
