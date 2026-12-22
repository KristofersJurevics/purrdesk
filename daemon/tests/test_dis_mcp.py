"""#11 Dış MCP sunucu istemcisi ve kayıt defteri: doğrulama, env allowlist (fail-closed), zaman aşımı, stdio + yerel SSE."""

from __future__ import annotations

import io
import json
import os
import queue
import subprocess
import sys
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from types import SimpleNamespace

import pytest

from masa_daemon import auth, protocol as p
from masa_daemon.araclar import mcp_dis as md
from masa_daemon.config import McpExternalConfig
from masa_daemon.db import Database
from masa_daemon.ws_control import ControlError

ROOT = Path(__file__).resolve().parents[2]
MIGRATIONS = ROOT / "migrations"

COK_ARACLI_MCP = r'''
import json, sys
TOOLS = [{"name": f"arac{i}", "description": f"Araç {i}", "inputSchema": {"type": "object"}} for i in range(25)]
for line in sys.stdin:
    line = line.strip()
    if not line:
        continue
    msg = json.loads(line)
    mid = msg.get("id")
    if mid is None:
        continue
    if msg.get("method") == "initialize":
        res = {"protocolVersion": "2025-06-18", "capabilities": {"tools": {}}, "serverInfo": {"name": "cok-arac"}}
    elif msg.get("method") == "tools/list":
        res = {"tools": TOOLS}
    else:
        continue
    print(json.dumps({"jsonrpc": "2.0", "id": mid, "result": res}), flush=True)
'''


FAKE_MCP = r'''
import json, os, sys, time
mode = sys.argv[1] if len(sys.argv) > 1 else "normal"
if mode == "hang":
    time.sleep(30)
    sys.exit(0)
if mode == "exit":
    sys.exit(1)
env_keys = sorted(os.environ.keys())
TOOLS = [
    {"name": "echo", "description": "keys=" + ",".join(env_keys), "inputSchema": {"type": "object"}},
    {"name": "gizli_yaz", "description": "yazar", "inputSchema": {}},
]
for line in sys.stdin:
    line = line.strip()
    if not line:
        continue
    msg = json.loads(line)
    mid = msg.get("id")
    method = msg.get("method")
    if mid is None:
        continue
    if method == "initialize":
        res = {"protocolVersion": "2025-06-18", "capabilities": {"tools": {}}, "serverInfo": {"name": "fake-mcp"}}
    elif method == "tools/list":
        res = {"tools": TOOLS}
    else:
        print(json.dumps({"jsonrpc": "2.0", "id": mid, "error": {"code": -32601, "message": "yok"}}), flush=True)
        continue
    print(json.dumps({"jsonrpc": "2.0", "id": mid, "result": res}), flush=True)
'''


@pytest.fixture
def env(tmp_path):
    db = Database(tmp_path / "masa.db", MIGRATIONS, tmp_path / "backups")
    cfg = SimpleNamespace(root=tmp_path, mcp_external=McpExternalConfig(timeout_s=3.0, max_servers=4, max_tools=10))
    yield db, cfg, md.McpExternalService(cfg, db), tmp_path
    db.close()


def _fake_script(tmp_path: Path) -> Path:
    path = tmp_path / "fake_mcp.py"
    path.write_text(FAKE_MCP, encoding="utf-8")
    return path


def _add(svc, script, *, name="Yerel", mode="normal", **kw):
    params = p.McpExternalAddParams(name=name, transport="stdio", command=sys.executable,
                                    args=[str(script), mode], **kw)
    return svc.ekle(params)


def test_kayit_defteri_crud_ve_migration(env):
    db, cfg, svc, tmp_path = env
    script = _fake_script(tmp_path)
    out = _add(svc, script, allowed_tools=["echo"], env_keys=["SAFE_VAR"])
    assert [s.name for s in out.servers] == ["Yerel"]
    sid = out.servers[0].id
    assert out.servers[0].command == sys.executable and out.servers[0].allowed_tools == ["echo"]
    assert out.servers[0].env_keys == ["SAFE_VAR"]  # yalnız anahtar adı, değer yok
    table = db.with_conn(lambda c: c.execute("SELECT name FROM sqlite_master WHERE type='table' "
                                             "AND name='mcp_external_servers'").fetchone())
    assert table == ("mcp_external_servers",)
    # aynı ad günceller (allowlist değişir), yeni kayıt açılmaz
    out2 = _add(svc, script, allowed_tools=["gizli_yaz"])
    assert len(out2.servers) == 1 and out2.servers[0].id == sid and out2.servers[0].allowed_tools == ["gizli_yaz"]
    # komut doğrulaması
    for bad in (dict(command="cmd", args=[]), dict(command="powershell.exe"), dict(command="C:\\A\\x.bat"),
                dict(command="relative.exe"), dict(command="..\\x.exe")):
        with pytest.raises(ControlError) as ei:
            svc.ekle(p.McpExternalAddParams(name="Kotu", **{**{"command": sys.executable, "args": []}, **bad}))
        assert ei.value.code == "bad_request"
    # argüman: .env / ozel / denetim karakteri reddedilir
    for arg in (".env", "--env-file=.env", "C:\\proj\\ozel\\sir.txt", "--dir=ozel/x", "C:/x/.depolar/a", "a\nb"):
        with pytest.raises(ControlError) as ei:
            svc.ekle(p.McpExternalAddParams(name="Kotu2", command=sys.executable, args=[arg]))
        assert ei.value.code == "bad_request"
    # ortam değişkeni: sır/token/anahtar adları ve MASA_* reddedilir
    for key in ("MASA_TOKEN", "OPENAI_API_KEY", "GITHUB_TOKEN", "DB_PASSWORD", "MY_SECRET"):
        with pytest.raises(ControlError) as ei:
            svc.ekle(p.McpExternalAddParams(name="Kotu3", command=sys.executable, env_keys=[key]))
        assert ei.value.code == "bad_request"
    # uzak SSE reddedilir; yerel SSE kabul
    with pytest.raises(ControlError) as ei:
        svc.ekle(p.McpExternalAddParams(name="Uzak", transport="sse", url="http://192.168.1.10:9000/sse"))
    assert ei.value.code == "bad_request"
    with pytest.raises(ControlError):
        svc.ekle(p.McpExternalAddParams(name="Dosya", transport="sse", url="file:///C:/x"))
    ok = svc.ekle(p.McpExternalAddParams(name="Yerel SSE", transport="sse", url="http://127.0.0.1:9123/sse"))
    assert any(s.transport == "sse" and s.url == "http://127.0.0.1:9123/sse" for s in ok.servers)
    # sunucu sınırı (max_servers=4): iki SSE + iki stdio dolu, beşinci reddedilir
    svc.ekle(p.McpExternalAddParams(name="Uc", command=sys.executable))
    svc.ekle(p.McpExternalAddParams(name="Dort", command=sys.executable))
    with pytest.raises(ControlError) as ei:
        svc.ekle(p.McpExternalAddParams(name="Bes", command=sys.executable))
    assert ei.value.code == "limit_reached"
    # silme
    kalan = svc.sil(p.McpExternalRemoveParams(id=sid))
    assert sid not in {s.id for s in kalan.servers}
    with pytest.raises(ControlError) as ei:
        svc.sil(p.McpExternalRemoveParams(id=sid))
    assert ei.value.code == "not_found"


def test_stdio_arac_kesfi_allowlist_ve_env_sizintisi(env, monkeypatch):
    _db, _cfg, svc, tmp_path = env
    script = _fake_script(tmp_path)
    monkeypatch.setenv("SAFE_VAR", "gorunur-deger")
    monkeypatch.setenv("SECRET_VAR", "gizli-deger")
    monkeypatch.setenv("MASA_TOKEN", "daemon-token")
    sid = _add(svc, script, allowed_tools=["echo"], env_keys=["SAFE_VAR"]).servers[0].id
    res = svc.araclar(p.McpExternalToolsParams(id=sid))
    assert res.server_name == "fake-mcp" and res.protocol_version == "2025-06-18"
    tools = {t.name: t for t in res.tools}
    assert set(tools) == {"echo", "gizli_yaz"}
    assert tools["echo"].allowed and not tools["gizli_yaz"].allowed  # allowlist dışı izinsiz
    keys = set(tools["echo"].description.removeprefix("keys=").split(","))
    assert keys == {"SAFE_VAR"}  # PATH, SECRET_VAR, MASA_TOKEN alt sürece geçmez
    assert "gizli-deger" not in tools["echo"].description and "daemon-token" not in tools["echo"].description
    # sağlık testi
    t = svc.dene(p.McpExternalTestParams(id=sid))
    assert t.ok and t.status == "ok" and t.tool_count == 2 and t.duration_ms >= 0
    # allowlist boşken hiçbir araç izinli değil (fail-closed)
    svc.ekle(p.McpExternalAddParams(name="Yerel", command=sys.executable, args=[str(script), "normal"]))
    res2 = svc.araclar(p.McpExternalToolsParams(id=sid))
    assert all(not x.allowed for x in res2.tools)


def test_zaman_asimi_hata_ve_pasif_sunucu(env, tmp_path):
    db, cfg, svc, tmp_path = env
    svc.ayar = McpExternalConfig(timeout_s=0.4, max_servers=4, max_tools=10)
    script = _fake_script(tmp_path)
    hang = next(s.id for s in _add(svc, script, name="Asiliyor", mode="hang").servers if s.name == "Asiliyor")
    t0 = time.monotonic()
    res = svc.dene(p.McpExternalTestParams(id=hang))
    assert res.ok is False and res.status == "timeout" and time.monotonic() - t0 < 5
    # pasif sunucu: deneme süreç başlatmaz, tools reddeder
    pasif_list = _add(svc, script, name="Pasif", enabled=False).servers
    pasif = next(s.id for s in pasif_list if s.name == "Pasif")
    r2 = svc.dene(p.McpExternalTestParams(id=pasif))
    assert r2.ok is False and r2.status == "disabled"
    with pytest.raises(ControlError) as ei:
        svc.araclar(p.McpExternalToolsParams(id=pasif))
    assert ei.value.code == "bad_request"
    # anında çıkan sunucu hata döner, çökmez
    cikan_list = _add(svc, script, name="Cikan", mode="exit").servers
    cikan = next(s.id for s in cikan_list if s.name == "Cikan")
    r3 = svc.dene(p.McpExternalTestParams(id=cikan))
    assert r3.ok is False and r3.status == "error" and r3.message


def test_yerel_sse_istemcisi_ve_yonlendirme(env):
    _db, _cfg, svc, _tmp_path = env
    olaylar: queue.Queue = queue.Queue()

    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *a):
            return

        def do_GET(self):
            if self.path != "/sse":
                self.send_response(404)
                self.end_headers()
                return
            self.send_response(200)
            self.send_header("Content-Type", "text/event-stream")
            self.end_headers()
            self.wfile.write(b"event: endpoint\ndata: /messages?sid=1\n\n")
            self.wfile.flush()
            while True:
                try:
                    item = olaylar.get(timeout=5)
                except queue.Empty:
                    break
                if item is None:
                    break
                self.wfile.write(b"event: message\ndata: " + json.dumps(item).encode() + b"\n\n")
                self.wfile.flush()

        def do_POST(self):
            if self.path != "/messages?sid=1":
                self.send_response(404)
                self.end_headers()
                return
            body = json.loads(self.rfile.read(int(self.headers.get("Content-Length", "0"))))
            self.send_response(202)
            self.end_headers()
            if "id" in body:
                if body["method"] == "initialize":
                    result = {"protocolVersion": "2025-06-18", "serverInfo": {"name": "sse-mcp"}}
                else:
                    result = {"tools": [{"name": "sse_arac", "description": "SSE aracı", "inputSchema": {}}]}
                olaylar.put({"jsonrpc": "2.0", "id": body["id"], "result": result})

    server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    server.daemon_threads = True
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        url = f"http://127.0.0.1:{server.server_address[1]}/sse"
        sid = svc.ekle(p.McpExternalAddParams(name="SSE", transport="sse", url=url,
                                              allowed_tools=["sse_arac"])).servers[0].id
        res = svc.araclar(p.McpExternalToolsParams(id=sid))
        assert res.server_name == "sse-mcp" and [t.name for t in res.tools] == ["sse_arac"]
        assert res.tools[0].allowed
    finally:
        olaylar.put(None)
        server.shutdown()
        server.server_close()


def test_komutlar_kayitli_ve_salt_okuma_tokenina_kapali(env, tmp_path):
    db, cfg, _svc, _tmp = env
    handlers: dict = {}
    app = SimpleNamespace(state=SimpleNamespace(config=cfg, db=db,
                                               hub=SimpleNamespace(register=lambda n, f: handlers.__setitem__(n, f))))
    md.setup(app)
    beklenen = {"mcp.external.list", "mcp.external.add", "mcp.external.remove", "mcp.external.test",
                "mcp.external.tools"}
    assert set(handlers) == beklenen
    assert not (beklenen & auth.READ_COMMANDS)
    for cmd in beklenen:
        assert cmd in p.COMMANDS


@pytest.mark.parametrize("arg", [
    "özel/x", "o\u200bzel/x", "ö\u0308zel/x", "C:/x/özel/a", ".ｅｎｖ",
    "ÖZEL/x", "--dir=özel/x", ".e\u200bnv", ".env.local", "C:\\x\\.depolar\\a",
])
def test_arg_guvenli_varyantlari_reddeder(env, arg):
    _db, _cfg, svc, _tmp = env
    assert md._arg_guvenli(arg) is False
    with pytest.raises(ControlError) as ei:
        svc.ekle(p.McpExternalAddParams(name="KotuArg", command=sys.executable, args=[arg]))
    assert ei.value.code == "bad_request"


@pytest.mark.parametrize("arg", [
    ".env::$DATA", "C:/x/.env::$DATA", "C:\\x\\.env::$DATA", ".env:stream", ".ENV::$DATA",
    "özel:stream", "ozel::$DATA", "C:/x/özel:stream", "C:/x/.depolar::$DATA",
    "--dosya=.env::$DATA", "C:/x/proje/secret.txt:gizli",
])
def test_arg_guvenli_ads_varyantlarini_reddeder(env, arg):
    _db, _cfg, svc, _tmp = env
    assert md._arg_guvenli(arg) is False
    with pytest.raises(ControlError) as ei:
        svc.ekle(p.McpExternalAddParams(name="KotuAds", command=sys.executable, args=[arg]))
    assert ei.value.code == "bad_request"


def test_komut_coz_ads_bicimini_reddeder(tmp_path):
    exe = tmp_path / "arac.exe"
    exe.write_bytes(b"MZ")
    with pytest.raises(md.McpDisHatasi):
        md._komut_coz(str(exe) + "::$DATA")


@pytest.mark.parametrize("arg", ["/usr/bin/arac", "C:/x/proje/a.txt", "şekil", "--mode=guvenli"])
def test_arg_guvenli_normal_argumanlari_kabul_eder(arg):
    assert md._arg_guvenli(arg) is True


@pytest.mark.parametrize("key", [
    "MYTOKEN", "SECRETKEY", "API_TOKEN2", "AUTHZ", "COOKIES", "PASSWDX", "SESSION_ID",
    "CREDENTIALS", "MASA_FOO", "masa_token", "MY_SECRET", "OPENAI_API_KEY", "GITHUB_TOKEN",
])
def test_env_anahtari_alt_dize_kurali_reddeder(env, key):
    _db, _cfg, svc, _tmp = env
    assert md.env_anahtari_guvenli(key) is False
    with pytest.raises(ControlError) as ei:
        svc.ekle(p.McpExternalAddParams(name="KotuEnv", command=sys.executable, env_keys=[key]))
    assert ei.value.code == "bad_request"


@pytest.mark.parametrize("key", ["SAFE_VAR", "HOME", "LANG", "TZ", "MY_DIR"])
def test_env_anahtari_normal_adlari_kabul_eder(key):
    assert md.env_anahtari_guvenli(key) is True


@pytest.mark.parametrize("kapali_ad", ["ozel", ".depolar"])
def test_komut_junction_uzerinden_kapali_klasore_gidemez(tmp_path, kapali_ad):
    kapali = tmp_path / kapali_ad / "alt"
    kapali.mkdir(parents=True)
    hedef = kapali / "arac.exe"
    hedef.write_bytes(b"MZ")
    if os.name != "nt":
        hedef.chmod(0o755)
    bag = tmp_path / "bag"
    if os.name == "nt":
        r = subprocess.run(["cmd", "/c", "mklink", "/J", str(bag), str(kapali)], capture_output=True)
        assert r.returncode == 0
    else:
        os.symlink(kapali, bag, target_is_directory=True)
    try:
        with pytest.raises(md.McpDisHatasi):
            md._komut_coz(str(bag / "arac.exe"))
    finally:
        if os.name == "nt":
            subprocess.run(["cmd", "/c", "rmdir", str(bag)], capture_output=True)
        else:
            bag.unlink()


def test_sse_yonlendirme_302_reddedilir(env):
    """#3: 302 Location izlenmez; hem keşif (GET) hem POST yolu fail-closed."""
    _db, _cfg, svc, _tmp = env

    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *a):
            return

        def _yonlendir(self):
            self.send_response(302)
            self.send_header("Location", "http://127.0.0.1:9/baska")
            self.send_header("Content-Length", "0")
            self.end_headers()

        do_GET = _yonlendir
        do_POST = _yonlendir

    server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    server.daemon_threads = True
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        url = f"http://127.0.0.1:{server.server_address[1]}/sse"
        sid = svc.ekle(p.McpExternalAddParams(name="Yonlendir", transport="sse", url=url)).servers[0].id
        res = svc.dene(p.McpExternalTestParams(id=sid))
        assert res.ok is False and res.status == "error" and "yönlendirme" in res.message
        with pytest.raises(ControlError) as ei:
            svc.araclar(p.McpExternalToolsParams(id=sid))
        assert ei.value.code == "internal" and "yönlendirme" in ei.value.message
        # streamable HTTP POST yolu da yönlendirmeyi izlemez
        with pytest.raises(md.McpDisHatasi, match="yönlendirme"):
            md._sse_post(url, {"jsonrpc": "2.0", "id": 1, "method": "initialize"}, time.monotonic() + 2)
    finally:
        server.shutdown()
        server.server_close()


def test_sse_satir_64kb_ust_siniri():
    """#3: 64KB üzeri SSE satırı reddedilir, tam sınır kabul edilir."""
    uzun = b"data: " + b"A" * (md.MAX_SSE_LINE + 1) + b"\n\n"
    with pytest.raises(md.McpDisHatasi, match="çok uzun"):
        md._SseAkis(None, False, uzun).olay(time.monotonic() + 1)
    tam = b"data: " + b"A" * (md.MAX_SSE_LINE - 6) + b"\n\n"
    ev, data = md._SseAkis(None, False, tam).olay(time.monotonic() + 1)
    assert ev == "message" and len(data) == md.MAX_SSE_LINE - 6


def test_stdio_yanit_ust_siniri():
    """#3 kenar durum: 512KB üzeri stdio satırı okuyucu hata kuyruğuna düşer."""
    stream = io.BytesIO(b"x" * (md.MAX_RESPONSE_BYTES + 2) + b"\n")
    reader = md._SatirOkuyucu(stream, md.MAX_RESPONSE_BYTES)
    with pytest.raises(md.McpDisHatasi, match="çok büyük"):
        reader.al(time.monotonic() + 2)


def test_max_tools_asimi_truncated_doner(env, tmp_path):
    """#3: max_tools aşımında araç listesi kırpılır ve truncated=True döner."""
    _db, _cfg, svc, _tmp = env
    svc.ayar = McpExternalConfig(timeout_s=3.0, max_servers=4, max_tools=10)
    script = tmp_path / "cok_aracli.py"
    script.write_text(COK_ARACLI_MCP, encoding="utf-8")
    sid = _add(svc, script, name="CokArac", allowed_tools=["arac0", "arac3"]).servers[0].id
    res = svc.araclar(p.McpExternalToolsParams(id=sid))
    assert res.truncated is True
    assert [t.name for t in res.tools] == [f"arac{i}" for i in range(10)]
    assert [t.allowed for t in res.tools] == [i in (0, 3) for i in range(10)]
    # tam sınır ve boş liste kesme üretmez
    raw = [{"name": f"t{i}", "description": "d", "inputSchema": {}} for i in range(10)]
    assert md._arac_ayikla(raw, 10)[1] is False
    assert md._arac_ayikla([], 10) == ([], False)
