---
type: sistem
tags: [sistem]
status: canonical
sensitivity: E1
allow_external_ai: true
guncelleme: "{{TARIH}}"
---
# Karar kaydı biçimi (mini ADR)

> `<Proje> - kararlar.md` ve `log.md` içindeki `karar` kayıtları bu biçimde yazılır. Kaynak fikir: Michael Nygard / Martin Fowler "Architecture Decision Record".

## Kurallar
1. **Yalnız sona eklenir.** Eski karar silinmez ve gövdesi değiştirilmez.
2. Karar değişirse yeni kayıt yazılır; eski kaydın yalnız `Durum:` satırı `yerini-aldı → YYYY-AA-GG · <yeni karar>` olur.
3. Kaynak her zaman yazılır: kullanıcının sözü (tırnakla, tarihle) > belge/kayıt > çıkarım. Çıkarım "(çıkarım)" diye işaretlenir.
4. Bir kayıt 6-8 satırı geçmez. Uzun gerekçe ayrı nota gider, buraya bağlantısı yazılır.

## Kalıp (kopyala)
```
## YYYY-AA-GG · <karar tek cümle>
- Durum: geçerli
- Bağlam: hangi sorun ya da soru bunu gerektirdi
- Neden: seçilen yolun gerekçesi
- Alternatif: düşünülen ve seçilmeyen yol, neden seçilmediği
- Bedel: bu kararla neyden vazgeçildi, neyi zorlaştırdı
- Kaynak: kullanıcı "..." (GG.AA) | belge yolu | (çıkarım)
- Araç: kararı kaydeden ajan ya da araç
```

Bağlantılar: [[AJAN-TALIMATI]] · [[AGENTS]]
