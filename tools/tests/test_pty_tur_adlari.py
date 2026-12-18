"""terminal/pty.py: PtyProcess tür adı tanımlı olmalı ama pywinpty modül açılışında yüklenmemeli.

0.6.3'te `Pty.__init__(self, proc: PtyProcess)` tanımsız ada bakıyordu (ruff F821, kalite kapısı kırmızı).
Düzeltme adı yalnız TYPE_CHECKING altında içe aktarır; çalışma anında __getattr__ ile tembel yükleme sürer.
"""
from __future__ import annotations

import ast
from pathlib import Path

PTY = Path(__file__).resolve().parents[2] / "daemon" / "src" / "masa_daemon" / "terminal" / "pty.py"


def _agac() -> ast.Module:
    return ast.parse(PTY.read_text(encoding="utf-8"))


def test_ptyprocess_yalniz_type_checking_altinda_ice_aktarilir():
    agac = _agac()
    ust_duzey_winpty = [
        d for d in agac.body
        if isinstance(d, ast.ImportFrom) and d.module == "winpty"
    ]
    assert not ust_duzey_winpty, "pywinpty modül açılışında yüklenmemeli"
    tc_bloklari = [
        d for d in agac.body
        if isinstance(d, ast.If) and isinstance(d.test, ast.Name) and d.test.id == "TYPE_CHECKING"
    ]
    adlar = {
        a.asname or a.name
        for blok in tc_bloklari
        for d in blok.body
        if isinstance(d, ast.ImportFrom) and d.module == "winpty"
        for a in d.names
    }
    assert "PtyProcess" in adlar


def test_tembel_getattr_yuklemesi_duruyor():
    agac = _agac()
    assert any(isinstance(d, ast.FunctionDef) and d.name == "__getattr__" for d in agac.body)
