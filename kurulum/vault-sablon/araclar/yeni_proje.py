#!/usr/bin/env python3
"""Herhangi bir klasördeki (Masaüstü, D:, Belgeler vb.) yeni projeyi tek komutla vault'a kaydeder
ve projenin türüne uygun skill profillerini karta yazar (bağlama Purrdesk `tools/skill_bagla.py proje` ile).

Kullanım:
  python araclar/yeni_proje.py --yol "D:\\Projelerim\\YeniOyun"
  python araclar/yeni_proje.py --yol "C:\\Users\\kullanici\\Desktop\\WebApp" --ad "WebApp" --aciklama "E-ticaret sitesi"
"""
import argparse, re, subprocess, sys
from datetime import date
from pathlib import Path

VAULT = Path(__file__).resolve().parent.parent


def tr_slug(s: str) -> str:
    tr = str.maketrans("çğıöşüÇĞİÖŞÜâîû", "cgiosuCGIOSUaiu")
    return re.sub(r"[^a-z0-9]+", "-", s.translate(tr).lower()).strip("-")[:60] or "proje"


# Dosya adında geçersiz (Windows) ya da Obsidian bağlantısını bozan karakterler: "C# Oyun" -> [[C# Oyun]]
# bağlantısı "C" notunun başlığına gider ve kırılır; "[", "]", "|", "^" da bağlantı sözdizimini bozar.
_AD_YASAK = re.compile(r'[<>:"/\\|?*#^\[\]\x00-\x1f]')
_WIN_AYRILMIS = {"con", "prn", "aux", "nul", *(f"com{i}" for i in range(1, 10)), *(f"lpt{i}" for i in range(1, 10))}


def proje_adi(ham: str) -> str:
    """Klasör/not adı olarak güvenli proje adı; kullanılamazsa ValueError."""
    ad = re.sub(r"-{2,}", "-", _AD_YASAK.sub("-", ham.strip())).strip(" .-")
    if not ad or ad.split(".")[0].casefold() in _WIN_AYRILMIS:
        raise ValueError(f"proje adı kullanılamaz: {ham!r} (--ad ile başka bir ad verin)")
    return ad


def profil_tahmin(proje_dir: Path):
    profiller = ["yazilim"]
    if not proje_dir.is_dir():
        return profiller
    adlar = {p.name.lower() for p in proje_dir.iterdir()}
    if any(x in adlar for x in ("projectsettings", "assets", "project.godot")) or any(proje_dir.glob("*.sln")):
        profiller.append("oyun")
    if any(x in adlar for x in ("package.json", "index.html", "astro.config.mjs", "next.config.js", "vite.config.ts", "vite.config.js")):
        profiller.append("web")
    return list(dict.fromkeys(profiller))


def proje_ekle(yol_str: str, ad: str = "", aciklama: str = "", profiller_str: str = ""):
    yol = Path(yol_str).expanduser().resolve()
    p_ad = proje_adi(ad or yol.name)
    bugun = date.today().isoformat()
    profiller = [x.strip() for x in profiller_str.split(",") if x.strip()] if profiller_str else profil_tahmin(yol)
    p_prof = ", ".join(profiller)
    p_acik = (aciklama or f"{p_ad} projesi ({yol}).").strip()
    slug = tr_slug(p_ad)

    p_dir = VAULT / "projeler" / p_ad
    p_dir.mkdir(parents=True, exist_ok=True)

    kart = p_dir / f"{p_ad}.md"
    if not kart.exists():
        kart.write_text(f"""---
type: proje
tags: [yazilim]
durum: aktif
klasör: "{yol.as_posix()}"
faz: "Geliştirme ve yapılandırma"
sonraki_eylem: "Mimari ve açık işleri bağlam notuna işle"
skill_profilleri: [{p_prof}]
skills_ek: []
skills_haric: []
status: canonical
sensitivity: E2
allow_external_ai: false
id: projeler-{slug}
guncelleme: {bugun}
---
# {p_ad}

## Şu an çalışan
<!-- Oturum başında: YYYY-AA-GG SS:DD · araç · ne yapıyor. Oturum sonunda sil. -->

> Ajanlar önce [[{p_ad} - bağlam]] okur; kayıtlar [[{p_ad} - oturumlar]], [[{p_ad} - kararlar]].

## Özet
{p_acik}

Bağlantılar: [[{p_ad} - bağlam]] · [[{p_ad} - kararlar]] · [[{p_ad} - oturumlar]] · [[Projeler]] · [[Dizin]]
""", encoding="utf-8")

    baglam = p_dir / f"{p_ad} - bağlam.md"
    if not baglam.exists():
        baglam.write_text(f"""---
type: baglam
tags: [sistem]
status: projection
sensitivity: E2
allow_external_ai: false
id: projeler-{slug}-baglam
guncelleme: {bugun}
---
# {p_ad} - bağlam

> Bir sonraki ajanın okuyacağı TEK özet (≤1000 token). Her oturum sonunda güncellenir.

## Ne
{p_acik} (Kod klasörü: `{yol}`).

## Şu Anki Durum ({bugun})
- Proje vault'a kaydedildi; skill profilleri: `{p_prof}`.

## Açık İşler
1. İlk geliştirme oturumunda mevcut kod yapısını ve sıradaki adımı buraya yazmak.

Bağlantılar: [[{p_ad}]] · [[Dizin]]
""", encoding="utf-8")

    kararlar = p_dir / f"{p_ad} - kararlar.md"
    if not kararlar.exists():
        kararlar.write_text(f"""---
type: karar
tags: [sistem]
status: canonical
sensitivity: E2
allow_external_ai: false
id: projeler-{slug}-kararlar
guncelleme: {bugun}
---
# {p_ad} - kararlar

> Yalnız sona eklenir. Biçim: `## YYYY-AA-GG · <karar>` altında Neden · Alternatif · Araç.

## {bugun} · Proje vault ortak hafızasına bağlandı
- Neden: Farklı yapay zekâ araçlarının aynı bağlamı paylaşması ve yalnız `{p_prof}` skill'lerinin yüklenmesi.

Bağlantılar: [[{p_ad}]] · [[Dizin]]
""", encoding="utf-8")

    devir = p_dir / f"{p_ad} - devir.md"
    if not devir.exists():
        devir.write_text(f"""---
type: devir
tags: [sistem, devir]
status: projection
sensitivity: E2
allow_external_ai: false
id: projeler-{slug}-devir
guncelleme: {bugun}
---
# {p_ad} - devir

> Canlı ve anlık devir bayrağı. Ajanlar oturum içinde her adımda burayı günceller. Bir araç limitlendiğinde sonraki araç buradan devam eder.

## 1. Aktif Hedef
- Proje başlangıç durumunun yapılandırılması.

## 2. Son Yapılan Adım
- Proje vault ortak hafızasına bağlandı.

## 3. Sıradaki Adım (Hemen Yapılacak)
- İlk geliştirme oturumunda hedefleri ve mimariyi netleştirmek.

## 4. Dokunulan Dosyalar
- `{yol}`

## 5. Açık Soru / Blokaj
- Yok

## 6. Son Konuşma ve Karar Özeti
- Proje kartı ve izleme dosyaları oluşturuldu.

Bağlantılar: [[{p_ad}]] · [[{p_ad} - bağlam]] · [[Dizin]]
""", encoding="utf-8")

    oturumlar = p_dir / f"{p_ad} - oturumlar.md"
    if not oturumlar.exists():
        oturumlar.write_text(f"""---
type: oturum
tags: [sistem]
status: extracted
sensitivity: E2
allow_external_ai: false
id: projeler-{slug}-oturumlar
guncelleme: {bugun}
---
# {p_ad} - oturumlar

> Yalnız sona eklenir. Oturum başında son 3 girdi okunur.

## {bugun} · yeni_proje.py
- Proje kartı, bağlam ve karar dosyaları oluşturuldu.

Bağlantılar: [[{p_ad}]] · [[Dizin]]
""", encoding="utf-8")

    # Dizin.md güncellemesi
    dizin_f = VAULT / "Dizin.md"
    if dizin_f.exists():
        dt = dizin_f.read_text(encoding="utf-8")
        if f"[[{p_ad}]]" not in dt:
            satir = f"- [[{p_ad}]] — {p_acik} ([[{p_ad} - devir]] · [[{p_ad} - bağlam]] · [[{p_ad} - kararlar]] · [[{p_ad} - oturumlar]])\n"
            for baslik in ("## Aktif ve Bekleyen Projeler (`projeler/`)\n", "## Aktif Projeler\n", "## projeler\n"):
                if baslik in dt:
                    dt = dt.replace(baslik, baslik + satir, 1)
                    break
            else:
                dt += "\n" + satir
            dizin_f.write_text(dt, encoding="utf-8")

    subprocess.run([sys.executable, str(VAULT / "araclar" / "graf.py"), "kur"], cwd=VAULT)
    subprocess.run([sys.executable, str(VAULT / "araclar" / "durum_ozeti.py")], cwd=VAULT)
    print(f"OK: '{p_ad}' ({yol}) vault'a eklendi; skill profilleri: [{p_prof}].")
    print(f"Skill'leri bu depoya bağlamak için (Purrdesk kuruluysa): python <Purrdesk klasörü>/tools/skill_bagla.py proje "
          f'--hedef "<Purrdesk klasörü>" --proje "{yol}" --profil {profiller[-1]}')


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    sys.stderr.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser(description="Yeni projeyi vault'a kaydet ve skill profillerini bağla")
    ap.add_argument("--yol", required=True, help="Projenin kod klasörü yolu")
    ap.add_argument("--ad", default="", help="Proje adı (varsayılan: klasör adı)")
    ap.add_argument("--aciklama", default="", help="Kısa proje açıklaması")
    ap.add_argument("--profiller", default="", help="Skill profilleri (ör. minimal,yazilim,web,oyun)")
    a = ap.parse_args()
    try:
        proje_ekle(a.yol, a.ad, a.aciklama, a.profiller)
    except ValueError as e:
        print(f"HATA: {e}", file=sys.stderr)
        raise SystemExit(2)
