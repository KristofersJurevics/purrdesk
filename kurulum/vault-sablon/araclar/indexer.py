"""Vault gölge indeksi (Eksen 2): başlık duyarlı parçalama + FTS5 (BM25) + isteğe bağlı vektör (sqlite-vec)
ve Reciprocal Rank Fusion (k=60) hibrit arama.

Markdown tek otoritedir; `.runtime/index.sqlite` türetilmiş veridir, silinip yeniden kurulabilir.
Anahtar kelime araması yalnız standart kütüphaneyle çalışır. Anlamsal arama için vault `.venv`'inde
`fastembed` + `sqlite-vec` gerekir (yoksa sessizce anahtar kelimeye düşer). Gömme modeli CPU'da çalışır
(0 MB VRAM; GTX 1050 Ti bütçesi korunur).

  python araclar/indexer.py                 # artımlı güncelle
  python araclar/indexer.py --rebuild       # sıfırdan kur
  python araclar/indexer.py --ara "sensör gürültüsü filtresi" [--mod hybrid|keyword|semantic]
  python araclar/indexer.py --durum
"""

import sys as _sys  # noqa: E402
if __name__ == '__main__' and any(_a in ('-h', '--help') for _a in _sys.argv[1:]):
    # Tanınmayan seçenekler yok sayıldığı için --help eskiden betiği çalıştırıp dosya yazıyordu.
    _sys.stdout.reconfigure(encoding='utf-8')
    print(__doc__)
    raise SystemExit(0)
import hashlib
import json
import os
import re
import sqlite3
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from vault_ortak import (RUNTIME, SEVIYELER, VAULT, fm, izinli_seviye, katla, meta_dis_izin,  # noqa: E402
                         meta_seviye, notlar, okunabilir_mi)

DB = RUNTIME / 'index.sqlite'
MODEL_DIR = RUNTIME / 'models'
ESZAMAN = 1           # şema sürümü (değişirse --rebuild)
PARCA_MAX = 1400      # karakter
PARCA_MIN = 120
RRF_K = 60
FTS_ANAHTAR = {'and', 'or', 'not', 'near'}
KATALOG = {'Dizin.md', 'HARİTA.md', 'log.md', 'inbox.md'}
MODELLER = [('intfloat/multilingual-e5-small', 384, 'e5'),
            ('sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2', 384, '')]

SCHEMA = '''
CREATE TABLE IF NOT EXISTS meta(k TEXT PRIMARY KEY, v TEXT);
CREATE TABLE IF NOT EXISTS notes_meta(
  path TEXT PRIMARY KEY, mtime REAL, size INTEGER, sha TEXT, title TEXT,
  sensitivity TEXT, allow_ext INTEGER, tags TEXT, project TEXT, indexed_at REAL,
  type TEXT, status TEXT, categories TEXT, review_by TEXT);
CREATE TABLE IF NOT EXISTS chunks(
  chunk_id INTEGER PRIMARY KEY, path TEXT NOT NULL REFERENCES notes_meta(path) ON DELETE CASCADE,
  ord INTEGER, heading TEXT, text TEXT, fold TEXT, vec_done INTEGER DEFAULT 0);
CREATE INDEX IF NOT EXISTS chunks_path ON chunks(path);
CREATE VIRTUAL TABLE IF NOT EXISTS chunks_fts USING fts5(
  fold, content='chunks', content_rowid='chunk_id', tokenize='unicode61 remove_diacritics 2');
CREATE TRIGGER IF NOT EXISTS chunks_ai AFTER INSERT ON chunks BEGIN
  INSERT INTO chunks_fts(rowid, fold) VALUES (new.chunk_id, new.fold); END;
CREATE TRIGGER IF NOT EXISTS chunks_ad AFTER DELETE ON chunks BEGIN
  INSERT INTO chunks_fts(chunks_fts, rowid, fold) VALUES ('delete', old.chunk_id, old.fold); END;
CREATE TRIGGER IF NOT EXISTS chunks_au AFTER UPDATE OF fold ON chunks BEGIN
  INSERT INTO chunks_fts(chunks_fts, rowid, fold) VALUES ('delete', old.chunk_id, old.fold);
  INSERT INTO chunks_fts(rowid, fold) VALUES (new.chunk_id, new.fold); END;
CREATE TABLE IF NOT EXISTS processed_telegram_updates(update_id INTEGER PRIMARY KEY, processed_at REAL);
'''


# ---------------------------------------------------------------- bağlantı

def baglan(db=None):
    db = Path(db or DB)
    db.parent.mkdir(parents=True, exist_ok=True)
    c = sqlite3.connect(db, timeout=5)
    for p in ('foreign_keys = ON', 'journal_mode = WAL', 'busy_timeout = 5000', 'synchronous = NORMAL'):
        c.execute(f'PRAGMA {p}')
    c.executescript(SCHEMA)
    # Geriye dönük uyumlu şema genişletme (Faz 3)
    cols = {r[1] for r in c.execute('PRAGMA table_info(notes_meta)')}
    for col, tip in (('type', 'TEXT'), ('status', 'TEXT'), ('categories', 'TEXT'), ('review_by', 'TEXT')):
        if col not in cols:
            c.execute(f'ALTER TABLE notes_meta ADD COLUMN {col} {tip}')
    return c


def vec_yukle(c):
    """sqlite-vec uzantısını yükler; başarılıysa True. Tablo boyutu model boyutuna göre."""
    ok = False
    try:
        import sqlite_vec  # type: ignore
        c.enable_load_extension(True)
        sqlite_vec.load(c)
        c.enable_load_extension(False)
        c.execute('CREATE VIRTUAL TABLE IF NOT EXISTS chunks_vec USING vec0(embedding float[384])')
        ok = True
    except Exception:
        ok = False
    return ok


class Gomucu:
    """fastembed sarmalayıcı (CPU, ONNX). İlk kullanımda model `.runtime/models`e iner."""
    _tek = None

    def __init__(self):
        from fastembed import TextEmbedding  # type: ignore
        os.environ.setdefault('OMP_NUM_THREADS', '2')
        hata = None
        for ad, boyut, tur in MODELLER:
            try:
                self.model = TextEmbedding(model_name=ad, cache_dir=str(MODEL_DIR), threads=2)
                self.ad, self.boyut, self.tur = ad, boyut, tur
                return
            except Exception as e:  # model listede yoksa sıradakine geç
                hata = e
        raise RuntimeError(f'gömme modeli yüklenemedi: {hata}')

    @classmethod
    def al(cls):
        if cls._tek is None:
            cls._tek = Gomucu()
        return cls._tek

    def belge(self, metinler):
        if self.tur == 'e5':
            metinler = ['passage: ' + m for m in metinler]
        return [list(map(float, v)) for v in self.model.embed(metinler, batch_size=32)]

    def sorgu(self, metin):
        m = ('query: ' + metin) if self.tur == 'e5' else metin
        return [float(x) for x in next(iter(self.model.embed([m])))]


def gomucu_var():
    try:
        import fastembed  # noqa: F401
        import sqlite_vec  # noqa: F401
        return True
    except Exception:
        return False


def _vec_bytes(v):
    import struct
    return struct.pack(f'{len(v)}f', *v)


# ---------------------------------------------------------------- parçalama

def parcala(govde, baslik):
    """Başlık duyarlı parçalama: her bölüm breadcrumb ile; uzun bölümler paragraf sınırında bölünür."""
    yol = {}
    parcalar, tampon, kod = [], [], False
    aktif = baslik

    def bosalt():
        metin = '\n'.join(tampon).strip()
        tampon.clear()
        if not metin:
            return
        while len(metin) > PARCA_MAX:
            kes = metin.rfind('\n\n', 0, PARCA_MAX)
            if kes < PARCA_MAX // 3:
                kes = metin.rfind('\n', 0, PARCA_MAX)
            if kes < PARCA_MAX // 3:
                kes = PARCA_MAX
            parcalar.append((aktif, metin[:kes].strip()))
            metin = metin[kes:].strip()
        if metin:
            if parcalar and parcalar[-1][0] == aktif and len(parcalar[-1][1]) + len(metin) < PARCA_MIN * 2:
                parcalar[-1] = (aktif, parcalar[-1][1] + '\n' + metin)
            else:
                parcalar.append((aktif, metin))

    for s in govde.splitlines():
        if s.lstrip().startswith('```'):
            kod = not kod
        m = None if kod else re.match(r'^(#{1,4})\s+(.+?)\s*$', s)
        if m:
            bosalt()
            sv = len(m.group(1))
            yol = {k: v for k, v in yol.items() if k < sv}
            yol[sv] = m.group(2).strip()
            zincir = [yol[k] for k in sorted(yol)]
            if not zincir or zincir[0] != baslik:
                zincir = [baslik] + zincir
            aktif = ' > '.join(zincir)
            continue
        tampon.append(s)
    bosalt()
    return parcalar


def proje_adi(rel):
    p = Path(rel).parts
    if len(p) >= 2 and p[0] == 'projeler':
        return Path(p[1]).stem if len(p) == 2 else p[1]
    return ''


# ---------------------------------------------------------------- indeksleme

def _meta_alanlari(meta):
    """Frontmatter sözlüğünden (type, status, categories_json, review_by) çıkarır."""
    tip = str(meta.get('type') or '').strip()
    durum = str(meta.get('status') or '').strip()
    kat = meta.get('categories')
    if isinstance(kat, list):
        kat_liste = [str(x).strip() for x in kat if str(x).strip()]
    elif isinstance(kat, str) and kat.strip():
        kat_liste = [kat.strip()]
    else:
        kat_liste = []
    rev = str(meta.get('review_by') or '').strip()
    return tip, durum, json.dumps(kat_liste, ensure_ascii=False), rev


def dosya_indeksle(rel, db=None, kok=None):
    """Tek bir dosyanın FTS5/notes_meta kaydını anında günceller (yazma sonrası önbellek tazeleme)."""
    kok = Path(kok or VAULT)
    rel = str(rel).replace('\\', '/').lstrip('/')
    f = kok / rel
    c = baglan(db)
    vec_k = gomucu_var() and vec_yukle(c)
    try:
        if not f.is_file():
            if vec_k:
                c.execute('DELETE FROM chunks_vec WHERE rowid IN (SELECT chunk_id FROM chunks WHERE path=?)', (rel,))
            c.execute('DELETE FROM notes_meta WHERE path=?', (rel,))
            c.commit()
            return False
        st = f.stat()
        ham = f.read_bytes()
        sha = hashlib.sha1(ham).hexdigest()
        metin = ham.decode('utf-8', errors='replace')
        meta, govde = fm(metin)
        sv = meta_seviye(meta)
        if sv == 'E4':
            if vec_k:
                c.execute('DELETE FROM chunks_vec WHERE rowid IN (SELECT chunk_id FROM chunks WHERE path=?)', (rel,))
            c.execute('DELETE FROM notes_meta WHERE path=?', (rel,))
            c.commit()
            return False
        baslik = f.stem
        m = re.search(r'^#\s+(.+)$', govde, re.M)
        if m:
            baslik = m.group(1).strip()
        etiket = meta.get('tags') if isinstance(meta.get('tags'), list) else []
        tip, durum_m, kat_js, rev = _meta_alanlari(meta)
        if vec_k:
            c.execute('DELETE FROM chunks_vec WHERE rowid IN (SELECT chunk_id FROM chunks WHERE path=?)', (rel,))
        c.execute('DELETE FROM notes_meta WHERE path=?', (rel,))
        c.execute(
            'INSERT INTO notes_meta(path, mtime, size, sha, title, sensitivity, allow_ext, tags, project, indexed_at, '
            'type, status, categories, review_by) VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?)',
            (rel, st.st_mtime, st.st_size, sha, baslik, sv, int(meta_dis_izin(meta)),
             json.dumps(etiket, ensure_ascii=False), proje_adi(rel), time.time(),
             tip, durum_m, kat_js, rev),
        )
        for i, (bas, txt) in enumerate(parcala(govde, baslik)):
            c.execute('INSERT INTO chunks(path, ord, heading, text, fold) VALUES(?,?,?,?,?)',
                      (rel, i, bas, txt, katla(bas + '\n' + txt)))
        c.commit()
        return True
    finally:
        c.close()


def guncelle(rebuild=False, vektor=True, sessiz=False, db=None, kok=None, vek_limit=None):
    """Artımlı indeksleme. Değişmeyen dosyalar (mtime+boyut, sonra sha) atlanır."""
    t0 = time.perf_counter()
    kok = Path(kok or VAULT)
    if rebuild and Path(db or DB).exists():
        for ek in ('', '-wal', '-shm'):
            q = Path(str(db or DB) + ek)
            if q.exists():
                q.unlink()
    c = baglan(db)
    vec_k = gomucu_var() and vec_yukle(c)     # vektör temizliği gömücü çalışmasa da yapılır
    vec = vektor and vec_k
    mevcut = {p: (m, s, h, tp, stt) for p, m, s, h, tp, stt in
              c.execute('SELECT path, mtime, size, sha, type, status FROM notes_meta')}
    goruldu, eklenen, silinen, atlanan = set(), 0, 0, 0
    for f in notlar(kok):
        rel = f.relative_to(kok).as_posix()
        st = f.stat()
        eski = mevcut.get(rel)
        # Migration sonrası yeni sütunlar (type/status) NULL ise en azından meta sütunlarını doldur
        meta_eksik = bool(eski and eski[3] is None and eski[4] is None)
        if eski and not meta_eksik and abs(eski[0] - st.st_mtime) < 1e-6 and eski[1] == st.st_size:
            goruldu.add(rel)
            continue
        ham = f.read_bytes()
        sha = hashlib.sha1(ham).hexdigest()
        metin = ham.decode('utf-8', errors='replace')
        meta, govde = fm(metin)
        sv = meta_seviye(meta)
        if sv == 'E4':                       # E4/etiketsiz notlar hiç indekslenmez
            atlanan += 1
            continue
        goruldu.add(rel)
        tip, durum_m, kat_js, rev = _meta_alanlari(meta)
        if eski and eski[2] == sha:
            c.execute(
                'UPDATE notes_meta SET mtime=?, size=?, type=?, status=?, categories=?, review_by=? WHERE path=?',
                (st.st_mtime, st.st_size, tip, durum_m, kat_js, rev, rel),
            )
            continue
        baslik = f.stem
        m = re.search(r'^#\s+(.+)$', govde, re.M)
        if m:
            baslik = m.group(1).strip()
        etiket = meta.get('tags') if isinstance(meta.get('tags'), list) else []
        if vec_k:                            # eski parçaların vektörleri yetim kalmasın
            c.execute('DELETE FROM chunks_vec WHERE rowid IN (SELECT chunk_id FROM chunks WHERE path=?)', (rel,))
        c.execute('DELETE FROM notes_meta WHERE path=?', (rel,))   # CASCADE → chunks → chunks_ad
        c.execute(
            'INSERT INTO notes_meta(path, mtime, size, sha, title, sensitivity, allow_ext, tags, project, indexed_at, '
            'type, status, categories, review_by) VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?)',
            (rel, st.st_mtime, st.st_size, sha, baslik, sv, int(meta_dis_izin(meta)),
             json.dumps(etiket, ensure_ascii=False), proje_adi(rel), time.time(),
             tip, durum_m, kat_js, rev),
        )
        for i, (bas, txt) in enumerate(parcala(govde, baslik)):
            c.execute('INSERT INTO chunks(path, ord, heading, text, fold) VALUES(?,?,?,?,?)',
                      (rel, i, bas, txt, katla(bas + '\n' + txt)))
        eklenen += 1
    for rel in set(mevcut) - goruldu:
        if vec_k:
            c.execute('DELETE FROM chunks_vec WHERE rowid IN (SELECT chunk_id FROM chunks WHERE path=?)', (rel,))
        c.execute('DELETE FROM notes_meta WHERE path=?', (rel,))
        silinen += 1
    if vec_k:                                # kendini onarım: vec_done=1 karşılığı olmayan vektörleri sil
        c.execute('DELETE FROM chunks_vec WHERE rowid NOT IN (SELECT chunk_id FROM chunks WHERE vec_done=1)')
    c.commit()
    vsayi = vektor_doldur(c, sessiz, vek_limit) if vec else 0
    c.execute("INSERT OR REPLACE INTO meta VALUES('son_guncelleme', ?)", (str(time.time()),))
    c.commit()
    sonuc = {'notlar_degisen': eklenen, 'silinen': silinen, 'e4_atlanan': atlanan,
             'vektor_eklenen': vsayi, 'vektor': bool(vec), 'sure_ms': round((time.perf_counter() - t0) * 1000)}
    c.close()
    if not sessiz:
        print(json.dumps(sonuc, ensure_ascii=False))
    return sonuc


def vektor_doldur(c, sessiz=True, limit=None):
    if limit is not None and int(limit) <= 0:
        return 0
    lim_sql = f' LIMIT {int(limit)}' if limit is not None else ''
    bekleyen = c.execute(
        "SELECT chunk_id, heading, text FROM chunks WHERE vec_done=0 "
        "AND path NOT LIKE '%/arsiv/%' AND path NOT LIKE '09-arsiv/%' AND path NOT LIKE 'logs/%'" + lim_sql
    ).fetchall()
    if not bekleyen:
        return 0
    g = Gomucu.al()
    n = 0
    for i in range(0, len(bekleyen), 64):
        grup = bekleyen[i:i + 64]
        vs = g.belge([(h + '\n' + t)[:2000] for _, h, t in grup])
        for (cid, _, _), v in zip(grup, vs):
            c.execute('DELETE FROM chunks_vec WHERE rowid=?', (cid,))
            c.execute('INSERT INTO chunks_vec(rowid, embedding) VALUES(?, ?)', (cid, _vec_bytes(v)))
            c.execute('UPDATE chunks SET vec_done=1 WHERE chunk_id=?', (cid,))
        n += len(grup)
        c.commit()
        if not sessiz:
            print(f'  vektör {n}/{len(bekleyen)}', file=sys.stderr)
    c.execute("INSERT OR REPLACE INTO meta VALUES('model', ?)", (g.ad,))
    return n


# ---------------------------------------------------------------- arama

def sanitize_fts5_query(sorgu):
    """Kullanıcı metnini güvenli FTS5 ifadesine çevirir. Geçerli terim yoksa '' döner (→ vektör)."""
    terimler = []
    for t in re.findall(r'\w+', katla(sorgu or '')):
        if t in FTS_ANAHTAR or len(t) < 2:
            continue
        terimler.append(f'"{t}"*' if len(t) >= 3 else f'"{t}"')
    return ' OR '.join(dict.fromkeys(terimler))


def _filtre_sql(project, tags, note_type=None, status=None, category=None):
    w, a = [], []
    if project:
        w.append('n.project = ?')
        a.append(project)
    for t in tags or []:
        w.append('n.tags LIKE ?')
        a.append(f'%"{t}"%')
    if note_type:
        w.append('LOWER(COALESCE(n.type, "")) = LOWER(?)')
        a.append(str(note_type).strip())
    if status:
        w.append('LOWER(COALESCE(n.status, "")) = LOWER(?)')
        a.append(str(status).strip())
    if category:
        w.append('LOWER(COALESCE(n.categories, "")) LIKE LOWER(?)')
        a.append(f'%{str(category).strip()}%')
    return (' AND ' + ' AND '.join(w)) if w else '', a


def _izinli(sv, ext, seviye):
    if sv == 'E4':
        return False
    return bool(ext) or SEVIYELER.index(sv) <= SEVIYELER.index(seviye)


def ara(sorgu, mod='hybrid', limit=10, project=None, tags=None, seviye=None, db=None, aday=60,
        note_type=None, status=None, category=None):
    """[{path, heading, snippet, score, kaynak}] — yalnız politika izinli notlar."""
    seviye = seviye or izinli_seviye()
    limit = max(1, min(int(limit or 10), 50))
    c = baglan(db)
    ek, ekarg = _filtre_sql(project, tags, note_type=note_type, status=status, category=category)
    kelime, vektor = [], []
    fts = sanitize_fts5_query(sorgu)
    if mod in ('hybrid', 'keyword') and fts:
        try:
            kelime = c.execute(
                'SELECT c.chunk_id, n.sensitivity, n.allow_ext FROM chunks_fts f JOIN chunks c ON c.chunk_id=f.rowid '
                'JOIN notes_meta n ON n.path=c.path WHERE chunks_fts MATCH ?' + ek +
                ' ORDER BY bm25(chunks_fts), c.chunk_id LIMIT ?', [fts, *ekarg, aday * 3]).fetchall()
        except sqlite3.OperationalError:
            kelime = []
    vec_var = c.execute('SELECT 1 FROM chunks WHERE vec_done=1 LIMIT 1').fetchone() is not None
    vec_ok = mod in ('hybrid', 'semantic') and vec_var and gomucu_var() and vec_yukle(c)
    if vec_ok and (mod == 'semantic' or mod == 'hybrid'):
        try:
            v = Gomucu.al().sorgu(sorgu)
            ham = c.execute('SELECT rowid, distance FROM chunks_vec WHERE embedding MATCH ? AND k = ? ORDER BY distance',
                            (_vec_bytes(v), aday * 3)).fetchall()
            if ham:
                ids = ','.join(str(r[0]) for r in ham)
                bilgi = {r[0]: r[1:] for r in c.execute(
                    f'SELECT c.chunk_id, n.sensitivity, n.allow_ext FROM chunks c JOIN notes_meta n ON n.path=c.path '
                    f'WHERE c.chunk_id IN ({ids})' + ek, ekarg)}
                vektor = [(cid, *bilgi[cid]) for cid, _ in ham if cid in bilgi]
        except Exception as e:
            print(f'vektör arama hatası: {e}', file=sys.stderr)
            vektor = []
    kelime = [r[0] for r in kelime if _izinli(r[1], r[2], seviye)][:aday]
    vektor = [r[0] for r in vektor if _izinli(r[1], r[2], seviye)][:aday]
    puan, kaynak = {}, {}
    for liste, ad in ((kelime, 'kelime'), (vektor, 'anlam')):
        for sira, cid in enumerate(liste, 1):
            puan[cid] = puan.get(cid, 0.0) + 1.0 / (RRF_K + sira)
            kaynak.setdefault(cid, set()).add(ad)
    satir = {r[0]: r[1:] for r in c.execute(
        f'SELECT chunk_id, path, heading, text FROM chunks WHERE chunk_id IN ({",".join(map(str, puan)) or "0"})')}
    for cid in puan:                          # katalog/arşiv/log notları asıl notların önüne geçmesin
        p = satir[cid][0]
        if p in KATALOG or '/arsiv/' in p or p.startswith(('09-arsiv/', 'logs/')):
            puan[cid] *= 0.6
    secilen = sorted(puan, key=lambda i: (-puan[i], i))
    # aynı nottan en fazla 2 parça → çeşitlilik
    sayac, sonuc = {}, []
    for cid in secilen:
        path, heading, text = satir[cid]
        if sayac.get(path, 0) >= 2:
            continue
        sayac[path] = sayac.get(path, 0) + 1
        sonuc.append({'path': path, 'heading': heading, 'snippet': _ozet(text, sorgu),
                      'score': round(puan[cid], 5), 'kaynak': '+'.join(sorted(kaynak[cid]))})
        if len(sonuc) >= limit:
            break
    c.close()
    return sonuc


def hybrid_search(sorgu, **kw):
    return ara(sorgu, mod='hybrid', **kw)


def _ozet(metin, sorgu, boy=320):
    terimler = [t for t in re.findall(r'\w+', katla(sorgu)) if len(t) >= 3]
    k = katla(metin)
    poz = min([k.find(t) for t in terimler if k.find(t) >= 0] or [0])
    bas = max(0, poz - boy // 3)
    s = metin[bas:bas + boy].replace('\n', ' ')
    return ('…' if bas else '') + s.strip() + ('…' if bas + boy < len(metin) else '')


def durum(db=None):
    c = baglan(db)
    d = {'notlar': c.execute('SELECT count(*) FROM notes_meta').fetchone()[0],
         'parcalar': c.execute('SELECT count(*) FROM chunks').fetchone()[0],
         'vektorlu': c.execute('SELECT count(*) FROM chunks WHERE vec_done=1').fetchone()[0],
         'model': (c.execute("SELECT v FROM meta WHERE k='model'").fetchone() or [None])[0],
         'boyut_kb': round(Path(db or DB).stat().st_size / 1024), 'gomucu_kurulu': gomucu_var()}
    c.close()
    return d


def test_trigger_update_sync(db=None):
    """chunks_au tetikleyicisinin FTS'yi senkron tuttuğunu geçici bir veritabanında doğrular."""
    import tempfile
    with tempfile.TemporaryDirectory() as td:
        c = baglan(Path(td) / 't.sqlite')
        c.execute("INSERT INTO notes_meta(path) VALUES('a.md')")
        c.execute("INSERT INTO chunks(path, ord, heading, text, fold) VALUES('a.md',0,'h','x','eski kelime')")
        c.execute("UPDATE chunks SET fold='yeni sozcuk' WHERE path='a.md'")
        eski = c.execute("SELECT count(*) FROM chunks_fts WHERE chunks_fts MATCH 'eski'").fetchone()[0]
        yeni = c.execute("SELECT count(*) FROM chunks_fts WHERE chunks_fts MATCH 'sozcuk'").fetchone()[0]
        c.execute("DELETE FROM notes_meta WHERE path='a.md'")
        kalan = c.execute("SELECT count(*) FROM chunks_fts WHERE chunks_fts MATCH 'sozcuk'").fetchone()[0]
        c.close()
        return eski == 0 and yeni == 1 and kalan == 0


if __name__ == '__main__':
    sys.stdout.reconfigure(encoding='utf-8')
    a = sys.argv[1:]
    if '--durum' in a:
        print(json.dumps(durum(), ensure_ascii=False, indent=1))
    elif '--ara' in a:
        q = a[a.index('--ara') + 1]
        mod = a[a.index('--mod') + 1] if '--mod' in a else 'hybrid'
        t = time.perf_counter()
        for r in ara(q, mod=mod):
            print(f"{r['score']:.4f} [{r['kaynak']}] {r['path']} — {r['heading']}\n    {r['snippet'][:200]}")
        print(f'({(time.perf_counter() - t) * 1000:.0f} ms)')
    else:
        guncelle(rebuild='--rebuild' in a, vektor='--vektorsuz' not in a)
