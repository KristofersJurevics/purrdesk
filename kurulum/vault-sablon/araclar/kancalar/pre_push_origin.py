"""git pre-push kancası: vault yalnız kullanıcının kendi private GitHub deposuna (origin) gönderilir.

AGENTS §9.5 metindeki kuralı kodla zorlar: push yalnız `origin` adlı uzak depoya ve yalnız
github.com adresine yapılabilir. Kurulum: `python araclar/kancalar/kur.py --uygula` (.git/hooks/pre-push yazar).
git, kancaya argüman olarak uzak adını ve URL'sini verir; izinli değilse çıkış 1 = push iptal.
Deponun private olduğunu GitHub'da sen ayarlarsın; kanca bunu denetleyemez.
"""
import re
import sys

GITHUB = re.compile(r'^(?:https://(?:[^@/]+@)?github\.com/|git@github\.com:|ssh://git@github\.com/)'
                    r'[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+?(?:\.git)?/?$', re.I)


def izinli_mi(uzak, url):
    return (uzak or '').strip() == 'origin' and bool(GITHUB.match((url or '').strip()))


def main(argv):
    if '--selftest' in argv:
        vakalar = [
            ('origin', 'https://github.com/kullanici/vault', True),
            ('origin', 'https://github.com/kullanici/vault.git', True),
            ('origin', 'git' + '@github.com:kullanici/vault.git', True),
            ('origin', 'https://x-access-token' + '@github.com/kullanici/vault', True),
            ('yedek', 'https://github.com/kullanici/vault', False),
            ('origin', 'https://gitlab.com/kullanici/vault', False),
            ('origin', 'https://github.com.kotu.site/kullanici/vault', False),
            ('origin', 'D:/yedek/vault.git', False),
        ]
        ok = True
        for uzak, url, beklenen in vakalar:
            d = izinli_mi(uzak, url) == beklenen
            ok &= d
            print(('OK  ' if d else 'HATA') + f' {uzak} {url}')
        return 0 if ok else 1
    uzak = argv[0] if argv else ''
    url = argv[1] if len(argv) > 1 else ''
    if izinli_mi(uzak, url):
        return 0
    print(f"[vault] push durduruldu: '{uzak}' / '{url}' izinli değil. Vault yalnız kendi private "
          "GitHub deponuza (origin) gönderilir (AGENTS §9.5).", file=sys.stderr)
    return 1


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
