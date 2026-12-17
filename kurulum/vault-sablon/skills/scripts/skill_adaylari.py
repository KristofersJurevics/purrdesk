"""Skill adayları: olgunluk raporu ve karantina listesi.
Yalnız okur; hiçbir skill'i aktif etmez (terfi haftalık bakımda elle yapılır).

  python skills/scripts/skill_adaylari.py

Olgun = aynı aday en az 2 farklı günde görülmüş (`gorulme:` listesi). Terfi: `projects/<Proje>/<ad>/SKILL.md`
(yalnız o projeye bağlanır) ya da genel ise `personal/<ad>/` + profil. Sonra adayın `durum: terfi` olur.
"""
import json, re, sys
from pathlib import Path

LIB = Path(__file__).resolve().parent.parent
PROP = LIB / 'proposals'
QUAR = LIB / 'quarantine'
LOCK = json.loads((LIB / 'LOCK.json').read_text(encoding='utf-8'))['skills']


def fm(t):
    m = re.match(r'---\n(.*?)\n---', t, re.S)
    out = {}
    for l in (m.group(1).splitlines() if m else []):
        k = re.match(r'^(\w+):\s*(.*?)\s*(#.*)?$', l)
        if k:
            v = k.group(2)
            out[k.group(1)] = [x.strip() for x in v[1:-1].split(',') if x.strip()] if v.startswith('[') else v
    return out


def adaylar():
    for p in sorted(PROP.rglob('*.md')):
        if p.name.startswith('_'):
            continue
        meta = fm(p.read_text(encoding='utf-8', errors='replace'))
        gun = {g for g in meta.get('gorulme', []) if re.fullmatch(r'\d{4}-\d\d-\d\d', g)}
        yield p, meta, gun


if __name__ == '__main__':
    sys.stdout.reconfigure(encoding='utf-8')
    olgun, bekleyen = [], []
    for p, meta, gun in adaylar():
        if meta.get('durum', 'aday') != 'aday':
            continue
        (olgun if len(gun) >= 2 else bekleyen).append((p, meta, gun))
    print('\nOLGUN (terfi için incele):')
    for p, meta, gun in olgun:
        print(f"  {meta.get('proje', '?'):20} {meta.get('name', p.stem):30} {len(gun)} gün  {p.relative_to(LIB).as_posix()}")
    print('BEKLEYEN (tek görülme):')
    for p, meta, gun in bekleyen:
        print(f"  {meta.get('proje', '?'):20} {meta.get('name', p.stem):30} {sorted(gun)}")
    q = [d for d in QUAR.iterdir() if d.is_dir()] if QUAR.is_dir() else []
    print('KARANTİNA (incelenmemiş dış skill/depo):')
    for d in q:
        kaynak = (d / 'KAYNAK.md').exists()
        print(f"  {d.name:40} {'KAYNAK.md var' if kaynak else 'KAYNAK.md YOK — kaynağı yazılmalı'}")
    print(f'\nÖzet: olgun={len(olgun)} bekleyen={len(bekleyen)} karantina={len(q)}')
    sys.exit(1 if olgun or q else 0)
