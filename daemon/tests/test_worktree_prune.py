"""`worktree.prune`: yalnız gerçekten silinmiş klasörlerin kayıtları gider; başka yerde olmayan iş korunur."""

import asyncio
import shutil
import subprocess
from pathlib import Path
from types import SimpleNamespace

import pytest

from masa_daemon import auth, protocol as p
from masa_daemon.git import worktree_prune as wp
from masa_daemon.git import worktrees as wt
from masa_daemon.worktree_api import WorktreeService
from masa_daemon.ws_control import ControlError


def git(cwd, *args, check=True):
    return subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@t", "-c", "core.autocrlf=false", *args],
                          cwd=cwd, check=check, capture_output=True, text=True, encoding="utf-8")


def commit(repo: Path, name="f.txt", msg="ilk") -> None:
    (repo / name).write_text("x\n", "utf-8")
    git(repo, "add", name)
    git(repo, "commit", "-q", "-m", msg)


@pytest.fixture
def repo(tmp_path) -> Path:
    r = tmp_path / "kod alanı" / "alfa çö"
    r.mkdir(parents=True)
    git(r, "init", "-q", "-b", "master")
    commit(r)
    return r


def add(repo: Path, name: str, *extra: str) -> Path:
    path = repo.parent / "ağaç lar" / name
    git(repo, "worktree", "add", "-q", *(extra or ("-b", name)), str(path))
    return path


def make(repo: Path, *terms) -> WorktreeService:
    return WorktreeService(SimpleNamespace(code_root=repo.parent),
                           SimpleNamespace(terminals=dict(enumerate(terms)), locked_paths=set()), lambda: {"alfa": repo})


def ids(repo: Path) -> dict[str, str]:
    return {Path(i.path).name: i.id for i in wt.collect(repo).items}


def prune(svc, *wanted):
    return asyncio.run(svc.prune(p.WorktreePruneParams(project_id="alfa", worktree_ids=list(wanted))))


def reasons(out):
    return [k.reason for k in out.kept]


def test_eksik_kayit_gider_dal_ve_digerleri_kalir(repo):
    a, b = add(repo, "a"), add(repo, "b")
    commit(a, "is.txt", "dalda duran iş")
    shutil.rmtree(a)
    out = prune(make(repo), ids(repo)["a"])
    assert out.removed == 1 and out.kept == [] and not out.still_locked
    assert set(ids(repo)) == {"alfa çö", "b"} and b.is_dir()
    assert git(repo, "log", "-1", "--format=%s", "a").stdout.strip() == "dalda duran iş"


def test_onaylanmayan_eksik_kayda_dokunulmaz_ve_kilit_kalmaz(repo):
    for n in ("a", "b"):
        shutil.rmtree(add(repo, n))
    out = prune(make(repo), ids(repo)["a"])
    assert out.removed == 1
    kalan = {Path(i.path).name: i for i in wt.collect(repo).items}
    assert "b" in kalan and not kalan["b"].locked


def test_duran_klasor_ana_klasor_ve_bilinmeyen_kimlik(repo):
    a = add(repo, "a")
    (a / ".git").unlink()  # git bunu "prunable" sayar ama klasörde kullanıcının dosyaları duruyor
    (a / "not.txt").write_text("benim", "utf-8")
    k = ids(repo)
    out = prune(make(repo), k["a"], k["alfa çö"], "yok")
    assert out.removed == 0 and reasons(out) == ["present"]
    assert (a / "not.txt").read_text("utf-8") == "benim" and "a" in ids(repo)


def test_duran_klasor_baska_kayit_temizlenirken_de_korunur(repo):
    a = add(repo, "a")
    (a / ".git").unlink()
    shutil.rmtree(add(repo, "b"))
    out = prune(make(repo), ids(repo)["b"])
    assert out.removed == 1 and "a" in ids(repo) and not wt.collect(repo).items[1].locked


def test_dalsiz_commit_korunur_dala_baglaninca_temizlenir(repo):
    d = add(repo, "d", "--detach")
    commit(d, "yetim.txt", "yetim iş")
    sha = git(d, "rev-parse", "HEAD").stdout.strip()
    shutil.rmtree(d)
    k = ids(repo)["d"]
    assert reasons(prune(make(repo), k)) == ["unreachable"] and "d" in ids(repo)
    git(repo, "branch", "kurtar", sha)
    assert prune(make(repo), k).removed == 1


def test_hazirlanmis_degisiklik_ve_alt_modul_korunur(repo):
    a, b = add(repo, "a"), add(repo, "b")
    (a / "yeni.txt").write_text("commit'lenmedi", "utf-8")
    git(a, "add", "yeni.txt")
    (wp._admin_dirs(str(repo))[wt.norm(b)] / "modules" / "alt").mkdir(parents=True)
    k = ids(repo)
    shutil.rmtree(a)
    shutil.rmtree(b)
    assert sorted(reasons(prune(make(repo), k["a"], k["b"]))) == ["staged", "submodule"]
    assert {"a", "b"} <= set(ids(repo))


def test_kilitli_ve_terminalli_kayit_korunur(repo):
    a, b, c = add(repo, "a"), add(repo, "b"), add(repo, "c")
    git(repo, "worktree", "lock", "--reason", "taşınabilir disk", str(a))
    k = ids(repo)
    for x in (a, b, c):
        shutil.rmtree(x)
    acik = SimpleNamespace(worktree_id=None, cwd=b / "alt", session=SimpleNamespace(exited=False))
    kimlikle = SimpleNamespace(worktree_id=k["c"], cwd=repo, session=SimpleNamespace(exited=False))
    out = prune(make(repo, acik, kimlikle), k["a"], k["b"], k["c"])
    assert out.removed == 0 and sorted(reasons(out)) == ["locked", "terminal", "terminal"]
    acik.session.exited = kimlikle.session.exited = True
    assert prune(make(repo, acik, kimlikle), k["b"], k["c"]).removed == 2
    assert wt.collect(repo).items[1].lock_reason == "taşınabilir disk"


def test_surucu_ya_da_ust_baglanti_yoksa_silindi_sayilmaz(tmp_path, monkeypatch):
    assert wp.surely_gone(str(tmp_path / "yok" / "alt")) is True
    assert wp.surely_gone(str(tmp_path)) is False
    bos = next(f"{c}:\\x" for c in "QRSTUVWXYZ" if not Path(f"{c}:\\").exists())
    assert wp.surely_gone(bos) is False
    assert wp.surely_gone(r"\\yok-sunucu-abc\paylasim\x") is False
    hedef, bag = tmp_path / "hedef", tmp_path / "bag"
    hedef.mkdir()
    subprocess.run(["cmd", "/c", "mklink", "/J", str(bag), str(hedef)], check=True, capture_output=True)
    hedef.rmdir()
    assert wp.surely_gone(str(bag / "wt")) is False
    monkeypatch.setattr(wp, "_fixed_drive", lambda _p: False)  # çıkarılabilir sürücü
    assert wp.surely_gone(str(tmp_path / "yok")) is False


def test_taninmayan_bozuk_kayit_varsa_hicbir_sey_yapilmaz(repo):
    shutil.rmtree(add(repo, "a"))
    bozuk = repo / ".git" / "worktrees" / "bozuk"
    bozuk.mkdir()
    (bozuk / "HEAD").write_text("ref: refs/heads/x\n", "utf-8")
    with pytest.raises(ControlError) as e:
        prune(make(repo), ids(repo)["a"])
    assert e.value.code == "busy" and bozuk.is_dir() and "a" in ids(repo)


def test_prune_hatasinda_gecici_kilit_geri_alinir(repo, monkeypatch):
    for n in ("a", "b"):
        shutil.rmtree(add(repo, n))
    asil = wp.git_write

    def bozuk(root, *args, timeout):
        if args[:2] == ("worktree", "prune"):
            raise wp.GitError("kasıtlı")
        return asil(root, *args, timeout=timeout)

    monkeypatch.setattr(wp, "git_write", bozuk)
    with pytest.raises(ControlError):
        prune(make(repo), ids(repo)["a"])
    assert [i.locked for i in wt.collect(repo).items] == [False] * 3


def test_goreli_yollu_kayit(repo):
    git(repo, "config", "worktree.useRelativePaths", "true")
    shutil.rmtree(add(repo, "a"))
    assert prune(make(repo), ids(repo)["a"]).removed == 1


def test_okuma_tokenina_kapali():
    assert "worktree.prune" in p.COMMANDS and "worktree.prune" not in auth.READ_COMMANDS
