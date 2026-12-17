---
name: close-project-session
description: "Proje oturumunu kapatır: yapılanı doğrular, vault'taki proje oturum/karar/bağlam dosyalarını günceller, tekrar edilebilir prosedür varsa skill adayı yazar. Oturum sonunda veya 'kapatalım' denince kullan."
license: MIT
metadata:
  author: Purrdesk
  version: "1.0.0"
  source: personal
  sensitivity: E1
  network-access: denied
  status: approved
---
# close-project-session

Proje klasörü: `${VAULT_ROOT}/projeler/<Proje>/` (kural kaynağı: `sistem/AJAN-TALIMATI.md` §3).

1. **Kanıt:** yapılanı göster (test çıktısı, `git status`); doğrulanmayanı açıkça "doğrulanmadı" yaz.
2. **Oturum kaydı:** `<Proje> - oturumlar.md` sonuna `## YYYY-AA-GG · <araç>` altında Yapılan (2-4 madde) · Kalan · Doğrulandı mı.
3. **Karar:** verildiyse `<Proje> - kararlar.md` sonuna mini ADR biçiminde (`sistem/Karar kaydı biçimi (mini ADR).md`).
4. **Bağlam:** `<Proje> - bağlam.md`yi şu anki gerçeğe göre yeniden yaz (≤1000 token, tarihçe değil). Kartta `faz`, `sonraki_eylem`, `guncelleme` güncelle; "Şu an çalışan" satırını sil.
5. **Skill adayı (yalnız gerçekten varsa):** bu oturumda *tekrar edilebilir, adımları belli* bir prosedür yaptıysan `skills/proposals/<Proje>/<kisa-ad>.md` dosyasını `proposals/_ADAY-SABLON.md` biçiminde aç; varsa yalnız `gorulme:` listesine bugünün tarihini ekle. Adayı aktif etme; terfi bakımda yapılır.
6. **Genel bilgi:** proje dışı kalıcı bir şey öğrendiysen `inbox.md` sonuna tek satır. Vault içindeysen `log.md` + yerel commit.
7. `project-handoff` ile kısa devir ver.

Yazılmaz: şifre, anahtar, token, IP, kod blokları, sohbet dökümü. `ozel/` yasak.

Kök: `${VAULT_ROOT}` = vault klasörü. Kurallar: `skills/POLICIES.md`, `AGENTS.md`.
