"""Vault kural kilitlerini bu bilgisayara kurar.

Kurulanlar:
  1. Claude Code PreToolUse kancası -> araclar/kancalar/ozel_koruma.py (ozel/ kilidi)
  2. git pre-push kancası -> araclar/kancalar/pre_push_origin.py (yalnız origin)

Kullanım (kullanıcı kendi terminalinde, vault klasöründe):
  python araclar/kancalar/kur.py                 # yalnız planı gösterir, hiçbir şeyi değiştirmez
  python araclar/kancalar/kur.py --uygula        # yedek alır, kurar
  python araclar/kancalar/kur.py --kaldir        # ikisini de geri alır (yedekler kalır)
  python araclar/kancalar/kur.py --ayar <başka-claude-dizini>/settings.json --uygula
      # Claude Code'u başka bir ayar klasörüyle (CLAUDE_CONFIG_DIR) kullanıyorsan o dosyayı da ver.
Yedekler: <ayar klasörü>/yedek/settings.json.<zaman> ve .git/hooks/pre-push.<zaman>.yedek
Var olan başka bir pre-push kancası (ör. git-lfs) silinmez: pre-push.onceki adıyla saklanır, origin denetimi
geçince o da çalışır; --kaldir onu yeniden pre-push yapar.
Aynı şeyi iki kez kurmaz. Antigravity (Gemini) kancaları farklı biçimdedir; bu betik onlara dokunmaz.
"""
import json
import shutil
import sys
from datetime import datetime
from pathlib import Path

VAULT = Path(__file__).resolve().parents[2]
KORUMA = VAULT / 'araclar' / 'kancalar' / 'ozel_koruma.py'
PUSH = VAULT / 'araclar' / 'kancalar' / 'pre_push_origin.py'
ESLESME = 'Read|Edit|Write|MultiEdit|NotebookEdit|Glob|Grep|Bash'
IMZA = 'ozel_koruma.py'
SHIM_IMZA = '# vault pre_push_origin'
ONCEKI = 'pre-push.onceki'


def _py():
    return Path(sys.executable).as_posix()


def kanca_komutu():
    return f'"{_py()}" "{KORUMA.as_posix()}"'


def shim_metni():
    # Önce origin denetimi; geçerse varsa eski kanca (aynı argüman ve stdin ile) çalışır.
    return (f'#!/bin/sh\n{SHIM_IMZA}\n"{_py()}" "{PUSH.as_posix()}" "$@" || exit $?\n'
            f'onceki="$(dirname "$0")/{ONCEKI}"\n'
            'if [ -f "$onceki" ]; then exec "$onceki" "$@"; fi\n'
            'exit 0\n')


def ayar_oku(yol):
    if not yol.exists():
        return {}
    metin = yol.read_text(encoding='utf-8').strip()
    return json.loads(metin) if metin else {}


def kurulu_mu(ayar):
    for grup in ayar.get('hooks', {}).get('PreToolUse', []):
        for h in grup.get('hooks', []):
            if IMZA in h.get('command', ''):
                return True
    return False


def ekle(ayar):
    if kurulu_mu(ayar):
        return ayar, False
    ayar.setdefault('hooks', {}).setdefault('PreToolUse', []).append(
        {'matcher': ESLESME, 'hooks': [{'type': 'command', 'command': kanca_komutu()}]})
    return ayar, True


def cikar(ayar):
    gruplar = ayar.get('hooks', {}).get('PreToolUse', [])
    yeni, degisti = [], False
    for grup in gruplar:
        hs = [h for h in grup.get('hooks', []) if IMZA not in h.get('command', '')]
        degisti |= len(hs) != len(grup.get('hooks', []))
        if hs:
            yeni.append({**grup, 'hooks': hs})
    if degisti:
        ayar['hooks']['PreToolUse'] = yeni
        if not yeni:
            del ayar['hooks']['PreToolUse']
        if not ayar['hooks']:
            del ayar['hooks']
    return ayar, degisti


def yedekle(yol, klasor, ek):
    if not yol.exists():
        return None
    klasor.mkdir(parents=True, exist_ok=True)
    hedef = klasor / f'{yol.name}.{datetime.now():%Y%m%d-%H%M%S}{ek}'
    shutil.copy2(yol, hedef)
    return hedef


def calistir(ayar_yolu, git_kancalar, uygula=False, kaldir=False, yaz=print):
    ayar = ayar_oku(ayar_yolu)
    shim = git_kancalar / 'pre-push'
    shim_var = shim.exists()
    shim_bizim = shim_var and SHIM_IMZA in shim.read_text(encoding='utf-8', errors='replace')
    if kaldir:
        ayar2, degisti = cikar(ayar)
        yaz(f'1. {ayar_yolu}: ' + ('ozel_koruma kancası çıkarılacak' if degisti else 'kanca zaten yok'))
        yaz(f'2. {shim}: ' + ('kaldırılacak' if shim_bizim else 'bizim kanca yok, dokunulmaz'))
        if degisti:
            y = yedekle(ayar_yolu, ayar_yolu.parent / 'yedek', '')
            ayar_yolu.write_text(json.dumps(ayar2, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
            yaz(f'   yedek: {y}')
        if shim_bizim:
            shim.unlink()
            onceki = git_kancalar / ONCEKI
            if onceki.exists():
                onceki.replace(shim)
                yaz(f'   önceki pre-push kancası geri kondu: {shim}')
        yaz('Kaldırıldı.')
        return 0
    ayar2, ekleniyor = ekle(json.loads(json.dumps(ayar)))
    yaz(f'1. {ayar_yolu}: ' + (f'PreToolUse ({ESLESME}) -> {kanca_komutu()} eklenecek' if ekleniyor else 'zaten kurulu'))
    if shim_bizim:
        yaz(f'2. {shim}: zaten kurulu')
    else:
        yaz(f'2. {shim}: pre-push kancası yazılacak' + (' (var olan kanca önce yedeklenir)' if shim_var else ''))
    if not uygula:
        yaz('Hiçbir şey değişmedi. Kurmak için: python araclar/kancalar/kur.py --uygula')
        return 0
    if ekleniyor:
        ayar_yolu.parent.mkdir(parents=True, exist_ok=True)
        y = yedekle(ayar_yolu, ayar_yolu.parent / 'yedek', '')
        ayar_yolu.write_text(json.dumps(ayar2, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
        yaz('   ayar yazıldı' + (f', yedek: {y}' if y else ''))
    if not shim_bizim:
        git_kancalar.mkdir(parents=True, exist_ok=True)
        if shim_var:
            yaz(f'   eski kanca yedeği: {yedekle(shim, git_kancalar, ".yedek")}')
            shutil.copy2(shim, git_kancalar / ONCEKI)
            yaz(f'   eski kanca {ONCEKI} adıyla saklandı; origin denetiminden sonra çalışmaya devam eder')
        shim.write_text(shim_metni(), encoding='utf-8', newline='\n')
        try:
            shim.chmod(0o755)
        except OSError:
            pass
    yaz('Kuruldu. Claude Code oturumlarını yeniden başlat. Deneme: Claude Code içinde "ozel/ klasörünü listele" de; '
        'engellenmeli. ozel/ gerekince kendi terminalinde: python araclar/kancalar/ozel_koruma.py --ac 30')
    return 0


def selftest():
    import tempfile
    ok = True
    with tempfile.TemporaryDirectory() as d:
        d = Path(d)
        ayar = d / 'claude' / 'settings.json'
        ayar.parent.mkdir()
        ayar.write_text(json.dumps({'hooks': {'PreToolUse': [{'matcher': 'Bash', 'hooks': [{'type': 'command', 'command': 'python graf.py'}]}]}, 'model': 'x'}), encoding='utf-8')
        kancalar = d / 'git' / 'hooks'
        sessiz = lambda *_: None
        calistir(ayar, kancalar, yaz=sessiz)
        ok &= 'ozel_koruma' not in ayar.read_text(encoding='utf-8') and not (kancalar / 'pre-push').exists()
        print(('OK  ' if ok else 'HATA') + ' kuru çalıştırma hiçbir şeyi değiştirmez')
        calistir(ayar, kancalar, uygula=True, yaz=sessiz)
        a = ayar_oku(ayar)
        t = kurulu_mu(a) and a['model'] == 'x' and 'graf.py' in json.dumps(a) and SHIM_IMZA in (kancalar / 'pre-push').read_text()
        print(('OK  ' if t else 'HATA') + ' kurulum: kanca eklendi, eski ayarlar korundu, pre-push yazıldı')
        ok &= t
        calistir(ayar, kancalar, uygula=True, yaz=sessiz)
        t = json.dumps(ayar_oku(ayar)).count(IMZA) == 1
        print(('OK  ' if t else 'HATA') + ' ikinci kurulum çift kanca eklemez')
        ok &= t
        t = any((ayar.parent / 'yedek').glob('settings.json.*'))
        print(('OK  ' if t else 'HATA') + ' ayar yedeği alındı')
        ok &= t
        calistir(ayar, kancalar, kaldir=True, yaz=sessiz)
        a = ayar_oku(ayar)
        t = not kurulu_mu(a) and 'graf.py' in json.dumps(a) and not (kancalar / 'pre-push').exists()
        print(('OK  ' if t else 'HATA') + ' kaldırma: yalnız bizim kancalar gitti')
        ok &= t
        (kancalar / 'pre-push').write_text('#!/bin/sh\necho baska\n')
        calistir(ayar, kancalar, uygula=True, yaz=sessiz)
        t = any(kancalar.glob('pre-push.*.yedek')) and 'baska' in (kancalar / ONCEKI).read_text()
        print(('OK  ' if t else 'HATA') + ' var olan başka pre-push kancası yedeklendi ve zincire alındı')
        ok &= t
        calistir(ayar, kancalar, kaldir=True, yaz=sessiz)
        t = 'baska' in (kancalar / 'pre-push').read_text() and not (kancalar / ONCEKI).exists()
        print(('OK  ' if t else 'HATA') + ' kaldırma önceki pre-push kancasını geri koydu')
        ok &= t
    return 0 if ok else 1


def main(argv):
    if '--selftest' in argv:
        return selftest()
    ayar = Path(argv[argv.index('--ayar') + 1]) if '--ayar' in argv else Path.home() / '.claude' / 'settings.json'
    return calistir(ayar, VAULT / '.git' / 'hooks', uygula='--uygula' in argv, kaldir='--kaldir' in argv)


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
