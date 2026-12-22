"""Yeni worktree: dal adı doğrulama, yol hesabı ve oluşturma. Yol istemciden gelmez, zorlama bayrağı yoktur.

Dal önce `update-ref <yeni> 000…` ile yalnız yoksa oluşturulur; böylece hata olursa geri alınacak dalın bizim dalımız
olduğu kesindir. Var olan dal, klasör ya da dosyanın üstüne hiçbir durumda yazılmaz; yarım kalan klasör silinmez.
Depodaki git kancaları çalıştırılmaz (`core.hooksPath`), dosya adı ve yol loglanmaz.
"""

import contextlib
import hashlib
import os
import re
import subprocess
import unicodedata
from collections.abc import Callable
from pathlib import Path

from .. import paths
from . import status as gs
from . import worktrees as wt
from .status import GitError

CREATE_TIMEOUT_S = 60
MAX_BRANCH_LEN = 120
MAX_BRANCHES = 500
CONTAINER = ".worktrees"
_RESERVED = frozenset({"con", "prn", "aux", "nul", *(f"{d}{n}" for d in ("com", "lpt") for n in range(1, 10))})
_WRITE = ["-c", "core.hooksPath=/dev/null", "-c", "core.fsmonitor=false", "-c", "core.quotepath=false"]


class Refused(Exception):
    """Oluşturulmadı. `reason` protokoldeki sabit kod; metni arayüz seçer (TR/EN). `detail` git'in son satırı."""

    def __init__(self, reason: str, detail: str | None = None) -> None:
        super().__init__(reason)
        self.reason, self.detail = reason, detail


class GitTimeout(GitError):
    pass


def git_write(folder: str, *args: str, timeout: float) -> str:
    try:
        r = gs._run([*gs.GIT_CMD, *_WRITE, "-C", folder, *args], timeout)
    except subprocess.TimeoutExpired as e:
        raise GitTimeout("git zaman aşımı") from e
    except OSError as e:
        raise GitError(f"git çalıştırılamadı: {type(e).__name__}") from e
    if r.returncode != 0:
        err = r.stderr.decode("utf-8", errors="replace").strip()
        raise GitError(err.splitlines()[-1][:300] if err else f"git çıkış kodu {r.returncode}")
    return r.stdout.decode("utf-8", errors="replace")


def raw_list(root: str) -> list[wt.Raw]:
    return wt.parse_z(wt._g(root, "worktree", "list", "--porcelain", "-z"))


def local_branches(root: str) -> list[str]:
    """Yerel dallar, en son commit'lenen önce."""
    out = wt._g(root, "for-each-ref", "--sort=-committerdate", "--format=%(refname)", "refs/heads")
    return [x.removeprefix("refs/heads/") for x in out.splitlines() if x]


def name_ok(root: str, name: str) -> bool:
    """Git'in kuralı + bayrak/özel ad/Windows'ta sorun çıkaran ad reddi. Ad hiçbir zaman düzeltilmez, reddedilir."""
    if not name or len(name) > MAX_BRANCH_LEN or name.startswith(("-", "refs/")):
        return False
    if name == "@" or name.casefold() == "head" or re.fullmatch(r"[0-9a-fA-F]{40}|[0-9a-fA-F]{64}", name):
        return False
    if any(unicodedata.category(c)[0] in "CZ" for c in name) or any(c in name for c in '<>|"'):
        return False
    for part in name.split("/"):
        if part.endswith(".") or part.split(".")[0].casefold() in _RESERVED:
            return False
    try:
        wt._g(root, "check-ref-format", f"refs/heads/{name}")
    except GitError:
        return False
    return True


def slug(text: str) -> str:
    """Kısa ASCII klasör adı (uzun yol ve kodlama sorunlarını önler)."""
    flat = unicodedata.normalize("NFKD", text.replace("ı", "i").replace("İ", "i")).lower()
    s = re.sub(r"[^a-z0-9]+", "-", "".join(c for c in flat if not unicodedata.combining(c))).strip("-")[:40].strip("-")
    return f"dal-{s}" if not s or s in _RESERVED else s


def _tag(text: str) -> str:
    return hashlib.sha1(text.encode("utf-8")).hexdigest()[:6]


def _destination(code_root: Path, project_id: str, branch: str) -> Path:
    """`<kod kökü>/.worktrees/<proje>/<dal>`; her basamak kod kökünün içinde kalmalı (bağlantı üzerinden de)."""
    container = Path(code_root) / CONTAINER
    pslug = slug(project_id)
    parent = container / (pslug if pslug == project_id else f"{pslug}-{_tag(project_id)}")
    if not paths.under(parent, code_root):
        raise Refused("path_blocked")
    for d in (container, parent):
        if os.path.lexists(d) and not os.path.isdir(d):
            raise Refused("path_blocked")
    name = slug(branch)
    for cand in (parent / name, parent / f"{name}-{_tag(branch)}"):
        if not os.path.lexists(cand):
            return cand
    raise Refused("path_exists")


def _hide_container(code_root: Path) -> None:
    """Kod kökü bir git deposunun içindeyse kapsayıcı o depoda izlenmeyen dosya gibi görünmesin."""
    if gs._has_git_marker(code_root):
        container = Path(code_root) / CONTAINER
        container.mkdir(exist_ok=True)
        with contextlib.suppress(FileExistsError), open(container / ".gitignore", "x", encoding="utf-8") as f:
            f.write("*\n")


def _undo_branch(root: str, branch: str, sha: str, dest: Path) -> bool:
    """Az önce açılan dalı yalnız hâlâ aynı commit'teyse ve hiçbir worktree kullanmıyorsa geri alır."""
    try:
        if os.path.lexists(dest) or any(r.branch == branch for r in raw_list(root)):
            return False
        git_write(root, "update-ref", "-d", f"refs/heads/{branch}", sha, timeout=gs.TIMEOUT_S)
        return True
    except GitError:
        return False


def create_worktree(root: str, code_root: Path, project_id: str, branch: str, base: str | None,
                    on_dest: Callable[[Path], None] = lambda _p: None) -> tuple[str, str]:
    """(kimlik, yol). Engelleyici: iş parçacığında ve servis kilidi altında çağır. Ret: Refused.
    `on_dest`: klasör belli olunca, git yazmaya başlamadan önce çağrılır."""
    try:
        raws = raw_list(root)
        branches = local_branches(root)
    except GitError as e:
        raise Refused("failed", str(e)) from e
    if not raws:
        raise Refused("failed")
    if len(raws) >= wt.MAX_ITEMS:  # üstü listede görünmez, arayüzden yönetilemez
        raise Refused("limit")
    if not name_ok(root, branch):
        raise Refused("bad_name")
    # Windows'ta dal dosyaları büyük/küçük harf ayırmaz; "a" ile "a/b" de aynı anda bulunamaz
    want = branch.casefold()
    for b in map(str.casefold, branches):
        if b == want:
            raise Refused("exists")
        if b.startswith(want + "/") or want.startswith(b + "/"):
            raise Refused("conflict")
    if base is not None and base not in branches:
        raise Refused("base_missing")
    main = raws[0]
    ref = f"refs/heads/{base or main.branch}" if base or main.branch else (main.head or "HEAD")
    try:
        sha = wt._g(root, "rev-parse", "--verify", "--quiet", f"{ref}^{{commit}}").strip()
    except GitError:
        raise Refused("base_missing" if branches else "no_commits") from None
    dest = _destination(code_root, project_id, branch)
    on_dest(dest)
    try:
        _hide_container(code_root)
    except OSError as e:
        raise Refused("path_blocked", type(e).__name__) from e
    try:
        git_write(root, "update-ref", "-m", "branch: Purrdesk worktree", f"refs/heads/{branch}", sha, "0" * len(sha),
                  timeout=gs.TIMEOUT_S)
    except GitTimeout as e:
        raise Refused("timeout") from e
    except GitError as e:
        raise Refused("failed", str(e)) from e
    try:
        git_write(root, "worktree", "add", "--", str(dest), branch, timeout=CREATE_TIMEOUT_S)
        made = next((r for r in raw_list(root) if paths.real_path(r.path) == paths.real_path(dest)), None)
    except GitError as e:
        clean = _undo_branch(root, branch, sha, dest)
        if isinstance(e, GitTimeout):
            raise Refused("timeout" if clean else "timeout_partial") from e
        raise Refused("failed" if clean else "failed_partial", str(e)) from e
    if made is None or made.branch != branch:
        raise Refused("failed_partial")
    return gs._worktree_id(made.path), made.path
