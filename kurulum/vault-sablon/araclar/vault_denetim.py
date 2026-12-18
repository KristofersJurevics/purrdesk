#!/usr/bin/env python3
"""vault denetimi (yalnız standart kütüphane; global paket gerekmez).

Kullanım (vault kökünden):
  python araclar/vault_denetim.py                 # yalnız rapor
  python araclar/vault_denetim.py --fix-defaults  # eksik status/sensitivity (+allow_external_ai) ekleme planını göster (dry-run)
  python araclar/vault_denetim.py --fix-defaults --yes   # planı uygula (mevcut değerlere dokunmaz)

Kurallar: sistem/Not standardı.md
"""

import sys as _sys  # noqa: E402
if __name__ == '__main__' and any(_a in ('-h', '--help') for _a in _sys.argv[1:]):
    # Tanınmayan seçenekler yok sayıldığı için --help eskiden betiği çalıştırıp dosya yazıyordu.
    _sys.stdout.reconfigure(encoding='utf-8')
    print(__doc__)
    raise SystemExit(0)
import os, re, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.stdout.reconfigure(encoding="utf-8")
SKIP_DIRS = {".obsidian", ".git", ".omc", "veri", "node_modules", "araclar", "skills", ".claude", ".depolar", "sablonlar"}
LINK = re.compile(r"\[\[([^\]|#\n]+)(?:#[^\]|\n]*)?(?:\|[^\]\n]*)?\]\]")
SECRET = [
    ("api-anahtarı", re.compile(r"\b(sk-[A-Za-z0-9_-]{16,}|nvapi-[A-Za-z0-9_-]{10,}|gsk_[A-Za-z0-9]{10,}|AIza[0-9A-Za-z_-]{20,}|ghp_[A-Za-z0-9]{20,}|xox[bap]-[A-Za-z0-9-]{10,})")),
    ("özel-anahtar", re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY-----")),
    ("parola", re.compile(r"(?i)\b(password|parola|şifre|sifre|token)\s*[:=]\s*[\"']?[^\s\"'<>*{}]{6,}")),
]
IPV4 = re.compile(r"\b(?:\d{1,3}\.){3}\d{1,3}\b")
IP_OK = ("127.0.0.1", "0.0.0.0", "1.1.1.1", "8.8.8.8", "255.", "192.168.", "10.0.0.", "100.64.")
EMAIL = re.compile(r"[A-Za-z0-9._-]+@[A-Za-z0-9.-]+\.[a-z]{2,}")
EMAIL_OK: set[str] = set()   # notlarda geçmesine izin verilen e-postalar (kur.ps1 doldurur)
AUTOLOAD = {"00-ozet/Beni tanı.md": 6500, "00-ozet/Şimdi.md": 4500, "00-ozet/Devir paketi.md": 4600}   # Bağlam tarifleri bütçe tablosu (12.12.2026)
BIG = 40_000
AYLAR = {"ocak": 1, "şubat": 2, "mart": 3, "nisan": 4, "mayıs": 5, "haziran": 6, "temmuz": 7, "ağustos": 8,
         "eylül": 9, "ekim": 10, "kasım": 11, "aralık": 12}
TARIH_ISO = re.compile(r"\b(20\d\d)-(\d\d)-(\d\d)\b")
TARIH_TR = re.compile(r"\b(\d{1,2})\s+(ocak|şubat|mart|nisan|mayıs|haziran|temmuz|ağustos|eylül|ekim|kasım|aralık)\s+(20\d\d)\b", re.I)
GUNCEL_KOK = ("00-ozet/", "01-alanlar/", "02-notlar/", "planlar/", "projeler/")   # review_by beklenen yerler


def ileri_tarih_var(govde, bugun):
    """Gövdede bugünden sonraki bir tarih geçiyor mu (eskiyebilecek not işareti; öneri 11)."""
    import datetime as _dt
    for y, a, g in TARIH_ISO.findall(govde):
        try:
            if _dt.date(int(y), int(a), int(g)) > bugun:
                return True
        except ValueError:
            pass
    for g, ay, y in TARIH_TR.findall(govde):
        try:
            if _dt.date(int(y), AYLAR[ay.lower().replace("i̇", "i")], int(g)) > bugun:
                return True
        except (ValueError, KeyError):
            pass
    return False


ALANLAR = {"egitim", "proje", "inanc", "ilgi", "firsat", "yasam", "dijital", "sistem"}   # 02-notlar alan: değerleri (AGENTS §2)


# Araçların ürettiği özet notları (durum_ozeti, haftalik_rapor, devir_paketi).
URETILEN_NOTLAR = {"Proje durumu", "Haftalık rapor", "Devir paketi"}


def notes():
    for root, dirs, files in os.walk(ROOT):
        dirs[:] = [d for d in dirs if d not in SKIP_DIRS and not (d.startswith(".") and d != ".claude")]
        for f in sorted(files):
            if f.endswith(".md"):
                p = Path(root) / f
                rel = p.relative_to(ROOT)
                if any(part in SKIP_DIRS for part in rel.parts):
                    continue
                yield p, rel.as_posix()


def split_fm(text):
    if text.startswith("---\n") or text.startswith("---\r\n"):
        m = re.search(r"\r?\n---[ \t]*\r?\n", text[3:])
        if m:
            end = 3 + m.start()
            return text[4:end], text[3 + m.end():]
    return None, text


def fm_dict(fm):
    d = {}
    if not fm:
        return d
    for line in fm.splitlines():
        m = re.match(r"^([A-Za-z_çğıöşüÇĞİÖŞÜ][\w çğıöşüÇĞİÖŞÜ-]*):\s*(.*)$", line)
        if m:
            d[m.group(1).strip()] = m.group(2).strip()
    return d


# ---- varsayılan etiket kuralları ------------------------------------------------
def defaults(rel):
    """(status, sensitivity, allow_external_ai, statement_type|None)"""
    name = rel.rsplit("/", 1)[-1][:-3]
    top = rel.split("/")[0]
    E4 = ("extracted", "E4", "false", None)
    if rel.startswith("ozel/ham/"):
        return ("cleaned", "E4", "false", "user_assertion")
    if top == "ozel":
        return E4
    if rel.startswith("09-arsiv/gunluk/ajan-sohbetleri/"):
        return ("extracted", "E3", "false", None)
    if rel.startswith("09-arsiv/gunluk/"):
        return ("extracted", "E4", "false", None)
    if top == "09-arsiv":
        return ("extracted", "E2", "false", None)
    if top == "00-ozet":
        table = {
            "Beni tanı": ("projection", "E1", "true", None),
            "Şimdi": ("projection", "E1", "true", None),
            "Devir paketi": ("projection", "E1", "true", None),
        }
        return table.get(name, ("extracted", "E3", "false", None))
    if top == "01-alanlar":
        return ("extracted", "E3", "false", None)
    if top == "02-notlar":
        if name in ("Açık sorular",):
            return ("canonical", "E3", "false", None)
        return ("extracted", "E3", "false", None)
    if top == "03-kaynaklar":
        return ("extracted", "E2", "false", None)
    if top == "planlar":
        return ("projection", "E2", "false", None)
    if top == "sistem":
        return ("canonical", "E2", "true", None)
    if top == "projeler":
        spec = False   # şartname gibi elle bakılan proje notları için ad önekleri buraya yazılabilir
        return ("canonical" if spec else "extracted", "E2", "false", None)
    # kök dosyalar
    if "/" not in rel:
        table = {
            "AGENTS": ("canonical", "E2", "true", None), "CLAUDE": ("canonical", "E2", "true", None),
            "README": ("canonical", "E2", "true", None), "HARİTA": ("projection", "E2", "false", None),
            "Dizin": ("projection", "E2", "false", None), "inbox": ("canonical", "E3", "false", None),
            "log": ("canonical", "E3", "false", None),
        }
        return table.get(name, ("extracted", "E3", "false", None))
    return E4


TR = str.maketrans("çğıöşüÇĞİÖŞÜâîû", "cgiosuCGIOSUaiu")
def slug(rel):
    name = rel[:-3].translate(TR).lower()
    return re.sub(r"[^a-z0-9]+", "-", name).strip("-")[:70]

# Tutar (gate.py, vault_denetim.py, devir_paketi.py aynı satırı taşır; test tutarlılığı denetler): sonda birim (500 TL, 10k TL, 500 try, 60 dolara, 20 $), önde simge (₺750, $20), önde büyük harf para kodu (USD 300, TL 500; küçük "try 3" sayılmaz), yazıyla sayı (elli dolar).
TUTAR = r"(?-i:\b(?:TL|TRY|USD|EUR|GBP)\s?\d)|\d(?:[\d.,]*\d)?\s?(?:k|bin|milyon|milyar)?\s?(?:tl\b|try\b|usd\b|eur\b|gbp\b|₺|lira|dolar|dollar|euro|avro|[$€£])|[₺$€£]\s?\d|(?<![a-zçğıöşü])(?:bir|iki|üç|dört|beş|altı|yedi|sekiz|dokuz|on|yirmi|otuz|kırk|elli|altmış|yetmiş|seksen|doksan|yüz|bin|milyon|milyar)\s+(?:tl\b|lira|dolar|euro|avro)"
HASSAS = re.compile(r"(?i)(" + TUTAR + r"|bahis|kumar|tahlil|ilaç|borç|(?<![a-zçğıöşü])şifre(?![a-zçğıöşü])|(?<![a-zçğıöşü])parola(?![a-zçğıöşü])|mahkeme|nafaka)")

def main():
    fix = "--fix-defaults" in sys.argv
    yes = "--yes" in sys.argv
    allnotes = {}
    for p, rel in notes():
        text = p.read_text(encoding="utf-8", errors="replace")
        allnotes[rel] = (p, text)
    names = {r.rsplit("/", 1)[-1][:-3]: r for r in allnotes}
    base_names = {p.name for p in (ROOT / "sistem" / "gorunumler").glob("*.base")} if (ROOT / "sistem" / "gorunumler").is_dir() else set()
    # Denetim şablon klasörlerini (sablonlar/) taramaz ama onlara verilen bağlantılar gerçektir ([[_Proje]] gibi);
    # araçların ürettiği özet notları da ilk üretimden önce bağlanabilir. İkisi kırık bağlantı sayılmaz
    # (yeni kurulan vault'ta doktor bu yüzden "HATA" veriyordu).
    gecerli_hedef = {p.stem for p in ROOT.glob("**/sablonlar/**/*.md")} | URETILEN_NOTLAR

    inbound = {n: 0 for n in names}
    broken = []
    missing, mismatch, big, secrets = [], [], [], []
    dizin_text = allnotes.get("Dizin.md", (None, ""))[1]
    dizin_links = {m.group(1).strip().rsplit("/", 1)[-1] for m in LINK.finditer(dizin_text)}
    # Dizin'in bağladığı MOC (hub) notlarının bağlantıları da "dizinli" sayılır
    for r, (_, t) in allnotes.items():
        n0 = r.rsplit("/", 1)[-1][:-3]
        if n0 in dizin_links and (n0.endswith(" MOC") or re.search(r"(?m)^type:\s*moc\s*$", t)):
            dizin_links |= {m.group(1).strip().rsplit("/", 1)[-1] for m in LINK.finditer(t)}

    import datetime as _dt
    bugun = _dt.date.today()
    review_gecmis, review_eksik, ozet_eksik = [], [], []
    for rel, (p, text) in allnotes.items():
        n = rel.rsplit("/", 1)[-1][:-3]
        fm, body = split_fm(text)
        d = fm_dict(fm)
        # Güncellik (12.12.2026, araştırma öneri 11 ve 8)
        uretilen = rel in ("00-ozet/Şimdi.md", "00-ozet/Devir paketi.md", "00-ozet/Proje durumu.md", "log.md", "AGENTS.md")
        if rel.startswith("ozel/"):
            uretilen = True   # ozel/ içeriği bu listelere girmez
        rb = d.get("review_by", "").strip("'\" ")
        if rb:
            try:
                if _dt.date.fromisoformat(rb[:10]) < bugun:
                    review_gecmis.append((rel, rb[:10]))
            except ValueError:
                mismatch.append((rel, f"review_by tarih değil: {rb[:20]}"))
        elif not uretilen and rel.startswith(GUNCEL_KOK) and "/arsiv/" not in rel and not rel.endswith((" - oturumlar.md", " - kararlar.md")) \
                and ileri_tarih_var(body, bugun):
            review_eksik.append(rel)
        if not uretilen and len(text.encode("utf-8")) > 12_000 and "ozet" not in d and "ai_okuma" not in d \
                and not rel.endswith((" - devir.md", " - oturumlar.md", " - kararlar.md")):
            ozet_eksik.append(rel)
        nocode = re.sub(r"```.*?```|`[^`\n]*`", "", text, flags=re.S)
        for m in LINK.finditer(nocode):
            t = m.group(1).strip().rsplit("/", 1)[-1]      # [[klasör/Not]] yol bağlantısı da geçerli
            if t.endswith(".md"):
                t = t[:-3]
            if t in names:
                if t != n:
                    inbound[t] += 1
            elif t in base_names or t in gecerli_hedef:
                pass
            else:
                broken.append((rel, t))
        for k in ("status", "sensitivity", "guncelleme"):   # zorunlu üçlü; review_by/statement_type/allow_external_ai isteğe bağlı (allow_external_ai yoksa false sayılır)
            if k not in d:
                missing.append((rel, k))
        if rel.startswith("02-notlar/"):   # öneri 5 (12.12.2026): düz havuzda tek alan alanı
            if "alan" not in d:
                missing.append((rel, "alan"))
            elif d["alan"] not in ALANLAR:
                mismatch.append((rel, f"bilinmeyen alan: {d['alan']}"))
        sens, allow = d.get("sensitivity", ""), d.get("allow_external_ai", "")
        if rel.startswith("ozel/") and sens and sens != "E4":
            mismatch.append((rel, f"ozel/ altında ama sensitivity={sens}"))
        if sens in ("E3", "E4") and allow == "true":
            mismatch.append((rel, f"{sens} ama allow_external_ai=true"))
        size = len(text.encode("utf-8"))
        if size > BIG:
            big.append((rel, size))
        if rel in AUTOLOAD and size > AUTOLOAD[rel]:
            big.append((rel + "  (otomatik yüklenir!)", size))
        if sens in ("E0", "E1") and rel not in ("sistem/Not standardı.md", "00-ozet/Not standardı.md"):
            for ln in re.sub(r"^---.*?---", "", text, count=1, flags=re.S).splitlines():
                if re.search(r"(?i)(YOK|isteme|yazılmaz|yazma|kural|hassas bilgi|ayrıntı)", ln):   # kural/politika cümlesi
                    continue
                m = HASSAS.search(ln)
                if m:
                    mismatch.append((rel, f"{sens} notta hassas ifade '{m.group(0)[:20]}' → satır: {ln.strip()[:70]}"))
                    break
        for label, rx in SECRET:
            for m in rx.finditer(text):
                secrets.append((rel, label, m.group(0)[:6] + "…"))
        for m in IPV4.finditer(text):
            ip = m.group(0)
            if not ip.startswith(IP_OK) and all(int(x) < 256 for x in ip.split(".")):
                secrets.append((rel, "ip", ip.rsplit(".", 1)[0] + ".x"))
        for m in EMAIL.finditer(text):
            if m.group(0) not in EMAIL_OK:
                secrets.append((rel, "e-posta", m.group(0)[:3] + "…@" + m.group(0).split("@")[1]))

    skip_orph = {"CLAUDE"}
    orphans = [names[n] for n, c in inbound.items() if c == 0 and n not in skip_orph]

    def _dizin_zorunlu(r):
        parts = r.split("/")
        if parts[0] in ("00-ozet", "01-alanlar", "planlar"):
            return True
        if parts[0] == "projeler" and len(parts) == 3 and parts[2] == f"{parts[1]}.md":
            return True
        return False

    not_in_dizin = [r for r in allnotes
                    if _dizin_zorunlu(r)
                    and r.rsplit("/", 1)[-1][:-3] not in dizin_links
                    and r.rsplit("/", 1)[-1][:-3] not in {"Dizin", "CLAUDE"}]

    print(f"# Vault denetimi: {len(allnotes)} not, {sum(len(t.encode()) for _, t in allnotes.values())//1024} KB")
    def sec(title, items, fmt):
        print(f"\n## {title} ({len(items)})")
        for it in items[:40]:
            print(" -", fmt(it))
        if len(items) > 40:
            print(f"   … +{len(items)-40} daha")
    sec("Kırık bağlantı", broken, lambda x: f"{x[0]} → [[{x[1]}]]")
    sec("Yetim not (gelen bağlantı yok)", orphans, lambda x: x)
    sec("Dizin'de olmayan not", not_in_dizin, lambda x: x)
    sec("Büyük dosya (>40 KB) / otomatik yüklenen dosya sınırı", big, lambda x: f"{x[0]}  {x[1]//1024} KB")
    sec("Etiket tutarsızlığı", mismatch, lambda x: f"{x[0]}: {x[1]}")
    sec("Sır / IP / yabancı e-posta (maskeli)", secrets, lambda x: f"{x[0]}: {x[1]} {x[2]}")
    sec("review_by tarihi geçmiş (gözden geçir, tarihi ileri al)", review_gecmis, lambda x: f"{x[0]}  ({x[1]})")
    sec("İleri tarih içeriyor ama review_by yok", review_eksik, lambda x: x)
    sec("12 KB üstü, `ozet:` ya da `ai_okuma` yok", ozet_eksik, lambda x: x)
    byk = {}
    for rel, k in missing:
        byk.setdefault(k, []).append(rel)
    print(f"\n## Eksik standart alan: " + ", ".join(f"{k}={len(v)} not" for k, v in byk.items()))

    if fix:
        plan = []
        for rel, (p, text) in allnotes.items():
            if rel.startswith("ozel/ham/"):
                continue
            fm, body = split_fm(text)
            d = fm_dict(fm)
            st, se, al, stt = defaults(rel)
            add = []
            if "status" not in d: add.append(f"status: {st}")
            if "statement_type" not in d and stt: add.append(f"statement_type: {stt}")
            if "id" not in d: add.append(f"id: {slug(rel)}")
            if "sensitivity" not in d: add.append(f"sensitivity: {se}")
            if "allow_external_ai" not in d: add.append(f"allow_external_ai: {al}")
            if add:
                plan.append((rel, p, text, fm, add))
        print(f"\n## Varsayılan etiket planı: {len(plan)} nota eklenecek" + ("" if yes else "  (DRY-RUN; uygulamak için --yes)"))
        for rel, p, text, fm, add in plan[:12]:
            print(f" - {rel}: " + "; ".join(add))
        if yes:
            for rel, p, text, fm, add in plan:
                nl = "\r\n" if "\r\n" in text[:200] else "\n"
                block = nl.join(add)
                if fm is not None:
                    i = text.index(fm) + len(fm)
                    new = text[:i] + (nl if not fm.endswith(("\n", "\r")) else "") + block + nl + text[i:].lstrip("\r\n") if False else None
                    # en güvenlisi: kapanış '---' satırından hemen önce ekle
                    m = re.search(r"\r?\n---[ \t]*\r?\n", text[3:])
                    cut = 3 + m.start()
                    new = text[:cut] + nl + block + text[cut:]
                else:
                    new = f"---{nl}{block}{nl}---{nl}" + text
                p.write_text(new, encoding="utf-8", newline="")
            print(f"{len(plan)} not güncellendi.")


if __name__ == "__main__":
    main()
