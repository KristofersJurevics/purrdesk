"""Vault araçlarının ortak çekirdeği: frontmatter okuma, Türkçe katlama, gizlilik politikası,
güvenli yol çözümleme (PathSanitizer) ve sır maskeleme. Yalnız standart kütüphane.

Gizlilik politikası (AGENTS.md §3, §9):
  - `ozel/`, `.git`, `.runtime`, `.depolar`, `.venv`, `.obsidian` ve nokta klasörleri: asla.
  - Etiketsiz not = E4 (okunmaz).  E4: asla.
  - `allow_external_ai: true` olan E0-E3 notlar: her zaman.
  - Diğerleri: `sensitivity` ≤ VAULT_MCP_SEVIYE (varsayılan E2). E3 için ortam değişkeni E3 yapılır.
"""
import os
import re
import unicodedata
import urllib.parse
from pathlib import Path

VAULT = Path(os.environ.get('VAULT_ROOT') or Path(__file__).resolve().parent.parent).resolve()
RUNTIME = VAULT / '.runtime'
KORUNAN = {'ozel', '.git', '.runtime', '.depolar', '.venv', '.obsidian', '.trash', '.agents', '.claude', 'node_modules', 'skills'}
ARSIV_KLASORLERI = {'09-arsiv', 'logs'}
KLASORLER = {
    'ozet': '00-ozet',
    'alanlar': '01-alanlar',
    'notlar': '02-notlar',
    'kaynaklar': '03-kaynaklar',
    'planlar': 'planlar',
    'projeler': 'projeler',
    'arsiv': '09-arsiv',
    'sistem': 'sistem',
    'gorunumler': 'sistem/gorunumler',
}
SEVIYELER = ['E0', 'E1', 'E2', 'E3', 'E4']


def izinli_seviye():
    s = (os.environ.get('VAULT_MCP_SEVIYE') or 'E2').strip().upper()
    return s if s in SEVIYELER[:4] else 'E2'


def fm(text):
    """Basit YAML frontmatter ayrıştırıcı → (sözlük, gövde). Liste `[a, b]` desteklenir."""
    if not text.startswith('---'):
        return {}, text
    try:
        end = text.index('\n---', 3)
    except ValueError:
        return {}, text
    out = {}
    for line in text[3:end].splitlines():
        m = re.match(r'^([\wçğıöşüÇĞİÖŞÜ_-]+):\s*(.*)$', line)
        if m:
            v = m.group(2).strip()
            if v.startswith('[') and v.endswith(']'):
                v = [x.strip().strip('"\'') for x in v[1:-1].split(',') if x.strip()]
            else:
                v = v.strip('"\'')
            out[m.group(1)] = v
    nl = text.find('\n', end + 4)
    return out, text[end + 4:] if nl < 0 else text[nl + 1:]


_TR = str.maketrans({'İ': 'i', 'I': 'i', 'ı': 'i', 'Ş': 's', 'ş': 's', 'Ç': 'c', 'ç': 'c',
                     'Ğ': 'g', 'ğ': 'g', 'Ö': 'o', 'ö': 'o', 'Ü': 'u', 'ü': 'u', 'Â': 'a', 'â': 'a',
                     'Î': 'i', 'î': 'i', 'Û': 'u', 'û': 'u'})


def boru_kacir(s, tablo=False):
    """Bağlantı dışındaki '|' → '/' (tablo/ayraç bozulmasın); `[[hedef|ad]]` takma adlı bağlantı korunur.

    Tabloda takma ad borusu sütunu böleceği için bağlantı `[[hedef]]`e indirilir (ad düşer, bağlantı kırılmaz)."""
    parcalar = re.split(r'(\[\[[^\]\n]*\]\])', s or '')
    for i, p in enumerate(parcalar):
        if i % 2 == 0:
            parcalar[i] = p.replace('|', '/')
        elif tablo and '|' in p:
            parcalar[i] = p.split('|', 1)[0].rstrip('\\') + ']]'
    return ''.join(parcalar)


def katla(s):
    """Türkçe duyarlı küçük harf + aksan atma (arama için): 'İstanbul Şehri' → 'istanbul sehri'."""
    s = s.translate(_TR).lower()
    s = unicodedata.normalize('NFKD', s)
    return ''.join(ch for ch in s if not unicodedata.combining(ch))


def meta_seviye(meta):
    s = str(meta.get('sensitivity') or '').strip().upper()
    return s if s in SEVIYELER else 'E4'


def meta_dis_izin(meta):
    return str(meta.get('allow_external_ai') or '').strip().lower() == 'true'


def okunabilir_mi(rel, meta, seviye=None):
    """(izin, gerekçe). rel: vault'a göre posix yol."""
    parts = [p.lower() for p in Path(rel).parts]
    if any(p in KORUNAN or p.startswith('.') for p in parts[:-1]):
        return False, 'korumalı klasör'
    sv = meta_seviye(meta)
    if sv == 'E4':
        return False, 'E4 (veya etiketsiz) not'
    if meta_dis_izin(meta):
        return True, ''
    sinir = seviye or izinli_seviye()
    if SEVIYELER.index(sv) <= SEVIYELER.index(sinir):
        return True, ''
    return False, f'{sv} not (izinli üst sınır {sinir}; VAULT_MCP_SEVIYE ile açılabilir)'


class GuvenlikHatasi(PermissionError):
    pass


class PathSanitizer:
    """Vault kök hapsi: URL çözme, ADS engeli, kanonik yol, büyük/küçük harf duyarsız korumalı klasör."""

    @classmethod
    def resolve(cls, raw, kok=None):
        kok = (kok or VAULT).resolve()
        s = urllib.parse.unquote(str(raw or '')).strip().replace('\\', '/').lstrip('/')
        if not s:
            raise GuvenlikHatasi('Boş yol.')
        if ':' in s:
            raise GuvenlikHatasi('Mutlak yol veya NTFS Alternate Data Stream (":") yasak.')
        if '\x00' in s:
            raise GuvenlikHatasi('Geçersiz karakter.')
        hedef = (kok / s).resolve()
        try:
            rel = hedef.relative_to(kok)
        except ValueError:
            raise GuvenlikHatasi('Dizin atlatma (path traversal) engellendi.')
        if any(p.lower() in KORUNAN or p.startswith('.') for p in rel.parts):
            raise GuvenlikHatasi('Korumalı konuma erişim engellendi.')   # yol yazılmaz: ozel/ dosya adları sızmasın
        return hedef

    @classmethod
    def is_safe(cls, raw, kok=None):
        try:
            cls.resolve(raw, kok)
            return True
        except GuvenlikHatasi:
            return False


_SIRLAR = [
    (re.compile(r'(sk-(?:ant-)?[A-Za-z0-9_-]{20,}|gsk_[A-Za-z0-9_-]{20,}|nvapi-[A-Za-z0-9_-]{20,}|AIza[0-9A-Za-z_-]{30,})'), '[SECRET_MASKED]'),
    (re.compile(r'(ghp_[A-Za-z0-9]{30,}|github_pat_[A-Za-z0-9_]{30,})'), '[GH_TOKEN_MASKED]'),
    (re.compile(r'\b\d{8,10}:[A-Za-z0-9_-]{30,}\b'), '[TELEGRAM_TOKEN_MASKED]'),
    (re.compile(r'ey[A-Za-z0-9_-]{10,}\.ey[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{10,}'), '[JWT_MASKED]'),
    (re.compile(r'-----BEGIN [A-Z ]*PRIVATE KEY-----[\s\S]*?(-----END [A-Z ]*PRIVATE KEY-----|$)'), '[PRIVATE_KEY_MASKED]'),
    (re.compile(r'\b(AKIA[0-9A-Z]{16}|hf_[A-Za-z0-9]{30,}|gh[ousr]_[A-Za-z0-9]{30,}|xox[abprs]-[A-Za-z0-9-]{10,}|[sr]k_live_[A-Za-z0-9]{20,}|GOCSPX-[\w-]{20,})\b'), '[SECRET_MASKED]'),
    (re.compile(r'(?i)\b(bearer)\s+[A-Za-z0-9._~+/=-]{16,}'), r'\1 [MASKED]'),
    (re.compile(r'([a-z][a-z0-9+.-]*://[^\s:/@]+:)[^\s@]+@'), r'\1[MASKED]@'),
    (re.compile(r'\bTR\d{2}(?:\s?\d{4}){5}\s?\d{2}\b'), '[IBAN_MASKED]'),
    (re.compile(r'(?i)((?:password|passwd|pwd|parola\w*|şifre\w*|sifre\w*|api[_-]?key|secret\w*|token|private_key)\W{0,4}[:=]\W{0,4})\S{6,}'), r'\1[MASKED]'),
    (re.compile(r'\b(?!(?:127|10|0)\.)(?!192\.168\.)(?!172\.(?:1[6-9]|2\d|3[01])\.)(?:\d{1,3}\.){3}\d{1,3}\b'), '[IP_MASKED]'),
]


def maskele(metin):
    for rx, yerine in _SIRLAR:
        metin = rx.sub(yerine, metin)
    return metin


def bolumler(govde):
    """Markdown başlıklarına göre [(seviye, başlık, başlangıç_satırı, bitiş_satırı)] (kod blokları atlanır)."""
    satirlar = govde.splitlines()
    basliklar, kod = [], False
    for i, s in enumerate(satirlar):
        if s.lstrip().startswith('```'):
            kod = not kod
            continue
        if not kod:
            m = re.match(r'^(#{1,6})\s+(.+?)\s*#*\s*$', s)
            if m:
                basliklar.append((len(m.group(1)), m.group(2).strip(), i))
    out = []
    for j, (sv, b, i) in enumerate(basliklar):
        son = len(satirlar)
        for sv2, _, i2 in basliklar[j + 1:]:
            if sv2 <= sv:
                son = i2
                break
        out.append((sv, b, i, son))
    return out


def bolum_bul(govde, istek):
    """'## Durum' veya '## Mimari > ### Güvenlik' (breadcrumb) ya da yalnız başlık metni → (başlangıç, bitiş) | None."""
    parcalar = [p.strip() for p in istek.split('>') if p.strip()]
    hedefler = []
    for p in parcalar:
        m = re.match(r'^(#{1,6})\s+(.+)$', p)
        hedefler.append((len(m.group(1)), m.group(2).strip()) if m else (None, p))
    bl = bolumler(govde)
    aralik = (0, len(govde.splitlines()))
    for sv, ad in hedefler:
        bulundu = None
        for s, b, i, son in bl:
            if aralik[0] <= i < aralik[1] and (sv is None or s == sv) and katla(b) == katla(ad):
                bulundu = (i, son)
                break
        if not bulundu:
            return None
        aralik = bulundu
    return aralik


def notlar(kok=None):
    """Vault'taki taranabilir .md dosyaları (korumalı/nokta klasörleri hariç)."""
    kok = kok or VAULT
    for dp, dirs, files in os.walk(kok):
        dirs[:] = sorted(d for d in dirs if d.lower() not in KORUNAN and not d.startswith('.'))
        for f in sorted(files):
            if f.endswith('.md'):
                yield Path(dp) / f
