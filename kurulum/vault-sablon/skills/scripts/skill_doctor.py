"""Skill sağlık kontrolü. Yalnız okur. Çıkış: 0 temiz, 1 uyarı, 2 hata.
Kullanım: python skills/scripts/skill_doctor.py"""
import json, os, re, sys
from pathlib import Path

LIB = Path(__file__).resolve().parent.parent
ACT = LIB.parent / ".claude" / "skills"
lock = json.loads((LIB / "LOCK.json").read_text(encoding="utf-8"))["skills"]
RISK = re.compile(r"curl[^|]*\|\s*(ba)?sh|Invoke-Expression|\biex\b|npm install -g|pip install(?! -r)")
res = []

def add(level, name, msg):
    res.append((level, name, msg))

for link in sorted(ACT.iterdir()) if ACT.exists() else []:
    n = link.name
    if not (link / "SKILL.md").exists():
        add("FAIL", n, "bağlantı hedefi yok / SKILL.md okunamıyor"); continue
    st = lock.get(n, {}).get("review_status")
    if n not in lock:
        add("FAIL", n, "LOCK.json kaydı yok")
    elif st in ("blocked", "review-required", "quarantine"):
        add("BLOCKED", n, f"aktif ama inceleme durumu: {st}")
    elif st == "reviewed":
        add("WARN", n, "reviewed (statik); denenmedi")
    else:
        add("PASS", n, st or "?")
    txt = (link / "SKILL.md").read_text(encoding="utf-8", errors="ignore")
    if RISK.search(txt):
        add("WARN", n, "SKILL.md içinde kurulum/uzaktan çalıştırma kalıbı")
for n, e in lock.items():
    if e.get("review_status") == "blocked" and e.get("silindi"):
        continue
    d = LIB / e.get("path", f"personal/{n}")
    if not (d / "SKILL.md").exists():
        add("FAIL", n, "LOCK kaydı var, dosya yok")
print("\n".join(f"{l:8} {n}: {m}" for l, n, m in res))
bad = any(l in ("FAIL", "BLOCKED") for l, _, _ in res)
warn = any(l == "WARN" for l, _, _ in res)
print(f"\nPASS={sum(l=='PASS' for l,_,_ in res)} WARN={sum(l=='WARN' for l,_,_ in res)} BLOCKED/FAIL={sum(l in ('FAIL','BLOCKED') for l,_,_ in res)}")
sys.exit(2 if bad else 1 if warn else 0)
