---
type: sistem
tags: [sistem, kurallar, gizlilik]
status: canonical
sensitivity: E0
guncelleme: "{{TARIH}}"
---
# Not Standardı

> Tüm vault notları için frontmatter, yaşam döngüsü (`status`) ve duyarlılık (`sensitivity`) kuralları.

## 1. Standart Frontmatter
```yaml
---
type: not
tags: [not]
status: draft
sensitivity: E1
allow_external_ai: false
guncelleme: "YYYY-AA-GG"
---
```

## 2. Duyarlılık Düzeyleri (`sensitivity`: E0–E4)
| Düzey | Anlam | Arayüz | Dış AI |
|---|---|---|---|
| **E0** | Genel / şablon / paylaşılabilir | Görünür | İzinli (`allow_external_ai: true` ise) |
| **E1** | Düşük duyarlılık (genel teknik not) | Görünür | İzinli (`allow_external_ai: true` ise) |
| **E2** | Kişisel çalışma / proje notu | Görünür | Varsayılan kapalı |
| **E3** | Kişisel profil / özel bağlam (ör. `Beni tanı.md`) | Görünür | Kapalı (`allow_external_ai: false`) |
| **E4** | Hassas özel alan (`ozel/`, sağlık, finans, aile) | **Gizli** | **Yasak** |

- **Fail-closed kuralı:** `sensitivity` alanı eksik, bozuk ya da belirsiz olan her not **E4 (gizli)** sayılır.
- `ozel/` ve `.depolar/` klasörleri içerikten bağımsız olarak her zaman gizlidir.

## 3. Yaşam Döngüsü (`status`)
- `raw`: İşlenmemiş ham metin veya alıntı.
- `extracted`: Yerel ayrıştırıcıyla çıkarılmış, kullanıcı onaylı kaynak özeti.
- `draft`: Taslak; doğrulanmayı bekler.
- `verified`: Kullanıcı tarafından gözden geçirilmiş not.
- `canonical`: Geçerli tek kaynak (anayasa, sözlük, aktif plan).
- `superseded`: Yerini yeni bir nota bırakmış kayıt.
- `archived`: Kapanmış veya `09-arsiv/` altına taşınmış kayıt.

## 4. Dosya Adlandırma
- Proje seti: `<Proje>.md`, `<Proje> - devir.md`, `<Proje> - bağlam.md`, `<Proje> - kararlar.md`, `<Proje> - oturumlar.md`.
- Ek teknik notlar: `<Proje> - <konu>.md`.
- Tarih biçimi her zaman ISO-8601 (`YYYY-AA-GG`).

## 5. Kaynak durumu ve doğrulama (ek alanlar)
> Amaç: bir notun *nereden geldiği*, *ne kadar güvenilir olduğu* ve *kime gösterilebileceği* notun kendisinde yazsın; böylece yanlış tanınmış bir ad "doğrulanmış gerçek" sanılıp başka notlara yayılmaz. Denetim: `python araclar/vault_denetim.py`.

| Alan | Değerler | Anlamı |
|---|---|---|
| `statement_type` | `user_assertion` · `external_record` · `model_interpretation` · `inferred_pattern` | İfadenin türü |
| `source_refs` | liste | Notun dayandığı kaynak(lar) |
| `confidence` | `high` · `medium` · `low` | Güven |
| `review_by` | tarih | Eskiyebilecek notlar için yeniden bakma tarihi |
| `alan` | `egitim` · `proje` · `yasam` · `sistem` … | `02-notlar/` notlarında tek konu alanı |
| `ozet` | tek cümle | 12 KB üstü notlarda ve `planlar/` notlarında zorunlu |
| `ai_okuma` | `katalog-yalniz-arama` · `bolum-oku` · `sadece-istenirse` | Ajanın notu nasıl okuyacağı |

- Ek `status` değerleri: `cleaned` (orijinalin okunur kopyası, düzeltmeleri yanında) · `disputed` (çelişkili; ikisi de saklanır, "Düzeltme:" ile işaretlenir) · `deprecated` (geçersiz; silinmez, yeni nota bağlanır) · `projection` (başka kayıtlardan üretilmiş görünüm: dizin, proje durumu).
- `user_assertion` kullanıcının kendi sözüdür (en güvenilir). `model_interpretation` **asla kesin gerçek olarak yazılmaz**; ruh hali, kişilik, sağlık hakkında tanı konmaz.
- Kurallar: orijinal asla düzenlenmez · kaynağı olmayan kişisel bilgi `extracted`/`low` kalır · çelişkide eski bilgi silinmez · yeni bilgiyi eklemeden önce türünü bil (ham mı, çıkarım mı, doğrulanmış mı, projection mı).
- `allow_external_ai: false` *otomatik* gönderimi yasaklar; kullanıcı bir oturumda "şu notu aç" derse o oturumda okunabilir, ama hiçbir ajan bunu kendiliğinden yapmaz.

Bağlantılar: [[AGENTS]] · [[Etiket sözlüğü]] · [[AJAN-TALIMATI]]
