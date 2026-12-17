"""Vault yedeği ve geri yükleme testi. Yalnız standart kütüphane + git.

  python araclar/yedek.py yedekle --hedef D:\\vault-yedek
  python araclar/yedek.py dene --yedek D:\\vault-yedek\\<damga>

yedekle: git bundle (tam geçmiş) + anlık zip (izlenen ve izlenmeyen-ama-ignore-edilmeyen dosyalar)
         + manifest.json (sha256, commit, dosya sayısı). Şifre/anahtar işlemez; şifreleme diskin işidir.
dene:    geçici klasöre geri yükler (bundle klonu + zip açma), hash ve denetim betiklerini çalıştırır.
"""
import argparse, hashlib, json, os, subprocess, sys, tempfile, zipfile, shutil
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
EXCL = ('.depolar/', '.claude/skills/', 'veri/', '.runtime/models/')  # korunan/türetilen alanlar


def sha(p):
    h = hashlib.sha256()
    with open(p, 'rb') as f:
        for b in iter(lambda: f.read(1 << 20), b''):
            h.update(b)
    return h.hexdigest()


def nsha(p):
    return hashlib.sha256(Path(p).read_bytes().replace(bytes([13, 10]), bytes([10]))).hexdigest()


def git(*a, cwd=ROOT):
    return subprocess.run(['git', *a], cwd=cwd, capture_output=True, text=True, encoding='utf-8', errors='replace', check=True).stdout


def files():
    out = git('ls-files', '-co', '--exclude-standard', '-z')
    return [f for f in out.split('\0') if f and not f.startswith(EXCL)]


def yedekle(hedef):
    if git('status', '--porcelain').strip():
        print('UYARI: commit edilmemiş değişiklik var; zip bunları içerir, bundle içermez.')
    damga = datetime.now().strftime('%Y%m%d-%H%M%S')
    d = Path(hedef) / damga
    d.mkdir(parents=True)
    bundle = d / 'vault.bundle'
    git('bundle', 'create', str(bundle), '--all')
    fl = files()
    z = d / 'vault-snapshot.zip'
    with zipfile.ZipFile(z, 'w', zipfile.ZIP_DEFLATED) as zf:
        for f in fl:
            zf.write(ROOT / f, f)
    man = {
        'created_at': datetime.now().astimezone().isoformat(timespec='seconds'),
        'vault_commit': git('rev-parse', 'HEAD').strip(),
        'file_count': len(fl),
        'excluded_paths': list(EXCL),
        'bundle': bundle.name, 'bundle_sha256': sha(bundle),
        'snapshot': z.name, 'snapshot_sha256': sha(z),
        'encrypted': False,
    }
    (d / 'manifest.json').write_text(json.dumps(man, indent=2, ensure_ascii=False), encoding='utf-8')
    print(f'Yedek: {d}\n  commit={man["vault_commit"][:8]} dosya={len(fl)}')
    return d


def dene(yedek):
    d = Path(yedek)
    man = json.loads((d / 'manifest.json').read_text(encoding='utf-8'))
    ok = True

    def rapor(durum, msg):
        nonlocal ok
        ok &= durum
        print(('PASS ' if durum else 'FAIL ') + msg)

    rapor(sha(d / man['bundle']) == man['bundle_sha256'], 'bundle sha256')
    rapor(sha(d / man['snapshot']) == man['snapshot_sha256'], 'snapshot sha256')
    tmp = Path(tempfile.mkdtemp(prefix='vault-geri-'))
    try:
        git('bundle', 'verify', str(d / man['bundle']))
        rapor(True, 'git bundle verify')
        kl = tmp / 'klon'
        subprocess.run(['git', 'clone', '-q', str(d / man['bundle']), str(kl)], check=True)
        rapor(git('rev-parse', 'HEAD', cwd=kl).strip() == man['vault_commit'], 'klon commit == manifest commit')
        sn = tmp / 'snapshot'
        with zipfile.ZipFile(d / man['snapshot']) as zf:
            zf.extractall(sn)
        n = sum(1 for _ in sn.rglob('*') if _.is_file())
        rapor(n == man['file_count'], f'zip dosya sayısı {n} == {man["file_count"]}')
        diff = [f for f in git('ls-files', '-z', cwd=kl).split(chr(0)) if f and not f.startswith(EXCL)
                and (not (sn / f).exists() or nsha(sn / f) != nsha(kl / f))]
        rapor(not diff, f'izlenen dosyalar klon ile snapshot arasında aynı (satır sonu CRLF/LF farkı yok sayılır) (fark: {len(diff)})')
        r = subprocess.run([sys.executable, str(kl / 'araclar' / 'vault_denetim.py')], cwd=kl, capture_output=True, text=True, encoding='utf-8', errors='replace')
        sorun = [l for l in r.stdout.splitlines() if l.startswith('## ') and not l.rstrip().endswith('(0)')
                 and 'Büyük dosya' not in l and 'Eksik standart' not in l]
        rapor(r.returncode == 0 and not sorun, 'geri yüklenen vault_denetim.py temiz ' + (str(sorun) if sorun else ''))
        hedef = tmp / 'skills'
        r = subprocess.run([sys.executable, str(kl / 'skills' / 'scripts' / 'install_skills.py'),
                            '--profile', 'vault', '--target', str(hedef)], capture_output=True, text=True, encoding='utf-8', errors='replace')
        rapor(r.returncode == 0 and len(list(hedef.iterdir())) >= 4, f'skill installer geçici hedefte {len(list(hedef.iterdir())) if hedef.exists() else 0} skill bağladı')
    finally:
        # junction'ları önce çöz (hedefi silmesin)
        sk = tmp / 'skills'
        if sk.exists():
            for j in sk.iterdir():
                try:
                    os.rmdir(j)
                except OSError:
                    pass
        shutil.rmtree(tmp, ignore_errors=True)
    print('SONUÇ: ' + ('GERİ YÜKLEME BAŞARILI' if ok else 'BAŞARISIZ'))
    return 0 if ok else 2


if __name__ == '__main__':
    ap = argparse.ArgumentParser()
    s = ap.add_subparsers(dest='c', required=True)
    a = s.add_parser('yedekle'); a.add_argument('--hedef', required=True)
    b = s.add_parser('dene'); b.add_argument('--yedek', required=True)
    x = ap.parse_args()
    if x.c == 'yedekle':
        yedekle(x.hedef)
    else:
        sys.exit(dene(x.yedek))
