---
name: vault-update-plan
description: "Bir konu için ilgili notları bulup kanonik notu seçer ve onaylanacak düzenleme planı çıkarır. 'Şunu vault'ta güncelle' isteklerinde düzenlemeden ÖNCE kullan."
license: MIT
metadata:
  author: Purrdesk
  version: "1.0.0"
  source: personal
  sensitivity: E1
  network-access: denied
  status: approved
---
# vault-update-plan

1. `Dizin.md` → ilgili notları bul; hangisi kanonik (`status: canonical`) belirle.
2. Plan: not · değişecek satır · neden · kaynak (kullanıcının sözü > belge > çıkarım). Çelişkide eskiyi silme: "~~eski~~ → yeni (kaynak, tarih)".
3. Planı göster, onay bekle. Onaydan sonra uygula, `log.md` + `Dizin.md` güncelle, yerel commit.

Kök: `${VAULT_ROOT}` = vault klasörü. Kurallar: `skills/POLICIES.md`, `AGENTS.md`.
