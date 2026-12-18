# Üçüncü taraf skill'ler (Purrdesk 0.6.3)

Bu belge Purrdesk kurulum paketine giren açık lisanslı üçüncü taraf skill'leri, kullanıcının kendi
indirebileceği skill'leri ve dışarıda bırakılanları listeler. Kaynak: kullanıcının vault skill
kütüphanesi (`skills/LOCK.json`, `SOURCES.yaml`, `KAYNAK.md`); vault salt okunur kullanılmıştır.

Lisans kuralı: pakete yalnız yeniden dağıtıma izin veren lisanslı (MIT, Apache-2.0, ISC, BSD,
Unlicense, CC-BY-4.0) ve incelemesi `approved`/`reviewed` olan skill'ler girer. Her skill klasörüne
`LICENSE` ve `KAYNAK.md` (depo, commit, lisans, içerik sha256) eklenir. Üçüncü taraf metinlerdeki
örnek e-posta adresleri paketleme sırasında `<e-posta>` ile nötrlenir; metinlerin geri kalanı
değiştirilmez. Lisansı belirsiz, lisanssız, kısıtlı (Unity-Companion, CC-BY-SA, GPL) ya da
karantina/engelli kayıtlı skill'ler pakete girmez.

## Paketlenen üçüncü taraf skill'ler (29)

| Skill | Lisans | Kaynak depo | Commit | Not |
|---|---|---|---|---|
| `anr-audit-and-fix` | Apache-2.0 | https://github.com/android/skills | `bf68e2d66a992a1e6aeb7e9263293cc23fcbf475` | android-skills (4'lü grup) |
| `engage-sdk-integration` | Apache-2.0 | https://github.com/android/skills | `bf68e2d66a992a1e6aeb7e9263293cc23fcbf475` | referans metinlerde Google adresi nötrlenir |
| `play-billing-library-version-upgrade` | Apache-2.0 | https://github.com/android/skills | `bf68e2d66a992a1e6aeb7e9263293cc23fcbf475` | |
| `r8-analyzer` | Apache-2.0 | https://github.com/android/skills | `bf68e2d66a992a1e6aeb7e9263293cc23fcbf475` | SKILL.md global `pip install` önerir; yalnız `.venv` içinde kur |
| `academy-guide` | Apache-2.0 | https://github.com/anthropics/skills | `ca45fc496a3436251f191354091d557da31c15b5` | anthropic (12'li grup) |
| `algorithmic-art` | Apache-2.0 | https://github.com/anthropics/skills | `ca45fc496a3436251f191354091d557da31c15b5` | |
| `brand-guidelines` | Apache-2.0 | https://github.com/anthropics/skills | `ca45fc496a3436251f191354091d557da31c15b5` | |
| `canvas-design` | Apache-2.0 | https://github.com/anthropics/skills | `ca45fc496a3436251f191354091d557da31c15b5` | fontlar OFL; OFL lisans dosyalarındaki yazar e-postaları nötrlenir |
| `claude-api` | Apache-2.0 | https://github.com/anthropics/skills | `ca45fc496a3436251f191354091d557da31c15b5` | dokümanlardaki örnek e-postalar nötrlenir |
| `discernment-nudge` | Apache-2.0 | https://github.com/anthropics/skills | `ca45fc496a3436251f191354091d557da31c15b5` | |
| `frontend-design` | Apache-2.0 | https://github.com/anthropics/skills | `ca45fc496a3436251f191354091d557da31c15b5` | |
| `internal-comms` | Apache-2.0 | https://github.com/anthropics/skills | `ca45fc496a3436251f191354091d557da31c15b5` | |
| `mcp-builder` | Apache-2.0 | https://github.com/anthropics/skills | `ca45fc496a3436251f191354091d557da31c15b5` | referanslardaki örnek e-postalar nötrlenir |
| `slack-gif-creator` | Apache-2.0 | https://github.com/anthropics/skills | `ca45fc496a3436251f191354091d557da31c15b5` | |
| `theme-factory` | Apache-2.0 | https://github.com/anthropics/skills | `ca45fc496a3436251f191354091d557da31c15b5` | tanıtım dosyası `theme-showcase.pdf` politikayla pakete alınmaz |
| `webapp-testing` | Apache-2.0 | https://github.com/anthropics/skills | `ca45fc496a3436251f191354091d557da31c15b5` | örnek betikteki e-posta nötrlenir |
| `interview-prep-generator` | MIT | https://github.com/Paramchoudhary/ResumeSkills | belirsiz (.git yok) | kariyer (8'li grup) |
| `job-description-analyzer` | MIT | https://github.com/Paramchoudhary/ResumeSkills | belirsiz | |
| `portfolio-case-study-writer` | MIT | https://github.com/Paramchoudhary/ResumeSkills | belirsiz | |
| `resume-ats-optimizer` | MIT | https://github.com/Paramchoudhary/ResumeSkills | belirsiz | |
| `resume-bullet-writer` | MIT | https://github.com/Paramchoudhary/ResumeSkills | belirsiz | |
| `resume-formatter` | MIT | https://github.com/Paramchoudhary/ResumeSkills | belirsiz | |
| `resume-tailor` | MIT | https://github.com/Paramchoudhary/ResumeSkills | belirsiz | |
| `tech-resume-optimizer` | MIT | https://github.com/Paramchoudhary/ResumeSkills | belirsiz | |
| `elephant-goldfish-model` | Apache-2.0 | https://github.com/google/elephant-goldfish-model | `403d8881d62022490637d740657b33f01e321ea8` | |
| `security-audit-skill` | MIT | https://github.com/cloudflare/security-audit-skill | `c1c8a8c1471069fb0e188eeaff69b8e8db6564a8` | KAYNAK.md lisansı yanlışlıkla Apache-2.0 yazıyor; LICENSE dosyası MIT, SPDX MIT kabul edildi |
| `claude-seo` | MIT | https://github.com/AgriciDaniel/claude-seo | `6be93f45064ffbadced572b5d5c95f55fd263af0` | |
| `hallmark` | MIT | https://github.com/Nutlope/hallmark | `4f6a46c6dc325d40ab268c93e25c7b96676ebccd` | |
| `unslop` | CC-BY-4.0 | https://github.com/heydamir/unslop | `1d13095e4bef6ad6c74f1dd828d84c4ba309a4dc` | atıf gerekir (Attribution 4.0 International); LICENSE ve KAYNAK.md paket içindedir |

Toplam: 29 üçüncü taraf skill (android 4 + anthropic 12 + kariyer 8 + coding/web 5).
Bunlara 14 kendi MIT skill'i ve 3 opsiyonel CLI skill'i (antigravity-fleet, codex-fleet,
opencode-fleet) eklenir: paketlenen toplam **46 skill**.

## Kullanıcının kendi indireceği skill'ler (indirici kataloğu: 23)

Bu skill'ler açık lisanslı olmadığı ya da kısıtlı lisanslı olduğu için kurulum paketine girmez;
kullanıcı isterse `python tools/skill_indir.py --skill <ad> --hedef <skills klasörü>` ile kendi
bilgisayarına indirebilir (onay istenir, lisans uyarısı gösterilir).

| Grup | Skill'ler | Kaynak depo | Lisans durumu |
|---|---|---|---|
| Unity (9) | `build-live-game`, `implement-in-app-purchases`, `levelplay-unity-integration`, `optimize-audio`, `optimize-text-mesh-pro`, `optimize-web`, `ui-imgui`, `ui-ugui`, `ui-uitk` | https://github.com/Unity-Technologies/skills (`ba28c24f…`) | Unity-Companion: yalnız Unity projelerinde kullanım, yeniden dağıtılamaz |
| mattpocock (5) | `diagnosing-bugs`, `domain-modeling`, `improve-codebase-architecture`, `tdd`, `writing-for-agents` | https://github.com/mattpocock/skills | lisans belirtilmemiş |
| ponytail (6) | `ponytail`, `ponytail-audit`, `ponytail-debt`, `ponytail-gain`, `ponytail-help`, `ponytail-review` | https://github.com/dietrichgebert/ponytail (`96608e07…`) | lisans belirtilmemiş |
| i-have-adhd (1) | `i-have-adhd` | https://github.com/ayghri/i-have-adhd (`1ecea199…`) | lisans belirtilmemiş |
| andrej-karpathy-skills (1) | `andrej-karpathy-skills` | https://github.com/multica-ai/andrej-karpathy-skills (`2c606141…`) | Unspecified / Open Community |
| anthropic doc-coauthoring (1) | `doc-coauthoring` | https://github.com/anthropics/skills (`ca45fc49…`) | skill klasöründe LICENSE yok |

İndirici kataloğu dışında kalan **vendor/community grupları** (lisans belirsiz ya da inceleme
tamamlanmamış; pakete girmez, indirici kataloğunda da yoktur): `affaan-m-everything-claude-code`,
`android-skills` (community kopyaları), `coreyhaines31-marketingskills`, `mattpocock-skills`
(community), `obra-superpowers`, `obsidian-skills`, `petergyang-no-ai-slop`, `scenario-labs-skills`,
`shanraisshan-claude-code-best-practice`, `tt-a1i-archify`, `unity-skills` (community kopyaları),
`web-quality-skills`. Ayrıca `agent-reach`, `api-anything`, `reverse-engineer-anything`, `ruflo`
engelli (`blocked`) kayıtlardır; indirici bu adları ve karantina adlarını reddeder.

## Karantina ve engellenenler

- `quarantine/` ve `deprecated/` altındaki hiçbir skill paketlenmez (yol yasak kök kuralı).
- `review_status` değeri `approved`/`reviewed` olmayan kayıtlar (`blocked`, `review-required`,
  `pending`) dışarıda kalır.
- Lisansı belirlenemeyen (LICENSE dosyası yok ve SOURCES/KAYNAK lisansı okunamayan) skill'ler
  `lisans-yok`/`lisans-belirsiz` ile dışarıda kalır.
- Paketleme çıktısı ayrıca kişisel iz ve e-posta taramalarından geçer; kalan iz varsa çıktı hiç yayımlanmaz.

## Sayılar (0.6.3)

- **Paketlenen:** 29 üçüncü taraf + 14 kendi + 3 opsiyonel = **46 skill** (vault LOCK'ta 9 kısıtlı
  lisanslı unity skill'i ayrıca `katalog.json` içinde kaynak bağlantısıyla listelenir).
- **İndiricide:** **23 skill** (unity 9, mattpocock 5, ponytail 6, i-have-adhd 1,
  andrej-karpathy-skills 1, doc-coauthoring 1).
- **Dışarıda:** kalan **1048** LOCK kaydı (karantina, engelli, lisanssız/lisansı belirsiz
  vendor/community grupları ve kısıtlı lisanslı kayıtlar; unity 9 katalog kaydı hariç).
