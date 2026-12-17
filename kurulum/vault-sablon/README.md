---
id: readme
type: sistem
tags: [sistem]
status: canonical
sensitivity: E0
allow_external_ai: true
guncelleme: "{{TARIH}}"
---
# Vault: tek sayfalık giriş

Bu klasör {{AD}} için kişisel hafızadır: düz Markdown dosyaları; Obsidian ya da herhangi bir editörle açılır, Purrdesk arayüzünde de görünür. **İnsan girişi bu sayfa; ajan yönlendirmesi [[Dizin]]; ajan kuralları [[AGENTS]], [[AJAN-TALIMATI]] ve [[ORKESTRASYON]].**

## Çekirdek
[[Beni tanı]] (kısa profil) · [[Şimdi]] (güncel odak) · [[Devir paketi]] (yeni yapay zekâya ilk verilen) · `Proje durumu.md` (betikle üretilir)

## Ana alanlar (`01-alanlar/`)
- [[Projeler]] · ihtiyaç oldukça yeni hub aç (ör. Eğitim, Yaşam ve rutinler)

## Görünümler (Obsidian Bases)
[[Projeler.base]] · [[Planlar.base]] · [[Kararlar.base]] · [[Fikirler.base]] · [[Kaynaklar.base]] · [[Suresi-Gelenler.base]] · [[Alanlar.base]]

## Hızlı giriş
[[Dizin]] · [[inbox]] · [[log]] · [[Bağlam tarifleri]] (bir iş için ne okunur) · [[Yönetim]] (şef masası panosu) · Graph view: Ctrl+G

## Yapı
- `00-ozet/` profil, güncel odak, devir paketi · `01-alanlar/` konu hub'ları · `02-notlar/` evergreen havuz (her notta `alan:`) · `03-kaynaklar/` dış kaynak sentezleri
- `planlar/` genel planlar · `projeler/` proje hafızaları (`<P>.md`, `- devir`, `- bağlam`, `- kararlar`, `- oturumlar`)
- `09-arsiv/` soğuk arşiv · `sistem/` kurallar, şablonlar, `.base` görünümleri · `araclar/`, `skills/` yerel araçlar ve skill kasası
- `inbox.md` ajanların bıraktığı geçici satırlar · `ozel/` hassas notlar (E4, yalnız sen isteyince açılır)
- Ham dışa aktarımlar vault dışında: `{{RAW_DATA_DIR}}`. Klasör kurallarının tek kaynağı [[AGENTS]] §2.

## Şef masası (çoklu ajan)
Purrdesk kurulumunda kod klasörü seçtiysen `yonetim/` klasörü şef masası olarak kurulur (`CLAUDE.md` + `AGENTS.md`). Orada açtığın ajan işi böler, alt ajanlara verir, bağımsız denetletir ve sonucu [[Yönetim]] panosuna yazar. Kurallar: [[ORKESTRASYON]].

## Başka yapay zekâda kullanmak
- **Purrdesk'in bağladığı araçlar** (Claude Code, Antigravity, Codex, OpenCode): global talimat dosyalarındaki Purrdesk bloğu [[AJAN-TALIMATI]] ve [[ORKESTRASYON]] notlarını kendiliğinden yükler.
- **Dosyaya erişen başka ajan:** başlangıçta şunu yapıştır:
```
Kişisel hafızam {{VAULT}} klasöründe (Markdown). Başlamadan önce:
1) 00-ozet/Beni tanı.md dosyasını oku; orada yazanları bana tekrar sorma.
2) Bu çalışma [PROJE ADI] ile ilgili; projeler/[PROJE ADI]/ klasörü varsa sistem/AJAN-TALIMATI.md'deki sırayla oku.
3) ozel/ klasörünü ben istemedikçe açma.
4) Oturum sonunda kalıcı işleri ve kararları inbox.md sonuna tek satır ekle: YYYY-AA-GG · konu · ne oldu. Kod, komut ve şifre ekleme.
Okuduğunu bir cümleyle özetle, sonra başlayalım.
```
- **Web yapay zekâları (dosyaya erişemez):** [[Devir paketi]] içeriğini sohbetin başına yapıştır. Kapanışta "kalıcı olanları `YYYY-AA-GG · konu · ne oldu` diye satır satır yaz" de, çıkanları `inbox.md`'ye yapıştır.
- `Beni tanı` varsayılan E3'tür; dış yapay zekâya vermeden önce içeriğine bak. `ozel/` başka yapay zekâya yüklenmez.

## Güncel tutma ve bakım
- Küçük değişiklik: `inbox.md`'ye tek satır. Büyük değişiklik: ajana "vault'u güncelle" de; ilgili notu düzeltir, `log.md`'ye yazar.
- Sağlık: `python araclar/doktor.py` · denetim: `python araclar/vault_denetim.py` · pano: `python araclar/durum_ozeti.py` · yeni proje: `python araclar/yeni_proje.py --yol "<kod klasörü>"` · yedek: `python araclar/yedek.py yedekle --hedef <klasör>`.
- İsteğe bağlı kilitler (ozel/ ve push): [[Kural kilitleri (kancalar)]].

Bağlantılar: [[Dizin]] · [[AGENTS]]
