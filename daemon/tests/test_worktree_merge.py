"""`worktree.merge`: gerçek geçici git depolarıyla. Ret durumlarında ana klasör, dal ve worktree olduğu gibi kalmalı."""

import asyncio
import shutil
import subprocess
from pathlib import Path
from types import SimpleNamespace

import pytest

from masa_daemon import auth
from masa_daemon import protocol as p
from masa_daemon.git import worktree_merge as wm
from masa_daemon.worktree_api import WorktreeService
from masa_daemon.ws_control import ControlError

pytestmark = pytest.mark.skipif(shutil.which("git") is None, reason="git yok")


def git(cwd, *args, check=True):
    return subprocess.run(["git", *args], cwd=cwd, check=check, capture_output=True, text=True, encoding="utf-8")


def commit(repo: Path, name="f.txt", text="x\n", msg="ilk") -> None:
    (repo / name).write_text(text, "utf-8")
    git(repo, "add", name)
    git(repo, "commit", "-q", "-m", msg)


@pytest.fixture
def repo(tmp_path) -> Path:
    r = tmp_path / "code" / "alfa proje çö"
    r.mkdir(parents=True)
    git(r, "init", "-q", "-b", "master")
    for k, v in (("user.name", "t"), ("user.email", "t@t"), ("core.autocrlf", "false"), ("commit.gpgsign", "false")):
        git(r, "config", k, v)
    commit(r)
    return r


@pytest.fixture
def dal(repo) -> Path:
    path = repo.parent / ".worktrees" / "is"
    git(repo, "worktree", "add", "-q", "-b", "is/bir", str(path))
    return path


def svc_for(repo: Path, code_root=None) -> WorktreeService:
    terms = SimpleNamespace(terminals={}, locked_paths=set())
    return WorktreeService(SimpleNamespace(code_root=code_root or repo.parent), terms, lambda: {"alfa": repo})


def merge(repo: Path, base="master", branch="is/bir", svc=None, direction="into_base") -> p.WorktreeMergeResult:
    svc = svc or svc_for(repo)

    async def go():
        items = (await svc.list(p.WorktreeListParams(project_id="alfa"))).items
        wid = next(i.id for i in items if i.branch == branch or (branch is None and i.detached))
        prm = p.WorktreeMergeParams(project_id="alfa", worktree_id=wid, base=base, direction=direction)
        while (r := await svc.merge(prm)).state == "running":
            await asyncio.sleep(0.05)
        return r
    return asyncio.run(go())


def head(repo: Path, ref="HEAD") -> str:
    return git(repo, "rev-parse", ref).stdout.strip()


def temiz(repo: Path) -> bool:
    return not git(repo, "status", "--porcelain").stdout.strip() and not (repo / ".git" / "MERGE_HEAD").exists()


def test_ileri_sarma_ve_birlesme_commiti_sonra_worktree_silinebilir(repo, dal):
    commit(dal, "a.txt", msg="a")
    commit(dal, "b.txt", msg="b")
    r = merge(repo)
    assert (r.state, r.commits) == ("done", 2)
    assert (repo / "b.txt").exists() and temiz(repo)
    commit(repo, "ana.txt", msg="ana ilerledi")
    commit(dal, "c.txt", msg="c")
    assert merge(repo).commits == 1
    assert git(repo, "log", "-1", "--format=%s").stdout.strip() == "Merge branch 'is/bir'"
    assert git(repo, "merge-base", "--is-ancestor", "is/bir", "master", check=False).returncode == 0
    assert merge(repo).reason == "nothing"
    items = asyncio.run(svc_for(repo).list(p.WorktreeListParams(project_id="alfa"))).items
    assert next(i for i in items if i.branch == "is/bir").removable


@pytest.mark.parametrize("onizleme", [True, False])
def test_cakisma_dosyalari_soyler_ve_ana_klasor_degismez(repo, dal, monkeypatch, onizleme):
    commit(repo, "f.txt", "ana\n", "ana")
    commit(dal, "f.txt", "dal\n", "dal")
    if not onizleme:  # git 2.38 öncesi: çakışma ancak birleştirirken görülür, geri alınır
        monkeypatch.setattr(wm, "_conflicts", lambda *_a: None)
    once = head(repo)
    r = merge(repo)
    assert (r.state, r.reason, r.files) == ("refused", "conflict", ["f.txt"])
    assert head(repo) == once and temiz(repo)
    assert (repo / "f.txt").read_text("utf-8") == "ana\n"


def test_ana_dali_worktreeye_alma(repo, dal):
    commit(dal, "a.txt", msg="a")
    commit(repo, "ana.txt", msg="ana")
    (repo / "f.txt").write_text("ana klasörde yarım iş\n", "utf-8")  # kaynak dal: klasörünün kirli olması engel değil
    once = head(repo)
    r = merge(repo, direction="from_base")
    assert (r.state, r.commits) == ("done", 1)
    assert (dal / "ana.txt").exists() and temiz(dal) and head(repo) == once
    assert (repo / "f.txt").read_text("utf-8") == "ana klasörde yarım iş\n"
    assert git(dal, "log", "-1", "--format=%s").stdout.strip() == "Merge branch 'master' into is/bir"
    assert merge(repo, direction="from_base").reason == "nothing"
    git(repo, "commit", "-qam", "f")
    (dal / "f.txt").write_text("ajanın yarım işi\n", "utf-8")
    assert merge(repo, direction="from_base").reason == "main_dirty"
    git(dal, "commit", "-qam", "dal f")
    tip = head(dal)
    r = merge(repo, direction="from_base")
    assert (r.reason, r.files) == ("conflict", ["f.txt"])
    assert head(dal) == tip and temiz(dal)


def test_kirli_taraf_baslatmaz_izlenmeyen_dosya_engel_degil(repo, dal):
    commit(dal, "a.txt", msg="a")
    (repo / "f.txt").write_text("yarım iş\n", "utf-8")
    assert merge(repo).reason == "main_dirty"
    assert (repo / "f.txt").read_text("utf-8") == "yarım iş\n"
    git(repo, "checkout", "--", "f.txt")
    (dal / "yeni.txt").write_text("n", "utf-8")
    assert merge(repo).reason == "dirty"
    (dal / "yeni.txt").unlink()
    (repo / "a.txt").write_text("benim notum", "utf-8")  # izlenmeyen; birleştirme üstüne yazacaktı
    r = merge(repo)
    assert r.reason == "failed" and (repo / "a.txt").read_text("utf-8") == "benim notum"
    (repo / "a.txt").rename(repo / "baska.txt")
    assert merge(repo).state == "done"


def test_kullanicinin_yarim_birlestirmesine_dokunmaz(repo, dal):
    commit(dal, "a.txt", msg="a")
    git(repo, "checkout", "-q", "-b", "diger")
    commit(repo, "f.txt", "diger\n", "diger")
    git(repo, "checkout", "-q", "master")
    commit(repo, "f.txt", "ana\n", "ana")
    git(repo, "merge", "diger", check=False)
    assert (repo / ".git" / "MERGE_HEAD").exists()
    assert merge(repo).reason == "main_busy"
    assert (repo / ".git" / "MERGE_HEAD").exists()


def test_kanca_reddederse_geri_alinir(repo, dal):
    commit(repo, "ana.txt", msg="ana")
    commit(dal, "a.txt", msg="a")
    kanca = repo / ".git" / "hooks" / "commit-msg"
    kanca.parent.mkdir(exist_ok=True)
    kanca.write_text("#!/bin/sh\necho kural disi >&2\nexit 1\n", "utf-8", newline="\n")
    kanca.chmod(0o755)
    once = head(repo)
    r = merge(repo)
    assert r.reason == "failed" and head(repo) == once and temiz(repo)


def test_ana_dal_degistiyse_ayrik_ve_kod_koku_disi(repo, dal, tmp_path):
    commit(dal, "a.txt", msg="a")
    assert merge(repo, base="main").reason == "changed"
    git(dal, "checkout", "-q", "--detach")
    assert merge(repo, branch=None).reason == "detached"
    # Proje klasörü bir worktree; ana klasör kod kökünün dışında: oraya yazılmaz.
    ic = tmp_path / "ic"
    git(repo, "worktree", "add", "-q", "-b", "ic", str(ic / "p"))
    commit(ic / "p", "c.txt", msg="c")
    once = head(repo)
    with pytest.raises(ControlError) as e:
        merge(ic / "p", branch="ic", svc=svc_for(ic / "p", code_root=ic))
    assert e.value.message_code == "project_outside_code_root"
    assert head(repo) == once


def test_surerken_baska_worktree_islemi_beklemeden_reddedilir(repo, dal, monkeypatch):
    commit(dal, "a.txt", msg="a")
    svc = svc_for(repo)
    monkeypatch.setattr("masa_daemon.worktree_api.CREATE_WAIT_S", 0.01)

    async def go():
        wid = next(i.id for i in (await svc.list(p.WorktreeListParams(project_id="alfa"))).items if not i.is_main)
        prm = p.WorktreeMergeParams(project_id="alfa", worktree_id=wid, base="master")
        real = wm.merge_branch
        monkeypatch.setattr(wm, "merge_branch", lambda *a: (__import__("time").sleep(0.4), real(*a))[1])
        assert (await svc.merge(prm)).state == "running"
        with pytest.raises(ControlError) as e:
            await svc.remove(p.WorktreeRemoveParams(project_id="alfa", worktree_id=wid))
        assert e.value.message_code == "worktree_busy"
        while (r := await svc.merge(prm)).state == "running":
            await asyncio.sleep(0.05)
        assert r.state == "done" and svc._merges == {}
    asyncio.run(go())


def test_okuma_tokenina_kapali():
    assert "worktree.merge" not in auth.READ_COMMANDS
