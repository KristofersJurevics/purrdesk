"""FastAPI uygulaması: /health, Host koruması, /ws/control, /ws/term/{id}. Plan §4.3."""

import logging
import os

from fastapi import FastAPI, Request, WebSocket
from fastapi.responses import JSONResponse

from . import DAEMON_VERSION, auth, hook_api, loglama, note_media_api, quota, tanilama, vault, wiring, ws_term
from . import protocol as p
from .config import Config
from .db.register import register_db
from .terminal.manager import TerminalManager
from .ws_control import ControlHub

LOG = logging.getLogger("masa.app")


def create_app(cfg: Config, token: str) -> FastAPI:
    app = FastAPI()
    hosts = auth.allowed_hosts(cfg.host, cfg.port)
    hub = ControlHub(token, hosts, DAEMON_VERSION)
    app.state.hub = hub
    app.state.config = cfg
    terminals = TerminalManager(cfg, hub)  # önce: kapanış kancalarında terminaller db.close()'dan önce kapanır
    terminals.register()
    app.state.terminals = terminals
    app.state.db = register_db(hub, cfg, media_token=token)
    diag = tanilama.setup_diag(app)  # 0.5.0: tanılama tablosu + diag.* komutları + günlük köprüsü
    if app.state.db.note_media_store is not None:
        note_media_api.setup(app, app.state.db.note_media_store, token)
    vault.setup(app, hub, cfg)
    hook_api.setup(app, hub, token)
    quota.setup(app, hub, token)  # P33: önce (wiring hesap listesine resmi kullanımı bağlar)
    wiring.wire(app)

    @app.middleware("http")
    async def host_guard(request: Request, call_next):
        # DNS rebinding koruması: her HTTP ucunda yalnız yerel Host; Origin varsa izinli olmalı
        if not auth.host_ok(request.headers, hosts):
            auth.record_login(False, "host_rejected")
            diag.record("WARNING", "http", "host_guard", message="host reddedildi", ok=False,
                        error_class="host_rejected", rate_limit=5)
            LOG.warning("HTTP host reddedildi", extra=loglama.log_ek(
                category="http", diag_name="host_guard", ok=False, error_class="host_rejected", diag_recorded=True))
            return JSONResponse({"detail": "host reddedildi"}, status_code=403)
        if not auth.origin_ok(request.headers):
            auth.record_login(False, "origin_rejected")
            diag.record("WARNING", "http", "host_guard", message="origin reddedildi", ok=False,
                        error_class="origin_rejected", rate_limit=5)
            LOG.warning("HTTP origin reddedildi", extra=loglama.log_ek(
                category="http", diag_name="host_guard", ok=False, error_class="origin_rejected", diag_recorded=True))
            return JSONResponse({"detail": "origin reddedildi"}, status_code=403)
        return await call_next(request)

    @app.get("/health")
    async def health() -> dict:
        return p.Health(ok=True, protocol_version=p.PROTOCOL_VERSION,
                        daemon_version=DAEMON_VERSION, pid=os.getpid()).model_dump()

    @app.websocket("/ws/control")
    async def control(ws: WebSocket) -> None:
        await hub.serve(ws)

    @app.websocket("/ws/term/{term_id}")
    async def term(ws: WebSocket, term_id: str) -> None:
        await ws_term.serve(ws, term_id, terminals)

    return app
