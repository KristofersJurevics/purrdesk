"""MCP köprüsü (0.5.0): Masa MCP sunucusunu ajan ayar dosyalarına güvenli bağlama/ayırma.

Gerçek kullanıcı ayarlarına dokunulmaz: tüm testler geçici home/dizin kullanır. Canlı CLI uyum testleri
opencode/agy kuruluysa geçici XDG/USERPROFILE ile çalışır; kurulu değilse yalnız fixture doğrulanır.
"""

from __future__ import annotations

import json
import os
import re
import shutil
import stat
import subprocess
import sys
import tomllib
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import pytest
from pydantic import ValidationError

from masa_daemon import auth, protocol as p
from masa_daemon.araclar import mcp_baglama as mb
from masa_daemon.araclar import mcp_servis as ms
from masa_daemon.ws_control import ControlError

PY = r"C:\Py\python.exe"
SCRIPT = r"C:\Masa\tools\masa_mcp.py"


def _hedef(home: Path, hedef_id: str, accounts: tuple[Any, ...] = (), profiles: Any = None) -> mb.Hedef:
    for h in mb.hedefler(home=home, accounts=accounts, profiles=profiles):
        if h.id == hedef_id:
            return h
    raise AssertionError(f"hedef yok: {hedef_id}")


def _oku_json(yol: Path) -> dict[str, Any]:
    return json.loads(yol.read_text(encoding="utf-8"))


def _yedekler(yol: Path) -> list[Path]:
    return sorted(yol.parent.glob(f"{yol.name}.masa.*.bak"))


# --- Claude ---

def test_claude_ana_merge_yedek_atomik_ve_tekrar_bagla(tmp_path):
    home = tmp_path / "home"
    home.mkdir()
    yol = home / ".claude.json"
    eski = {"theme": "dark", "mcpServers": {"baska": {"type": "stdio", "command": "x", "args": ["--a"]}},
            "projects": {"C:\\p": {"mcpServers": {"masa": {"command": "x", "args": ["y"]}}}}}
    eski_bytes = json.dumps(eski, ensure_ascii=False, indent=2).encode()
    yol.write_bytes(eski_bytes)
    h = _hedef(home, "claude:ana")
    assert h.bicim == "claude_json" and h.yol == yol and not h.deneysel
    assert mb.durum(h, PY, SCRIPT)[0] == "bagli_degil"

    deg = mb.hesapla(h, "bagla", PY, SCRIPT)
    assert deg.degisim == "ekle" and deg.yeni_metin
    mb.uygula(deg, now=1_765_000_000)
    veri = _oku_json(yol)
    assert veri["mcpServers"]["masa"] == {"type": "stdio", "command": PY, "args": [SCRIPT]}
    assert veri["mcpServers"]["baska"] == eski["mcpServers"]["baska"]
    assert veri["projects"] == eski["projects"] and veri["theme"] == "dark"  # diğer bölümlere dokunulmadı
    assert set(veri["mcpServers"]["masa"]) == {"type", "command", "args"}  # token/secret alanı yok
    assert "read_token" not in yol.read_text(encoding="utf-8")
    yedek = _yedekler(yol)
    assert len(yedek) == 1 and yedek[0].read_bytes() == eski_bytes  # zaman damgalı yedek asıl baytları korur
    assert not list(yol.parent.glob("*.masa-tmp"))  # atomik yazım geçici dosya bırakmaz
    assert mb.durum(h, PY, SCRIPT) == ("bagli", "")

    # zaten bağlı: plan no-op, ikinci yedek oluşmaz
    deg2 = mb.hesapla(h, "bagla", PY, SCRIPT)
    assert deg2.degisim == "yok" and deg2.yeni_metin is None
    mb.uygula(deg2, now=1_765_000_001)
    assert len(_yedekler(yol)) == 1 and _oku_json(yol) == veri


def test_claude_hesap_bicimi_ve_yedekler_ezilmez(tmp_path):
    home = tmp_path / "home"
    acc_dir = home / ".claude-hesap2"
    acc_dir.mkdir(parents=True)
    yol = acc_dir / ".claude.json"
    yol.write_text(json.dumps({"mcpServers": {"fastsh": {"command": "f", "args": []},
                                               "masa": {"command": "eski", "args": ["eski.py"]}}}),
                    encoding="utf-8")
    acc = SimpleNamespace(id="hesap2", label="Hesap 2", tool="claude", env={"CLAUDE_CONFIG_DIR": str(acc_dir)})
    h = _hedef(home, "claude:hesap2", accounts=(acc,))
    assert h.yol == yol and h.etiket == "Claude Code · Hesap 2"
    assert mb.durum(h, PY, SCRIPT)[0] == "bayat"
    d1 = mb.hesapla(h, "bagla", PY, SCRIPT)
    assert d1.degisim == "guncelle"
    mb.uygula(d1, now=1_765_000_000)
    veri = _oku_json(yol)
    assert veri["mcpServers"]["masa"] == {"type": "stdio", "command": PY, "args": [SCRIPT]}
    assert veri["mcpServers"]["fastsh"] == {"command": "f", "args": []}
    # aynı saniyede ikinci yazım -1 ekiyle yeni yedek alır, önceki yedeği ezmez
    yeniden = mb.hesapla(h, "ayir", PY, SCRIPT)
    mb.uygula(yeniden, now=1_765_000_000)
    assert len(_yedekler(yol)) == 2
    assert "mcpServers" in _oku_json(yol) and "masa" not in _oku_json(yol)["mcpServers"]
    assert _oku_json(yol)["mcpServers"]["fastsh"] == {"command": "f", "args": []}


def test_bayat_script_yolu_guncellenir_ve_remove_yalniz_masa(tmp_path):
    home = tmp_path / "home"
    home.mkdir()
    yol = home / ".claude.json"
    yol.write_text(json.dumps({"mcpServers": {
        "masa": {"type": "stdio", "command": "C:\\eski\\python.exe", "args": ["C:\\eski\\tools\\masa_mcp.py"]},
        "diger": {"type": "stdio", "command": "d", "args": []}}}), encoding="utf-8")
    h = _hedef(home, "claude:ana")
    durum, neden = mb.durum(h, PY, SCRIPT)
    assert durum == "bayat" and "uyuşmuyor" in neden and "eski" in neden
    deg = mb.hesapla(h, "bagla", PY, SCRIPT)
    assert deg.degisim == "guncelle" and "güncelle" in deg.ozet and "masa_mcp.py" in deg.ozet
    mb.uygula(deg, now=1_765_000_000)
    veri = _oku_json(yol)
    assert veri["mcpServers"]["masa"]["args"] == [SCRIPT]
    assert "C:\\eski" not in yol.read_text(encoding="utf-8")
    assert mb.durum(h, PY, SCRIPT)[0] == "bagli"

    sil = mb.hesapla(h, "ayir", PY, SCRIPT)
    assert sil.degisim == "sil"
    mb.uygula(sil, now=1_765_000_001)
    veri2 = _oku_json(yol)
    assert "masa" not in veri2["mcpServers"]
    assert veri2["mcpServers"]["diger"] == {"type": "stdio", "command": "d", "args": []}
    # ikinci ayır no-op
    tekrar = mb.hesapla(h, "ayir", PY, SCRIPT)
    assert tekrar.degisim == "yok" and tekrar.yeni_metin is None


# --- Bozuk / BOM / güvensiz yollar ---

@pytest.mark.parametrize("icerik,parca", [
    (b"{bozuk", "bozuk JSON"),
    (b"\xef\xbb\xbf{\"mcpServers\": {}}", "BOM"),
    (b"[]", "kökü"),
    (b"\xff\xfe\x00", "UTF-8"),
    (b"{\"mcpServers\": []}", "nesne değil"),
    (b"{\"mcpServers\": {\"masa\": \"metin\"}}", "nesne değil"),
])
def test_bozuk_ve_bomlu_dosyaya_dokunulmaz(tmp_path, icerik, parca):
    home = tmp_path / "home"
    home.mkdir()
    yol = home / ".claude.json"
    yol.write_bytes(icerik)
    h = _hedef(home, "claude:ana")
    durum, neden = mb.durum(h, PY, SCRIPT)
    assert durum == "bozuk" and parca in neden
    for action in ("bagla", "ayir"):
        with pytest.raises(mb.McpBaglamaHatasi) as exc:
            mb.hesapla(h, action, PY, SCRIPT)
        assert exc.value.kod == "bad_request"
    assert yol.read_bytes() == icerik  # bayt bayt dokunulmadı
    assert not _yedekler(yol)


def test_unc_extended_ve_ust_dizin_reddedilir():
    for raw in (r"\\sunucu\pay\.claude.json", "//sunucu/pay/.claude.json", r"\\?\C:\x\.claude.json",
                r"\\.\C:\x\.claude.json"):
        with pytest.raises(mb.McpBaglamaHatasi) as exc:
            mb.guvenli_yol(raw)
        assert exc.value.kod == "forbidden_path"
    for raw in ("goreli\\yol.json", r"C:\a\..\b\.claude.json", "C:\\a\x00b"):
        with pytest.raises(mb.McpBaglamaHatasi):
            mb.guvenli_yol(raw)
    h = mb.Hedef("x:ana", "claude", "x", "ana", Path(r"\\sunucu\pay\.claude.json"), "claude_json")
    assert mb.durum(h, PY, SCRIPT)[0] == "bozuk"
    with pytest.raises(mb.McpBaglamaHatasi) as exc:
        mb.hesapla(h, "bagla", PY, SCRIPT)
    assert exc.value.kod == "forbidden_path"


def test_junction_ve_symlink_hedefi_reddedilir(tmp_path):
    home = tmp_path / "home"
    home.mkdir()
    gercek = tmp_path / "hedef"
    gercek.mkdir()
    (gercek / "config").mkdir()
    if sys.platform == "win32":
        import _winapi  # noqa: PLC0415 - yalnız Windows'ta

        _winapi.CreateJunction(str(gercek), str(home / ".gemini"))
    else:
        os.symlink(gercek, home / ".gemini", target_is_directory=True)
    h = _hedef(home, "agy:ana")
    durum, neden = mb.durum(h, PY, SCRIPT)
    assert durum == "bozuk" and ("junction" in neden or "symlink" in neden)
    with pytest.raises(mb.McpBaglamaHatasi) as exc:
        mb.hesapla(h, "bagla", PY, SCRIPT)
    assert exc.value.kod == "forbidden_path"
    assert not any(gercek.rglob("mcp_config.json"))

    # dosya symlink'i
    yol = home / ".claude.json"
    hedef_dosya = tmp_path / "baska.json"
    hedef_dosya.write_text("{\"mcpServers\": {}}", encoding="utf-8")
    try:
        os.symlink(hedef_dosya, yol)
    except OSError:
        return  # simge bağlantı izni yoksa (Windows geliştirici kipi kapalı) atlanır; junction yukarıda test edildi
    h2 = _hedef(home, "claude:ana")
    with pytest.raises(mb.McpBaglamaHatasi) as exc2:
        mb.hesapla(h2, "bagla", PY, SCRIPT)
    assert exc2.value.kod == "forbidden_path"
    assert hedef_dosya.read_text(encoding="utf-8") == "{\"mcpServers\": {}}"


# --- agy / OpenCode / Codex biçimleri ---

def test_agy_bicimi_hesap_env_ve_fixture(tmp_path):
    home = tmp_path / "home"
    home.mkdir()
    acc_home = tmp_path / ".agy-hesap2"
    (acc_home / ".gemini" / "config").mkdir(parents=True)
    yol = acc_home / ".gemini" / "config" / "mcp_config.json"
    # `agy mcp add` canlı çıktısıyla aynı biçim: mcpServers.<ad> {args, command, disabled}
    yol.write_text(json.dumps({"mcpServers": {"baska": {"command": "b", "args": [], "disabled": False}}}),
                   encoding="utf-8")
    acc = SimpleNamespace(id="hesap2", label="Hesap 2", tool="agy", env={"USERPROFILE": str(acc_home)})
    h = _hedef(home, "agy:hesap2", accounts=(acc,))
    assert h.yol == yol and h.bicim == "agy_json"
    assert mb.durum(h, PY, SCRIPT)[0] == "bagli_degil"
    mb.uygula(mb.hesapla(h, "bagla", PY, SCRIPT), now=1_765_000_000)
    veri = _oku_json(yol)
    assert veri["mcpServers"]["masa"] == {"command": PY, "args": [SCRIPT], "disabled": False}
    assert veri["mcpServers"]["baska"] == {"command": "b", "args": [], "disabled": False}
    assert mb.durum(h, PY, SCRIPT)[0] == "bagli"
    # bozuk JSON dokunulmaz
    yol.write_text("{bozuk", encoding="utf-8")
    assert mb.durum(h, PY, SCRIPT)[0] == "bozuk"


def test_opencode_bicimi_xdg_hesap_ve_remove(tmp_path):
    home = tmp_path / "home"
    home.mkdir()
    xdg = tmp_path / ".opencode-oc2" / "config"
    oc_dir = xdg / "opencode"
    oc_dir.mkdir(parents=True)
    yol = oc_dir / "opencode.json"
    # `opencode mcp add masa --global` canlı çıktısıyla aynı biçim
    yol.write_text(json.dumps({"mcp": {"servers": {"baska": {"type": "local", "command": ["x", "y"]}},
                                       "diger_ayar": 1}, "baska_anahtar": {"a": True}}, ensure_ascii=False),
                   encoding="utf-8")
    acc = SimpleNamespace(id="oc2", label="OC 2", tool="opencode", env={"XDG_CONFIG_HOME": str(xdg)})
    h = _hedef(home, "opencode:oc2", accounts=(acc,))
    assert h.yol == yol and h.bicim == "opencode_json"
    mb.uygula(mb.hesapla(h, "bagla", PY, SCRIPT), now=1_765_000_000)
    veri = _oku_json(yol)
    assert veri["mcp"]["servers"]["masa"] == {"type": "local", "command": [PY, SCRIPT]}
    assert veri["mcp"]["servers"]["baska"] == {"type": "local", "command": ["x", "y"]}
    assert veri["mcp"]["diger_ayar"] == 1 and veri["baska_anahtar"] == {"a": True}
    assert mb.durum(h, PY, SCRIPT)[0] == "bagli"
    mb.uygula(mb.hesapla(h, "ayir", PY, SCRIPT), now=1_765_000_001)
    veri2 = _oku_json(yol)
    assert "masa" not in veri2["mcp"]["servers"] and veri2["mcp"]["servers"]["baska"]["command"] == ["x", "y"]
    assert veri2["baska_anahtar"] == {"a": True} and veri2["mcp"]["diger_ayar"] == 1


TOM_ESKI = """model = "gpt-5"

[mcp_servers.diger]
command = "x"
args = ["a"]

[profiles.foo]
x = 1
"""


def test_codex_toml_ekle_guncelle_sil_dokunmaz(tmp_path):
    home = tmp_path / "home"
    (home / ".codex").mkdir(parents=True)
    yol = home / ".codex" / "config.toml"
    yol.write_text(TOM_ESKI, encoding="utf-8")
    h = _hedef(home, "codex:ana")
    assert h.deneysel and h.bicim == "codex_toml" and h.yol == yol
    assert mb.durum(h, PY, SCRIPT)[0] == "bagli_degil"
    d = mb.hesapla(h, "bagla", PY, SCRIPT)
    assert "deneysel" in d.ozet
    mb.uygula(d, now=1_765_000_000)
    veri = tomllib.loads(yol.read_text(encoding="utf-8"))
    assert veri["mcp_servers"]["masa"] == {"command": PY, "args": [SCRIPT]}
    assert veri["mcp_servers"]["diger"] == {"command": "x", "args": ["a"]}
    assert veri["profiles"] == {"foo": {"x": 1}} and veri["model"] == "gpt-5"
    assert len(_yedekler(yol)) == 1 and _yedekler(yol)[0].read_text(encoding="utf-8") == TOM_ESKI
    assert mb.durum(h, PY, SCRIPT)[0] == "bagli"
    # bayat güncelleme
    eski = mb.hesapla(mb.Hedef(h.id, h.agent, h.etiket, h.hesap, yol, h.bicim, h.deneysel), "bagla", "C:\\yeni\\py.exe", SCRIPT)
    assert eski.degisim == "guncelle"
    mb.uygula(eski, now=1_765_000_001)
    assert tomllib.loads(yol.read_text(encoding="utf-8"))["mcp_servers"]["masa"]["command"] == "C:\\yeni\\py.exe"
    # ayır: yalnız masa bölümü kalkar
    mb.uygula(mb.hesapla(h, "ayir", PY, SCRIPT), now=1_765_000_002)
    son = tomllib.loads(yol.read_text(encoding="utf-8"))
    assert "masa" not in son.get("mcp_servers", {}) and "diger" in son["mcp_servers"]
    assert son["profiles"] == {"foo": {"x": 1}} and son["model"] == "gpt-5"
    assert mb.durum(h, PY, SCRIPT)[0] == "bagli_degil"


def test_codex_toml_alt_tablo_ve_inline_bicim(tmp_path):
    home = tmp_path / "home"
    (home / ".codex").mkdir(parents=True)
    yol = home / ".codex" / "config.toml"
    yol.write_text("[mcp_servers.masa]\ncommand = \"eski\"\nargs = [\"e\"]\n\n[mcp_servers.masa.env]\nX = \"1\"\n\n"
                   "[mcp_servers.baska]\ncommand = \"b\"\nargs = []\n", encoding="utf-8")
    h = _hedef(home, "codex:ana")
    assert mb.durum(h, PY, SCRIPT)[0] == "bayat"
    mb.uygula(mb.hesapla(h, "bagla", PY, SCRIPT), now=1_765_000_000)
    veri = tomllib.loads(yol.read_text(encoding="utf-8"))
    assert veri["mcp_servers"]["masa"] == {"command": PY, "args": [SCRIPT]}  # eski alt tablo temizlendi
    assert veri["mcp_servers"]["baska"] == {"command": "b", "args": []}

    inline = home / ".codex-inline"
    (inline / ".codex").mkdir(parents=True)
    iyol = inline / ".codex" / "config.toml"
    metin = "mcp_servers = { masa = { command = \"x\", args = [] } }\n"
    iyol.write_text(metin, encoding="utf-8")
    ih = _hedef(inline, "codex:ana")
    with pytest.raises(mb.McpBaglamaHatasi) as exc:
        mb.hesapla(ih, "bagla", PY, SCRIPT)
    assert exc.value.kod == "bad_request" and iyol.read_text(encoding="utf-8") == metin


@pytest.mark.parametrize("icerik", [b"bozuk = [", b"\xef\xbb\xbf[mcp_servers]\n"])
def test_codex_bozuk_ve_bomlu_toml_dokunulmaz(tmp_path, icerik):
    home = tmp_path / "home"
    (home / ".codex").mkdir(parents=True)
    yol = home / ".codex" / "config.toml"
    yol.write_bytes(icerik)
    h = _hedef(home, "codex:ana")
    assert mb.durum(h, PY, SCRIPT)[0] == "bozuk"
    with pytest.raises(mb.McpBaglamaHatasi):
        mb.hesapla(h, "bagla", PY, SCRIPT)
    assert yol.read_bytes() == icerik and not _yedekler(yol)


# --- Hedef listesi ---

def test_hedefler_tekrarsiz_ve_profil_destekli(tmp_path):
    home = tmp_path / "home"
    home.mkdir()
    accs = (
        SimpleNamespace(id="c2", label="C2", tool="claude", env={"CLAUDE_CONFIG_DIR": str(home / ".claude-c2")}),
        SimpleNamespace(id="c_ana", label="Ana", tool="claude", env={}),  # ev config -> ana hedefle aynı, tekrar yok
        SimpleNamespace(id="x", label="X", tool="api", env={"CLAUDE_CONFIG_DIR": str(home / ".baska")}),
    )
    profiles = {"ozel": {"env": {"CLAUDE_CONFIG_DIR": str(home / ".claude-profil")}},
                "ocp": {"tool": "opencode", "env": {"XDG_CONFIG_HOME": str(home / ".ocp" / "config")}}}
    hs = mb.hedefler(home=home, accounts=accs, profiles=profiles)
    ids = [h.id for h in hs]
    assert len(ids) == len(set(ids))
    assert {"claude:ana", "claude:c2", "claude:profil-ozel", "opencode:profil-ocp", "agy:ana", "codex:ana"} <= set(ids)
    assert not any(h.hesap == "c_ana" or h.hesap == "x" for h in hs)
    # yollar: opencode ana = ~/.config/opencode/opencode.json; agy hesap env yolu
    assert _hedef(home, "opencode:ana").yol == home / ".config" / "opencode" / "opencode.json"
    agy = SimpleNamespace(id="a2", label="A2", tool="agy", env={"USERPROFILE": str(tmp_path / "agy2")})
    assert _hedef(home, "agy:a2", accounts=(agy,)).yol == tmp_path / "agy2" / ".gemini" / "config" / "mcp_config.json"


# --- Servis: plan/apply/remove, tek kullanım, süre, yanlış parametre ---

def _servis(tmp_path: Path, home: Path, accounts: tuple[Any, ...] = ()) -> tuple[ms.McpServisi, Path, str]:
    script = tmp_path / "tools" / "masa_mcp.py"
    script.parent.mkdir(parents=True, exist_ok=True)
    script.write_text("# test\n", encoding="utf-8")
    py = tmp_path / "bin" / "python.exe"
    py.parent.mkdir(parents=True, exist_ok=True)
    py.write_bytes(b"")
    cfg = SimpleNamespace(accounts=accounts, profiles={})
    return ms.McpServisi(cfg, home=home, python=str(py), script=script), script, str(py)


def test_servis_plan_apply_tek_kullanim_ve_durum(tmp_path):
    home = tmp_path / "home"
    home.mkdir()
    svc, script, py = _servis(tmp_path, home)
    durum = svc.durum()
    kimlikler = {h.id: h for h in durum.hedefler}
    assert {"claude:ana", "agy:ana", "codex:ana", "opencode:ana"} <= set(kimlikler)
    assert kimlikler["claude:ana"].durum == "bagli_degil" and not kimlikler["claude:ana"].deneysel
    assert kimlikler["codex:ana"].deneysel

    plan = svc.plan(p.McpPlanParams(hedef="claude:ana", action="bagla"))
    assert plan.hedef == "claude:ana" and plan.agent == "claude" and plan.action == "bagla"
    assert not plan.deneysel and plan.plan_id
    sonuc = svc.apply(p.McpApplyParams(plan_id=plan.plan_id))
    assert sonuc.ok and {h.id: h for h in sonuc.durum.hedefler}["claude:ana"].durum == "bagli"
    veri = _oku_json(home / ".claude.json")
    assert veri["mcpServers"]["masa"] == {"type": "stdio", "command": py, "args": [str(script)]}
    # tek kullanımlık: ikinci apply aynı kimlikle reddedilir
    with pytest.raises(ControlError) as exc:
        svc.apply(p.McpApplyParams(plan_id=plan.plan_id))
    assert exc.value.code == "confirm_required"
    # olmayan plan
    with pytest.raises(ControlError):
        svc.apply(p.McpApplyParams(plan_id="olmayan-plan"))
    # remove komutu bağlama planıyla çalışmaz (onaysız/yanlış plan reddi)
    bagla_plan = svc.plan(p.McpPlanParams(hedef="claude:ana", action="bagla"))
    with pytest.raises(ControlError) as exc_b:
        svc.remove(p.McpRemoveParams(plan_id=bagla_plan.plan_id))
    assert exc_b.value.code == "confirm_required"
    # remove yalnız ayir planıyla ve tek kullanımlık çalışır; yalnız masa girdisini siler
    ayir_plan = svc.plan(p.McpPlanParams(hedef="claude:ana", action="ayir"))
    sil = svc.remove(p.McpRemoveParams(plan_id=ayir_plan.plan_id))
    assert sil.ok and "masa" not in _oku_json(home / ".claude.json")["mcpServers"]
    with pytest.raises(ControlError):
        svc.remove(p.McpRemoveParams(plan_id=ayir_plan.plan_id))
    # tekrar ayır (masa yok) no-op planla başarılı
    sil2 = svc.remove(p.McpRemoveParams(plan_id=svc.plan(p.McpPlanParams(hedef="claude:ana", action="ayir")).plan_id))
    assert sil2.ok and "değişiklik yok" in sil2.summary


def test_servis_plan_suresi_dolar_ve_dosya_degisirse_reddedilir(tmp_path, monkeypatch):
    home = tmp_path / "home"
    home.mkdir()
    svc, _script, _py = _servis(tmp_path, home)
    simdi = [1000.0]
    monkeypatch.setattr(ms.time, "monotonic", lambda: simdi[0])
    plan = svc.plan(p.McpPlanParams(hedef="claude:ana", action="bagla"))
    simdi[0] += ms.PLAN_TTL_S + 1
    with pytest.raises(ControlError) as exc:
        svc.apply(p.McpApplyParams(plan_id=plan.plan_id))
    assert exc.value.code == "confirm_required"
    assert not (home / ".claude.json").exists()

    # dosya plandan sonra değiştiyse uygulanmaz, üzerine yazılmaz
    simdi[0] = 2000.0
    plan2 = svc.plan(p.McpPlanParams(hedef="claude:ana", action="bagla"))
    yol = home / ".claude.json"
    yol.write_text("{\"mcpServers\": {\"elle\": {\"command\": \"x\", \"args\": []}}}", encoding="utf-8")
    with pytest.raises(ControlError) as exc2:
        svc.apply(p.McpApplyParams(plan_id=plan2.plan_id))
    assert exc2.value.code == "confirm_required"
    assert "elle" in yol.read_text(encoding="utf-8")


def test_servis_yanlis_hedef_ve_parametreler(tmp_path):
    home = tmp_path / "home"
    home.mkdir()
    svc, _script, _py = _servis(tmp_path, home)
    with pytest.raises(ControlError) as exc:
        svc.plan(p.McpPlanParams(hedef="claude:olmayan", action="bagla"))
    assert exc.value.code == "not_found"
    with pytest.raises(ControlError) as exc2:
        svc.remove(p.McpRemoveParams(plan_id="olmayan-plan"))
    assert exc2.value.code == "confirm_required"
    with pytest.raises(ValidationError):
        p.McpRemoveParams(hedef="../../.claude.json")
    with pytest.raises(ValidationError):
        p.McpRemoveParams(hedef="claude:ana")  # type: ignore[call-arg]
    with pytest.raises(ValidationError):
        p.McpRemoveParams(plan_id="")
    with pytest.raises(ValidationError):
        p.McpPlanParams(hedef="../.claude.json", action="bagla")
    with pytest.raises(ValidationError):
        p.McpPlanParams(hedef="claude:ana", action="sil")  # type: ignore[arg-type]
    with pytest.raises(ValidationError):
        p.McpPlanParams(hedef="claude:ana", action="bagla", yol="C:\\x")  # type: ignore[call-arg]


def test_mcp_yazma_komutlari_salt_okuma_tokenina_acilmaz():
    komutlar = {"arac.mcp.durum", "arac.mcp.plan", "arac.mcp.apply", "arac.mcp.remove"}
    assert komutlar <= set(p.COMMANDS)
    assert not (komutlar & set(auth.READ_COMMANDS))


# --- Canlı CLI uyumu (geçici HOME/XDG; gerçek kullanıcı ayarına dokunulmaz) ---

def _temiz_env(**ek: str) -> dict[str, str]:
    env = {k: v for k, v in os.environ.items()
           if not k.upper().startswith(("OPENCODE_", "XDG_", "AGY_", "GEMINI_", "ANTIGRAVITY_", "JETSKI_"))}
    env.update(ek)
    return env


def _opencode_calistir(args: list[str], env: dict[str, str], timeout: float = 90) -> subprocess.CompletedProcess[str]:
    exe = shutil.which("opencode")
    assert exe is not None
    if exe.lower().endswith((".cmd", ".bat")):
        ps1 = Path(exe).with_suffix(".ps1")
        argv = (["pwsh", "-NoProfile", "-File", str(ps1), *args] if ps1.is_file()
                else ["cmd", "/c", exe, *args])
    else:
        argv = [exe, *args]
    return subprocess.run(argv, env=env, stdin=subprocess.DEVNULL, capture_output=True, text=True, encoding="utf-8",
                          errors="replace", timeout=timeout, check=False)


def test_canli_opencode_gecici_xdg_uyumu(tmp_path):
    if shutil.which("opencode") is None:
        return  # bu makinede opencode yok: fixture karşılaştırması test_opencode_bicimi_xdg_hesap_ve_remove'da
    base = tmp_path / "oc-live"
    env = _temiz_env(
        XDG_CONFIG_HOME=str(base / "config"), XDG_DATA_HOME=str(base / "data"),
        XDG_STATE_HOME=str(base / "state"), XDG_CACHE_HOME=str(base / "cache"))
    res = _opencode_calistir(["mcp", "add", "masa", "--global", "--", PY, SCRIPT], env)
    assert res.returncode == 0, res.stderr[-400:] + res.stdout[-400:]
    yol = base / "config" / "opencode" / "opencode.json"
    assert yol.is_file()
    veri = _oku_json(yol)
    assert veri["mcp"]["servers"]["masa"] == mb.beklenen_girdi("opencode_json", PY, SCRIPT)
    acc = SimpleNamespace(id="oc", label="OC", tool="opencode", env={"XDG_CONFIG_HOME": str(base / "config")})
    h = _hedef(tmp_path / "ev", "opencode:oc", accounts=(acc,))
    assert h.yol == yol
    assert mb.durum(h, PY, SCRIPT) == ("bagli", "")  # CLI'nin yazdığı biçim bizim beklenen girdimizle aynı
    mb.uygula(mb.hesapla(h, "ayir", PY, SCRIPT))
    assert "masa" not in _oku_json(yol)["mcp"]["servers"]


def test_canli_agy_gecici_home_uyumu(tmp_path):
    if shutil.which("agy") is None:
        return
    base = tmp_path / "agy-live"
    env = _temiz_env(
        USERPROFILE=str(base), GEMINI_HOME=str(base / ".gemini"),
        ANTIGRAVITY_GEMINI_DIR=str(base / ".gemini"), ANTIGRAVITY_APP_DATA_DIR=str(base / ".gemini" / "antigravity"),
        JETSKI_APP_DATA_DIR=str(base / ".gemini" / "antigravity"),
        ANTIGRAVITY_SIDECAR_APP_DATA_DIR=str(base / ".gemini" / "antigravity"),
        AGY_CLI_FORCE_FILE_TOKEN_STORAGE="1")
    res = subprocess.run([shutil.which("agy") or "agy", "mcp", "add", "masa", PY, SCRIPT], env=env,
                         stdin=subprocess.DEVNULL, capture_output=True, text=True, encoding="utf-8", errors="replace",
                         timeout=60, check=False)
    assert res.returncode == 0, res.stderr[-400:] + res.stdout[-400:]
    yol = base / ".gemini" / "config" / "mcp_config.json"
    assert yol.is_file()
    veri = _oku_json(yol)
    assert veri["mcpServers"]["masa"] == mb.beklenen_girdi("agy_json", PY, SCRIPT)
    acc = SimpleNamespace(id="a", label="A", tool="agy", env={"USERPROFILE": str(base)})
    h = _hedef(tmp_path / "ev", "agy:a", accounts=(acc,))
    assert mb.durum(h, PY, SCRIPT) == ("bagli", "")


def test_atomik_yazim_yeni_dosya_ve_temizlik(tmp_path):
    yol = tmp_path / "yeni" / ".claude.json"
    h = mb.Hedef("claude:ana", "claude", "Claude Code (Ana)", "ana", yol, "claude_json")
    d = mb.hesapla(h, "bagla", PY, SCRIPT)
    mb.uygula(d, now=1_765_000_000)
    assert yol.is_file() and _oku_json(yol)["mcpServers"]["masa"]["command"] == PY
    assert not list(yol.parent.glob("*.masa-tmp"))
    assert not _yedekler(yol)  # dosya yoktu: gereksiz yedek yazılmaz


# --- Düzeltme turu 1: B1-B12 ---

def test_b1_id_cakismasi_yok_dogru_dosyaya_yazar(tmp_path):
    home = tmp_path / "home"
    home.mkdir()
    ozel = tmp_path / "c_ozel"
    # "ana" hesabı ana hedefle aynı kimliği almaya çalışıyor; farklı CLAUDE_CONFIG_DIR
    acc = SimpleNamespace(id="ana", label="Özel", tool="claude", env={"CLAUDE_CONFIG_DIR": str(ozel)})
    profiles = {
        "ö": {"env": {"CLAUDE_CONFIG_DIR": str(tmp_path / "p-o")}},
        "ü": {"env": {"CLAUDE_CONFIG_DIR": str(tmp_path / "p-u")}},
    }
    hs = mb.hedefler(home=home, accounts=(acc,), profiles=profiles)
    ids = [h.id for h in hs]
    assert len(ids) == len(set(ids))  # React key / _hedef çakışması yok
    ana = next(h for h in hs if h.hesap == "ana" and h.yol == home / ".claude.json")
    oz = next(h for h in hs if h.yol == ozel / ".claude.json")
    assert ana.id == "claude:ana" and oz.id != ana.id and oz.hesap != "ana"
    po = next(h for h in hs if h.yol == tmp_path / "p-o" / ".claude.json")
    pu = next(h for h in hs if h.yol == tmp_path / "p-u" / ".claude.json")
    assert po.id != pu.id and po.hesap != pu.hesap
    for h in hs:
        assert re.match(r"^[A-Za-z0-9_.:-]+$", h.id) and len(h.id) <= 80 and len(h.hesap) <= 64

    # durum ve plan aynı kimliği benzersiz hedefe eşler; yazım doğru dosyaya olur
    svc, _script, py = _servis(tmp_path, home, accounts=(acc,))
    d = svc.durum()
    kimlikler = {h.id: h for h in d.hedefler}
    assert len(kimlikler) == len(d.hedefler)
    assert str(ozel / ".claude.json") in [h.yol for h in d.hedefler]
    plan = svc.plan(p.McpPlanParams(hedef=oz.id, action="bagla"))
    svc.apply(p.McpApplyParams(plan_id=plan.plan_id))
    assert _oku_json(ozel / ".claude.json")["mcpServers"]["masa"]["command"] == py
    assert not (home / ".claude.json").exists()


def test_b2_gecersiz_hesap_id_etiketi_durumu_cokertmez(tmp_path):
    home = tmp_path / "home"
    home.mkdir()
    accs = (
        SimpleNamespace(id="iş-hesabı", label="İş Hesabı", tool="claude",
                        env={"CLAUDE_CONFIG_DIR": str(tmp_path / "c1")}),
        SimpleNamespace(id="ikinci hesap", label="İ k i n c i", tool="claude",
                        env={"CLAUDE_CONFIG_DIR": str(tmp_path / "c2")}),
        SimpleNamespace(id="a" * 75, label="L" * 165, tool="claude",
                        env={"CLAUDE_CONFIG_DIR": str(tmp_path / "c3")}),
    )
    svc, _script, _py = _servis(tmp_path, home, accounts=accs)
    d = svc.durum()  # ValidationError ile çökmemeli
    hedefler = {h.yol: h for h in d.hedefler}
    for ad in ("c1", "c2", "c3"):
        h = hedefler[str(tmp_path / ad / ".claude.json")]
        assert re.match(r"^[A-Za-z0-9_.:-]+$", h.id) and len(h.id) <= 80
        assert len(h.hesap) <= 64 and len(h.etiket) <= 160 and len(h.yol) <= 1024
    # bu hedeflerle plan/apply de çalışır
    hedef = hedefler[str(tmp_path / "c1" / ".claude.json")]
    plan = svc.plan(p.McpPlanParams(hedef=hedef.id, action="bagla"))
    assert svc.apply(p.McpApplyParams(plan_id=plan.plan_id)).ok


def test_b4_env_yolu_ve_guvenli_yol_kacislari(tmp_path, monkeypatch):
    home = tmp_path / "home"
    home.mkdir()
    for kotu in (r"\Windows\Temp", "C:foo", "//sunucu/pay", r"\\sunucu\pay"):
        with pytest.raises(mb.McpBaglamaHatasi) as exc:
            mb._env_yolu(kotu, home)
        assert exc.value.kod == "forbidden_path"
    # %USERPROFILE% gerçek ortamı değil verilen home'u kullanır
    monkeypatch.setenv("USERPROFILE", str(tmp_path / "gercek-ev"))
    monkeypatch.setenv("HOME", str(tmp_path / "gercek-ev"))
    assert mb._env_yolu(r"%USERPROFILE%\.claude-alt", home) == home / ".claude-alt"
    assert mb._env_yolu("$HOME/.claude-alt", home) == home / ".claude-alt"
    assert mb._env_yolu("~/x/.claude.json", home) == home / "x" / ".claude.json"

    for kotu in (r"C:\tmp\.claude.json:ads", r"C:\tmp\NUL\.claude.json", r"C:\tmp\con.txt",
                 r"C:\tmp\PRN\a.json", r"C:\tmp\COM1\a.json", r"C:\tmp\LPT9", r"C:\tmp\aux.real"):
        with pytest.raises(mb.McpBaglamaHatasi) as exc:
            mb.guvenli_yol(kotu)
        assert exc.value.kod == "forbidden_path"
    assert mb.guvenli_yol(tmp_path / "console" / "a.json").name == "a.json"  # meşru ad etkilenmez

    # kaçış yollu hesap hedefi listeye alınmaz; durum çökmez
    acc = SimpleNamespace(id="kotu", label="K", tool="claude", env={"CLAUDE_CONFIG_DIR": r"\Windows\Temp"})
    svc, _script, _py = _servis(tmp_path, home, accounts=(acc,))
    assert all("Windows" not in h.yol for h in svc.durum().hedefler)


def test_b5_salt_okunur_hedefte_sahipsiz_yedek_kalmaz(tmp_path):
    home = tmp_path / "home"
    home.mkdir()
    yol = home / ".claude.json"
    eski_metin = json.dumps({"mcpServers": {"baska": {"command": "b", "args": []}}})
    yol.write_text(eski_metin, encoding="utf-8")
    h = _hedef(home, "claude:ana")
    d = mb.hesapla(h, "bagla", PY, SCRIPT)
    os.chmod(yol, stat.S_IREAD)  # yalnız okunur hedef: os.replace başarısız
    try:
        with pytest.raises(mb.McpBaglamaHatasi) as exc:
            mb.uygula(d, now=1_765_000_000)
        assert exc.value.kod == "internal"
        assert _yedekler(yol) == []  # sahipsiz .bak kalmaz
        assert not list(yol.parent.glob("*.masa-tmp"))
        assert yol.read_text(encoding="utf-8") == eski_metin
    finally:
        os.chmod(yol, stat.S_IREAD | stat.S_IWRITE)


def test_b5_dogrulama_hatasinda_yedekten_geri_yuklenir(tmp_path, monkeypatch):
    home = tmp_path / "home"
    home.mkdir()
    yol = home / ".claude.json"
    eski = b"{\"mcpServers\": {\"baska\": {\"command\": \"b\", \"args\": []}}}\n"
    yol.write_bytes(eski)
    h = _hedef(home, "claude:ana")
    d = mb.hesapla(h, "bagla", PY, SCRIPT)
    monkeypatch.setattr(mb, "durum", lambda *_a, **_k: ("bozuk", "test hatası"))
    with pytest.raises(mb.McpBaglamaHatasi) as exc:
        mb.uygula(d, now=1_765_000_000)
    assert exc.value.kod == "internal" and "geri yüklendi" in exc.value.mesaj
    assert yol.read_bytes() == eski  # orijinal baytlar geri geldi
    assert _yedekler(yol) == []  # geri yükleme sonrası yedek de temizlendi


def test_b6_ayir_script_yokken_calisir_bagla_python_dogrulanir(tmp_path):
    home = tmp_path / "home"
    home.mkdir()
    yol = home / ".claude.json"
    yol.write_text(json.dumps({"mcpServers": {"masa": {"type": "stdio", "command": "eski", "args": ["eski.py"]}}}),
                   encoding="utf-8")
    script = tmp_path / "tools" / "masa_mcp.py"
    script.parent.mkdir(parents=True)
    script.write_text("#\n", encoding="utf-8")
    py = tmp_path / "bin" / "python.exe"
    py.parent.mkdir(parents=True)
    py.write_bytes(b"")
    svc = ms.McpServisi(SimpleNamespace(accounts=(), profiles={}), home=home, python=str(py), script=script)
    script.unlink()  # betik artık yok: bayat kayıt yine de ayrılabilmeli
    assert svc.durum().hedefler
    ayir = svc.plan(p.McpPlanParams(hedef="claude:ana", action="ayir"))
    assert svc.apply(p.McpApplyParams(plan_id=ayir.plan_id)).ok
    assert "masa" not in _oku_json(yol)["mcpServers"]
    with pytest.raises(ControlError) as exc:
        svc.plan(p.McpPlanParams(hedef="claude:ana", action="bagla"))
    assert exc.value.code == "internal"  # masa_mcp.py yok
    for kotu_py in ("nonexistent_py.exe", r"goreli\python.exe"):
        svc2 = ms.McpServisi(SimpleNamespace(accounts=(), profiles={}), home=home, python=kotu_py, script=script)
        script.write_text("#\n", encoding="utf-8")
        with pytest.raises(ControlError) as exc2:
            svc2.plan(p.McpPlanParams(hedef="claude:ana", action="bagla"))
        assert exc2.value.code == "bad_request"


def test_b7_toml_cok_satirli_string_ve_matris_basligi_sanmaz(tmp_path):
    home = tmp_path / "home"
    (home / ".codex").mkdir(parents=True)
    yol = home / ".codex" / "config.toml"
    eski = ('note = """\n[mcp_servers.masa]\ncommand = "sahte"\n"""\n'
            "literal = '''\n[mcp_servers.masa]\n'''\n"
            "matrix = [\n  [1, 2],\n  [3, 4],\n]\n\n"
            '[mcp_servers.diger]\ncommand = "x"\nargs = []\n')
    yol.write_text(eski, encoding="utf-8")
    h = _hedef(home, "codex:ana")
    assert mb.durum(h, PY, SCRIPT)[0] == "bagli_degil"  # metin içindeki sahte başlık sayılmadı
    mb.uygula(mb.hesapla(h, "bagla", PY, SCRIPT), now=1_765_000_000)
    veri = tomllib.loads(yol.read_text(encoding="utf-8"))
    assert veri["mcp_servers"]["masa"] == {"command": PY, "args": [SCRIPT]}
    assert veri["mcp_servers"]["diger"] == {"command": "x", "args": []}
    assert "[mcp_servers.masa]" in veri["note"] and "[mcp_servers.masa]" in veri["literal"]
    assert veri["matrix"] == [[1, 2], [3, 4]]
    assert mb.durum(h, PY, SCRIPT)[0] == "bagli"
    mb.uygula(mb.hesapla(h, "ayir", PY, SCRIPT), now=1_765_000_001)
    son = tomllib.loads(yol.read_text(encoding="utf-8"))
    assert "masa" not in son["mcp_servers"] and "diger" in son["mcp_servers"]
    assert son["matrix"] == [[1, 2], [3, 4]] and "[mcp_servers.masa]" in son["note"]


def test_b8_opencode_jsonc_uyarisi_ve_ana_hedef_env(tmp_path, monkeypatch):
    home = tmp_path / "home"
    home.mkdir()
    # yorumlu JSONC: açık uyarı, dosyaya dokunulmaz
    oc_yol = home / ".config" / "opencode" / "opencode.json"
    oc_yol.parent.mkdir(parents=True)
    jsonc = '{\n  // yorum\n  "mcp": { "servers": {} }\n}\n'
    oc_yol.write_text(jsonc, encoding="utf-8")
    h = _hedef(home, "opencode:ana")
    durum, neden = mb.durum(h, PY, SCRIPT)
    assert durum == "bozuk" and "JSONC" in neden and "dokunulmadı" in neden
    with pytest.raises(mb.McpBaglamaHatasi):
        mb.hesapla(h, "bagla", PY, SCRIPT)
    assert oc_yol.read_text(encoding="utf-8") == jsonc
    # sondaki virgül de JSONC sayılır
    oc_yol.write_text('{"mcp": {"servers": {},},}\n', encoding="utf-8")
    assert mb.durum(h, PY, SCRIPT)[0] == "bozuk"
    oc_yol.write_text('{"mcp": {"servers": {}}}\n', encoding="utf-8")

    # yalnız opencode.jsonc varsa hedef odur ve desteklenmiyor uyarısı verilir; json oluşturulmaz
    home2 = tmp_path / "home2"
    jc = home2 / ".config" / "opencode" / "opencode.jsonc"
    jc.parent.mkdir(parents=True)
    jc.write_text(jsonc, encoding="utf-8")
    h2 = _hedef(home2, "opencode:ana")
    assert h2.yol == jc
    assert mb.durum(h2, PY, SCRIPT)[0] == "bozuk" and "JSONC" in mb.durum(h2, PY, SCRIPT)[1]
    with pytest.raises(mb.McpBaglamaHatasi):
        mb.hesapla(h2, "bagla", PY, SCRIPT)
    assert jc.read_text(encoding="utf-8") == jsonc and not (home2 / ".config" / "opencode" / "opencode.json").exists()

    # home is None iken ana hedefler ortam değişkenlerini dikkate alır
    ev = tmp_path / "izole"
    (ev / "xdg").mkdir(parents=True)
    monkeypatch.setenv("USERPROFILE", str(ev))
    monkeypatch.setenv("CLAUDE_CONFIG_DIR", str(tmp_path / "claude-alt"))
    monkeypatch.setenv("CODEX_HOME", str(tmp_path / "codex-alt"))
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path / "xdg"))
    hs = {h.id: h for h in mb.hedefler(accounts=())}
    assert hs["claude:ana"].yol == tmp_path / "claude-alt" / ".claude.json"
    assert hs["codex:ana"].yol == tmp_path / "codex-alt" / "config.toml"
    assert hs["opencode:ana"].yol == tmp_path / "xdg" / "opencode" / "opencode.json"
    # açık home verilince ortam yok sayılır (izole test)
    hs2 = {h.id: h for h in mb.hedefler(home=tmp_path / "acik-ev", accounts=())}
    assert hs2["opencode:ana"].yol == tmp_path / "acik-ev" / ".config" / "opencode" / "opencode.json"


def test_b10_boyut_siniri_nan_reddi(tmp_path):
    home = tmp_path / "home"
    home.mkdir()
    yol = home / ".claude.json"
    h = _hedef(home, "claude:ana")
    icerik = b'{"mcpServers": {}, "x": NaN}'
    yol.write_bytes(icerik)
    durum, neden = mb.durum(h, PY, SCRIPT)
    assert durum == "bozuk" and "standart dışı" in neden
    with pytest.raises(mb.McpBaglamaHatasi):
        mb.hesapla(h, "bagla", PY, SCRIPT)
    assert yol.read_bytes() == icerik
    # dize içindeki "NaN" yanlış pozitif değil
    yol.write_text('{"mcpServers": {}, "x": "NaN"}', encoding="utf-8")
    assert mb.durum(h, PY, SCRIPT)[0] == "bagli_degil"
    # 10 MB üstü dosya reddedilir
    buyuk = home / "buyuk.json"
    with buyuk.open("wb") as fh:
        fh.truncate(mb.MAX_DOSYA_BYTES + 1)
    hb = mb.Hedef("claude:ana", "claude", "Claude Code (Ana)", "ana", buyuk, "claude_json")
    durum, neden = mb.durum(hb, PY, SCRIPT)
    assert durum == "bozuk" and "büyük" in neden
    with pytest.raises(mb.McpBaglamaHatasi):
        mb.hesapla(hb, "bagla", PY, SCRIPT)
    assert buyuk.stat().st_size == mb.MAX_DOSYA_BYTES + 1


# --- Düzeltme turu 2: B4, Y1, Y2, Y3 ---

def test_b4r2_env_yalniz_userprofile_home_allowlist(tmp_path, monkeypatch):
    home = tmp_path / "home"
    home.mkdir()
    monkeypatch.setenv("TEMP", str(tmp_path / "temp"))
    monkeypatch.setenv("APPDATA", str(tmp_path / "appdata"))
    monkeypatch.setenv("LOCALAPPDATA", str(tmp_path / "localappdata"))
    for kotu in (r"%TEMP%\.claude-alt", r"%APPDATA%\Masa", r"%LOCALAPPDATA%\x",
                 r"%HOMEDRIVE%%HOMEPATH%\x", "%XDG_CONFIG_HOME%\\x", r"$TEMP\.claude-alt",
                 r"%BILINMEYEN_TOKEN%\x"):
        with pytest.raises(mb.McpBaglamaHatasi) as exc:
            mb._env_yolu(kotu, home)
        assert exc.value.kod == "forbidden_path"
    assert mb._env_yolu(r"%USERPROFILE%\.claude-alt", home) == home / ".claude-alt"
    assert mb._env_yolu("%HOME%/.claude-alt", home) == home / ".claude-alt"
    assert mb._env_yolu("${HOME}/.claude-alt", home) == home / ".claude-alt"
    # %TEMP% ile kaçış yapan hesap hedeflere girmez
    acc = SimpleNamespace(id="temp", label="T", tool="claude", env={"CLAUDE_CONFIG_DIR": r"%TEMP%\.claude-alt"})
    svc, _script, _py = _servis(tmp_path, home, accounts=(acc,))
    assert all(h.hesap != "temp" for h in svc.durum().hedefler)


def test_y1_derin_ic_ice_likler_recursion_error_uretmez(tmp_path):
    home = tmp_path / "home"
    home.mkdir()
    json_yol = home / ".claude.json"
    json_icerik = b"[" * 50_000 + b"]" * 50_000
    json_yol.write_bytes(json_icerik)
    h = _hedef(home, "claude:ana")
    durum, neden = mb.durum(h, PY, SCRIPT)
    assert durum == "bozuk" and "dokunulmadı" in neden
    with pytest.raises(mb.McpBaglamaHatasi) as exc:
        mb.hesapla(h, "bagla", PY, SCRIPT)
    assert exc.value.kod == "bad_request"
    assert json_yol.read_bytes() == json_icerik

    (home / ".codex").mkdir(parents=True)
    toml_yol = home / ".codex" / "config.toml"
    toml_icerik = ("x = " + "[" * 5_000 + "]" * 5_000 + "\n").encode("utf-8")
    toml_yol.write_bytes(toml_icerik)
    ht = _hedef(home, "codex:ana")
    durum_t, neden_t = mb.durum(ht, PY, SCRIPT)
    assert durum_t == "bozuk" and "dokunulmadı" in neden_t
    with pytest.raises(mb.McpBaglamaHatasi) as exc_t:
        mb.hesapla(ht, "bagla", PY, SCRIPT)
    assert exc_t.value.kod == "bad_request"
    assert toml_yol.read_bytes() == toml_icerik


def test_y2_sonlu_olmayan_float_reddedilir(tmp_path):
    home = tmp_path / "home"
    home.mkdir()
    yol = home / ".claude.json"
    h = _hedef(home, "claude:ana")
    for sayi in (b"1e999", b"-1e999", b"1e309"):
        icerik = b'{"mcpServers": {}, "x": ' + sayi + b"}"
        yol.write_bytes(icerik)
        durum, neden = mb.durum(h, PY, SCRIPT)
        assert durum == "bozuk" and "dokunulmadı" in neden
        with pytest.raises(mb.McpBaglamaHatasi) as exc:
            mb.hesapla(h, "bagla", PY, SCRIPT)
        assert exc.value.kod == "bad_request"
        assert yol.read_bytes() == icerik and not _yedekler(yol)
    # sonlu ondalıklı sayı ve büyük tam sayı kabul edilir
    yol.write_text('{"mcpServers": {}, "x": 1.5, "y": 1e300, "z": 123456789012345678901234567890}', encoding="utf-8")
    assert mb.durum(h, PY, SCRIPT)[0] == "bagli_degil"
    assert mb.hesapla(h, "bagla", PY, SCRIPT).degisim == "ekle"


def test_y3_yedek_sirasinda_araya_yazma_ezilmez(tmp_path, monkeypatch):
    home = tmp_path / "home"
    home.mkdir()
    yol = home / ".claude.json"
    yol.write_text(json.dumps({"mcpServers": {}}), encoding="utf-8")
    h = _hedef(home, "claude:ana")
    d = mb.hesapla(h, "bagla", PY, SCRIPT)
    asil = mb._yedek_al
    yarisli = {"mcpServers": {"elle2": {"type": "stdio", "command": "e", "args": []}}}

    def kancali(yedek_yol: Path, raw: bytes, now: float | None = None) -> Path:
        yedek_yol.write_text(json.dumps(yarisli), encoding="utf-8")  # plan sonrası araya yazım
        return asil(yedek_yol, raw, now)

    monkeypatch.setattr(mb, "_yedek_al", kancali)
    with pytest.raises(mb.McpBaglamaHatasi) as exc:
        mb.uygula(d, now=1_765_000_000)
    assert exc.value.kod == "confirm_required"
    son = _oku_json(yol)
    assert "elle2" in son["mcpServers"] and "masa" not in son["mcpServers"]
    assert _yedekler(yol) == []  # yarışta alınan yedek sahipsiz bırakılmaz


def test_y1_499_999_derinlik_bad_request_uretir(tmp_path):
    home = tmp_path / "home"
    home.mkdir()
    yol = home / ".claude.json"
    h = _hedef(home, "claude:ana")
    svc, _script, _py = _servis(tmp_path, home)
    for derinlik in (499, 999):
        icerik = b'{"a":' + b"[" * derinlik + b"]" * derinlik + b"}"
        yol.write_bytes(icerik)
        durum, neden = mb.durum(h, PY, SCRIPT)
        assert durum == "bozuk" and "dokunulmadı" in neden
        with pytest.raises(mb.McpBaglamaHatasi) as exc:
            mb.hesapla(h, "bagla", PY, SCRIPT)
        assert exc.value.kod == "bad_request"
        with pytest.raises(ControlError) as exc_s:
            svc.plan(p.McpPlanParams(hedef="claude:ana", action="bagla"))
        assert exc_s.value.code == "bad_request"
        assert yol.read_bytes() == icerik and not _yedekler(yol)


def test_y3_atomik_yaz_kancasinda_araya_yazma_ezilmez(tmp_path, monkeypatch):
    home = tmp_path / "home"
    home.mkdir()
    yol = home / ".claude.json"
    yol.write_text(json.dumps({"mcpServers": {}}), encoding="utf-8")
    h = _hedef(home, "claude:ana")
    d = mb.hesapla(h, "bagla", PY, SCRIPT)
    asil = mb.atomik_yaz
    yarisli = {"mcpServers": {"elle2": {"type": "stdio", "command": "e", "args": []}}}

    def kancali(yaz_yol: Path, metin: str) -> None:
        yaz_yol.write_text(json.dumps(yarisli), encoding="utf-8")  # son hash denetimi ile replace arasında araya yazım
        return asil(yaz_yol, metin)

    monkeypatch.setattr(mb, "atomik_yaz", kancali)
    with pytest.raises(mb.McpBaglamaHatasi) as exc:
        mb.uygula(d, now=1_765_000_000)
    assert exc.value.kod == "confirm_required"
    son = _oku_json(yol)
    assert "elle2" in son["mcpServers"] and "masa" not in son["mcpServers"]
    assert _yedekler(yol) == []
    assert not list(yol.parent.glob("*.masa.lock")) and not list(yol.parent.glob("*.masa-tmp"))
