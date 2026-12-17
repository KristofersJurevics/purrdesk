---
type: sistem
tags: [sistem, mimari]
status: projection
sensitivity: E1
allow_external_ai: true
guncelleme: "{{TARIH}}"
ozet: Kural notlarının aylık denetimi; her denetimin bulguları ve yapılanlar. Mekanik kısım araclar/kural_denetimi.py.
---
# Kural denetimi

> **Ayda bir** bakımda yapılır (AGENTS §5). İki parça: (1) `python araclar/kural_denetimi.py` bütçe, bayat yol, eskimiş nota bağlantı ve iki notta tekrar eden kuralı bulur; (2) ajan kural notlarını ([[AGENTS]], [[AJAN-TALIMATI]], [[Dizin]], [[README]], [[Devir paketi]], [[Şimdi]], [[Beni tanı]], [[Ajan dersleri]]) okuyup çelişki ve yanlış yerdeki kuralı yazar. Kural notu kullanıcı onayı olmadan değişmez; olgu düzeltmesi (bayat bağlantı, yanlış yol) bakımda yapılır ve `log.md`'ye yazılır.
>
> Her denetim bu notun başına yeni bir bölüm olarak eklenir. 3'ten fazla bölüm olunca en eskisi `09-arsiv/sistem/` altına taşınır.

## Kalıp
`## YYYY-AA-GG · denetim` → **Betik çıktısı:** N bulgu → tablo: `# | Bulgu | Tür (olgu/bütçe/yer/tekrar) | Ne yapıldı`

(henüz denetim yok)

Bağlantılar: [[AGENTS]] · [[AJAN-TALIMATI]] · [[Dizin]]
