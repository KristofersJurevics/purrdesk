"""Haftalık rapor: `00-ozet/Haftalık rapor.md` üretir (model kullanmaz; ajan yalnız kısa yorum ekler).

  python araclar/haftalik_rapor.py            # raporu yaz (yeni haftaysa eskisini arşive taşı)
  python araclar/haftalik_rapor.py --goster   # yalnız ekrana
  python araclar/haftalik_rapor.py --selftest

Neden: vault'ta dönemsel rapor yoktu. Fikir:
Tiago Forte haftalık gözden geçirme (geriye 1-2 hafta, ileriye 4 hafta, "başkasını bekleyenler") ve
Generative Agents "yansıma". Kaynaklar yalnız vault: `log.md`, proje kartları ve oturum notları,
`00-ozet/Şimdi.md`, `planlar/` aşamaları, `review_by` alanları, `inbox.md`, [[Ajan dersleri]].

Rapor E2'dir (Proje durumu gibi). `ozel/` ve izin dışı notlar okunmaz (graf.kartlar ve vault_ortak.okunabilir_mi).
"## Ajan yorumu" bölümü aynı hafta içinde yeniden üretimde korunur; yeni haftada eski rapor
`09-arsiv/raporlar/YYYY-Hnn.md` olarak taşınır. Windows dışında `TZ=Europe/Istanbul` ile çalıştırın.
"""

import sys as _sys  # noqa: E402
if __name__ == '__main__' and any(_a in ('-h', '--help') for _a in _sys.argv[1:]):
    # Tanınmayan seçenekler yok sayıldığı için --help eskiden betiği çalıştırıp dosya yazıyordu.
    _sys.stdout.reconfigure(encoding='utf-8')
    print(__doc__)
    raise SystemExit(0)
import re
import sys
from datetime import date, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from vault_ortak import VAULT, KORUNAN, boru_kacir, fm, okunabilir_mi  # noqa: E402

HEDEF = VAULT / '00-ozet' / 'Haftalık rapor.md'
ARSIV = VAULT / '09-arsiv' / 'raporlar'
YORUM_BASLIK = '## Ajan yorumu'
YORUM_BOS = '_Ajan, raporu okuyup en çok 5 satır yazar: haftanın ana çıktısı, dikkat isteyen 1-2 şey, sorulacak soru. Çıkarımlar "(çıkarım)" diye işaretlenir._'


def hafta(bugun):
    y, w, _ = bugun.isocalendar()
    bas = bugun - timedelta(days=bugun.weekday())
    return f'{y}-H{w:02d}', bas, bas + timedelta(days=6)


def kisalt(s, n=110):
    s = re.sub(r'\s+', ' ', boru_kacir(s)).strip()
    if len(s) <= n:
        return s
    kes = s[:n - 1]
    if kes.rfind('[[') > kes.rfind(']]'):  # bağlantının ortasından kesme
        kes = kes[:kes.rfind('[[')].rstrip(' →')
    return kes.rstrip() + '…'


def log_girdileri(metin, bas, son):
    out = []
    for g, tur, baslik in re.findall(r'^## \[(\d{4}-\d\d-\d\d)\] ([^|\n]+?)\s*\|\s*(.+)$', metin, re.M):
        try:
            d = date.fromisoformat(g)
        except ValueError:
            continue
        if bas <= d <= son:
            out.append((g, tur.strip(), baslik.strip()))
    return out


def notlar():
    for p in VAULT.rglob('*.md'):
        rel = p.relative_to(VAULT)
        if any(x in KORUNAN or x.startswith('.') for x in rel.parts) or 'sablonlar' in rel.parts:
            continue
        try:
            meta, govde = fm(p.read_text(encoding='utf-8', errors='replace'))
        except OSError:
            continue
        if okunabilir_mi(rel.as_posix(), meta)[0]:
            yield rel.as_posix(), meta, govde


def bolum(govde, bas):
    m = re.search(r'^## ' + re.escape(bas) + r'.*?\n(.*?)(?=^## |\Z)', govde, re.S | re.M)
    return [l.strip()[2:].strip() for l in (m.group(1) if m else '').splitlines() if l.strip().startswith('- ')]


def topla(bugun):
    from graf import kartlar
    kod, bas, son = hafta(bugun)
    gecen_bas = bas - timedelta(days=7)
    v = {'kod': kod, 'bas': bas, 'son': son, 'bugun': bugun}
    log = (VAULT / 'log.md').read_text(encoding='utf-8')
    v['log'] = log_girdileri(log, gecen_bas, son)
    oturum, bekleyen = {}, []
    for kart, meta, _ in kartlar():
        f = kart.parent / f'{kart.stem} - oturumlar.md'
        if f.exists():
            for g in re.findall(r'^## (\d{4}-\d\d-\d\d) ·', f.read_text(encoding='utf-8', errors='replace'), re.M):
                try:
                    if gecen_bas <= date.fromisoformat(g) <= son:
                        oturum[kart.stem] = oturum.get(kart.stem, 0) + 1
                except ValueError:
                    pass
        # Başkasını bekleyen işler: kartta `bekleniyor:` alanı varsa o; yoksa sonraki_eylem'de bekleme sözcüğü
        # (çıkarım; ortak adlarını da yakalamak için aşağıdaki desene ekleyebilirsin).
        s = meta.get('bekleniyor') or meta.get('sonraki_eylem', '')
        if meta.get('durum', 'aktif') in ('aktif', 'beklemede', '') and (
                meta.get('bekleniyor') or re.search(r'bekle|bekliyor|onay', s, re.I)):
            bekleyen.append((kart.stem, s))
    v['oturum'] = sorted(oturum.items(), key=lambda x: -x[1])
    v['bekleyen_kart'] = bekleyen
    simdi_meta, simdi = fm((VAULT / '00-ozet' / 'Şimdi.md').read_text(encoding='utf-8'))
    v['simdi_tarih'] = simdi_meta.get('guncelleme', '?')
    v['takvim'] = bolum(simdi, 'Önümüzdeki 14 gün')
    v['beni_bekleyen'] = bolum(simdi, 'Beni bekleyenler')
    gecmis, yaklasan, asama = [], [], {}
    for rel, meta, _ in notlar():
        rb = str(meta.get('review_by', ''))[:10]
        if rb:
            try:
                d = date.fromisoformat(rb)
                if d < bugun:
                    gecmis.append((rel, rb))
                elif d <= bugun + timedelta(days=28):
                    yaklasan.append((rel, rb))
            except ValueError:
                pass
        if rel.startswith('planlar/'):
            a = meta.get('asama', 'yok')
            asama.setdefault(a, []).append(Path(rel).stem)
    v['review_gecmis'], v['review_yaklasan'], v['asama'] = sorted(gecmis), sorted(yaklasan, key=lambda x: x[1]), asama
    inbox = (VAULT / 'inbox.md').read_text(encoding='utf-8')
    v['inbox'] = len(re.findall(r'^(?:-\s+(?:\[ \]\s+)?)?\[?\d{4}-\d\d-\d\d\b', inbox, re.M))
    ders = VAULT / 'sistem' / 'Ajan dersleri.md'
    dersler = ders.read_text(encoding='utf-8') if ders.exists() else ''
    v['ders'] = [l[2:] for l in dersler.splitlines() if re.match(r'- \d{4}-\d\d-\d\d', l)
                 and gecen_bas.isoformat() <= l[2:12] <= son.isoformat()]
    return v


def yaz(v, yorum=YORUM_BOS):
    tr = lambda d: d.strftime('%d.%m.%Y')
    o = [f"""---
id: haftalik-rapor
type: özet
tags: [sistem]
status: projection
statement_type: external_record
sensitivity: E2
allow_external_ai: false
guncelleme: {v['bugun'].isoformat()}
review_by: {(v['son'] + timedelta(days=1)).isoformat()}
ozet: "{v['kod']} haftalık raporu: son iki haftada olanlar, önümüzdeki 4 hafta, bekleyenler ve vault sağlığı."
---
# Haftalık rapor ({v['kod']}: {tr(v['bas'])} – {tr(v['son'])})

> OTOMATİK ÜRETİLİR (`python araclar/haftalik_rapor.py`, {tr(v['bugun'])}); elle yalnız "Ajan yorumu" yazılır. Eski raporlar `09-arsiv/raporlar/`. Ayrıntı için bağlantılı notları aç; bu rapor yazıldığı anı gösterir.
"""]
    o.append('## Son iki haftada ne oldu')
    if v['oturum']:
        o.append('- **Proje oturumları:** ' + ' · '.join(f'[[{a}]] {n}' for a, n in v['oturum'][:10]))
    turler = {}
    for g, tur, b in v['log']:
        turler.setdefault(tur, []).append((g, b))
    for tur, liste in sorted(turler.items()):
        o.append(f'- **log, {tur} ({len(liste)}):** ' + '; '.join(kisalt(b, 60) for _, b in liste[-6:]) + (' …' if len(liste) > 6 else ''))
    if not v['oturum'] and not v['log']:
        o.append('- Kayıt yok.')
    o.append('')
    o.append(f"## Önümüzdeki 4 hafta (kaynak [[Şimdi]] {v['simdi_tarih']} ve `review_by`)")
    o += [f'- {kisalt(t, 170)}' for t in v['takvim']] or ['- Şimdi notunda tarih yok.']
    if v['review_yaklasan']:
        o.append('- **Gözden geçirilecek notlar:** ' + ' · '.join(f'[[{Path(r).stem}]] ({d[5:]})' for r, d in v['review_yaklasan'][:8]))
    o.append('')
    o.append('## Bekleyenler')
    if v['beni_bekleyen']:
        o.append(f"- **Beni bekleyen:** {kisalt(v['beni_bekleyen'][0], 260)}")
    for ad, s in v['bekleyen_kart'][:8]:
        o.append(f'- **[[{ad}]]** (kart, başkasına bağlı görünüyor; çıkarım): {kisalt(s, 110)}')
    karar = v['asama'].get('karar-bekliyor', [])
    if karar:
        o.append('- **Karar bekleyen planlar:** ' + ' · '.join(f'[[{p}]]' for p in karar))
    o.append('')
    o.append('## Vault sağlığı')
    o.append(f"- `inbox.md`: {v['inbox']} satır işlenmeyi bekliyor.")
    o.append(f"- `review_by` tarihi geçmiş not: {len(v['review_gecmis'])}" + (' → ' + ' · '.join(f'[[{Path(r).stem}]]' for r, _ in v['review_gecmis'][:6]) if v['review_gecmis'] else ''))
    o.append('- Plan aşamaları: ' + ' · '.join(f'{a} {len(l)}' for a, l in sorted(v['asama'].items())))
    if v['ders']:
        o.append(f"- Bu dönemde yazılan ajan dersi: {len(v['ders'])} ([[Ajan dersleri]])")
    o.append('')
    o.append(YORUM_BASLIK)
    o.append(yorum.strip())
    o.append('\nBağlantılar: [[Şimdi]] · [[Proje durumu]] · [[Dizin]]\n')
    return '\n'.join(o)


def mevcut_yorum(metin):
    i = metin.find(YORUM_BASLIK)
    if i < 0:
        return None
    gov = metin[i + len(YORUM_BASLIK):]
    j = gov.find('\nBağlantılar:')
    return gov[:j].strip() if j >= 0 else gov.strip()


def main(argv):
    if '--selftest' in argv:
        return selftest()
    sys.stdout.reconfigure(encoding='utf-8')
    v = topla(date.today())
    yorum = YORUM_BOS
    if HEDEF.exists():
        eski = HEDEF.read_text(encoding='utf-8')
        m = re.search(r'^# Haftalık rapor \((\d{4}-H\d\d)', eski, re.M)
        if m and m.group(1) != v['kod']:
            ARSIV.mkdir(parents=True, exist_ok=True)
            (ARSIV / f'{m.group(1)}.md').write_text(eski.replace('id: haftalik-rapor', f'id: haftalik-rapor-{m.group(1).lower()}'), encoding='utf-8', newline='\n')
            print(f'arşivlendi: 09-arsiv/raporlar/{m.group(1)}.md')
        elif m:
            yorum = mevcut_yorum(eski) or YORUM_BOS
    metin = yaz(v, yorum)
    if '--goster' in argv:
        print(metin)
        return 0
    HEDEF.write_text(metin, encoding='utf-8', newline='\n')
    print(f'yazıldı: {HEDEF.relative_to(VAULT)} ({len(metin.encode())} B)')
    return 0


def selftest():
    ok = True
    kod, bas, son = hafta(date(2026, 12, 12))
    for ad, k in [('hafta kodu', kod == '2026-H50'), ('pazartesi', bas == date(2026, 12, 7)), ('pazar', son == date(2026, 12, 13))]:
        print(('OK  ' if k else 'HATA') + ' ' + ad)
        ok &= k
    log = '## [2026-12-12] karar | A\n## [2026-11-01] lint | eski\n## [2026-12-01] düzen | B\n'
    g = log_girdileri(log, date(2026, 11, 30), date(2026, 12, 13))
    k = [x[2] for x in g] == ['A', 'B']
    print(('OK  ' if k else 'HATA') + ' log süzme')
    ok &= k
    v = {'kod': kod, 'bas': bas, 'son': son, 'bugun': date(2026, 12, 12), 'log': g, 'oturum': [('X', 2)],
         'bekleyen_kart': [('Y', 'ortak onayı bekleniyor')], 'simdi_tarih': '2026-12-12', 'takvim': ['14 Aralık: son gün'],
         'beni_bekleyen': ['başvuru'], 'review_gecmis': [], 'review_yaklasan': [], 'asama': {'bitti': ['P']}, 'inbox': 0, 'ders': []}
    m = yaz(v, 'yorum satırı')
    for ad, k in [('başlık', '2026-H50' in m), ('yorum korunur', mevcut_yorum(m) == 'yorum satırı'),
                  ('bekleyen kart', '[[Y]]' in m), ('takvim', '14 Aralık' in m),
                  ('bağlantı kesilmez', kisalt('abc → [[Uzun bir not adı burada]]', 14) == 'abc…'),
                  ('takma ad korunur', kisalt('a | [[Not|ad]]') == 'a / [[Not|ad]]')]:
        print(('OK  ' if k else 'HATA') + ' ' + ad)
        ok &= k
    return 0 if ok else 1


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
