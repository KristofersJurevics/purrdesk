"""Claude Code durum satırı: abonelik limitini gösterir ve şefin okuması için `.runtime/limit.json`'a yazar.

Claude Code (terminal sürümü) her durum satırı yenilenişinde stdin'e oturum JSON'u verir; içindeki
`rate_limits.five_hour` / `seven_day` alanları Claude.ai abonelik kullanım yüzdesidir (yalnız abonelerde,
ilk API yanıtından sonra). Yalnız standart kütüphane; ağ yok.

Ayar (`.claude/settings.json`):  "statusLine": {"type": "command", "command": "python <vault>/araclar/limit_satiri.py"}
Mod önerisi: en dolu pencere ≥ %80 → kıt, ikisi de ≤ %40 → bol, arası normal.
"""
import json
import os
import sys
import time
from pathlib import Path

HEDEF = Path(__file__).resolve().parent.parent / '.runtime' / 'limit.json'


def mod_oner(yuzdeler):
    if not yuzdeler:
        return None
    if max(yuzdeler) >= 80:
        return 'kıt'
    if max(yuzdeler) <= 40:
        return 'bol'
    return 'normal'


def kalan_sure(epoch):
    s = max(0, int(epoch - time.time()))
    g, s = divmod(s, 86400)
    sa, s = divmod(s, 3600)
    return f'{g}g{sa}s' if g else f'{sa}s{s // 60}dk'


def main():
    sys.stdout.reconfigure(encoding='utf-8')
    try:
        veri = json.loads(sys.stdin.buffer.read().decode('utf-8', 'replace') or '{}')
    except ValueError:
        veri = {}
    rl = veri.get('rate_limits') or {}
    kayit, parca = {'guncelleme': int(time.time())}, []
    for ad, etiket in (('five_hour', '5s'), ('seven_day', 'hafta')):
        p = rl.get(ad) or {}
        if isinstance(p.get('used_percentage'), (int, float)):
            kayit[ad] = {'kullanilan': round(p['used_percentage'], 1), 'sifirlanma': p.get('resets_at')}
            ek = f" ({kalan_sure(p['resets_at'])})" if p.get('resets_at') else ''
            parca.append(f"{etiket} %{p['used_percentage']:.0f}{ek}")
    kayit['mod_onerisi'] = mod_oner([v['kullanilan'] for k, v in kayit.items() if isinstance(v, dict)])
    if len(kayit) > 2:   # en az bir pencere geldiyse yaz (gelmediyse eski kaydı ezme)
        try:
            HEDEF.parent.mkdir(parents=True, exist_ok=True)
            tmp = HEDEF.with_suffix('.tmp')
            tmp.write_text(json.dumps(kayit, ensure_ascii=False), encoding='utf-8')
            os.replace(tmp, HEDEF)
        except OSError:
            pass
    model = (veri.get('model') or {}).get('display_name') or ''
    print(' · '.join(x for x in [model, *parca, f"mod: {kayit['mod_onerisi']}" if kayit['mod_onerisi'] else 'limit: bilgi yok'] if x))


if __name__ == '__main__':
    main()
