---
name: smart-delegate
description: "Yalnız kullanıcı açıkça 'delege et' / 'alt modellere böl' dediğinde: mekanik alt işleri yapılandırılmış ucuz ya da yerel modellere verir, sonucu ana modelde doğrular."
license: MIT
metadata:
  author: Purrdesk
  version: "1.2.0"
  source: personal
  sensitivity: E1
  network-access: yapılandırmaya bağlı (yalnız açık istekle)
  status: approved
---
# smart-delegate

**Yalnız açık istekle** çalışır: kullanıcı o oturumda "delege et" / "alt modellere böl" demeden hiçbir içerik başka bir modele gönderilmez. "delege kapat" ya da "iptal" denince durulur, ana modelle devam edilir.

## Kurallar
1. **Mimari ve karar ana modelde kalır:** tasarım, güvenlik açısından kritik kod ve son birleştirme alt modele bırakılmaz.
2. **Bölünebilecek işler:** çok dosya/log okuyup özet çıkarma, şablon kod ve birim testi taslağı, veri dönüştürme, belge ve çeviri taslağı. Hangi modelin kullanılacağı kullanıcının kurulumundan gelir (ör. yerel Ollama modeli, kendi hesabınla kullandığın ikinci bir CLI, ücretsiz API). Kurulu değilse uydurma; kullanıcıya sor.
3. **Gizlilik sınırı (`sistem/ORKESTRASYON.md` §4):**
   - Kendi hesabınla kullandığın CLI'lar iç ajandır (E0-E3). Üçüncü taraf ücretsiz/paylaşımlı API'lere yalnız E0-E1 içerik gider.
   - `ozel/`, E4, etiketsiz notlar, `.env`, anahtar, token, şifre ve sunucu adresi içeren dosya/satır asla gönderilmez.
   - Ücretsiz katmanlar veriyi eğitimde kullanabilir; bunu kullanıcıya bir kez hatırlat.
4. **Kalite kapısı:** alt modelden gelen her çıktıyı ana model okur, test/lint ile doğrular; uydurma varsa reddeder ve kendisi düzeltir.

Kök: `${VAULT_ROOT}` = vault klasörü. Kurallar: `skills/POLICIES.md`, `AGENTS.md`.
