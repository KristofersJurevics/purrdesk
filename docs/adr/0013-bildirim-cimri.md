# ADR 0013: Bildirim cimri

Durum: kabul (nihai plan v2, K13).

- **Karar:** Bildirim yalnız "izin bekliyor", "sıra sende" ve "hata" için, pencere odakta değilken verilir. Ses yok. İzin ve sıra sende için aynı ajanda 60 sn'de en çok bir bildirim. Hata, ajan (oturum) başına uygulama açıkken en çok bir kez bildirilir; bir kez olduğu için 60 sn sınırına takılıp kaybolmaz.
- **Metin (gizlilik):** Başlık proje adı; gövde araç adı, kullanıcının terminale kendisinin verdiği ad (yoksa kısa oturum kimliği) ve durum. İstem, terminal içeriği, hata nedeni ve otomatik üretilen terminal başlığı (istem içerebilir) yazılmaz.
- **Gerekçe:** "Bildirim yağmuru olmasın."
- **Çıkış kapısı:** Planda belirtilmemiş.
