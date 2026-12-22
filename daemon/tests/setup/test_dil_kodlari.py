"""Dil denetimi 04: daemon makine okunur kod + parametre döndürür; ham Türkçe ileti yedek kalır."""
from __future__ import annotations

import asyncio
import json
from pathlib import Path
from types import SimpleNamespace

import pytest

from masa_daemon.setup import vault_init as vi
from masa_daemon.setup.service import SetupService
from masa_daemon.ws_control import ControlError


def test_vault_init_hata_kodu_ve_parametre() -> None:
    with pytest.raises(vi.VaultInitError) as ei:
        vi.validate_vault_path("D:Notlar", "Vault")
    assert ei.value.code == "path_not_absolute" and ei.value.params == {"what": "Vault"}
    assert "tam yol" in str(ei.value)

    with pytest.raises(vi.VaultInitError) as ei2:
        vi.resolve_subfolder(Path.cwd(), "../kacis")
    assert ei2.value.code == "invalid_subfolder"


def test_inspect_onedrive_kodu(tmp_path: Path) -> None:
    od = tmp_path / "OneDrive - Kisisel" / "Vault"
    od.mkdir(parents=True)
    res = vi.inspect_vault(od)
    assert res.is_onedrive and res.onedrive_code == "onedrive_warning" and res.onedrive_params == {}
    assert res.onedrive_warning and "OneDrive" in res.onedrive_warning


def test_setup_notu_ve_ilerleme_kodu(tmp_path: Path) -> None:
    def detect(target: str) -> dict:
        if target == "claude":
            return {"state": "eski", "version": "1.0.0", "path": "C:/x/claude.exe"}
        return {"state": "kurulu", "version": "2.0.0", "path": "C:/x/agy.exe"}

    marker = tmp_path / "runtime" / "setup-running.json"
    marker.parent.mkdir(parents=True)
    marker.write_text(json.dumps({"target": "agy"}), encoding="utf-8")
    hub = SimpleNamespace(publish=lambda *_: None, register=lambda *_: None)
    svc = SetupService(hub, tmp_path, detect=detect)
    st = svc.status()
    claude = next(t for t in st.tools if t.target == "claude")
    assert claude.note_code == "outdated" and claude.note and "Sürüm eski" in claude.note
    recovered = svc.last["agy"]
    assert recovered.message_code == "interrupted" and recovered.message and "yarıda kaldı" in recovered.message


def test_control_error_makine_kodu_tasir(tmp_path: Path) -> None:
    hub = SimpleNamespace(publish=lambda *_: None, register=lambda *_: None)
    cfg = SimpleNamespace(root=tmp_path, data_dir=tmp_path / "data")
    svc = SetupService(hub, tmp_path / "data", config=cfg)
    with pytest.raises(ControlError) as ei:
        asyncio.run(svc.cmd_configure(SimpleNamespace(vault_root="D:Notlar", code_root=None)))
    assert ei.value.code == "bad_request"
    assert ei.value.message_code == "path_not_absolute" and ei.value.message_params == {"what": "Vault"}
