"""Ortak hızlı doğrulama kapısı (Faz 3): YAML frontmatter, sır/E4 sızıntısı ve devir boyut kontrolü.

Git `pre-commit` kancasından ya da elle çağrılır.
`ozel/` ve `.depolar/` klasörlerine asla girmez.

Kullanım:
  python araclar/gate.py --staged     # yalnız Git'te staged .md dosyalarını doğrula (<1 sn)
  python araclar/gate.py --selftest   # birim testleri
"""
from __future__ import annotations

import os
import re
import subprocess
import sys
from pathlib import Path

try:
    import yaml  # type: ignore
except Exception:  # pragma: no cover - PyYAML yoksa yedek ayrıştırıcı
    yaml = None

ROOT = Path(os.environ.get('VAULT_ROOT') or Path(__file__).resolve().parent.parent).resolve()

ATLA_KOKLER = {'ozel', '.depolar', '.git', '.runtime', '.venv', '.obsidian', 'node_modules'}

SIR_DESENLERI = [
    ('api-anahtarı', re.compile(
        r'\b(sk-(?:ant-)?[A-Za-z0-9_-]{20,}|nvapi-[A-Za-z0-9_-]{10,}|gsk_[A-Za-z0-9_-]{16,}'
        r'|AIza[0-9A-Za-z_-]{20,}|ghp_[A-Za-z0-9]{20,}|github_pat_[A-Za-z0-9_]{20,}'
        r'|gh[ousr]_[A-Za-z0-9]{25,}|AKIA[0-9A-Z]{16}|hf_[A-Za-z0-9]{25,}'
        r'|xox[abprs]-[A-Za-z0-9-]{10,}|[sr]k_live_[A-Za-z0-9]{20,}|GOCSPX-[\w-]{20,})\b'
    )),
    ('özel-anahtar', re.compile(r'-----BEGIN [A-Z ]*PRIVATE KEY-----')),
    ('telegram-token', re.compile(r'\b\d{8,10}:[A-Za-z0-9_-]{30,}\b')),
    ('jwt', re.compile(r'\beyJ[A-Za-z0-9_-]{10,}\.eyJ[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{10,}\b')),
    ('parola', re.compile(
        r'(?i)\b(?:password|passwd|parola|şifre|sifre|api[_-]?key|secret[_-]?key|access[_-]?token)\s*[:=]\s*["\']?([^\s"\'<>*{}\[\]]{6,})'
    )),
]

YER_TUTUCULAR = ('[masked]', '[secret', 'placeholder', 'example', 'changeme', 'your_', 'dummy', 'test_', 'xxxx', '****')

# Tutar (gate.py, vault_denetim.py, devir_paketi.py aynı satırı taşır; test tutarlılığı denetler): sonda birim (500 TL, 10k TL, 500 try, 60 dolara, 20 $), önde simge (₺750, $20), önde büyük harf para kodu (USD 300, TL 500; küçük "try 3" sayılmaz), yazıyla sayı (elli dolar).
TUTAR = r"(?-i:\b(?:TL|TRY|USD|EUR|GBP)\s?\d)|\d(?:[\d.,]*\d)?\s?(?:k|bin|milyon|milyar)?\s?(?:tl\b|try\b|usd\b|eur\b|gbp\b|₺|lira|dolar|dollar|euro|avro|[$€£])|[₺$€£]\s?\d|(?<![a-zçğıöşü])(?:bir|iki|üç|dört|beş|altı|yedi|sekiz|dokuz|on|yirmi|otuz|kırk|elli|altmış|yetmiş|seksen|doksan|yüz|bin|milyon|milyar)\s+(?:tl\b|lira|dolar|euro|avro)"
HASSAS_E01 = re.compile(
    r'(?i)(' + TUTAR + r'|bahis|kumar|tahlil|ilaç|borç|mahkeme|nafaka)'
)
KURAL_SATIRI = re.compile(r'(?i)(YOK|isteme|yazılmaz|yazma|kural|hassas bilgi|ayrıntı|örnek|yasak)')


def _norm_yol(yol) -> str:
    return str(yol or '').replace('\\', '/').lstrip('/')


def _fm_ayir(metin: str):
    """(fm_ham | None, hata | None). `---` ile başlıyorsa kapanış zorunludur."""
    s = metin.lstrip('\ufeff')
    if not (s.startswith('---\n') or s.startswith('---\r\n')):
        if s.startswith('---') and len(s) >= 3 and (len(s) == 3 or s[3] in ' \t'):
            return None, 'Frontmatter başlangıç satırı geçersiz veya kapanmamış.'
        return None, None
    m = re.search(r'\r?\n---[ \t]*(?:\r?\n|$)', s[3:])
    if not m:
        return None, 'YAML frontmatter kapanış "---" satırı eksik.'
    fm_ham = s[4:3 + m.start()] if s.startswith('---\n') else s[5:3 + m.start()]
    return fm_ham, None


def _basit_yaml_yukle(fm_ham: str):
    """PyYAML yoksa temel YAML frontmatter ayrıştırıcı."""
    d = {}
    son_anahtar = None
    for no, satir in enumerate(fm_ham.splitlines(), 1):
        bos = satir.strip()
        if not bos or bos.startswith('#'):
            continue
        if re.match(r'^\s+-\s+', satir):
            if son_anahtar is None:
                raise ValueError(f'satır {no}: anahtarsız liste öğesi')
            if not isinstance(d.get(son_anahtar), list):
                d[son_anahtar] = []
            d[son_anahtar].append(bos[2:].strip().strip('"\''))
            continue
        m = re.match(r'^([A-Za-z_çğıöşüÇĞİÖŞÜ][\w çğıöşüÇĞİÖŞÜ-]*):\s*(.*)$', satir)
        if not m:
            raise ValueError(f'satır {no}: geçersiz YAML satırı ({bos[:40]})')
        k, v = m.group(1).strip(), m.group(2).strip()
        son_anahtar = k
        if v.startswith('[') and not v.endswith(']'):
            raise ValueError(f'satır {no}: kapanmamış liste "["')
        if v.startswith('[') and v.endswith(']'):
            d[k] = [x.strip().strip('"\'') for x in v[1:-1].split(',') if x.strip()]
        else:
            d[k] = v.strip('"\'')
    return d


def yaml_kontrol(metin: str):
    """Frontmatter YAML doğruluğunu denetler → (ok: bool, hatalar: list[str], meta: dict)."""
    fm_ham, err = _fm_ayir(metin)
    if err:
        return False, [err], {}
    if fm_ham is None:
        return True, [], {}
    if yaml is not None:
        try:
            veri = yaml.safe_load(fm_ham)
        except Exception as e:
            return False, [f'Bozuk YAML frontmatter: {e}'], {}
        if veri is None:
            return True, [], {}
        if not isinstance(veri, dict):
            return False, ['YAML frontmatter bir anahtar-değer sözlüğü (mapping) olmalıdır.'], {}
        return True, [], veri
    try:
        return True, [], _basit_yaml_yukle(fm_ham)
    except ValueError as e:
        return False, [f'Bozuk YAML frontmatter: {e}'], {}


def _kod_bloklarini_temizle(metin: str) -> str:
    """Fenced kod bloklarını maskeleyerek dokümantasyon örneklerinde yanlış pozitif azaltır."""
    return re.sub(r'```[\s\S]*?```', '', metin)


def sir_ve_e4_kontrol(yol, metin: str, meta: dict | None = None):
    """Gerçek sır/anahtar ve E4 gizlilik sızıntısı kontrolü → (hatalar: list[str], uyarilar: list[str])."""
    rel = _norm_yol(yol)
    hatalar, uyarilar = [], []
    if meta is None:
        _, _, meta = yaml_kontrol(metin)

    # 1) Sır / özel anahtar / token taraması (kod blokları dahil tüm ham metinde gerçek anahtarlar, parola için kod dışı)
    kodsuz = _kod_bloklarini_temizle(metin)
    for etiket, rx in SIR_DESENLERI:
        hedef = kodsuz if etiket == 'parola' else metin
        for m in rx.finditer(hedef):
            eslesme = m.group(0)
            deger = (m.group(1) if m.lastindex else eslesme).lower()
            if any(p in deger for p in YER_TUTUCULAR):
                continue
            hatalar.append(f'{rel}: olası sır tespit edildi ({etiket}: {eslesme[:10]}…)')
            break

    # 2) E4 / gizlilik politikası ihlalleri
    sens = str((meta or {}).get('sensitivity') or '').strip().upper()
    allow = str((meta or {}).get('allow_external_ai') or '').strip().lower()
    if rel.startswith('ozel/') and sens and sens != 'E4':
        hatalar.append(f'{rel}: ozel/ altındaki notun sensitivity değeri E4 olmalı (bulunan: {sens}).')
    if sens in ('E3', 'E4') and allow == 'true':
        hatalar.append(f'{rel}: {sens} notta allow_external_ai=true olamaz (E4/E3 sızıntı engeli).')
    if sens in ('E0', 'E1') and rel not in (
        'sistem/Not standardı.md',
        '00-ozet/Not standardı.md',
    ):
        govde = re.sub(r'^---[\s\S]*?---', '', metin, count=1)
        for ln in govde.splitlines():
            if KURAL_SATIRI.search(ln):
                continue
            hm = HASSAS_E01.search(ln)
            if hm:
                uyarilar.append(f"{rel}: {sens} notta hassas ifade '{hm.group(0)[:20]}' (kontrol edin)")
                break

    return hatalar, uyarilar


def devir_boyut_kontrol(yol, metin: str, limit_kb: int = 12):
    """`- devir.md` dosyalarının boyut sınırını (varsayılan 12 KB) denetler → uyarilar: list[str]."""
    rel = _norm_yol(yol)
    if not rel.lower().endswith(' - devir.md'):
        return []
    boyut = len(metin.encode('utf-8'))
    if boyut > limit_kb * 1024:
        return [f'{rel}: devir dosyası {boyut / 1024:.1f} KB (sınır {limit_kb} KB); arsiv/ rotasyonu önerilir.']
    return []


def dosya_dogrula(yol, metin: str, devir_limit_kb: int = 12):
    """Tek merkezden dosya doğrulama → (ok: bool, hatalar: list[str], uyarilar: list[str])."""
    rel = _norm_yol(yol)
    y_ok, y_hatalar, meta = yaml_kontrol(metin)
    s_hatalar, s_uyarilar = sir_ve_e4_kontrol(rel, metin, meta=meta)
    d_uyarilar = devir_boyut_kontrol(rel, metin, limit_kb=devir_limit_kb)
    hatalar = [f'{rel}: {h}' if not h.startswith(rel) else h for h in y_hatalar] + s_hatalar
    uyarilar = s_uyarilar + d_uyarilar
    return (len(hatalar) == 0), hatalar, uyarilar


def _atla_mi(rel: str) -> bool:
    parcalar = Path(rel).parts
    if not parcalar:
        return True
    ilk = parcalar[0].lower()
    if ilk in ATLA_KOKLER:
        return True
    if any(p.lower() in ('ozel', '.depolar', 'quarantine') for p in parcalar):
        return True
    return False


def staged_kontrol(kok: Path | None = None) -> int:
    """Git'te staged .md dosyalarını doğrular (<1 sn). Hata varsa 1, yoksa 0 döndürür."""
    kok = Path(kok or ROOT).resolve()
    r = subprocess.run(
        ['git', 'diff', '--cached', '--name-only', '--diff-filter=ACM', '-z'],
        cwd=kok, capture_output=True, check=False,
    )
    if r.returncode != 0:
        print(f'[gate] git diff çalıştırılamadı: {r.stderr.decode("utf-8", errors="replace")}', file=sys.stderr)
        return 1
    dosyalar = [p for p in r.stdout.decode('utf-8', errors='replace').split('\0') if p and p.lower().endswith('.md')]
    tum_hatalar, tum_uyarilar = [], []
    taranan = 0
    for rel in dosyalar:
        if _atla_mi(rel):
            continue
        taranan += 1
        icerik_r = subprocess.run(['git', 'show', f':{rel}'], cwd=kok, capture_output=True, check=False)
        if icerik_r.returncode == 0:
            metin = icerik_r.stdout.decode('utf-8', errors='replace')
        else:
            yol = kok / rel
            if not yol.is_file():
                continue
            metin = yol.read_text(encoding='utf-8', errors='replace')
        ok, hatalar, uyarilar = dosya_dogrula(rel, metin)
        if not ok:
            tum_hatalar.extend(hatalar)
        tum_uyarilar.extend(uyarilar)
    for u in tum_uyarilar:
        print(f'[gate UYARI] {u}', file=sys.stderr)
    if tum_hatalar:
        print('[gate ENGEL] Commit reddedildi:', file=sys.stderr)
        for h in tum_hatalar:
            print(f'  - {h}', file=sys.stderr)
        return 1
    if taranan:
        print(f'[gate] OK ({taranan} staged .md doğrulandı)')
    return 0


def selftest() -> int:
    sonuc = []

    def kontrol(ad, kosul):
        sonuc.append((ad, bool(kosul)))
        print(f"  {'OK  ' if kosul else 'HATA'} {ad}")

    # 1) Geçerli not
    temiz = '---\ntype: bilgi\nstatus: canonical\nsensitivity: E2\nguncelleme: 2026-11-25\n---\n# Başlık\nTemiz içerik.\n'
    ok, h, u = dosya_dogrula('02-notlar/Test.md', temiz)
    kontrol('temiz not geçer', ok and not h and not u)

    # 2) Bozuk YAML
    bozuk = '---\ntype: [bozuk\nsensitivity: E2\n---\n# Hata\n'
    ok, h, _ = dosya_dogrula('02-notlar/Bozuk.md', bozuk)
    kontrol('bozuk YAML reddedilir', not ok and any('YAML' in x for x in h))

    # 3) Kapanmamış frontmatter
    kapasiz = '---\ntype: bilgi\nsensitivity: E2\n# Kapanmadı\n'
    ok, h, _ = dosya_dogrula('02-notlar/Kapasiz.md', kapasiz)
    kontrol('kapanmamış frontmatter reddedilir', not ok and any('kapanış' in x for x in h))

    # 4) Gerçek API anahtarı / özel anahtar / parola
    sahte_key = 'sk-' + 'A1b2C3d4E5f6G7h8I9j0K1l2'
    ok, h, _ = dosya_dogrula('02-notlar/Sir.md', temiz + f'anahtar: {sahte_key}\n')
    kontrol('API anahtarı yakalanır', not ok and any('api-anahtarı' in x for x in h))

    priv = '-----BEGIN RSA PRIVATE ' + 'KEY-----\nMIIE...\n'
    ok, h, _ = dosya_dogrula('02-notlar/Key.md', temiz + priv)
    kontrol('özel anahtar yakalanır', not ok and any('özel-anahtar' in x for x in h))

    ok, h, _ = dosya_dogrula('02-notlar/Pass.md', temiz + 'password: SuperSecret1234\n')
    kontrol('parola ataması yakalanır', not ok and any('parola' in x for x in h))

    ok, h, _ = dosya_dogrula('02-notlar/Mask.md', temiz + 'password: [MASKED]\n')
    kontrol('[MASKED] yer tutucu yanlış pozitif üretmez', ok and not h)

    # 5) E4 + allow_external_ai: true
    e4_sizinti = '---\ntype: bilgi\nsensitivity: E4\nallow_external_ai: true\n---\n# Gizli\n'
    ok, h, _ = dosya_dogrula('02-notlar/E4.md', e4_sizinti)
    kontrol('E4 + allow_external_ai=true reddedilir', not ok and any('allow_external_ai' in x for x in h))

    # 6) devir.md > 12 KB uyarısı (engel değil, uyarı)
    buyuk_devir = temiz + ('A' * (13 * 1024))
    ok, h, u = dosya_dogrula('projeler/Test/Test - devir.md', buyuk_devir)
    kontrol('devir.md > 12 KB uyarı üretir (ok=True)', ok and not h and any('12 KB' in x for x in u))

    # 6b) E1 notta tutar: sonda birim ya da önde simge (uyarı)
    e1 = temiz.replace('sensitivity: E2', 'sensitivity: E1')
    for ifade in ('kira 750 TL', 'abonelik $20', 'ödeme ₺750', '60 dolara aldım', '12,5 €', 'USD 300 ödendi',
                  'TRY 500', 'EUR 20', 'TL 500', '10k TL', '500 try', 'elli dolar verdim'):
        _, _, u = dosya_dogrula('02-notlar/Tutar.md', e1 + ifade + '\n')
        kontrol(f'E1 notta tutar uyarı üretir: {ifade}', any('hassas ifade' in x for x in u))
    _, _, u = dosya_dogrula('02-notlar/Tutar.md', e1 + '3 TLS sürümü ve $PATH değişkeni, v0.6.4, %95, try again, try 3 times, USD kuru\n')
    kontrol('TLS / $PATH / sürüm / yüzde / try / tek başına USD tutar sayılmaz', not u)

    # 7) Frontmatter olmayan not
    ok, h, u = dosya_dogrula('README.md', '# Merhaba\nNormal metin.\n')
    kontrol('frontmattersız not kabul edilir', ok and not h)

    hatalar = [a for a, k in sonuc if not k]
    print(f"selftest: {'OK' if not hatalar else 'HATA'} ({len(sonuc) - len(hatalar)}/{len(sonuc)})")
    return 1 if hatalar else 0


if __name__ == '__main__':
    sys.stdout.reconfigure(encoding='utf-8')
    sys.stderr.reconfigure(encoding='utf-8')
    args = sys.argv[1:]
    if '--selftest' in args:
        sys.exit(selftest())
    if '--staged' in args:
        sys.exit(staged_kontrol())
    if args:
        cikis = 0
        for p_str in args:
            p = Path(p_str)
            if not p.is_file():
                print(f'[gate] bulunamadı: {p}', file=sys.stderr)
                cikis = 1
                continue
            rel = p.resolve().relative_to(ROOT).as_posix() if p.resolve().is_relative_to(ROOT) else p.as_posix()
            ok, h, u = dosya_dogrula(rel, p.read_text(encoding='utf-8', errors='replace'))
            for x in u:
                print(f'[gate UYARI] {x}', file=sys.stderr)
            if not ok:
                cikis = 1
                for x in h:
                    print(f'[gate HATA] {x}', file=sys.stderr)
        sys.exit(cikis)
    print('Kullanım: python araclar/gate.py --staged | --selftest | <dosya.md...>')
