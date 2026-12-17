---
type: sistem
tags: [sistem, ajan]
status: canonical
sensitivity: E1
allow_external_ai: true
guncelleme: "{{TARIH}}"
ozet: Sık gelen işler için "hangi notları, hangi sırayla, ne kadar okumalı" tarifleri ve yüklenen katman bütçesi.
---
# Bağlam tarifleri

> İlke: az ama ilgili bağlam, uzun bağlamdan iyidir. Tüm vault'u okuma; işe uyan tarifi seç, önce `ozet:` alanına ve başlıklara bak, yalnız gereken bölümü aç.
> Gizlilik değişmez: `ozel/` ve E4 açılmaz, E3 yalnız gerektiğinde.

## proje-oturumu
Bir projede çalışmaya başlarken. **Oku:** sırayla `<Proje> - devir` → `<Proje> - bağlam` → `<Proje> - oturumlar` son 3 girdi → kartın "Şu an çalışan" bölümü → [[Ajan dersleri]] "Dersler". **Bütçe:** ~1500 token. **Dikkat:** 24 saatten eski bayrak bayattır ([[AJAN-TALIMATI]] §1).

## genel-durum
"Nerede kalmıştık?", "neler oluyor?". **Oku:** [[Şimdi]] → [[Proje durumu]] → Haftalık rapor (varsa). **Bütçe:** ~2000 token. **Dikkat:** bu notlar yazıldıkları anı gösterir; tarih ve durum soruluyorsa kaynağına (kart, kod deposu) bak.

## yeni-ajan
Yeni bir yapay zekâya kullanıcıyı ve işleri tanıtırken. **Oku:** yalnız [[Devir paketi]] (+ gerekiyorsa ilgili proje kartı). **Bütçe:** ~1000 token. **Dikkat:** paket E1'dir; dış araca bundan fazlası verilmez.

## karar-gecmisi
"Neden X'i seçtik?", "bunu daha önce konuştuk mu?". **Oku:** `<Proje> - kararlar` (başlıklar, sonra tek bölüm) → `log.md`'de `karar` satırları → arama. **Bütçe:** ~1500 token. **Dikkat:** `Durum: yerini-aldı` kaydı geçersizdir ([[Karar kaydı biçimi (mini ADR)]]).

## tarih-ve-basvuru
Sınav, başvuru, son gün soruları. **Oku:** [[Şimdi]] "Önümüzdeki 14 gün" → ilgili not. **Bütçe:** ~1500 token. **Dikkat:** notun `review_by` tarihi geçmişse bilgi bayat olabilir; resmî kaynaktan doğrula.

## kisisel-tavsiye
Plan, öneri ya da çalışma düzeni önerirken. **Oku:** [[Beni tanı]] → ilgili `02-notlar/` notu. **Bütçe:** ~2000 token. **Dikkat:** yeni bir şey önerirken neyi çıkaracağını söyle. Sağlık, para, aile ayrıntısı yazıya geçmez.

## vault-bakimi
"Bakım yap", haftalık ya da aylık bakım. **Oku:** [[AGENTS]] §5 → `python araclar/doktor.py` → `python araclar/vault_denetim.py` → ayın ilk bakımında `python araclar/kural_denetimi.py` ve [[Kural denetimi]]. **Bütçe:** betik çıktıları; notları yalnız bulguya göre aç.

## haftalik-rapor
Haftanın değerlendirmesi. **Oku:** `python araclar/haftalik_rapor.py` çıktısı, ardından yalnız açık sorulardaki notlar. **Bütçe:** ~2500 token. **Dikkat:** rapor betikle üretilir; ajan yorumu en çok 5 satırdır ve "(çıkarım)" işareti taşır.

## Yüklenen katman bütçesi
Her oturumda yüklenen notlar küçük kalır; aşılırsa ayrıntı yan nota taşınır (AGENTS §10). Sınırları `araclar/kural_denetimi.py` denetler.

| Not | Kim yükler | Sınır |
|---|---|---|
| `AGENTS.md` (+`CLAUDE.md`) | vault içindeki her oturum | 15 KB |
| [[AJAN-TALIMATI]] | başka projedeki her ajan | 8 KB |
| [[Şimdi]] · [[Beni tanı]] | her oturum | 4,5 KB · 6,5 KB |
| [[Devir paketi]] | yeni yapay zekâya ilk verilen | 4,6 KB |
| [[Dizin]] · [[Ajan dersleri]] | ajan yönlendirmesi · oturum başı | 5,2 KB · 4,5 KB |

Bağlantılar: [[AGENTS]] · [[AJAN-TALIMATI]] · [[Dizin]]
