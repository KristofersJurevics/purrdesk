"""Bütün projelerin tek bakışta durumu: `00-ozet/Proje durumu.md` üretir (model kullanmaz).

  python araclar/durum_ozeti.py          # dosyayı yeniden yaz
  python araclar/durum_ozeti.py --goster # yalnız ekrana

Kaynak: proje kartlarının frontmatter'ı
(durum, faz, sonraki_eylem, guncelleme), `<Proje> - oturumlar.md` son girdisi ve kartın
"Şu an çalışan" bölümü. Dosya otomatik üretilir, elle düzenlenmez.
"""

import sys as _sys  # noqa: E402
if __name__ == '__main__' and any(_a in ('-h', '--help') for _a in _sys.argv[1:]):
    # Tanınmayan seçenekler yok sayıldığı için --help eskiden betiği çalıştırıp dosya yazıyordu.
    _sys.stdout.reconfigure(encoding='utf-8')
    print(__doc__)
    raise SystemExit(0)
import re, sys
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from graf import kartlar, VAULT  # noqa: E402
from vault_ortak import boru_kacir  # noqa: E402

HEDEF = VAULT / '00-ozet' / 'Proje durumu.md'


def kisalt(s, n=90, tablo=True):
    s = boru_kacir((s or '').strip(), tablo=tablo)
    if len(s) <= n:
        return s
    kes = s[:n - 1]
    if kes.rfind('[[') > kes.rfind(']]'):  # bağlantının ortasından kesme
        kes = kes[:kes.rfind('[[')]
    return kes.rstrip() + '…'


def son_oturum(card):
    f = card.parent / f'{card.stem} - oturumlar.md'
    if not f.exists():
        return '', ''
    basl = re.findall(r'^## (\d{4}-\d\d-\d\d) · (.+)$', f.read_text(encoding='utf-8'), re.M)
    return basl[-1] if basl else ('', '')


def calisan(body):
    m = re.search(r'## Şu an çalışan\n(.*?)(?=\n## |\n> |\Z)', body, re.S)
    if not m:
        return ''
    # Yalnız bayrak satırları (`YYYY-AA-GG SS:DD · araç · iş`) sayılır; yer tutucu (*(yok)*) ve
    # başlığı unutulmuş düz metin bölümü bayrak gibi görünmesin .
    satir = [l.strip('- ').strip() for l in m.group(1).splitlines()]
    satir = [l for l in satir if re.match(r'\d{4}-\d\d-\d\d', l)]
    # 2 günden eski bayrak büyük olasılıkla kapanmamış oturumdur; silmek bayrağı koyanın işi, burada yalnız işaretlenir.
    bugun = date.today()
    def isaretle(l):
        try:
            gun = date.fromisoformat(l[:10])
        except ValueError:
            return l
        return f'{l} *(bayat? {(bugun - gun).days} gün)*' if (bugun - gun).days >= 1 else l  # 24 saat kuralı (AJAN-TALIMATI)
    return '; '.join(isaretle(l) for l in satir)


def uret():
    satirlar = []
    for card, meta, body in kartlar():
        tarih, arac = son_oturum(card)
        satirlar.append({
            'ad': card.stem, 'durum': meta.get('durum', ''), 'faz': meta.get('faz', ''),
            'sonraki': meta.get('sonraki_eylem', ''), 'guncel': meta.get('guncelleme', ''),
            'oturum': f'{tarih} {arac}'.strip(), 'calisan': calisan(body),
            'aktif': (card.parent / f'{card.stem} - bağlam.md').exists(),
        })
    satirlar.sort(key=lambda r: (not r['aktif'], r['oturum'] or r['guncel']), reverse=False)
    aktif = sorted([r for r in satirlar if r['aktif']], key=lambda r: r['oturum'] or r['guncel'], reverse=True)
    diger = sorted([r for r in satirlar if not r['aktif']], key=lambda r: r['ad'])
    out = [f"""---
id: proje-durumu
type: özet
tags: [sistem]
status: projection
statement_type: external_record
sensitivity: E2
allow_external_ai: false
guncelleme: {date.today().isoformat()}
---
# Proje durumu

> OTOMATİK ÜRETİLİR (`python araclar/durum_ozeti.py`), elle düzenleme. Kaynak: proje kartları ve oturum dosyaları.
> Bir projeye girmeden önce "nerede kalmıştık?" sorusunun cevabı burada; ayrıntı için projenin bağlam notu.
"""]
    calisanlar = [r for r in satirlar if r['calisan']]
    if calisanlar:
        out.append('## Şu an çalışan (aynı projeye ikinci ajan girmesin)')
        out += [f"- **{r['ad']}**: {r['calisan']}" for r in calisanlar]
        out.append('')
    out.append('## Aktif yazılım projeleri (son oturuma göre)')
    out.append('| Proje | Son oturum | Faz | Sıradaki eylem |')
    out.append('|---|---|---|---|')
    for r in aktif:
        out.append(f"| [[{r['ad']}]] | {r['oturum'] or '—'} | {kisalt(r['faz'], 60) or '—'} | {kisalt(r['sonraki'], 80) or '—'} |")
    out.append('')
    out.append('## Diğer proje kartları')
    out += [f"- [[{r['ad']}]] — {kisalt(r['durum'], 110, tablo=False) or '?'}" for r in diger]
    out.append('\nBağlantılar: [[Dizin]] · [[Şimdi]]\n')
    return '\n'.join(out)


if __name__ == '__main__':
    sys.stdout.reconfigure(encoding='utf-8')
    metin = uret()
    if '--goster' in sys.argv:
        print(metin)
    else:
        HEDEF.write_text(metin, encoding='utf-8', newline='\n')
        print(f'yazıldı: {HEDEF}')
