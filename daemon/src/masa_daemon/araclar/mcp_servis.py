"""MCP köprüsü servisi (0.5.0): `arac.mcp.{durum,plan,apply,remove}` komutları.

`mcp_baglama` saf katmanını kullanır; plan kimliği tek kullanımlık ve sürelidir (fastsh deseni), apply/remove
eşzamanlı yazımı kilitle serileştirir. `arac.mcp.remove` da tek kullanımlık `ayir` planı ister (onaysız yazım
yoktur). MCP salt-okuma token'ı bu komutları çağıramaz (`auth.READ_COMMANDS` listesine eklenmez).
"""

from __future__ import annotations

import asyncio
import secrets
import sys
import threading
import time
from pathlib import Path
from typing import Any

from .. import protocol as p
from ..ws_control import ControlError
from . import mcp_baglama as mb

PLAN_TTL_S = 300.0
PLAN_MAX = 16
_IZINLI_HATA = frozenset({"bad_request", "forbidden_path", "not_found", "confirm_required", "internal", "busy"})


def _cevir(exc: mb.McpBaglamaHatasi) -> ControlError:
    kod = exc.kod if exc.kod in _IZINLI_HATA else "internal"
    return ControlError(kod, exc.mesaj)


def _kisa(metin: str, sinir: int) -> str:
    return metin if len(metin) <= sinir else metin[: sinir - 1] + "…"


class McpServisi:
    def __init__(self, cfg: Any, *, home: Path | None = None, python: str | None = None,
                 script: Path | None = None) -> None:
        self.cfg = cfg
        self.home = home
        kok = Path(__file__).resolve().parents[4]
        self.python = python or sys.executable
        self.script = Path(script) if script is not None else kok / "tools" / "masa_mcp.py"
        self._plans: dict[str, tuple[mb.Degisiklik, float]] = {}
        self._plan_lock = threading.Lock()
        self._apply_lock = threading.Lock()

    def _hedefler(self) -> list[mb.Hedef]:
        return mb.hedefler(home=self.home, accounts=getattr(self.cfg, "accounts", ()), profiles=getattr(self.cfg, "profiles", {}))

    def _hedef(self, hedef_id: str) -> mb.Hedef:
        for h in self._hedefler():
            if h.id == hedef_id:
                return h
        raise ControlError("not_found", "bilinmeyen MCP hedefi")

    def _py_script(self) -> tuple[str, str]:
        """Bağlama için python mutlak ve var olan dosya, masa_mcp.py var olan betik olmalı."""
        py, script = str(self.python), str(self.script)
        ps = Path(py) if py else None
        if ps is None or not ps.is_absolute() or not ps.is_file():
            raise ControlError("bad_request", "python yolu geçerli değil (mutlak ve var olan dosya olmalı)")
        ss = Path(script)
        if not script or not ss.is_absolute() or not ss.is_file():
            raise ControlError("internal", "masa_mcp.py bulunamadı")
        return py, script

    def durum(self) -> p.McpDurum:
        py, script = str(self.python), str(self.script)
        satirlar: list[p.McpHedef] = []
        for h in self._hedefler():
            durum, neden = mb.durum(h, py, script)
            satirlar.append(p.McpHedef(
                id=_kisa(h.id, 80), agent=h.agent, etiket=_kisa(h.etiket, 160), hesap=_kisa(h.hesap, 64),
                yol=_kisa(str(h.yol), 1024), durum=durum, neden=_kisa(neden, 300), deneysel=h.deneysel))
        return p.McpDurum(hedefler=satirlar)

    def plan(self, params: p.McpPlanParams) -> p.McpPlan:
        hedef = self._hedef(params.hedef)
        if params.action == "bagla":
            py, script = self._py_script()
        else:  # ayır: python/betik dosyası artık olmasa da bayat kayıt kaldırılabilir
            py, script = str(self.python), str(self.script)
        try:
            degisiklik = mb.hesapla(hedef, params.action, py, script)
        except mb.McpBaglamaHatasi as exc:
            raise _cevir(exc) from None
        except RecursionError:
            raise ControlError("bad_request", "dosya aşırı iç içe değer içeriyor; dokunulmadı") from None
        pid = secrets.token_urlsafe(12)
        expires_wall = time.time() + PLAN_TTL_S  # yalnız arayüze (epoch ms); süre denetimi monotonic saatle
        expires = time.monotonic() + PLAN_TTL_S
        with self._plan_lock:
            simdi = time.monotonic()
            canli = sorted(((k, v) for k, v in self._plans.items() if v[1] > simdi), key=lambda kv: kv[1][1])
            self._plans = dict(canli[-(PLAN_MAX - 1):])
            self._plans[pid] = (degisiklik, expires)
        return p.McpPlan(plan_id=pid, hedef=hedef.id, agent=hedef.agent, etiket=_kisa(hedef.etiket, 160),
                         action=params.action, summary=_kisa(degisiklik.ozet, p.ARAC_SUMMARY_MAX),
                         deneysel=hedef.deneysel, expires_at=int(expires_wall * 1000))

    def _uygula_plan(self, degisiklik: mb.Degisiklik) -> p.McpApplyResult:
        try:
            sonuc = mb.uygula(degisiklik)
        except mb.McpBaglamaHatasi as exc:
            raise _cevir(exc) from None
        return p.McpApplyResult(ok=True, summary=_kisa(sonuc.ozet, p.ARAC_SUMMARY_MAX), durum=self.durum())

    def _pop_plan(self, plan_id: str) -> mb.Degisiklik:
        with self._plan_lock:
            kayit = self._plans.pop(plan_id, None)
        if kayit is None or kayit[1] < time.monotonic():
            raise ControlError("confirm_required", "önce plan önizlemesini alın (plan yok ya da süresi doldu)")
        return kayit[0]

    def apply(self, params: p.McpApplyParams) -> p.McpApplyResult:
        # Önce kilit: eşzamanlı ikinci istek "meşgul" alır ve geçerli planı tüketmez.
        if not self._apply_lock.acquire(blocking=False):
            raise ControlError("busy", "başka bir MCP bağlama işlemi sürüyor")
        try:
            return self._uygula_plan(self._pop_plan(params.plan_id))
        finally:
            self._apply_lock.release()

    def remove(self, params: p.McpRemoveParams) -> p.McpApplyResult:
        """Yalnız `ayir` planıyla çalışır: onaysız (plansız) kaldırma yoktur."""
        if not self._apply_lock.acquire(blocking=False):
            raise ControlError("busy", "başka bir MCP bağlama işlemi sürüyor")
        try:
            degisiklik = self._pop_plan(params.plan_id)
            if degisiklik.action != "ayir":
                raise ControlError("confirm_required", "önce ayırma planı alın (bağlama planı remove ile çalışmaz)")
            return self._uygula_plan(degisiklik)
        finally:
            self._apply_lock.release()


def _threaded(fn: Any) -> Any:
    async def run(params: Any) -> Any:
        return await asyncio.to_thread(fn, params)
    return run


def setup_mcp(app: Any) -> McpServisi:
    svc = McpServisi(app.state.config)
    hub = app.state.hub
    hub.register("arac.mcp.durum", _threaded(lambda _p: svc.durum()))
    hub.register("arac.mcp.plan", _threaded(svc.plan))
    hub.register("arac.mcp.apply", _threaded(svc.apply))
    hub.register("arac.mcp.remove", _threaded(svc.remove))
    app.state.mcp = svc
    return svc
