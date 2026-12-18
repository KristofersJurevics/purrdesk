"""Vault sağlığı tek komutta. Yalnız okur; --duzelt ile türetilmiş
dosyaları yeniden üretir (graf, Proje durumu, Devir paketi). Çıkış: 0 temiz, 1 uyarı, 2 hata.

  python araclar/doktor.py
  python araclar/doktor.py --duzelt
"""

import sys as _sys  # noqa: E402
if __name__ == '__main__' and any(_a in ('-h', '--help') for _a in _sys.argv[1:]):
    # Tanınmayan seçenekler yok sayıldığı için --help eskiden betiği çalıştırıp dosya yazıyordu.
    _sys.stdout.reconfigure(encoding='utf-8')
    print(__doc__)
    raise SystemExit(0)
import json, os, re, subprocess, sys
from datetime import date, datetime
from pathlib import Path

VAULT = Path(__file__).resolve().parent.parent
HOME = Path.home()
YEDEK = Path(os.environ.get('VAULT_YEDEK') or (Path.home() / 'vault-yedek'))
sonuc = []


def kayit(seviye, ad, mesaj):
    sonuc.append((seviye, ad, mesaj))


VENV_PY = VAULT / '.venv' / 'Scripts' / 'python.exe'
PY_EXE = str(VENV_PY) if VENV_PY.exists() else sys.executable


def calistir(*arg):
    return subprocess.run([PY_EXE, *arg], cwd=VAULT, capture_output=True, text=True, encoding='utf-8', errors='replace')


def oku(yol):
    try:
        return yol.read_text(encoding='utf-8')
    except OSError:
        return ''


def gun_once(s):
    try:
        return (date.today() - date.fromisoformat(s[:10])).days
    except ValueError:
        return None


# 1. Not denetimi
r = calistir('araclar/vault_denetim.py')
for baslik, seviye in (('Kırık bağlantı', 'FAIL'), ('Yetim not', 'WARN'), ("Dizin'de olmayan not", 'WARN'),
                       ('Etiket tutarsızlığı', 'WARN'), ('Sır / IP', 'WARN')):
    m = re.search(r'^## ' + re.escape(baslik) + r'.*\((\d+)\)\s*$', r.stdout, re.M)
    n = int(m.group(1)) if m else -1
    kayit('PASS' if n == 0 else seviye if n > 0 else 'FAIL', 'denetim', f'{baslik}: {n if n >= 0 else "okunamadı"}')

# 2. Skill'ler
r = calistir('skills/scripts/skill_doctor.py')
kayit({0: 'PASS', 1: 'PASS'}.get(r.returncode, 'FAIL'), 'skill', (r.stdout.strip().splitlines() or ['?'])[-1])

# 3. Graf ve hook'lar
try:
    sys.path.insert(0, str(VAULT / 'araclar'))
    import graf
    graf.kur()
    c = graf.sqlite3.connect(graf.DB)
    n = c.execute("SELECT count(*) FROM ent WHERE tur='PROJE'").fetchone()[0]
    c.close()
    kayit('PASS', 'graf', f'{n} proje kuruldu')
except Exception as e:
    kayit('FAIL', 'graf', str(e))
for ad, dosya, iz in (('Claude hook', HOME / '.claude' / 'settings.json', 'graf.py'),
                      ('Antigravity hook', HOME / '.gemini' / 'config' / 'hooks.json', 'graf.py'),
                      ('ozel/ kilidi', HOME / '.claude' / 'settings.json', 'ozel_koruma.py'),
                      ('push kilidi', VAULT / '.git' / 'hooks' / 'pre-push', 'pre_push_origin')):
    try:
        kayit('PASS' if iz in dosya.read_text(encoding='utf-8') else 'WARN', 'hook', f'{ad}: ' + ('kurulu' if iz in dosya.read_text(encoding='utf-8') else 'yok'))
    except OSError:
        kayit('WARN', 'hook', f'{ad}: dosya yok')

# 4. Güncellik
s = oku(VAULT / '00-ozet' / 'Şimdi.md')
m = re.search(r'^guncelleme:\s*(\S+)', s, re.M)
g = gun_once(m.group(1)) if m else None
kayit('PASS' if g is not None and g <= 10 else 'WARN', 'şimdi', f'Şimdi notu {g} gün önce güncellendi' + ('' if g is not None and g <= 10 else ' → /simdi'))
s = oku(VAULT / '00-ozet' / 'Proje durumu.md')
m = re.search(r'^guncelleme:\s*(\S+)', s, re.M)
g = gun_once(m.group(1)) if m else None
kayit('PASS' if g is not None and g <= 7 else 'WARN', 'pano', f'Proje durumu {g} gün önce üretildi' + ('' if g is not None and g <= 7 else ' → python araclar/durum_ozeti.py'))
# Devir paketi ve Beni tanı tazeliği (12.12.2026, araştırma öneri 2): elle tutulan özetler bayatlıyordu.
for ad, dosya, sinir, cozum in (('devir', 'Devir paketi.md', 7, 'python araclar/devir_paketi.py'),
                                ('tanı', 'Beni tanı.md', 30, 'Beni tanı kullanıcıyla gözden geçirilsin')):
    s = oku(VAULT / '00-ozet' / dosya)
    m = re.search(r'^guncelleme:\s*(\S+)', s, re.M)
    g = gun_once(m.group(1)) if m else None
    kayit('PASS' if g is not None and g <= sinir else 'WARN', ad, f'{dosya[:-3]} {g} gün önce güncellendi' + ('' if g is not None and g <= sinir else f' → {cozum}'))
inbox = oku(VAULT / 'inbox.md')
n = len(re.findall(r'^(?:-\s+(?:\[ \]\s+)?)?\[?\d{4}-\d\d-\d\d\b', inbox, re.M))
kayit('PASS' if n == 0 else 'WARN', 'inbox', f'{n} satır işlenmeyi bekliyor' + (' → /bakim' if n else ''))
kb = (VAULT / 'log.md').stat().st_size // 1024 if (VAULT / 'log.md').exists() else 0
kayit('PASS' if kb <= 40 else 'WARN', 'log', f'log.md {kb} KB' + (' → 09-arsiv/logs/ arşivine taşı (AGENTS §6)' if kb > 40 else ''))

# 4a. Kural notları: bütçe, bayat yol, eskimiş nota bağlantı, tekrar (12.12.2026)
r = calistir('araclar/kural_denetimi.py')
kayit('PASS' if r.returncode == 0 else 'WARN', 'kural', (r.stdout.strip().splitlines() or ['?'])[-1] + ('' if r.returncode == 0 else ' → python araclar/kural_denetimi.py'))

# 4b. Skill adayları
r = calistir('skills/scripts/skill_adaylari.py')
kayit('PASS' if r.returncode == 0 else 'WARN', 'aday', (r.stdout.strip().splitlines() or ['?'])[-1] + ('' if r.returncode == 0 else ' → bakımda incele'))

# 5. Yedek
try:
    son = max((p for p in YEDEK.iterdir() if (p / 'manifest.json').exists()), key=lambda p: p.name)
    gun = (datetime.now() - datetime.strptime(son.name[:8], '%Y%m%d')).days
    kayit('PASS' if gun <= 7 else 'WARN', 'yedek', f'son yedek {gun} gün önce ({son.name})' + ('' if gun <= 7 else ' → araclar/yedek.py yedekle'))
except (OSError, ValueError):
    kayit('WARN', 'yedek', f'{YEDEK} altında yedek bulunamadı (VAULT_YEDEK ortam değişkeniyle başka klasör verilebilir)')

# 6. Git
r = subprocess.run(['git', 'status', '--porcelain'], cwd=VAULT, capture_output=True, text=True, encoding='utf-8')
d = [l for l in r.stdout.splitlines() if l.strip()]
kayit('PASS' if not d else 'WARN', 'git', 'temiz' if not d else f'{len(d)} commit edilmemiş değişiklik')

# 7. Türetilmiş dosyalar
if '--duzelt' in sys.argv:
    r = calistir('araclar/durum_ozeti.py')
    kayit('PASS' if r.returncode == 0 else 'FAIL', 'özet', 'Proje durumu yeniden üretildi' if r.returncode == 0 else r.stderr[-200:])
    r3 = calistir('araclar/devir_paketi.py')
    kayit('PASS' if r3.returncode == 0 else 'WARN', 'devir', 'Devir paketi otomatik bloğu tazelendi' if r3.returncode == 0 else (r3.stdout + r3.stderr)[-200:])

if __name__ == '__main__':
    sys.stdout.reconfigure(encoding='utf-8')
    for sv, ad, m in sonuc:
        print(f'{sv:5} {ad:8} {m}')
    hata = any(s == 'FAIL' for s, _, _ in sonuc)
    uyari = any(s == 'WARN' for s, _, _ in sonuc)
    print(f"\nSONUÇ: {'HATA' if hata else 'UYARI' if uyari else 'TEMİZ'}")
    sys.exit(2 if hata else 1 if uyari else 0)
