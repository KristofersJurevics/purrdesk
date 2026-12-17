---
name: create-vault-proposal
description: "Vault dışındaki ajan/proje için kontrollü vault öneri paketi üretir; notlara dokunmadan inbox satırı veya taslak öneri çıkarır."
license: MIT
metadata:
  author: Purrdesk
  version: "1.0.0"
  source: personal
  sensitivity: E1
  network-access: denied
  status: approved
---
# create-vault-proposal

1. Öneriyi tek cümlelik `inbox.md` satırına indirgeyebiliyorsan onu ekle: `YYYY-AA-GG · konu · ne yapıldı/öğrenildi`.
2. Daha büyükse `skills/proposals/<tarih>-<konu>.md` taslağı yaz (hedef not, değişiklik, kaynak, güven düzeyi); asıl notu düzenleme.
3. Sır, tutar, sağlık ayrıntısı yazma.

Kök: `${VAULT_ROOT}` = vault klasörü. Kurallar: `skills/POLICIES.md`, `AGENTS.md`.
