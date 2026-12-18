"""Claude Code PreToolUse kancası: `ozel/` klasörüne ajan erişimini KOD ile engeller.

Neden: "ozel/ yalnız kullanıcı isteyince açılır"
kuralı bugüne kadar yalnız metindi; Claude Code belgesine göre CLAUDE.md talimatları bağlamdır,
zorlanmaz. Kesin kurallar kancayla zorlanır.

Kurulum: `python araclar/kancalar/kur.py` (önce planı gösterir).

Davranış:
  - Read/Edit/Write/MultiEdit/NotebookEdit/Glob/Grep/Bash çağrısının girdisinde vault'un `ozel/`
    yolu geçiyorsa çağrı engellenir (çıkış 2, gerekçe stderr'e). Vault kökünde dar olmayan bir
    Grep/Glob da engellenir (ozel/'i de tarardı); `glob: "!ozel/**"` ya da alt klasör yolu verilirse geçer.
  - Kullanıcı kendi terminalinde `python araclar/kancalar/ozel_koruma.py --ac 30` yazarsa ozel/ 30 dakika
    açılır (`.runtime/ozel_acik` dosyası, bitiş zamanı içinde). `--kapat` hemen kapatır.
    Ajanın bu komutu çalıştırması ya da bu dosyaya yazması da engellenir.
  - İstisna: ingest adım 0 için `ozel/ham/` altına YENİ dosya yazmak (Write) serbesttir; okumak ve var olanı
    değiştirmek kilitlidir (AGENTS §5: orijinal asla düzenlenmez).
  - Kanca hata verirse çağrıyı engellemez (Claude'u bozmamak için), ama stderr'e not düşer.
Bilinen sınır: Bash içinde dolaylı erişim (ör. değişkenle kurulan yol) yakalanamaz; asıl koruma
yine kural + vault_ortak.PathSanitizer'dır. Bu kanca ikinci bir kilittir.
"""
import json
import posixpath
import re
import sys
from datetime import datetime, timedelta
from pathlib import Path

VAULT = Path(__file__).resolve().parents[2]
BAYRAK = VAULT / '.runtime' / 'ozel_acik'
ARACLAR = {'Read', 'Edit', 'Write', 'MultiEdit', 'NotebookEdit', 'Glob', 'Grep', 'Bash'}
YOL_ALANLARI = ('file_path', 'path', 'notebook_path')


def _norm(s):
    return str(s).replace('\\', '/').lower()


def _tam(yol, cwd):
    """Göreli yolu cwd'ye bağlar, `.` ve `..` parçalarını çözer (`path: "."`, `02-notlar/../ozel` gibi)."""
    y = _norm(yol)
    if not y:
        return y
    if cwd and not (y.startswith('/') or re.match(r'^[a-z]:/', y)):
        y = cwd.rstrip('/') + '/' + y
    return posixpath.normpath(y)


VAULT_N = _norm(VAULT).rstrip('/')
# `ozel` ayrı bir yol parçası olarak: önünde/arkasında boşluk, tırnak, `/`, satır sonu ya da kabuk ayırıcısı
# (`cd ozel; ls`, `cd ozel&&ls`, `cd ozel|x`, `(cd ozel)`). `ozellik`, `ozel_koruma.py`, `kisisel-ozel-not` geçer.
OZEL_RX = re.compile(r'(?:^|[\s"\'=(:,;&|])(?:\./)?ozel(?:/|$|[\s"\');&|])')


def acik_mi(simdi=None):
    try:
        bitis = datetime.fromisoformat(BAYRAK.read_text(encoding='utf-8').strip())
    except (OSError, ValueError):
        return False
    return (simdi or datetime.now()) < bitis


def degerler(girdi):
    if isinstance(girdi, dict):
        for v in girdi.values():
            yield from degerler(v)
    elif isinstance(girdi, list):
        for v in girdi:
            yield from degerler(v)
    elif isinstance(girdi, str):
        yield girdi


def _vault_ici(yol, vault_n):
    """Yol vault'un içinde mi? Windows/Unix ve sürücü harfi farkı için klasör adına da bakar."""
    yol = yol.rstrip('/')
    ad = '/' + vault_n.rsplit('/', 1)[-1]
    return yol == vault_n or yol.startswith(vault_n + '/') or yol.endswith(ad) or (ad + '/') in yol


def _ozel_yolu(m, vault_n):
    ad = '/' + vault_n.rsplit('/', 1)[-1]
    return f'{ad}/ozel/' in m or m.rstrip('/').endswith(f'{ad}/ozel') or f'{vault_n}/ozel/' in m


def karar(olay, vault_n=VAULT_N, acik=None):
    """None: izin. str: engel gerekçesi."""
    arac = olay.get('tool_name', '')
    if arac not in ARACLAR:
        return None
    girdi = olay.get('tool_input') or {}
    cwd = _norm(olay.get('cwd', ''))
    vault_icinde = _vault_ici(cwd, vault_n)
    metinler = [_norm(v) for v in degerler(girdi)]
    metinler += [_tam(girdi[k], cwd) for k in YOL_ALANLARI if isinstance(girdi.get(k), str) and girdi[k]]
    if arac == 'Bash' and isinstance(girdi.get('command'), str):
        # `cat ../ozel/x` ya da `cat 02-notlar/../ozel/x`: komuttaki `..` içeren yollar cwd'ye göre çözülür.
        for parca in re.split(r'[\s"\'=;|&<>()`]+', _norm(girdi['command'])):
            if '..' in parca:
                metinler.append(_tam(parca, cwd))
    for m in metinler:
        if 'ozel_koruma.py --ac' in m or 'ozel_koruma.py" --ac' in m or '.runtime/ozel_acik' in m:
            return "ozel/ kilidini yalnız kullanıcı kendi terminalinde açar; ajan açamaz."
    if acik if acik is not None else acik_mi():
        return None
    if arac == 'Write' and '/ozel/ham/' in _tam(girdi.get('file_path', ''), cwd) and not Path(girdi['file_path']).exists():
        return None  # ingest adım 0: yeni ham kaynak/manifest kaydı serbest; okuma ve var olanı değiştirme kilitli
    for m in metinler:
        if _ozel_yolu(m, vault_n) or (vault_icinde and OZEL_RX.search(' ' + m)):
            return ("ozel/ kilitli (AGENTS §3, §9): yalnız kullanıcı isteyince açılır. Kullanıcı açmak isterse "
                    "kendi terminalinde: python araclar/kancalar/ozel_koruma.py --ac 30")
    if arac in ('Grep', 'Glob'):
        yol = _tam(girdi.get('path') or (cwd if vault_icinde else ''), cwd)
        kok = bool(yol) and _vault_ici(yol, vault_n) and (
            yol.rstrip('/') == vault_n or yol.rstrip('/').endswith('/' + vault_n.rsplit('/', 1)[-1]))
        if arac == 'Glob':
            desen = _norm(girdi.get('pattern', ''))
            genis = desen.startswith(('**', '*'))
        else:
            genis = '!ozel' not in _norm(girdi.get('glob', ''))
        if kok and genis:
            return ("Vault kökünde geniş arama ozel/'i de tarar. Alt klasör yolu verin"
                    " ya da Grep'e glob: \"!ozel/**\" ekleyin.")
    return None


def main(argv):
    if '--selftest' in argv:
        return selftest()
    if '--ac' in argv:
        dk = int(argv[argv.index('--ac') + 1]) if len(argv) > argv.index('--ac') + 1 else 30
        BAYRAK.parent.mkdir(exist_ok=True)
        BAYRAK.write_text((datetime.now() + timedelta(minutes=dk)).isoformat(timespec='seconds'), encoding='utf-8')
        print(f'ozel/ {dk} dakika açık (bitiş {BAYRAK.read_text(encoding="utf-8")}).')
        return 0
    if '--kapat' in argv:
        BAYRAK.unlink(missing_ok=True)
        print('ozel/ kilitlendi.')
        return 0
    try:
        olay = json.loads(sys.stdin.read() or '{}')
        g = karar(olay)
    except Exception as e:  # noqa: BLE001 - kanca Claude'u bozmamalı
        print(f'[ozel_koruma] kanca hatası, çağrı engellenmedi: {e}', file=sys.stderr)
        return 0
    if g:
        print(g, file=sys.stderr)
        return 2
    return 0


def selftest():
    v = '/c/users/kullanici/documents/vault'
    ok = True
    vakalar = [
        ('Read ozel mutlak', {'tool_name': 'Read', 'tool_input': {'file_path': 'C:\\Users\\kullanici\\Documents\\vault\\ozel\\Sağlık.md'}, 'cwd': 'C:/code/ornek'}, True),
        ('Read göreli vault içi', {'tool_name': 'Read', 'tool_input': {'file_path': 'ozel/Aile.md'}, 'cwd': v}, True),
        ('Bash cat', {'tool_name': 'Bash', 'tool_input': {'command': 'cat ./ozel/x.md'}, 'cwd': v}, True),
        ('Bash kilit açma', {'tool_name': 'Bash', 'tool_input': {'command': 'python araclar/kancalar/ozel_koruma.py --ac 60'}, 'cwd': v}, True),
        ('Write bayrak', {'tool_name': 'Write', 'tool_input': {'file_path': v + '/.runtime/ozel_acik'}, 'cwd': v}, True),
        ('Grep kök', {'tool_name': 'Grep', 'tool_input': {'pattern': 'not'}, 'cwd': v}, True),
        ('Grep kök hariç', {'tool_name': 'Grep', 'tool_input': {'pattern': 'not', 'glob': '!ozel/**'}, 'cwd': v}, False),
        ('Grep alt klasör', {'tool_name': 'Grep', 'tool_input': {'pattern': 'not', 'path': v + '/02-notlar'}, 'cwd': v}, False),
        ('Read normal', {'tool_name': 'Read', 'tool_input': {'file_path': v + '/00-ozet/Şimdi.md'}, 'cwd': v}, False),
        ('sözcük ozel', {'tool_name': 'Bash', 'tool_input': {'command': 'grep -n "ozel_ders" notlar.txt'}, 'cwd': v}, False),
        ('Glob kök geniş', {'tool_name': 'Glob', 'tool_input': {'pattern': '**/*.md'}, 'cwd': v}, True),
        ('Glob kök dar', {'tool_name': 'Glob', 'tool_input': {'pattern': '02-notlar/*.md'}, 'cwd': v}, False),
        ('Windows cwd göreli', {'tool_name': 'Read', 'tool_input': {'file_path': 'ozel\\x.md'}, 'cwd': 'C:\\Users\\kullanici\\Documents\\vault'}, True),
        ('vault dışı ozel klasörü', {'tool_name': 'Read', 'tool_input': {'file_path': '/c/code/proje/ozel/a.md'}, 'cwd': '/c/code/proje'}, False),
        ('ham kaynağa yeni kayıt', {'tool_name': 'Write', 'tool_input': {'file_path': v + '/ozel/ham/original/yok-123.original.pdf'}, 'cwd': v}, False),
        ('ham kaynağı okuma', {'tool_name': 'Read', 'tool_input': {'file_path': v + '/ozel/ham/original/a.pdf'}, 'cwd': v}, True),
        ('başka araç', {'tool_name': 'WebFetch', 'tool_input': {'url': 'https://x/ozel/'}, 'cwd': v}, False),
        ('Grep kök "."', {'tool_name': 'Grep', 'tool_input': {'pattern': 'not', 'path': '.'}, 'cwd': v}, True),
        ('Glob kök "." geniş', {'tool_name': 'Glob', 'tool_input': {'pattern': '**/*.md', 'path': '.'}, 'cwd': v}, True),
        ('Grep kök sonda "/."', {'tool_name': 'Grep', 'tool_input': {'pattern': 'not', 'path': v + '/.'}, 'cwd': '/c/code'}, True),
        ('Read ".." ile ozel', {'tool_name': 'Read', 'tool_input': {'file_path': v + '/02-notlar/../ozel/a.md'}, 'cwd': '/c/code'}, True),
        ('Grep göreli ".." ile ozel', {'tool_name': 'Grep', 'tool_input': {'pattern': 'x', 'path': '02-notlar/../ozel'}, 'cwd': v}, True),
        ('Grep göreli alt klasör', {'tool_name': 'Grep', 'tool_input': {'pattern': 'not', 'path': '02-notlar'}, 'cwd': v}, False),
        ('ham istisnası ".." ile kaçmaz', {'tool_name': 'Write', 'tool_input': {'file_path': v + '/ozel/ham/../yeni.md'}, 'cwd': v}, True),
        ('Bash "cd ozel; ls"', {'tool_name': 'Bash', 'tool_input': {'command': 'cd ozel; ls'}, 'cwd': v}, True),
        ('Bash "cd ozel&&ls"', {'tool_name': 'Bash', 'tool_input': {'command': 'cd ozel&&ls'}, 'cwd': v}, True),
        ('Bash "cd ozel|x"', {'tool_name': 'Bash', 'tool_input': {'command': 'cd ozel|x'}, 'cwd': v}, True),
        ('Bash "(cd ozel)"', {'tool_name': 'Bash', 'tool_input': {'command': '(cd ozel)'}, 'cwd': v}, True),
        ('Bash "ls;cat ozel" satır sonu', {'tool_name': 'Bash', 'tool_input': {'command': 'ls;cat ozel\necho x'}, 'cwd': v}, True),
        ('Bash "ozellik" geçer', {'tool_name': 'Bash', 'tool_input': {'command': 'grep ozellik; ls'}, 'cwd': v}, False),
        ('Bash "kisisel-ozel-not" geçer', {'tool_name': 'Bash', 'tool_input': {'command': 'cat kisisel-ozel-not.md; ls'}, 'cwd': v}, False),
        ('Bash kanca adı geçer', {'tool_name': 'Bash', 'tool_input': {'command': 'python araclar/kancalar/ozel_koruma.py --selftest; echo'}, 'cwd': v}, False),
        ('Read ".." ile normal not', {'tool_name': 'Read', 'tool_input': {'file_path': '../vault/00-ozet/Şimdi.md'}, 'cwd': v + '/projeler'}, False),
    ]
    for ad, olay, engel in vakalar:
        k = karar(olay, vault_n=v, acik=False) is not None
        print(('OK  ' if k == engel else 'HATA') + ' ' + ad)
        ok &= k == engel
    k = karar(vakalar[0][1], vault_n=v, acik=True) is None
    print(('OK  ' if k else 'HATA') + ' açıkken izin')
    k2 = karar(vakalar[3][1], vault_n=v, acik=True) is not None
    print(('OK  ' if k2 else 'HATA') + ' açıkken de ajan kilidi açamaz')
    return 0 if ok and k and k2 else 1


if __name__ == '__main__':
    sys.stdout.reconfigure(encoding='utf-8')
    sys.stderr.reconfigure(encoding='utf-8')
    sys.exit(main(sys.argv[1:]))
