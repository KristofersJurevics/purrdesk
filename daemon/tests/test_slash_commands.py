"""Sohbet kutusunda kullanıcının kendi "/" komutları: ad, açıklama ve ipucu; gövde dönmez, bozuk dosya listeyi düşürmez."""

import asyncio
from pathlib import Path
from types import SimpleNamespace

import pytest

from masa_daemon import auth
from masa_daemon import protocol as p
from masa_daemon import slash_commands as sc
from masa_daemon.ws_control import ControlError


def yaz(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, "utf-8")


def al(provider: str, cwd: Path, home: Path, account=None) -> dict[str, p.SlashItem]:
    return {i.cmd: i for i in sc.collect(provider, cwd, account, home)}


def test_claude_klasor_ve_hesap(tmp_path):
    cwd, home = tmp_path / "proje", tmp_path / "ev"
    yaz(cwd / ".claude/commands/yayin.md", '---\ndescription: "Sürümü hazırla"\nargument-hint: [sürüm]\n---\ngizli gövde\n')
    yaz(cwd / ".claude/commands/düz.md", "\n# Testleri çalıştır\nikinci satır\n")
    yaz(cwd / ".claude/commands/alt/ic.md", "alt klasör")
    yaz(cwd / ".claude/commands/kötü ad.md", "x")
    yaz(cwd / ".claude/commands/not.txt", "x")
    yaz(home / ".claude/commands/yayin.md", "---\ndescription: hesaptaki\n---\n")
    yaz(home / ".claude/skills/inceleme/SKILL.md", "---\nname: inceleme\ndescription: >-\n  Kodu incele\n  ve özetle\n---\n")
    yaz(home / ".claude/skills/arka/SKILL.md", "---\nuser-invocable: false\ndescription: x\n---\n")
    (home / ".claude/skills/bos").mkdir()
    out = al("claude", cwd, home)
    assert set(out) == {"/yayin", "/düz", "/inceleme"}
    assert out["/yayin"].model_dump() == {"cmd": "/yayin", "scope": "project", "description": "Sürümü hazırla", "args": "[sürüm]"}
    assert out["/düz"].description == "Testleri çalıştır"
    assert (out["/inceleme"].scope, out["/inceleme"].description) == ("user", "Kodu incele ve özetle")


def test_hesabin_kendi_klasoru_ve_codex(tmp_path):
    home, ikinci = tmp_path / "ev", tmp_path / "ikinci"
    yaz(home / ".claude/commands/bir.md", "bir")
    yaz(ikinci / "commands/iki.md", "iki")
    acc = SimpleNamespace(id="a", env={"CLAUDE_CONFIG_DIR": str(ikinci)})
    assert set(al("claude", tmp_path, home, acc)) == {"/iki"}
    yaz(home / ".codex/prompts/plan.md", "---\ndescription: Plan yap\n---\n")
    assert al("codex", tmp_path, home)["/prompts:plan"].description == "Plan yap"
    assert al("opencode", tmp_path, home) == {} and al("pwsh", tmp_path, home) == {}


def test_bozuk_ve_buyuk_dosya(tmp_path):
    d = tmp_path / ".claude/commands"
    yaz(d / "a.md", "---\ndescription: kapanmamış\n" + "x" * 20_000)
    (d / "b.md").write_bytes(b"\xff\xfe\x00\x01\x1b[31m kirmizi")
    (d / "c.md").mkdir()
    out = al("claude", tmp_path, tmp_path / "ev")
    assert set(out) == {"/a", "/b"}
    assert len(out["/a"].description) <= sc.MAX_TEXT and out["/b"].description.isprintable()


def test_komut_terminal_kaydindan_okur_ve_token_a_kapali(tmp_path):
    yaz(tmp_path / ".claude/commands/bir.md", "bir")
    kayit = {}
    term = SimpleNamespace(profile="claude-surdur", cwd=tmp_path, account_id=None)
    st = SimpleNamespace(terminals=SimpleNamespace(terminals={"t1": term}, home=tmp_path / "ev"), config=SimpleNamespace(accounts=()),
                         hub=SimpleNamespace(register=lambda ad, f: kayit.update({ad: f})))
    sc.setup_slash_commands(SimpleNamespace(state=st))
    r = asyncio.run(kayit["terminal.commands"](p.TerminalFocusParams(id="t1")))
    assert [i.cmd for i in r.items] == ["/bir"]
    with pytest.raises(ControlError):
        asyncio.run(kayit["terminal.commands"](p.TerminalFocusParams(id="yok")))
    assert "terminal.commands" not in auth.READ_COMMANDS
