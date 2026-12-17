# Politikalar
1. Skill'ler şifre, anahtar, token okumaz/yazmaz; `ozel/` yalnız kullanıcı isterse açılır.
2. Vault dışındaki projede çalışan skill notlara dokunmaz; yalnız o projenin `projeler/<Proje>/` klasörüne ve `inbox.md`'ye yazar (AGENTS.md §4).
3. Otomatik ret: `curl|sh`, kaynaksız indirme, registry/sistem ayarı, `~` taraması, anahtar okuma, vault içeriğini dışarı gönderme, checksum'sız bağımlılık, kendini doğrulamadan güncelleyen betik.
4. Dış skill akışı: `quarantine/` → `skill-security-review` → `curated/` → `LOCK.json` kaydı (`review_status: approved`).
5. Vault'a binary/venv/node_modules girmez.

## Korunan yollar
- `ozel/`: yalnız kullanıcı isterse; içerik dış servise gitmez.
- `vendor/` (kullanırsan): değiştirilmez; yalnız `review_status` approved/reviewed olanlar bağlanır (`scripts/skill_doctor.py` denetler).

## Dış skill klasörü kuralı
- Bağlanan skill klasörünün kökünde `CLAUDE.md`, `AGENTS.md`, `GEMINI.md` bulunmaz: bunlar dış deponun geliştirici talimatıdır ve araçlar tarafından otomatik yüklenebilir. Kurulumda `KAYNAK-` önekiyle yeniden adlandırılır.
- SKILL.md'nin çalıştırmayı istediği betik kopyada yoksa ya da betik ağdan bir şey indiriyorsa skill `review-required` kalır.
