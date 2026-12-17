---
name: process-transcript
description: "Ham ses/metin dökümünü bozmadan temiz kopya yapar, kullanıcı sözü / kayıt / çıkarım ayrımıyla vault öneri taslağı çıkarır. Yeni döküm geldiğinde kullan."
license: MIT
metadata:
  author: Purrdesk
  version: "1.1.0"
  source: personal
  sensitivity: E1
  network-access: denied
  status: approved
---
# process-transcript

1. **Orijinali koru:** ham döküm vault dışındaki ham veri klasöründe kalır (`AGENTS.md` §1); değiştirme. Okunur kopya gerekiyorsa ayrı `cleaned` dosyası yap ve sha256'sını yanına yaz.
2. Temiz kopyada yalnız yazım/noktalama düzelt; düzeltmeleri listele. Anlam değiştirme, cümle ekleme.
3. Çıktıyı üçe ayır: (a) kullanıcının kendi sözleri (alıntıyla), (b) belge/kayıt olguları, (c) "(çıkarım)" işaretli yorumlar. Sağlık, para, aile gibi hassas bilgi yalnız `ozel/` için önerilir; başka nota yazılmaz.
4. Etkilenen notlar için `vault-update-plan` biçiminde öneri ver; uygulamadan önce kullanıcıyla konuş. Yanlış tanınmış ad/terimleri "doğrulanmadı" diye işaretle (`sistem/Not standardı.md`).

Kök: `${VAULT_ROOT}` = vault klasörü. Kurallar: `skills/POLICIES.md`, `AGENTS.md`.
