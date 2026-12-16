"""Kimlik ve sınır denetimleri: token, Host, Origin. Plan §4.3, §4.8.

Origin'siz WebSocket isteği KABUL edilir (bilinçli karar): tarayıcılar Origin'i her zaman yollar ve
başka bir siteden gelen istek Origin taşıdığı için reddedilir; Origin'siz istek yalnız aynı makinedeki
tarayıcı dışı bir süreçten (betik, test) gelebilir ve o süreç zaten güvenilir sınırın içindedir.
Token yine zorunludur, yani Origin'siz istek tek başına bir yetki vermez.
"""

import secrets
import threading
from collections.abc import Mapping

ALLOWED_ORIGINS = frozenset({
    "http://tauri.localhost",
    "https://tauri.localhost",
    "http://127.0.0.1:5173",
})


# P31: 'oku' kapsamlı token (MCP sunucusu) yalnız bu komutları çağırabilir; gerisi reddedilir.
READ_COMMANDS = frozenset({
    "snapshot", "project.get", "activity.list",
    "history.search", "history.sessions", "history.session",
    "search.global",
})
READ_COMMANDS = READ_COMMANDS | {"panel.list", "panel.get"}  # F3-1
READ_COMMANDS = READ_COMMANDS | {
    "browser.visit.recent", "browser.visit.search",
    "browser.exclusions.get", "browser.page.shared",
    "browser.agent.exec",  # Ayarlar > Tarayıcı'daki izin kapalıysa daemon fail-closed reddeder
}  # P49 + v0.3 tarayıcı ajan kontrolü
READ_COMMANDS = READ_COMMANDS | {"component.list"}  # U7
# W2-H + H2: ajan kasadan yalnız meta görür (kilit durumu, kayıt var/yok, site adı) ve kullanıcı onaylı doldurma isteği gönderebilir; şifre asla dönmez
READ_COMMANDS = READ_COMMANDS | {"kasa.status", "kasa.lookup", "kasa.fill.request"}
# Başsız sayfa okuma (Obscura): Ayarlar > Araçlar'daki izin kapalıysa daemon fail-closed reddeder
READ_COMMANDS = READ_COMMANDS | {"arac.obscura.status", "arac.obscura.fetch"}
# 0.5.0 Fırsat #4: yerel kullanım/maliyet yalnız üst veri (token, maliyet, zaman); salt-okuma token'ı çağırabilir
READ_COMMANDS = READ_COMMANDS | {"quota.local"}


def new_token() -> str:
    return secrets.token_urlsafe(32)


# 0.5.0: giriş (hello el sıkışma) sayaçları. Token değeri hiçbir zaman saklanmaz/yazılmaz; yalnız sonuç + neden sayılır.
_LOGIN_LOCK = threading.Lock()
_LOGIN: dict[str, int] = {
    "ok": 0, "fail": 0, "timeout": 0, "bad_request": 0, "invalid_token": 0, "version_mismatch": 0,
    "host_rejected": 0, "origin_rejected": 0, "read_ok": 0, "write_ok": 0,
}


def record_login(ok: bool, reason: str = "") -> None:
    """hello sonucunu sayar. `reason`: timeout/bad_request/invalid_token/version_mismatch/host_rejected/
    origin_rejected ya da başarı için write/read (kapsam). Girdi kısa anahtara indirgenir; serbest metin saklanmaz."""
    with _LOGIN_LOCK:
        if ok:
            _LOGIN["ok"] += 1
            _LOGIN["write_ok" if reason != "read" else "read_ok"] += 1
        else:
            # Hem neden sayacı hem toplam başarısız giriş sayacı artar.
            _LOGIN["fail"] += 1
            key = reason if reason in _LOGIN and reason != "fail" else "fail"
            if key != "fail":
                _LOGIN[key] += 1


def login_stats() -> dict[str, int]:
    with _LOGIN_LOCK:
        return dict(_LOGIN)


def allowed_hosts(host: str, port: int) -> frozenset[str]:
    return frozenset({f"{host}:{port}"})


def host_ok(headers: Mapping[str, str], hosts: frozenset[str]) -> bool:
    return headers.get("host", "") in hosts


def origin_ok(headers: Mapping[str, str]) -> bool:
    origin = headers.get("origin")
    return origin is None or origin in ALLOWED_ORIGINS


def token_ok(given: str, expected: str) -> bool:
    return secrets.compare_digest(given.encode(), expected.encode())
