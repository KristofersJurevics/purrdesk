"""Yeniden oynatma sınırı: ilk ikili çerçeve = daha önce bir istemciye iletilmiş tampon (içindeki sorgular eski);
hiç iletilmemiş kuyruk ayrı ve canlı çerçevedir (yeni terminalde ConPTY'nin açılış sorgusu yanıt bekler)."""

import time

from conftest import ready
from masa_daemon.terminal import session as sessmod

DA1 = "\x1b[?1;2c"


def _emit(session, data: bytes) -> None:
    """PTY çıktısı gelmiş gibi: okuma iş parçacığının yaptığı demet + boşaltma."""
    def push() -> None:
        with session._lock:
            session._pending += data
        session._flush()
    session.loop.call_soon_threadsafe(push)


def _attach(live, tid):
    return live.attach(tid).ws


def _until(ws, needle: bytes) -> list[bytes]:
    out: list[bytes] = []
    deadline = time.monotonic() + 15
    while needle not in b"".join(out):
        assert time.monotonic() < deadline, out
        msg = ws.recv(timeout=15)
        if isinstance(msg, bytes):
            out.append(msg)
    return out


def test_hic_iletilmemis_cikti_replay_degil_canli_gider(live):
    tid = live.open()
    session = live.manager.get(tid).session
    _emit(session, b"YENI-SORGU")
    time.sleep(0.2)
    first, *rest = _until(_attach(live, tid), b"YENI-SORGU")
    assert first == sessmod.RESET
    assert b"YENI-SORGU" in b"".join(rest)


def test_yeniden_baglanista_eski_kisim_replay_kopukken_gelen_canli(live):
    tid = live.open()
    session = live.manager.get(tid).session
    ws = _attach(live, tid)
    _emit(session, b"ESKI-SORGU")
    _until(ws, b"ESKI-SORGU")
    ws.close()
    deadline = time.monotonic() + 10
    while session.clients and time.monotonic() < deadline:
        time.sleep(0.02)
    _emit(session, b"KOPUKKEN")
    time.sleep(0.2)
    first, *rest = _until(_attach(live, tid), b"KOPUKKEN")
    assert first.startswith(sessmod.RESET) and b"ESKI-SORGU" in first and b"KOPUKKEN" not in first
    assert b"ESKI-SORGU" not in b"".join(rest)


def test_halka_tampon_basi_kesilse_de_sinir_dogru(live):
    tid = live.open()
    session = live.manager.get(tid).session
    screen = live.attach(tid)
    ready(screen)  # kabuğun açılış çıktısı sayıma karışmasın
    time.sleep(0.5)
    session.ring.cap = 1000
    ws = screen.ws
    _emit(session, b"e" * 3000 + b"ESKI")
    _until(ws, b"ESKI")
    ws.close()
    deadline = time.monotonic() + 10
    while session.clients and time.monotonic() < deadline:
        time.sleep(0.02)
    _emit(session, "ş".encode() * 300 + b"YENI")
    time.sleep(0.2)
    old, new = session.replay()
    assert old.endswith(b"ESKI") and new == "ş".encode() * 300 + b"YENI"
    _emit(session, "ğ".encode() * 900 + b"SON")  # eski kısım tamponda hiç kalmadı
    time.sleep(0.2)
    old, new = session.replay()
    assert old == sessmod.RESET and new.endswith(b"SON") and new.decode("utf-8")


def test_cok_istemcide_otomatik_yaniti_yalniz_ilk_istemci_verir(live, monkeypatch):
    tid = live.open()
    session = live.manager.get(tid).session
    got: list[str] = []

    async def record(text: str) -> None:
        got.append(text)
    monkeypatch.setattr(session, "write", record)
    a, b = _attach(live, tid), _attach(live, tid)

    def expect(want: list[str]) -> None:
        deadline = time.monotonic() + 5
        while len(got) < len(want) and time.monotonic() < deadline:
            time.sleep(0.02)
        assert got == want
    b.send(DA1.encode())
    b.send(b"\x1b[?2026;2$y")
    b.send(b"\x1b]11;rgb:0000/0000/0000\x1b\\")
    b.send(b"\x1b[I")  # odak ve tuşlar her istemciden geçer
    b.send(b"b")
    expect(["\x1b[I", "b"])
    a.send(DA1.encode())
    expect(["\x1b[I", "b", DA1])
    a.close()
    deadline = time.monotonic() + 10
    while len(session.clients) > 1 and time.monotonic() < deadline:
        time.sleep(0.02)
    b.send(DA1.encode())
    expect(["\x1b[I", "b", DA1, DA1])


def test_ekran_disinda_bitmis_programin_sorgusu_donuste_canli_sayilmaz(live, monkeypatch):
    monkeypatch.setattr(sessmod, "STALE_QUERY_S", 0.3)
    tid = live.open()
    session = live.manager.get(tid).session
    ws = _attach(live, tid)
    _emit(session, b"ILK")
    _until(ws, b"ILK")
    ws.close()
    deadline = time.monotonic() + 10
    while session.clients and time.monotonic() < deadline:
        time.sleep(0.02)
    _emit(session, b"BITMIS-SORGU")
    time.sleep(0.6)
    _emit(session, b"TAZE-SORGU")
    first, *rest = _until(_attach(live, tid), b"TAZE-SORGU")
    assert b"BITMIS-SORGU" in first and b"TAZE-SORGU" not in first
    assert b"BITMIS-SORGU" not in b"".join(rest)


def test_hic_baglanilmamis_terminalde_acilis_sorgusu_beklese_de_canli_gider(live, monkeypatch):
    monkeypatch.setattr(sessmod, "STALE_QUERY_S", 0.1)
    tid = live.open()
    session = live.manager.get(tid).session
    _emit(session, b"ACILIS-SORGUSU")
    time.sleep(0.5)
    first, *rest = _until(_attach(live, tid), b"ACILIS-SORGUSU")
    assert first == sessmod.RESET and b"ACILIS-SORGUSU" in b"".join(rest)
