"""Veritabanını ControlHub'a bağlar: settings.get/set, activity.list, snapshot.settings, olaylar."""

import json

from .. import protocol as p
from ..config import DEFAULT_ROOT, Config
from ..ws_control import ControlError, ControlHub
from .store import Database, SafeModeError

MAX_VALUE_BYTES = 64 * 1024
MAX_KEY_LEN = 128
MIGRATIONS_DIR = DEFAULT_ROOT / "migrations"  # kodla birlikte gelir; --root'tan bağımsız


def register_db(hub: ControlHub, cfg: Config) -> Database:
    db = Database(cfg.data_dir / "masa.db", MIGRATIONS_DIR, cfg.data_dir / "backups")
    db.on_activity = lambda item: hub.publish("activity.appended", item)

    def settings_set(params: p.SettingsSetParams) -> None:
        if params.key.startswith("_"):
            raise ControlError("bad_request", "ayar anahtarı '_' ile başlayamaz")
        if len(params.key) > MAX_KEY_LEN:
            raise ControlError("bad_request", "ayar anahtarı çok uzun")
        try:
            size = len(json.dumps(params.value, allow_nan=False))
        except ValueError:
            raise ControlError("bad_request", "ayar değeri NaN/Infinity içeremez") from None
        if size > MAX_VALUE_BYTES:
            raise ControlError("bad_request", "ayar değeri çok büyük")
        try:
            db.set_setting(params.key, params.value)
        except SafeModeError:
            raise ControlError("internal", "veritabanı güvenli kipte, ayar kaydedilmedi") from None

    hub.register("settings.get", lambda _params: p.SettingsValues(values=db.settings()), blocking=True)
    hub.register("settings.set", settings_set, blocking=True)
    hub.register("activity.list", lambda q: p.ActivityList(items=db.list_activity(q.project_id, q.before, q.limit)), blocking=True)
    hub.register_snapshot("settings", db.settings)
    hub.register_snapshot("safe_mode", lambda: bool(db.safe_mode))
    hub.shutdown_hooks.append(lambda _kill: db.close())
    return db
