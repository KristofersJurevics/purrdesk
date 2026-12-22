"""Worktree'deki oturum ana projeye sayılır, kendi klasöründe sürdürülür; gizli projenin worktree'si de gizlidir."""

import os
import shutil
from types import SimpleNamespace

import pytest
from test_gecmis_saglayicilar import CXID, _codex_body, _codex_file, _index, _store, db  # noqa: F401
from test_worktree_merge import commit, git

from masa_daemon.git.status import list_worktrees
from masa_daemon.git.worktree_create import _tag, slug
from masa_daemon.history.ingest import Root
from masa_daemon.history.service import _session_worktree
from masa_daemon.project_dirs import project_matcher, worktree_main

pytestmark = pytest.mark.skipif(shutil.which("git") is None, reason="git yok")


@pytest.fixture
def kod(tmp_path) -> SimpleNamespace:
    kok = tmp_path / "code"
    ana = kok / "alfa"
    ana.mkdir(parents=True)
    git(ana, "init", "-q", "-b", "master")
    for k, v in (("user.name", "t"), ("user.email", "t@t"), ("commit.gpgsign", "false")):
        git(ana, "config", k, v)
    (ana / "ui").mkdir()
    commit(ana, "ui/a.txt")
    dal = kok / ".worktrees" / "alfa" / "is-bir"
    git(ana, "worktree", "add", "-q", "-b", "is/bir", str(dal))
    baska = tmp_path / "disarida"
    git(ana, "worktree", "add", "-q", "-b", "iki", str(baska))
    return SimpleNamespace(kok=kok, ana=ana, dal=dal, baska=baska)


def test_worktree_ana_projeye_eslenir(kod, tmp_path):
    match = project_matcher(lambda: {"alfa": kod.ana, "ui": kod.ana / "ui", "öteki": kod.kok / "oteki"})
    assert match(str(kod.ana)) == "alfa" and match(str(kod.dal)) == "alfa" and match(str(kod.baska)) == "alfa"
    assert match(str(kod.dal / "ui" / "yok" / "derin")) == "ui"  # ana klasördeki karşılığı ui projesinde
    assert match(str(tmp_path)) is None and match(str(kod.kok / "alfa2")) is None
    assert worktree_main(str(kod.ana / "ui")) is None and worktree_main("goreli/yol") is None
    # klasör silinmiş: uygulamanın kendi düzeninden
    shutil.rmtree(kod.dal)
    assert match(str(kod.dal)) == "alfa"
    assert match(str(kod.kok / ".worktrees" / f"{slug('öteki')}-{_tag('öteki')}" / "dal" / "x")) == "öteki"
    assert match(str(tmp_path / "baska" / ".worktrees" / "alfa" / "dal")) is None  # başka kod kökü


def test_proje_klasoru_baska_yazilisla_gelse_de_eslenir(kod, tmp_path):
    """Kart junction ya da kısa adla (RUNNER~1), oturum gerçek yolla gelir: sürdürülen oturum vault klasöründe açılıyordu."""
    kisa = tmp_path / "kisa"
    if os.name == "nt":
        import _winapi

        _winapi.CreateJunction(str(kod.kok), str(kisa))
    else:
        kisa.symlink_to(kod.kok, target_is_directory=True)
    match = project_matcher(lambda: {"alfa": kisa / "alfa"})
    assert match(str(kod.ana / "ui")) == "alfa" and match(str(kod.dal)) == "alfa" and match(str(kod.baska)) == "alfa"
    assert match(str(kisa / "alfa")) == "alfa" and match(str(kod.kok)) is None
    assert project_matcher(lambda: {"alfa": kod.ana})(str(kisa / "alfa" / "ui")) == "alfa"
    shutil.rmtree(kod.dal)  # worktree silindi: geçmişteki oturumu projesiz kalmaz
    assert match(str(kod.dal)) == "alfa" and match(str(kisa / ".worktrees" / "alfa" / "is-bir")) == "alfa"


def test_alt_modul_ve_bozuk_git_dosyasi(tmp_path):
    for i, text in enumerate(("gitdir: ../.git/modules/x\n", "gitdir: \n", "bozuk", "")):
        d = tmp_path / str(i)
        d.mkdir()
        (d / ".git").write_text(text, "utf-8")
        assert worktree_main(str(d)) is None
    (tmp_path / "9").mkdir()
    (tmp_path / "9" / ".git").write_bytes(b"\xff\xfe\x00")
    assert worktree_main(str(tmp_path / "9")) is None


def test_eski_projesiz_oturum_sonraki_taramada_baglanir(db, tmp_path, kod):  # noqa: F811
    root = tmp_path / "ev" / ".codex"
    _codex_file(root, body=_codex_body(cwd=str(kod.dal)))
    _index(db, [Root(root, None, "codex")], project_of=lambda _c: None)
    store = _store(db)
    assert store.row(CXID)[3] is None
    _index(db, [Root(root, None, "codex")], project_of=project_matcher(lambda: {"alfa": kod.ana}))
    assert store.row(CXID)[3] == "alfa"
    store.close()


def test_gizli_projenin_worktreesi_gizli(db, tmp_path, kod):  # noqa: F811
    from masa_daemon.history.service import HistoryStore

    root = tmp_path / "ev" / ".codex"
    _codex_file(root, body=_codex_body(cwd=str(kod.dal)))
    _index(db, [Root(root, None, "codex")], project_of=lambda _c: None)
    acik, gizli = HistoryStore(db.path), HistoryStore(db.path, hidden_folders=lambda: [kod.ana], hidden_projects=lambda: ["alfa"])
    assert acik.row(CXID) is not None and gizli.row(CXID) is None
    shutil.rmtree(kod.dal)
    gizli2 = HistoryStore(db.path, hidden_folders=lambda: [], hidden_projects=lambda: ["alfa"])
    assert gizli2.row(CXID) is None
    benzer = HistoryStore(db.path, hidden_folders=lambda: [], hidden_projects=lambda: ["Alfa!", "alfa-2"])
    assert benzer.row(CXID) is not None
    for s in (acik, gizli, gizli2, benzer):
        s.close()


def test_surdurme_worktree_klasorunu_bulur(kod):
    terms = SimpleNamespace(list_worktrees=list_worktrees)
    ids = {os.path.realpath(w.path): w.id for w in list_worktrees(kod.ana)}
    bul = lambda cwd, root=kod.ana: _session_worktree(terms, root, cwd)  # noqa: E731
    assert bul(str(kod.dal / "ui")) == ids[os.path.realpath(kod.dal)]
    assert bul(str(kod.ana / "ui")) is None and bul(None) is None and bul(str(kod.dal), None) is None
    git(kod.ana, "worktree", "add", "-q", "-b", "ic", str(kod.ana / ".claude" / "worktrees" / "ic"))
    assert bul(str(kod.ana / ".claude" / "worktrees" / "ic")) not in (None, *ids.values())
    shutil.rmtree(kod.dal)
    assert bul(str(kod.dal)) is None


def test_dis_ajan_worktreede_projesini_bulur(kod, tmp_path):
    from test_p28 import _reg

    reg = _reg([1_000])
    reg.project_roots = lambda: {"alfa": kod.ana}
    reg.apply_polled("codex", "a", "running", cwd=str(kod.dal))
    reg.apply_polled("codex", "b", "running", cwd=str(tmp_path))
    assert {a.session_id: a.project_id for a in reg.list()} == {"a": "alfa", "b": None}
