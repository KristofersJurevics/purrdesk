"""Kural notlarının mekanik denetimi (model kullanmaz, yalnız okur).

  python araclar/kural_denetimi.py            # rapor ekrana; bulgu varsa çıkış 1
  python araclar/kural_denetimi.py --selftest

Neden: kurallar notlara dağılınca
bayat yol, yönlendirme notuna giden bağlantı, iki notta tekrar eden kural ve şişen "her oturumda
yüklenen" katman fark edilmiyordu. Denetlenen dosyalar `KURAL_NOTLARI`; boyut sınırları `BUTCE`
([[Bağlam tarifleri]] bütçe tablosuyla aynı tutulur). Ayda bir bakımda çalıştırılır; `doktor.py` de çağırır.

Denetimler:
  1. bütçe     dosya boyutu sınırı aşıyor mu
  2. yol       `araclar/x.py` gibi vault içi yollar gerçekten var mı
  3. yönlendirme  [[bağlantı]] `status: deprecated` bir nota mı gidiyor
  4. tekrar    80+ karakterlik aynı cümle iki kural notunda birden mi
"""

import sys as _sys  # noqa: E402
if __name__ == '__main__' and any(_a in ('-h', '--help') for _a in _sys.argv[1:]):
    # Tanınmayan seçenekler yok sayıldığı için --help eskiden betiği çalıştırıp dosya yazıyordu.
    _sys.stdout.reconfigure(encoding='utf-8')
    print(__doc__)
    raise SystemExit(0)
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from vault_ortak import VAULT, KORUNAN, fm  # noqa: E402

KURAL_NOTLARI = ['CLAUDE.md', 'AGENTS.md', 'sistem/AJAN-TALIMATI.md', 'sistem/AJAN-TALIMATI (ayrıntı).md',
                 'Dizin.md', 'README.md', '00-ozet/Devir paketi.md', '00-ozet/Şimdi.md', '00-ozet/Beni tanı.md',
                 'sistem/Ajan dersleri.md', 'sistem/Bağlam tarifleri.md']
# Bayt sınırları. "Her oturum" katmanı küçük kalır (Anthropic: bağlam bütçesi; Claude Code: CLAUDE.md <200 satır).
BUTCE = {
    'AGENTS.md': 15000,                    # vault içi her oturum (CLAUDE.md @import)
    'sistem/AJAN-TALIMATI.md': 8000,       # başka projedeki her ajan oturumu
    '00-ozet/Şimdi.md': 4500,              # her oturum
    '00-ozet/Beni tanı.md': 6500,          # her oturum (kişisel yükleme)
    '00-ozet/Devir paketi.md': 4600,       # yeni yapay zekâya ilk verilen (~1000 token)
    'Dizin.md': 5200,                      # ajan yönlendiricisi
    'sistem/Ajan dersleri.md': 4500,       # oturum başında göz atılır
    '00-ozet/Haftalık rapor.md': 5000,     # genel-durum tarifi
    'sistem/Bağlam tarifleri.md': 5000,    # sık işlerin okuma tarifleri
}
# Üretilmiş içerik başka nottan kopyalandığı için tekrar sayılmaz.
TEKRAR_DISI = {'00-ozet/Devir paketi.md'}
# Bilerek bırakılmış eskimiş-not anışları (geçmişi anlatan cümle).
BILEREK = {('README.md', 'HARİTA')}
YOL_KOKLERI = ('araclar/', 'sistem/', '00-ozet/', '01-alanlar/', '02-notlar/', '03-kaynaklar/', 'planlar/',
               'projeler/', '09-arsiv/', 'skills/')


def notlar_haritasi():
    harita = {}
    for p in VAULT.rglob('*.md'):
        rel = p.relative_to(VAULT)
        if any(k in rel.parts for k in KORUNAN if k != 'skills') or any(x.startswith('.') for x in rel.parts):
            continue
        harita.setdefault(p.stem.lower(), p)
    return harita


def baglantilar(metin):
    metin = re.sub(r'```.*?```', '', metin, flags=re.S)
    return [m.split('|')[0].split('#')[0].strip() for m in re.findall(r'\[\[([^\]]+)\]\]', metin)]


def yollar(metin):
    out = []
    for tok in re.findall(r'`([^`\n]+)`', metin):
        t = tok.strip().removeprefix('VAULT/').removeprefix('python ').strip()
        m = re.match(r'^(\S+\.py)\b', t)  # `araclar/x.py --bayrak` → yalnız betik
        t = m.group(1) if m else t
        # Yalnız uzantılı dosya yolları; klasör adları bağlama göre göreli yazılabildiği için atlanır.
        if not t.startswith(YOL_KOKLERI) or not re.search(r'\.(md|py|base|json|yaml|ps1)$', t):
            continue
        if any(c in t for c in '<>*{}$~|') or re.search(r'YYYY|AA-GG', t):
            continue
        out.append(t)
    return out


def cumleler(metin):
    metin = re.sub(r'^---.*?\n---', '', metin, flags=re.S)
    for parca in re.split(r'(?<=[.!?])\s+|\n', metin):
        s = re.sub(r'\s+', ' ', parca).strip(' -*#>')
        if len(s) >= 80:
            yield s


def denetle(kok=VAULT, notlar=None, harita=None):
    notlar = notlar if notlar is not None else {r: (kok / r).read_text(encoding='utf-8')
                                                for r in KURAL_NOTLARI if (kok / r).exists()}
    harita = harita if harita is not None else notlar_haritasi()
    bulgular = []
    for rel, sinir in BUTCE.items():
        p = kok / rel
        if p.exists() and p.stat().st_size > sinir:
            bulgular.append(('bütçe', rel, f'{p.stat().st_size} B > {sinir} B'))
    gorulen = {}
    for rel, metin in notlar.items():
        for y in yollar(metin):
            if not (kok / y).exists():
                bulgular.append(('yol', rel, f'`{y}` bulunamadı'))
        for b in sorted(set(baglantilar(metin))):
            hedef = harita.get(b.lower())
            if hedef is None:
                continue  # kırık bağlantıyı vault_denetim.py zaten raporlar
            meta, _ = fm(hedef.read_text(encoding='utf-8'))
            if meta.get('status') == 'deprecated' and (rel, b) not in BILEREK:
                bulgular.append(('yönlendirme', rel, f'[[{b}]] eskimiş (deprecated) nota gidiyor'))
        if rel in TEKRAR_DISI:
            continue
        for c in set(cumleler(metin)):
            gorulen.setdefault(c, set()).add(rel)
    for c, yerler in gorulen.items():
        if len(yerler) > 1:
            bulgular.append(('tekrar', ' + '.join(sorted(yerler)), c[:90] + '…'))
    return bulgular


def main(argv):
    if '--selftest' in argv:
        return selftest()
    sys.stdout.reconfigure(encoding='utf-8')
    b = denetle()
    for tur, yer, mesaj in b:
        print(f'{tur:12} {yer}: {mesaj}')
    print(f'\nKural denetimi: {len(b)} bulgu')
    return 1 if b else 0


def selftest():
    import tempfile
    with tempfile.TemporaryDirectory() as d:
        kok = Path(d)
        (kok / 'araclar').mkdir()
        (kok / 'araclar' / 'var.py').write_text('', encoding='utf-8')
        eski = kok / 'Eski.md'
        eski.write_text('---\nstatus: deprecated\n---\nx', encoding='utf-8')
        uzun = 'Bu cümle iki kural notunda birden geçen ve en az seksen karakter uzunluğunda olan örnek bir kural cümlesidir.'
        notlar = {'A.md': f'`araclar/var.py` `araclar/yok.py --x` `sistem/Bir not.md` [[Eski]]\n{uzun}', 'B.md': uzun}
        b = denetle(kok, notlar, {'eski': eski})
        turler = sorted(t for t, _, _ in b)
        beklenen = ['tekrar', 'yol', 'yol', 'yönlendirme']  # yok.py ve boşluklu yol
        print('OK  ' if turler == beklenen else 'HATA', 'bulgu türleri', turler)
        return 0 if turler == beklenen else 1


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
