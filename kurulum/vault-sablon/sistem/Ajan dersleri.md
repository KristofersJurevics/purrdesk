---
type: sistem
tags: [sistem, ajan]
status: canonical
sensitivity: E1
allow_external_ai: true
guncelleme: "{{TARIH}}"
ozet: Ajanların yaptığı hatalardan ve kullanıcının düzeltmelerinden çıkan kısa dersler; oturum başında "Dersler" bölümü okunur.
---
# Ajan dersleri

> Fikir: "hataları bağlamda tut" ve "yansıma". Hata tekrar etmesin diye her ders tek satır yazılır.

## Kurallar
- **Ne zaman yazılır:** bir ajan hata yaptığında, kullanıcı bir şeyi düzelttiğinde ya da bir araç (gate, doktor, denetim) bir yazmayı reddettiğinde. Oturum sonunda en çok 1-2 satır.
- **Biçim:** `- YYYY-AA-GG · <ders, emir kipinde, tek cümle> · <kaynak: kullanıcının sözü / log başlığı / araç çıktısı>`
- **Terfi:** aynı ders **iki ayrı günde** görülürse ilgili kural notuna ([[AJAN-TALIMATI]] ya da [[AGENTS]]) kural satırı **önerilir** (`inbox.md`'ye yazılır). Kural notu kullanıcı onayıyla değişir; ders satırının sonuna `→ kurala alındı (tarih)` eklenir.
- **Boyut:** bu not 4 KB'ı geçmez. Kurala alınan ya da 90 günden eski dersler `09-arsiv/` altına taşınır.
- Şifre, anahtar, token, IP ve kişisel ayrıntı yazılmaz; ders kişi hakkında değil iş hakkındadır.

## Dersler
- (henüz ders yok)

Bağlantılar: [[AJAN-TALIMATI]] · [[AGENTS]] · [[Dizin]]
