---
name: research-to-vault
description: "Web'de birincil kaynakları tarayıp çelişkileri çıkarır, kaynaklı araştırma notu TASLAĞI sunar. Vault'a not eklenecek araştırmalarda kullan."
license: MIT
metadata:
  author: Purrdesk
  version: "1.0.0"
  source: personal
  sensitivity: E1
  network-access: web (yalnız açık istekle)
  status: approved
---
# research-to-vault

1. Birincil kaynak (resmî doküman, yazarın kendisi) önce; ikincil kaynak yalnız destek.
2. Her iddia: kaynak URL + erişim tarihi; kaynaklar çelişirse ikisini de yaz.
3. Taslak not: frontmatter (`status: extracted`, `statement_type: external_record`, `source_refs`, `sensitivity`, `allow_external_ai`) + "Bağlantılar:" satırı.
4. Vault'a yazmadan kullanıcıya taslağı göster. Telif: uzun alıntı yok, özetle.

Kök: `${VAULT_ROOT}` = vault klasörü. Kurallar: `skills/POLICIES.md`, `AGENTS.md`.
