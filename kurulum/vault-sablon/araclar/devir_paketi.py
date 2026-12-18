"""`00-ozet/Devir paketi.md` içindeki otomatik bloğu [[Şimdi]] notundan yeniden üretir (model kullanmaz).

  python araclar/devir_paketi.py            # dosyadaki otomatik bloğu tazele
  python araclar/devir_paketi.py --goster   # yalnız ekrana
  python araclar/devir_paketi.py --selftest

Neden: elle tutulan devir paketi kolayca bayatlar. Bu yüzden iki parçası var:
  - Elle yazılan sabit kısım (Kim, hedef, ortam, vault, kesin kurallar): yavaş değişir.
  - `<!-- OTOMATIK:BASLA -->` ile `<!-- OTOMATIK:BITIR -->` arası: bu betik yazar, elle düzenlenmez.

Kaynak yalnız `00-ozet/Şimdi.md` (E1, dışa açık). Daha hassas notlardan (Proje durumu E2 vb.)
hiçbir şey alınmaz; paket E1 kalır. Satırlar kısaltılır, toplam ~1000 token (≈4,5 KB) sınırı denetlenir.
Windows dışında tarih için `TZ=Europe/Istanbul` ile çalıştırın.
"""

import sys as _sys  # noqa: E402
if __name__ == '__main__' and any(_a in ('-h', '--help') for _a in _sys.argv[1:]):
    # Tanınmayan seçenekler yok sayıldığı için --help eskiden betiği çalıştırıp dosya yazıyordu.
    _sys.stdout.reconfigure(encoding='utf-8')
    print(__doc__)
    raise SystemExit(0)
import re
import sys
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from vault_ortak import VAULT, fm  # noqa: E402

HEDEF = VAULT / '00-ozet' / 'Devir paketi.md'
SIMDI = VAULT / '00-ozet' / 'Şimdi.md'
BASLA, BITIR = '<!-- OTOMATIK:BASLA -->', '<!-- OTOMATIK:BITIR -->'
SINIR_BAYT = 4600
# E1 pakete girmemesi gerekenler: tutar, IP, e-posta, uzun sayı dizileri.
# Tutar (gate.py, vault_denetim.py, devir_paketi.py aynı satırı taşır; test tutarlılığı denetler): sonda birim (500 TL, 10k TL, 500 try, 60 dolara, 20 $), önde simge (₺750, $20), önde büyük harf para kodu (USD 300, TL 500; küçük "try 3" sayılmaz), yazıyla sayı (elli dolar).
TUTAR = r"(?-i:\b(?:TL|TRY|USD|EUR|GBP)\s?\d)|\d(?:[\d.,]*\d)?\s?(?:k|bin|milyon|milyar)?\s?(?:tl\b|try\b|usd\b|eur\b|gbp\b|₺|lira|dolar|dollar|euro|avro|[$€£])|[₺$€£]\s?\d|(?<![a-zçğıöşü])(?:bir|iki|üç|dört|beş|altı|yedi|sekiz|dokuz|on|yirmi|otuz|kırk|elli|altmış|yetmiş|seksen|doksan|yüz|bin|milyon|milyar)\s+(?:tl\b|lira|dolar|euro|avro)"
YASAK = [re.compile(p, re.I) for p in (TUTAR, r'\b\d{1,3}(\.\d{1,3}){3}\b',
                                         r'[\w.+-]+@[\w-]+\.[\w.]+', r'\b\d{9,}\b')]


def bolum(govde, baslik_bas):
    m = re.search(r'^## ' + re.escape(baslik_bas) + r'.*?\n(.*?)(?=^## |\Z)', govde, re.S | re.M)
    return m.group(1) if m else ''


def maddeler(metin):
    out = []
    for satir in metin.splitlines():
        s = satir.strip()
        m = re.match(r'^(?:[-*]|\d+\.)\s+(.*)$', s)
        if m:
            out.append(m.group(1).strip())
    return out


def kisalt(s, n=170):
    s = re.sub(r'\s*→\s*\[\[[^\]]+\]\](?:,\s*\[\[[^\]]+\]\])*\s*\.?$', '', s).strip()
    if len(s) <= n:
        return s
    kes = s[:n]
    nokta = max(kes.rfind('. '), kes.rfind('; '))
    return (kes[:nokta + 1] if nokta > n * 0.5 else kes.rstrip() + '…')


def temiz(s):
    return not any(p.search(s) for p in YASAK)


def blok_uret(simdi_metin, bugun=None):
    bugun = bugun or date.today()
    meta, govde = fm(simdi_metin)
    s_tarih = meta.get('guncelleme', '?')
    projeler = [kisalt(x) for x in maddeler(bolum(govde, 'Projeler')) if temiz(x)]
    projeler = projeler[:6]
    takvim = [kisalt(x, 150) for x in maddeler(bolum(govde, 'Önümüzdeki 14 gün')) if temiz(x)][:4]
    bekleyen = [kisalt(x, 260) for x in maddeler(bolum(govde, 'Beni bekleyenler')) if temiz(x)][:1]
    satirlar = [BASLA,
                f'**Aktif işler** (otomatik, kaynak [[Şimdi]] {s_tarih}; üretim {bugun.isoformat()}):']
    satirlar += [f'- {p}' for p in projeler] or ['- (Şimdi notunda proje listesi yok)']
    if takvim:
        satirlar.append('**Yakın tarihler:**')
        satirlar += [f'- {t}' for t in takvim]
    if bekleyen:
        satirlar.append(f'**Beni bekleyenler:** {bekleyen[0]}')
    satirlar.append(BITIR)
    return '\n'.join(satirlar)


def yerlestir(paket_metin, blok, bugun=None):
    bugun = bugun or date.today()
    if BASLA in paket_metin and BITIR in paket_metin:
        i, j = paket_metin.index(BASLA), paket_metin.index(BITIR) + len(BITIR)
        yeni = paket_metin[:i] + blok + paket_metin[j:]
    else:
        raise SystemExit('Devir paketinde OTOMATIK işaretleri yok; önce elle ekleyin.')
    return re.sub(r'^guncelleme: .*$', f'guncelleme: {bugun.isoformat()}', yeni, count=1, flags=re.M)


def main(argv):
    if '--selftest' in argv:
        return selftest()
    blok = blok_uret(SIMDI.read_text(encoding='utf-8'))
    if '--goster' in argv:
        print(blok)
        return 0
    yeni = yerlestir(HEDEF.read_text(encoding='utf-8'), blok)
    HEDEF.write_text(yeni, encoding='utf-8')
    boyut = len(yeni.encode('utf-8'))
    print(f'[devir_paketi] yazıldı: {HEDEF.relative_to(VAULT)} ({boyut} B)')
    if boyut > SINIR_BAYT:
        print(f'[devir_paketi] UYARI: {boyut} B > {SINIR_BAYT} B (~1000 token); elle yazılan kısmı kısaltın.')
        return 2
    return 0


def selftest():
    ornek = ('---\nguncelleme: 2026-12-12\n---\n# Şimdi\n## Projeler\n1. **A:** bir iş → [[A - devir]].\n'
             '2. **B:** fiyat 500 TL oldu.\n3. **C:** kira 750 ₺ oldu.\n4. **D:** abonelik $20.\n'
             '5. **E:** 60 dolara aldım.\n6. **F:** USD 300 ödendi.\n7. **G:** 10k TL bütçe.\n8. **H:** elli dolar.\n'
             '9. **I:** v0.6.4 sürümü %95 kota, try again.\n## Önümüzdeki 14 gün (x)\n- **13 Aralık:** son gün.\n'
             "## Beni bekleyenler\n- X · Y\n## Ajan için\n- z\n")
    blok = blok_uret(ornek, date(2026, 12, 12))
    ok = True
    for ad, kosul in [('proje A var', '**A:** bir iş' in blok), ('bağlantı kuyruğu kırpıldı', '[[A - devir]]' not in blok),
                      ('tutar elendi', '500 TL' not in blok),
                      ('simgeli tutar elendi', not any(x in blok for x in ('750', '$20', '60 dolar'))),
                      ('kodlu/yazılı tutar elendi', not any(x in blok for x in ('USD 300', '10k', 'elli dolar'))),
                      ('tutar olmayan satır kaldı', 'v0.6.4' in blok),
                      ('takvim var', '13 Aralık' in blok), ('bekleyen var', 'X · Y' in blok)]:
        print(('OK  ' if kosul else 'HATA') + ' ' + ad)
        ok &= kosul
    paket = f'---\nguncelleme: 2026-01-01\n---\nüst\n{BASLA}\neski\n{BITIR}\nalt\n'
    y = yerlestir(paket, blok, date(2026, 12, 12))
    for ad, kosul in [('eski blok gitti', 'eski' not in y), ('sabit kısım kaldı', 'üst' in y and 'alt' in y),
                      ('tarih güncellendi', 'guncelleme: 2026-12-12' in y)]:
        print(('OK  ' if kosul else 'HATA') + ' ' + ad)
        ok &= kosul
    return 0 if ok else 1


if __name__ == '__main__':
    sys.stdout.reconfigure(encoding='utf-8')
    sys.stderr.reconfigure(encoding='utf-8')
    sys.exit(main(sys.argv[1:]))
