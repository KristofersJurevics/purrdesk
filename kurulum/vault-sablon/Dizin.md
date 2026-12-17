---
id: dizin
type: hub
tags: [sistem, dizin]
status: canonical
sensitivity: E0
guncelleme: "{{TARIH}}"
---
# Dizin

> **≤5 KB yönlendirme haritası (ajan girişi).** Tekil notları listelemez; çekirdek özetleri, konu hub'larını (`01-alanlar/`), projeleri (`projeler/`), planları, görünümleri (`.base`) ve sistem kurallarını bağlar. `02-notlar/` ve `03-kaynaklar/` içindeki tekil notlar için arama (`rg`, Obsidian araması) ya da `.base` görünümlerini kullan. İnsan girişi: [[README]].

## 00 — Çekirdek ve Özet (`00-ozet/`)
- [[Beni tanı]] — kısa profil, dil ve çalışma tercihleri (E3)
- [[Şimdi]] — güncel odak, aktif işler ve yaklaşan tarihler
- [[Devir paketi]] — yeni bir yapay zekâya ilk verilen minimum bağlam
- [[Vault nasıl kullanılır]] — başlangıç/kapanış istemleri ve kullanım rehberi
- `Proje durumu.md` — `python araclar/durum_ozeti.py` ile üretilen proje tablosu
- [[HARİTA]] — tek ekranlık başlangıç panosu · [[inbox]] · [[log]]

## 01 — Konu Hub'ları (`01-alanlar/`)
- [[Projeler]] — aktif, bekleyen ve fikir aşamasındaki projeler
- `02-notlar/` notlarının `alan:` alanına göre listesi: [[Alanlar.base]]

## 02–03 — Evergreen Havuz ve Kaynaklar
- `02-notlar/` — düz evergreen sentez havuzu · `03-kaynaklar/` — dış kaynak sentezleri ([[Kaynaklar.base]])

## Aktif ve Bekleyen Projeler (`projeler/`)
- [[Yönetim]] — şef ajan masası ve görev panosu
- [[Ornek Proje]] — doldurma örneği; kendi ilk projeni açınca silebilirsin

## Planlar (`planlar/`)
- (henüz yok) — şablon `sistem/sablonlar/plan.md`; görünüm [[Planlar.base]]

## Dinamik Görünümler (`sistem/gorunumler/`)
- [[Projeler.base]] · [[Kararlar.base]] · [[Fikirler.base]] · [[Kaynaklar.base]] · [[Planlar.base]] · [[Suresi-Gelenler.base]] · [[Alanlar.base]]

## Sistem, Kurallar ve Şablonlar (`sistem/`)
- [[AGENTS]] — vault şeması · [[AJAN-TALIMATI]] · [[AJAN-TALIMATI (ayrıntı)]] — tüm ajanlar için oturum protokolü
- [[ORKESTRASYON]] — şef/alt ajan iş dağıtımı, gizlilik kapısı, denetim ve git akışı
- [[Etiket sözlüğü]] · [[Not standardı]] · [[Karar kaydı biçimi (mini ADR)]] · [[Bağlam tarifleri]] · [[Ajan dersleri]]
- [[Kural denetimi]] · [[Kural kilitleri (kancalar)]]
- [[_Proje]] — yeni proje için 5'li şablon seti (`sistem/sablonlar/proje/`) · yeni proje: `python araclar/yeni_proje.py --yol "<kod klasörü>"`
- Araçlar (`araclar/`) ve skill kasası (`skills/`): [[AGENTS]] §2, §5

## Arşiv ve Gizli
- `09-arsiv/` eski loglar, biten projeler · `ozel/` (E4, ajanlara kapalı)

Bağlantılar: [[README]] · [[Şimdi]] · [[AGENTS]]
