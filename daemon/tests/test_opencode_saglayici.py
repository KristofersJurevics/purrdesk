"""OpenCode sağlayıcısı: profil, çoklu hesap (XDG yalıtımı), algılama, protokol ve bilinmeyen sağlayıcı sınırları."""

import tomllib
from pathlib import Path

import pytest

from masa_daemon import accounts, config, wiring
from masa_daemon.setup import arac_algi, detect
from masa_daemon.terminal import manager, profiles, yalitim

REPO = Path(__file__).resolve().parents[2]


def test_masa_toml_opencode_profilleri():
    raw = tomllib.loads((REPO / "masa.toml").read_text(encoding="utf-8"))["profiles"]
    for name in ("opencode", "opencode-giris", "opencode-ilk"):
        assert raw[name]["requires"] == "opencode"
        assert profiles.profile_tool(name, raw[name]) == "opencode"
        assert profiles.env_tool(name, raw[name]) == "opencode"
    assert profiles.build_argv(raw["opencode"])[-1].endswith("; opencode --standalone")
    assert profiles.build_argv(raw["opencode-giris"])[-1].endswith("; opencode auth login --standalone")
    ilk = profiles.build_argv(raw["opencode-ilk"])[-1]
    assert "MASA_FIRST_PROMPT" in ilk and "--standalone" in ilk
    assert "Get-Command opencode.exe" in ilk and "Get-Command opencode.ps1" in ilk
    assert "else { opencode --standalone }" in ilk
    assert "if ($oc) { & $oc.Source" in ilk and "exit 1" not in ilk  # hata açık sekmede kalsın (N2)
    assert manager.format_tool_label("opencode", raw["opencode"]) == "OpenCode"
    assert manager.format_tool_label("opencode-ilk", raw["opencode-ilk"]) == "OpenCode"
    assert manager.format_tool_label("opencode-giris", raw["opencode-giris"]) == "OpenCode"


def test_opencode_profil_ozeti_requires_yoksa_pasif(monkeypatch):
    monkeypatch.setattr(wiring.shutil, "which", lambda cmd: None if cmd == "opencode" else "C:/bin/x.cmd")
    out = {s.name: s for s in wiring.profile_summaries({
        "opencode": {"command": "pwsh", "requires": "opencode"},
        "opencode-giris": {"command": "pwsh", "requires": "opencode"},
        "opencode-ilk": {"command": "pwsh", "requires": "opencode",
                         "args": ["-NoLogo", "-NoExit", "-Command", "if ($env:MASA_FIRST_PROMPT) { opencode --prompt $env:MASA_FIRST_PROMPT } else { opencode }"]},
        "bos": {"command": "pwsh"},
    })}
    assert not out["opencode"].available and not out["opencode-giris"].available and not out["opencode-ilk"].available
    assert out["bos"].available
    assert out["opencode"].label == "OpenCode" and out["opencode-giris"].label == "OpenCode (giriş)"
    assert out["opencode-ilk"].label == "OpenCode (ilk mesaj)" and out["opencode-ilk"].first_prompt


def test_opencode_env_ve_hesap_ekleme(tmp_path):
    env = accounts.opencode_env("C:\\hesap")
    assert env == {
        "XDG_CONFIG_HOME": "C:\\hesap\\config", "XDG_DATA_HOME": "C:\\hesap\\data",
        "XDG_STATE_HOME": "C:\\hesap\\state", "XDG_CACHE_HOME": "C:\\hesap\\cache",
    }
    res = accounts.add_account("opencode", "oc1", label="İş", target=tmp_path / "oc1")
    assert res.target_dir == tmp_path / "oc1" and (tmp_path / "oc1").is_dir()
    assert 'tool = "opencode"' in res.toml_block
    for k in env:
        assert f'{k} = "' in res.toml_block
    assert any("opencode auth login --standalone" in s and "XDG_DATA_HOME" in s for s in res.login_instructions)
    with pytest.raises(ValueError):
        accounts.add_account("olmayan-saglayici", "x1")


def _root_with_local(tmp_path: Path) -> Path:
    root = tmp_path / "kök"
    root.mkdir()
    (root / "masa.toml").write_text(REPO.joinpath("masa.toml").read_text(encoding="utf-8"), encoding="utf-8")
    return root


def test_opencode_ui_hesap_ekleme_dizin_tekil(tmp_path, monkeypatch):
    root = _root_with_local(tmp_path)
    home = tmp_path / "home"
    home.mkdir()
    monkeypatch.setenv("USERPROFILE", str(home))
    out = accounts.add_ui_account(root, "opencode", "İş", home=home)
    ids = [b.split('id = "')[1].split('"')[0] for b in out.plan.blocks]
    assert ids == ["opencode-ana", "opencode2"]
    assert (home / ".opencode-opencode2").is_dir()
    assert any(a.id == "opencode-ana" and a.tool == "opencode" and not a.env for a in out.accounts)
    acc2 = next(a for a in out.accounts if a.id == "opencode2")
    assert set(acc2.env) == set(accounts.opencode_env("x"))
    # elle düzenlenmiş dosyada mevcut hesap, sıradaki yeni hesabın (opencode3) dizinine işaret ederse reddedilir
    text = (root / "masa.local.toml").read_text(encoding="utf-8")
    line = next(ln for ln in text.splitlines() if ln.startswith("XDG_CONFIG_HOME"))
    clash = (home / ".opencode-opencode3" / "config").as_posix()
    (root / "masa.local.toml").write_text(text.replace(line, f'XDG_CONFIG_HOME = "{clash}"'), encoding="utf-8")
    with pytest.raises(ValueError, match="başka bir hesapta"):
        accounts.add_ui_account(root, "opencode", "Başka", home=home)
    assert 'id = "opencode3"' not in (root / "masa.local.toml").read_text(encoding="utf-8")  # reddedilince kayıt yazılmaz
    assert not (home / ".opencode-opencode3").exists()  # reddedilince yetim boş dizin de kalmaz


def test_opencode_giris_durumu_bilinmiyor_ve_ozet(tmp_path):
    root = _root_with_local(tmp_path)
    home = tmp_path / "home"
    home.mkdir()
    accounts.add_ui_account(root, "opencode", None, home=home)
    cfg = config.load_config(root, 8770)
    summaries = wiring.account_summaries(cfg.accounts, home=home)
    oc = [s for s in summaries if s.tool == "opencode"]
    assert len(oc) == 2
    for s in oc:
        assert s.logged_in is None and s.usage is None and s.email is None


def test_opencode_home_hesapta_miras_xdg_temizlenir_ve_alt_hesap_uygulanir(monkeypatch):
    for k, v in accounts.opencode_env("C:/miras").items():
        monkeypatch.setenv(k, v)
    monkeypatch.setenv("OPENCODE_CONFIG_DIR", "C:/miras/ozel")
    ana = profiles.build_env("t", "l", None, "http://h", tool="opencode", home_tool="opencode")
    assert not any(k in ana for k in profiles.OPENCODE_HOME_VARS)
    alt = profiles.build_env("t", "l", None, "http://h", tool="opencode",
                             account_env=accounts.opencode_env("C:/hesap"))
    assert alt["XDG_DATA_HOME"].replace("\\", "/").endswith("C:/hesap/data")
    assert alt["XDG_CONFIG_HOME"].replace("\\", "/").endswith("C:/hesap/config")
    # bilinmeyen araç adı da seyrek ortamda çökmez
    assert profiles.build_env("t", "l", None, "http://h", tool="olmayan")["MASA_LAUNCH_ID"] == "l"


def test_opencode_config_dir_ikincil_hesaba_ve_hesapsiza_sizmaz(monkeypatch):
    leak = {
        "OPENCODE_CONFIG_DIR": "C:/leaked/opencode_cfg", "OPENCODE_CONFIG": "C:/leaked/opencode.json",
        "OPENCODE_CONFIG_CONTENT": "{}", "OPENCODE_TEST_HOME": "C:/leaked/hijacked_home",
        "OPENCODE_PERMISSION": '{"*":"allow"}', "OPENCODE_MODEL": "leaked/model",
        "OPENCODE_DISABLE_PROJECT_CONFIG": "1", "OPENCODE_DISABLE_CLAUDE_CODE": "1",
        "OPENCODE_SERVER_PASSWORD": "leaked-pass", "OPENCODE_SESSION_ID": "ses_leaked",
        "OPENCODE_API_KEY": "inherited-key", "XDG_CONFIG_HOME": "C:/leaked/cfg", "XDG_DATA_HOME": "C:/leaked/data",
    }
    for k, v in leak.items():
        monkeypatch.setenv(k, v)
    alt = profiles.build_env("t", "l", None, "http://h", tool="opencode",
                             account_env=accounts.opencode_env("C:/hesap"))
    assert not any(k.upper().startswith("OPENCODE_") for k in alt), "miras OPENCODE_* sızmamalı"
    assert alt["XDG_CONFIG_HOME"].replace("\\", "/").endswith("C:/hesap/config")
    assert alt["XDG_DATA_HOME"].replace("\\", "/").endswith("C:/hesap/data")
    for k, v in leak.items():
        if k.startswith("XDG_"):
            continue
        assert k not in alt or alt[k] != v, k
    bos = profiles.build_env("t", "l", None, "http://h", tool="opencode")
    for k, v in leak.items():
        assert k not in bos or bos[k] != v, k
    assert not any(k.upper().startswith("OPENCODE_") for k in bos)
    # açıkça verilen profile_env/account_env korunur (hesap env'i öne geçer)
    explicit = profiles.build_env(
        "t", "l", None, "http://h", tool="opencode",
        profile_env={"OPENCODE_API_KEY": "profile-key", "OPENCODE_MODEL": "profile/model"},
        account_env={"OPENCODE_API_KEY": "account-key", "OPENCODE_PERMISSION": '{"*":"ask"}',
                     "OPENCODE_DISABLE_PROJECT_CONFIG": "1"},
    )
    assert explicit["OPENCODE_API_KEY"] == "account-key"
    assert explicit["OPENCODE_MODEL"] == "profile/model"
    assert explicit["OPENCODE_PERMISSION"] == '{"*":"ask"}'
    assert explicit["OPENCODE_DISABLE_PROJECT_CONFIG"] == "1"
    assert "OPENCODE_TEST_HOME" not in explicit and "OPENCODE_SESSION_ID" not in explicit
    assert "OPENCODE_TEST_HOME" in profiles.OPENCODE_HOME_VARS
    # hesap yokken ev aracı profilden türetilir
    assert profiles.home_tool_for("opencode", {"command": "pwsh", "args": ["opencode"]}, None) == "opencode"
    assert profiles.home_tool_for("pwsh", {"command": "pwsh", "args": ["-NoLogo"]}, None) is None
    assert profiles.home_tool_for("opencode", {"command": "pwsh"}, None) == "opencode"


def test_opencode_iki_hesap_xdg_cakismasi_kucuk_harf_ana_hesap_junction(tmp_path, monkeypatch):
    from types import SimpleNamespace

    home = tmp_path / "home"
    home.mkdir()
    def acc(i, env=None):
        return SimpleNamespace(id=i, tool="opencode", env=env or {})
    # küçük harfli anahtar (TOML elle düzenlenmiş) yakalanır
    same = str(home / ".opencode-x" / "data")
    with pytest.raises(ValueError, match="başka bir hesapta"):
        accounts._check_opencode_dirs_unique(
            (acc("a", {"XDG_DATA_HOME": same}), acc("b", {"xdg_data_home": same})), "b", home=home)
    # ana hesabın varsayılan XDG yolu (env yok) çakışma kümesine dahil
    with pytest.raises(ValueError, match="başka bir hesapta"):
        accounts._check_opencode_dirs_unique(
            (acc("opencode-ana"), acc("b", {"XDG_CONFIG_HOME": str(home / ".config").upper()})), "b", home=home)
    # normal ek hesap ana hesapla çakışmaz
    accounts._check_opencode_dirs_unique(
        (acc("opencode-ana"), acc("b", accounts.opencode_env(str(home / ".opencode-b")))), "b", home=home)
    # junction/symlink: hedef henüz yokken bile en yakın mevcut ebeveyn çözülür
    target = home / ".opencode-opencode3"
    target.mkdir()
    link = home / ".opencode-link"
    import subprocess
    subprocess.run(["cmd", "/c", "mklink", "/J", str(link), str(target)], check=True, capture_output=True)
    with pytest.raises(ValueError, match="başka bir hesapta"):
        accounts._check_opencode_dirs_unique(
            (acc("a", {"XDG_DATA_HOME": str(link / "data")}),
             acc("b", {"XDG_DATA_HOME": str(target / "data")})), "b", home=home)
    # N4: OPENCODE_CONFIG_DIR çakışmaları + <XDG_CONFIG_HOME>/opencode eşlemesi
    cfg_dir = str(home / ".opencode-x" / "config" / "opencode")
    with pytest.raises(ValueError, match="başka bir hesapta"):
        accounts._check_opencode_dirs_unique(
            (acc("a", {"OPENCODE_CONFIG_DIR": cfg_dir}), acc("b", {"opencode_config_dir": cfg_dir})), "b", home=home)
    with pytest.raises(ValueError, match="başka bir hesapta"):
        accounts._check_opencode_dirs_unique(
            (acc("a", {"OPENCODE_CONFIG_DIR": str(home / ".opencode-x" / "config" / "opencode")}),
             acc("b", {"XDG_CONFIG_HOME": str(home / ".opencode-x" / "config")})), "b", home=home)
    # N4: ~ ve %USERPROFILE% home parametresine göre genişler (ortam USERPROFILE'ı farklı olsa bile)
    monkeypatch.setenv("USERPROFILE", str(tmp_path / "baska-ev"))
    with pytest.raises(ValueError, match="başka bir hesapta"):
        accounts._check_opencode_dirs_unique(
            (acc("opencode-ana"), acc("b", {"OPENCODE_CONFIG_DIR": "~/.config/opencode"})), "b", home=home)
    with pytest.raises(ValueError, match="başka bir hesapta"):
        accounts._check_opencode_dirs_unique(
            (acc("opencode-ana"), acc("b", {"OPENCODE_CONFIG_DIR": "%USERPROFILE%\\.config\\opencode"})), "b", home=home)
    # N4: dangling junction (hedef henüz yok) da çözülür
    dangling = home / ".opencode-dangling"
    future = home / ".opencode-future"
    subprocess.run(["cmd", "/c", "mklink", "/J", str(dangling), str(future)], check=True, capture_output=True)
    assert not future.exists()
    with pytest.raises(ValueError, match="başka bir hesapta"):
        accounts._check_opencode_dirs_unique(
            (acc("a", {"XDG_DATA_HOME": str(dangling / "data")}),
             acc("b", {"XDG_DATA_HOME": str(future / "data")})), "b", home=home)


def _fake_template_service(tmp_path, profiles_map, opened=None, projects=None):
    import asyncio
    from types import SimpleNamespace

    from masa_daemon.templates import TemplateService

    class FakeDb:
        def __init__(self):
            self.s = {}
        def settings(self):
            return self.s
        def set_setting(self, k, v):
            self.s[k] = v

    async def fake_open(params, extra_env=None):
        (opened if opened is not None else []).append((params, extra_env))
        return "TERMINAL"

    cfg = SimpleNamespace(profiles=profiles_map, templates=(), chef_cwd=tmp_path / "yonetim")
    return TemplateService(cfg, FakeDb(), SimpleNamespace(open=fake_open), lambda: projects or {}), asyncio


def test_opencode_sablonda_mesru_istemler_ve_guvenli_prompt(tmp_path):
    import pytest as _pytest

    from masa_daemon import protocol as p
    from masa_daemon.ws_control import ControlError

    profiles_map = {
        "opencode-ilk": {"command": "pwsh", "requires": "opencode", "args": [
            "-NoLogo", "-Command", "Get-Command opencode.exe; Get-Command opencode.ps1; & $oc.Source --prompt $env:MASA_FIRST_PROMPT"]},
        "cmd-ilk": {"command": "cmd", "args": ["/c", "opencode.cmd $env:MASA_FIRST_PROMPT"]},
    }
    svc, asyncio = _fake_template_service(tmp_path, profiles_map)
    legit = [
        "Test kapsamını %90 üstüne çıkar.", "x > 0 ve y < 10 koşullarını kontrol et.",
        "`main.py` dosyasındaki `parse()` fonksiyonunu incele.",
        "A & B modüllerini karşılaştır.", "Çıktıyı JSON | YAML biçiminde özetle.",
        "React bileşenini a -> b şeklinde güncelle.", "Bütçe $500 olsun.",
        "Değeri $(echo x) gibi değil düz metin olarak yaz.", "Devir notunu oku ve özetle.",
    ]
    for i, text in enumerate(legit):
        out = asyncio.run(svc.save(p.TemplateSaveParams(label=f"m{i}", profile="opencode-ilk", where="project", prompt=text)))
        assert any(t.prompt == text for t in out.items if not t.builtin), text
    # güvenli pwsh 7 yolunda tek yasak: çift tırnak (powershell 5.1 argüman bölmesi)
    # .cmd shim kullanan profilde tam tehlikeli küme reddedilir (mevcut güvenlik korunur)
    for i, bad in enumerate(['a" & echo PWNED_rem', "a%USERNAME%", "a&b", "a|b", "a<b", "a>b", "a`b", "a$(echo x)"]):
        with _pytest.raises(ControlError):
            asyncio.run(svc.save(p.TemplateSaveParams(label=f"c{i}", profile="cmd-ilk", where="project", prompt=bad)))
    with _pytest.raises(ControlError):
        asyncio.run(svc.save(p.TemplateSaveParams(label="oc", profile="opencode-ilk", where="project",
                                                  prompt='Hata mesajını "bağlantı kesildi" olarak düzelt.')))


def test_opencode_ilk_proje_klasoru_ampersand_ve_karakterlerle_calisir(tmp_path):
    from masa_daemon import protocol as p

    opened = []
    proje = tmp_path / "a & b (c)"
    proje.mkdir()
    profiles_map = {"opencode-ilk": {"command": "pwsh", "requires": "opencode", "args": [
        "-NoLogo", "-Command", "Get-Command opencode.ps1; & $oc.Source --prompt $env:MASA_FIRST_PROMPT"]}}
    svc, asyncio = _fake_template_service(tmp_path, profiles_map, opened, {"p1": proje})
    svc.db.set_setting("launch_templates", [{
        "id": "u-amp", "label": "Amp", "profile": "opencode-ilk", "where": "project",
        "prompt": "x > 0 ve y < 10 koşullarında %90 oranında {proje} / {klasor} incele.",
    }])
    out = asyncio.run(svc.launch(p.TemplateLaunchParams(template_id="u-amp", project_id="p1")))
    assert out == "TERMINAL"
    text = opened[0][1]["MASA_FIRST_PROMPT"]
    assert "a & b (c)" in text and "%90" in text and "x > 0 ve y < 10" in text


def test_gercek_masa_toml_opencode_ilk_guvenli_kip_ve_mesru_istemler(tmp_path):
    from masa_daemon import protocol as p
    from masa_daemon.templates import _prompt_mode
    from masa_daemon.ws_control import ControlError

    cfg = config.load_config(REPO)
    spec = cfg.profiles["opencode-ilk"]
    assert _prompt_mode("opencode-ilk", spec) == "quote"  # N1: hata mesajındaki metin cmd sanılmasın
    # Y1: gerçek komut/argüman eşleşmesi; tırnaklı mesaj gövdesi taranmaz
    assert _prompt_mode("opencode-ilk", {"command": "pwsh", "args": ["-Command", "Write-Error 'x; .cmd shim'"]}) == "quote"
    for prof, sp in [
        ("x", {"command": "cmd", "args": ["/c", "opencode $env:MASA_FIRST_PROMPT"]}),
        ("x", {"command": "CMD.EXE", "args": ["/c", "opencode $env:MASA_FIRST_PROMPT"]}),
        ("opencode-ozel", {"command": "cmd.exe", "args": ["/c", "opencode $env:MASA_FIRST_PROMPT"]}),
        ("x", {"command": "opencode.bat", "args": ["$env:MASA_FIRST_PROMPT"]}),
        ("x", {"command": "pwsh", "args": ["-Command", "opencode.cmd $env:MASA_FIRST_PROMPT"]}),
    ]:
        assert _prompt_mode(prof, sp) == "cmd", (prof, sp)
    svc, asyncio = _fake_template_service(tmp_path, cfg.profiles)
    legit = [
        "Test kapsamını %90 üstüne çıkar.",
        "x > 0 ve y < 10 koşullarını kontrol et.",
        "`main.py` dosyasındaki `parse()` fonksiyonunu incele.",
        "A & B modüllerini karşılaştır.",
        "Çıktıyı JSON | YAML biçiminde özetle.",
        "React bileşenini a -> b şeklinde güncelle.",
        "Değeri $(echo x) gibi değil düz metin olarak yaz.",
        "Bütçe $500 olsun.",
    ]
    for i, text in enumerate(legit):
        out = asyncio.run(svc.save(p.TemplateSaveParams(label=f"gercek{i}", profile="opencode-ilk", where="project", prompt=text)))
        assert any(t.prompt == text for t in out.items if not t.builtin), text
    with pytest.raises(ControlError):
        asyncio.run(svc.save(p.TemplateSaveParams(label="tirnak", profile="opencode-ilk", where="project",
                                                  prompt='Hata mesajını "bağlantı kesildi" olarak düzelt.')))
    # & içeren proje klasörü render/launch'ta hata vermez
    opened = []
    proje = tmp_path / "a & b"
    proje.mkdir()
    svc2, asyncio2 = _fake_template_service(tmp_path, cfg.profiles, opened, {"p1": proje})
    svc2.db.set_setting("launch_templates", [{
        "id": "u-amp2", "label": "Amp2", "profile": "opencode-ilk", "where": "project",
        "prompt": "x > 0 ve y < 10 koşullarında {proje} klasörünü incele.",
    }])
    assert asyncio2.run(svc2.launch(p.TemplateLaunchParams(template_id="u-amp2", project_id="p1"))) == "TERMINAL"
    assert "a & b" in opened[0][1]["MASA_FIRST_PROMPT"]


def test_opencode_yalitim_oneki_ve_api_anahtari(monkeypatch):
    env = {"OPENCODE_CONFIG_DIR": "C:/cfg", "OPENCODE_API_KEY": "opencode-secret-value", "PATH": "x"}
    claude = yalitim.sirlari_ayikla(dict(env), "claude")
    assert "OPENCODE_CONFIG_DIR" in claude and "OPENCODE_API_KEY" in claude
    oc_env = dict(env)
    removed = yalitim.sirlari_ayikla(oc_env, "opencode")
    assert "OPENCODE_API_KEY" not in removed and oc_env["OPENCODE_API_KEY"] == "opencode-secret-value"
    duz = yalitim.sirlari_ayikla(dict(env), None)
    assert "OPENCODE_CONFIG_DIR" in duz and "OPENCODE_API_KEY" in duz


def test_opencode_account_add_kurulu_degilken_pwsh_doner(tmp_path, monkeypatch):
    import json
    from starlette.testclient import TestClient

    from conftest import write_term_toml
    from masa_daemon.app import create_app

    home = tmp_path / "home"
    home.mkdir()
    monkeypatch.setenv("USERPROFILE", str(home))
    root = tmp_path / "root"
    root.mkdir()
    write_term_toml(root)
    with (root / "masa.toml").open("a", encoding="utf-8") as f:
        f.write('[profiles.opencode-giris]\ncommand = "pwsh"\nargs = ["-NoLogo", "-NoExit", "-Command", "opencode auth login --standalone"]\nrequires = "opencode"\n')
    cfg = config.load_config(root, 8770)
    client = TestClient(create_app(cfg, "tok"), base_url="http://127.0.0.1:8770")
    headers = {"origin": "http://tauri.localhost", "host": "127.0.0.1:8770"}

    def call_add(which, label):
        monkeypatch.setattr(wiring.shutil, "which", lambda cmd: which)
        with client, client.websocket_connect("/ws/control", headers=headers) as ws:
            ws.send_json({"v": 1, "id": "1", "cmd": "hello", "data": {"token": "tok", "protocol_version": 1}})
            assert ws.receive_json()["ok"]
            ws.send_json({"v": 1, "id": "2", "cmd": "account.add", "data": {"tool": "opencode", "label": label}})
            while True:
                msg = ws.receive_json()
                if msg.get("id") == "2":
                    return msg

    res = call_add(None, "Okul")
    assert res["ok"], res
    assert res["data"]["login_profile"] == "pwsh"
    res2 = call_add("C:/bin/opencode.cmd", "Ev")
    assert res2["ok"] and res2["data"]["login_profile"] == "opencode-giris"


def test_opencode_yalitim_ve_algilama(monkeypatch, tmp_path):
    assert "opencode" in yalitim.AJAN_ARACLARI
    assert "opencode" in arac_algi.AI_CLI_TOOLS
    assert "opencode" in detect.WIZARD_TARGETS
    assert "opencode" in arac_algi._ROLE_PREFS["builder"]
    out = arac_algi.detect_tool("opencode", which_fn=lambda n: "C:/bin/opencode.cmd" if n == "opencode" else None,
                                version_fn=lambda p: "2.5.1")
    assert out["installed"] and out["version"] == "2.5.1" and out["kind"] == "ai_cli"
    assert arac_algi.detect_tool("opencode", which_fn=lambda n: None, version_fn=lambda p: "2.5.1")["installed"] is False
    with pytest.raises(ValueError):
        arac_algi.detect_tool("olmayan-saglayici")
    # bilinen yollar: yalnız gerçek dosyalar; PATH'te yoksa npm/ev adayları
    appdata, home = tmp_path / "appdata", tmp_path / "home"
    (appdata / "npm").mkdir(parents=True)
    (appdata / "npm" / "opencode.cmd").write_text("@echo off\n", encoding="utf-8")
    (home / ".local" / "bin").mkdir(parents=True)
    (home / ".local" / "bin" / "opencode.exe").write_text("x", encoding="utf-8")
    monkeypatch.setenv("APPDATA", str(appdata))
    monkeypatch.setenv("LOCALAPPDATA", str(tmp_path / "local"))
    monkeypatch.setenv("USERPROFILE", str(home))
    monkeypatch.setattr(detect.shutil, "which", lambda n: None)
    cands = [p.resolve() for p in detect.candidates("opencode")]
    assert appdata / "npm" / "opencode.cmd" in cands and home / ".local" / "bin" / "opencode.exe" in cands
    assert detect.MANUAL_URL["opencode"].startswith("https://opencode.ai/")


def test_opencode_protokol_literalleri_ve_bilinmeyen_reddi():
    from typing import get_args

    from masa_daemon import protocol as p

    s = p.AccountSummary(id="opencode-ana", label="Ana", tool="opencode")
    assert s.tool == "opencode" and s.logged_in is None
    assert p.AccountAddParams(tool="opencode").tool == "opencode"
    assert "opencode" in get_args(p.Provider)
    with pytest.raises(ValueError):
        p.AccountAddParams(tool="olmayan")
    with pytest.raises(ValueError):
        p.AccountSummary(id="x", label="X", tool="olmayan")
