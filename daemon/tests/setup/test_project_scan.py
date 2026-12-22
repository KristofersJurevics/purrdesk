"""U3 Commit 3 testleri: git depo tarama, göreli yollu kart üretimi ve Poller göreli/mutlak okuma."""

from __future__ import annotations

import os
import subprocess
from pathlib import Path

import pytest

from masa_daemon.setup import project_scan as ps
from masa_daemon.setup import vault_init as vi
from masa_daemon.vault.cards import parse_card, read_note, resolve_card_folder
from masa_daemon.vault.poller import Poller


class _Hub:
    def publish(self, _event: str, _data: object) -> None:
        pass


def test_scan_git_projects_depth_and_filter(mock_code_dir: Path) -> None:
    found = ps.scan_git_projects(mock_code_dir)
    by_rel = {item.rel_code_path: item for item in found}
    assert set(by_rel) == {"repo-a", "repo-b", "alt/repo-c"}
    assert by_rel["repo-a"].default_branch == "master"
    assert by_rel["repo-b"].default_branch == "main"
    assert by_rel["alt/repo-c"].default_branch == "dev"
    assert all(item.has_git and not item.already_in_vault and item.selected for item in found)


def test_already_vaulted_flag_matches_relative_and_absolute(mock_code_dir: Path, empty_vault: Path) -> None:
    vi.init_skeleton(empty_vault, user_name="Deniz", today="2026-11-26")
    # repo-a göreli yolla, repo-b mutlak yolla vault'ta kayıtlı olsun
    (empty_vault / "projeler" / "RepoA").mkdir(parents=True)
    (empty_vault / "projeler" / "RepoA" / "RepoA.md").write_text(
        "---\ntype: proje\nid: farkli-id-a\ndurum: aktif\nklasör: repo-a\nsensitivity: E0\n---\n# RepoA\n",
        encoding="utf-8",
    )
    (empty_vault / "projeler" / "RepoB").mkdir(parents=True)
    (empty_vault / "projeler" / "RepoB" / "RepoB.md").write_text(
        f"---\ntype: proje\nid: farkli-id-b\ndurum: aktif\nklasör: {(mock_code_dir / 'repo-b').as_posix()}\nsensitivity: E0\n---\n# RepoB\n",
        encoding="utf-8",
    )

    found = {item.rel_code_path: item for item in ps.scan_git_projects(mock_code_dir, empty_vault)}
    assert found["repo-a"].already_in_vault is True and found["repo-a"].selected is False
    assert found["repo-b"].already_in_vault is True and found["repo-b"].selected is False
    assert found["alt/repo-c"].already_in_vault is False and found["alt/repo-c"].selected is True


def test_create_project_cards_writes_relative_path_and_five_files(mock_code_dir: Path, empty_vault: Path) -> None:
    """Kabul ölçütü (4): kod klasöründen proje kartı önerisi `klasör:` alanına göreli yol yazar."""
    vi.init_skeleton(empty_vault, user_name="Deniz", today="2026-11-26")
    suggestions = ps.scan_git_projects(mock_code_dir, empty_vault)
    # repo-b'yi seçili olmaktan çıkaralım
    for item in suggestions:
        if item.rel_code_path == "repo-b":
            item.selected = False

    created = ps.create_project_cards(empty_vault, suggestions, today="2026-11-26")
    assert len(created) == 10  # 2 seçili proje * 5 standart dosya
    assert not (empty_vault / "projeler" / "repo-b").exists()

    for name, expected_rel in (("repo-a", "repo-a"), ("repo-c", "alt/repo-c")):
        pdir = empty_vault / "projeler" / name
        assert (pdir / f"{name}.md").is_file()
        assert (pdir / f"{name} - devir.md").is_file()
        assert (pdir / f"{name} - bağlam.md").is_file()
        assert (pdir / f"{name} - kararlar.md").is_file()
        assert (pdir / f"{name} - oturumlar.md").is_file()
        card = parse_card(pdir / f"{name}.md", read_note(pdir / f"{name}.md"))
        assert card is not None
        assert card.folder == expected_rel
        assert not Path(card.folder).is_absolute()

    # İkinci kez çağrılınca var olan dosyaların üzerine YAZILMAZ
    card_a = empty_vault / "projeler" / "repo-a" / "repo-a.md"
    custom = card_a.read_text(encoding="utf-8") + "\n<!-- ozel not -->\n"
    card_a.write_text(custom, encoding="utf-8")
    created_again = ps.create_project_cards(empty_vault, suggestions, today="2026-11-26")
    assert created_again == []
    assert card_a.read_text(encoding="utf-8") == custom


def test_create_project_cards_english_follows_lang(mock_code_dir: Path, empty_vault: Path) -> None:
    vi.init_skeleton(empty_vault, user_name="Deniz", lang="en", today="2026-11-27")
    suggestions = [s for s in ps.scan_git_projects(mock_code_dir, empty_vault) if s.rel_code_path == "repo-b"]
    created = ps.create_project_cards(empty_vault, suggestions, today="2026-11-27", lang="en")
    assert len(created) == 5
    pdir = empty_vault / "projeler" / "repo-b"
    card = (pdir / "repo-b.md").read_text(encoding="utf-8")
    assert "faz: Starting" in card and "Code folder: `repo-b` (branch: `main`)" in card
    devir = (pdir / "repo-b - devir.md").read_text(encoding="utf-8")
    assert "Active Goal" in devir and "Last Step" in devir and "Aktif Hedef" not in devir
    baglam = (pdir / "repo-b - bağlam.md").read_text(encoding="utf-8")
    assert "## What?" in baglam and "## State" in baglam and "Ne?" not in baglam
    assert "Project card created." in (pdir / "repo-b - oturumlar.md").read_text(encoding="utf-8")


def test_poller_reads_relative_and_absolute_folder(mock_code_dir: Path, empty_vault: Path) -> None:
    """§7 Karar 2: yeni kartlar göreli yol yazar, okuyucu (Poller) hem göreli hem mutlak yolu kabul eder."""
    vi.init_skeleton(empty_vault, user_name="Deniz", today="2026-11-26")
    # Göreli yol kartı
    suggestions = [s for s in ps.scan_git_projects(mock_code_dir, empty_vault) if s.rel_code_path == "alt/repo-c"]
    ps.create_project_cards(empty_vault, suggestions, today="2026-11-26")

    # Mutlak yol kartı
    abs_target = (mock_code_dir / "repo-b").resolve()
    (empty_vault / "projeler" / "MutlakProje").mkdir(parents=True)
    (empty_vault / "projeler" / "MutlakProje" / "MutlakProje.md").write_text(
        f"---\ntype: proje\nid: mutlak-proje\ndurum: aktif\nklasör: {abs_target.as_posix()}\nsensitivity: E0\n---\n# MutlakProje\n",
        encoding="utf-8",
    )

    # Kaçış deneyen (..) kart reddedilir
    assert resolve_card_folder("../kacis", mock_code_dir) is None
    assert resolve_card_folder("ozel/gizli", mock_code_dir) is None
    # Mutlak UNC / uzun yol öneki eskisi gibi çözülür (gizli kart klasörü gizleme listesinde kaybolmasın)
    assert resolve_card_folder(r"\\sunucu\pay\p", mock_code_dir) == Path(r"\\sunucu\pay\p")
    assert resolve_card_folder(r"\\sunucu\pay\p", None) == Path(r"\\sunucu\pay\p")
    assert resolve_card_folder(r"\\?\D:\kod\x", mock_code_dir) == Path(r"\\?\D:\kod\x")

    poller = Poller(empty_vault, _Hub(), code_root=mock_code_dir)  # type: ignore[arg-type]
    folders = poller.folders()
    assert folders["repo-c"] == (mock_code_dir / "alt" / "repo-c").resolve()
    assert folders["mutlak-proje"] == abs_target


def test_scan_turkish_spaced_and_junction_skipped(tmp_path: Path) -> None:
    code = tmp_path / "İsmail Şahin Kodları"
    repo = code / "Güneş Takip"
    (repo / ".git").mkdir(parents=True)
    (repo / ".git" / "HEAD").write_text("ref: refs/heads/main\n", encoding="utf-8")

    if os.name == "nt":
        outside = tmp_path / "dis_depo"
        (outside / ".git").mkdir(parents=True)
        link = code / "bagli_depo"
        subprocess.run(
            ["cmd", "/c", "mklink", "/J", str(link), str(outside)],
            check=True,
            capture_output=True,
            creationflags=0x08000000,
        )

    found = ps.scan_git_projects(code)
    assert len(found) == 1
    assert found[0].name == "Güneş Takip"
    assert found[0].id == "gunes-takip"
    assert found[0].rel_code_path == "Güneş Takip"


def test_ayni_adli_iki_depo_iki_ayri_kart_alir(tmp_path):
    from masa_daemon.setup import project_scan, vault_init

    code = tmp_path / "code"
    for rel in ("is/api", "kisisel/api"):
        (code / rel / ".git").mkdir(parents=True)
        (code / rel / ".git" / "HEAD").write_text("ref: refs/heads/main\n", encoding="utf-8")
    v = tmp_path / "vault"
    vault_init.init_skeleton(v, "A", "tr")
    oneriler = project_scan.scan_git_projects(code, v)
    assert sorted(o.rel_code_path for o in oneriler if o.selected) == ["is/api", "kisisel/api"]
    project_scan.create_project_cards(v, oneriler)
    klasorler = {}
    for kart in (v / "projeler").glob("*/*.md"):
        if kart.stem == kart.parent.name:
            metin = kart.read_text(encoding="utf-8")
            for satir in metin.splitlines():
                if satir.startswith("klasör:"):
                    klasorler[kart.parent.name] = satir.split(":", 1)[1].strip().strip('"')
    assert sorted(v for k, v in klasorler.items() if "api" in k) == ["is/api", "kisisel/api"]
    # ikinci çalıştırma yeni kart üretmez, var olanlara dokunmaz
    assert project_scan.create_project_cards(v, oneriler) == []
