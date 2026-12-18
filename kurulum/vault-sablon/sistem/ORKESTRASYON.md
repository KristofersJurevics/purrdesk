---
type: sistem
tags: [sistem, ajan]
status: canonical
sensitivity: E0
allow_external_ai: true
guncelleme: "{{TARIH}}"
---
# Orkestrasyon / Agent Orchestration (Şef + alt ajanlar · Chief + sub-agents)

> Vault: `{{VAULT}}` · Kullanıcı / User: `{{AD}}` · Dil / Language: `{{DIL}}`
> Yetenek dosyası / Capabilities file: `data/kurulum/capabilities.json` (yalnız yerel araç tespiti; sır veya anahtar içermez / local CLI detection only; contains no secrets or keys).
> Şef masası / Chief desk: kod klasöründeki `yonetim/CLAUDE.md` + vault `projeler/Yönetim/` panosu.

---

## TR — Genel Şef ve Çoklu Ajan Akışı

### 0. İlkeler
1. **Önce bağlam:** karmaşık ya da yeni işte körlemesine kod yazdırılmaz; önce paralel keşif (kod/mimari tarayıcı + belge/web araştırmacısı + uç nokta analisti), sonra yazıcılar.
2. **Uç noktalarda düşün:** boş girdi, Türkçe/boşluklu/uzun yol, yarıda kesilme, eşzamanlılık, izin hatası baştan hesaba katılır.
3. **Karar ve blokaj:** küçük/orta kararları şef verir ve `Yönetim - kararlar.md`'ye yazar; yön değiştirici kararı kullanıcıya sorar ama beklerken bağımsız işleri bitirir, en sona tek net soruyla gelir.
4. **Kaynak koruma:** en dar ve pahalı limit yalnız yargı ve zor kod için harcanır; okuma/tarama/özet varsa daha ucuz modele ya da araca gider.
5. **Şapka ayrımı:** yazan kendi işini onaylamaz; "bitti" beyanı kanıt değildir.

### 1. Algıla + Yapılandır (Detect + Configure) ve limit modu
- Sabit bir araç, model veya ücretli/ücretsiz API havuzu zorunlu değildir.
- Uygulama yerel `PATH` üzerindeki kurulu araçları (`claude`, `codex`, `agy`, `gemini`, `opencode`, `ollama`, `git`, `gh`) sır okumadan algılar ve `data/kurulum/capabilities.json` dosyasına yazar.
- **Limit modu** (varsa `VAULT/.runtime/limit.json`; yoksa "normal" say):

| Kullanım | Mod | Davranış |
|---|---|---|
| < %50 | bol | zor işte en güçlü model serbest; paralel yazıcı ≤4 |
| %50-80 | normal | yazma orta modelde, en güçlü model yalnız tasarımda; paralel yazıcı ≤3 |
| %80-95 | kıt | yalnız kod yazan/düzelten iş; denetim ve ilk taslak ucuz modelde |
| ≥ %95 | mühür | yeni ajan yok; devir, pano, kararlar kaydedilir, kullanıcıya bildirilir |

Bir alt ajan limit hatası dönerse mod bir basamak düşer, iş başka model/araca devredilir.

### 2. Soyut roller ve araç eşlemesi
İş akışı sabit model adları yerine **5 soyut rol** üzerinden yürür:
- `scout`: Hızlı salt-okunur keşif, kod tabanı/belge taraması ve bilgi toplama.
- `builder`: Ana kod yazımı, düzeltme ve birim/entegrasyon testi geliştirme.
- `architect`: Zor tasarım kararları, mimari planlama ve uç nokta analizi.
- `reviewer`: Saldırgan bağımsız denetçi (mümkünse `builder` rolünden farklı bir araç veya ayrı oturum).
- `bulk-e0`: Yalnız `E0–E1` duyarlılıktaki toplu metin, özetleme veya sınıflandırma işleri (tercihen yerel model).

| İş | İlk tercih | Yedek |
|---|---|---|
| Uzun okuma, tarama, araştırma (`scout`) | uzun bağlamlı/ucuz model ya da ikinci CLI (varsa) | ana araçta küçük model |
| Mimari, uç nokta tasarımı (`architect`) | ana araçtaki en güçlü model (+ varsa farklı aileden ikinci görüş) | orta model |
| Kod yazma, 1-5 dosya (`builder`) | orta model, ayrı worktree | ikinci CLI (varsa) |
| Saldırgan denetim (`reviewer`) | yazandan **farklı** model/araç | ayrı oturumda aynı araç |
| Toplu E0-E1 metin (`bulk-e0`) | yerel model (varsa) | küçük model |
| Test, birleştirme, temizlik | küçük model ya da denetçi ajan | — |

- **Tek araca zarif düşüş (Graceful Degradation):** Makinede yalnızca tek bir yapay zekâ CLI'ı kuruluysa tüm soyut roller otomatik olarak o araca düşer; `reviewer` rolü ayrı oturum yalıtımıyla yürütülür. Hiç yapay zekâ CLI'ı yoksa sistem çökmeden rehberli/elle kipte çalışır.
- İkinci CLI'lara iş vermenin tarifleri opsiyonel skill'lerdedir (`antigravity-fleet`, `codex-fleet`, `opencode-fleet`; yalnız araç kuruluysa bağlanır). Başsız çağrıda brief'e "Onay bekleme, plan dosyası yazma; doğrudan uygula ya da raporu yanıtın olarak ver" ve "`ozel/`, `.env` ve anahtar dosyalarını okuma" satırları eklenir.

### 3. Mühendislik Akışı (Pipeline)
1. **Keşif (`scout`):** Mevcut kod, testler, sınırlar ve uç noktalar salt-okunur incelenir.
2. **Tasarım (`architect`):** Küçük, doğrulanabilir paketlere bölünür; dosya sahipliği tablosu, ortak dosya çakışmaları ve kabul ölçütleri netleştirilir.
3. **İzole Worktree Yazımı (`builder`):** Her iş paketi kendi `git worktree` dalında (`paket/<ad>`, `feat/<ad>`) geliştirilir; ana dala (`main`/`master`) doğrudan yazılmaz.
4. **Saldırgan Bağımsız Denetim (`reviewer`, ≤3 tur):** Yazan ajan kendi işini onaylamaz; denetçi testleri koşturur, "bu kodu nasıl kırarım?" diye uç nokta, güvenlik, gizlilik ve test gevşetmesi arar (en fazla 3 düzeltme turu; çözülmezse kullanıcıya sorulur). Paralel dallar ortak veri biçimine dayanıyorsa karşı dalın gerçek verisiyle entegrasyon denetimi yapılır.
5. **Doğrulama ve Canlı Kayıt:** Tüm testler ve yayın/iz kapıları yeşil olmadan iş tamamlanmış sayılmaz; önemli her adımda `projeler/<Proje>/<Proje> - devir.md` güncellenir.

**Hazır hatlar:** (A) özellik: keşif → tasarım → parça başına bir yazıcı → denetim → birleştirme → birleşik dalda test → temizlik · (B) hata: paralel log/kod okuma + en küçük kırılma testi → kök neden düzeltmesi (worktree) → denetim · (C) araştırma/karar: iç (kod/vault) + dış (belge/web) tarama → şef sentezi → `planlar/` notu · (D) toplu E0-E1 metin: parçalara böl + gizlilik ve sır süzgeci → paralel iş → ≥%10 örneklem denetimi.

**Paralellik:** aynı depoya yazan her ajan ayrı worktree/dalda; dosya sahipliği talimatta açık ("şunlara DOKUNMA"); birleştirme sırası önceden belirlenir (en az bağımlı önce); çakışmayı yeni bir ajan çözer. Kartında "Şu an çalışan" satırı olan projeye yazan iş gönderilmez.

### 4. Gizlilik ve Duyarlılık Kapısı (E0–E4)
- `E0` (Açık) ve `E1` (Genel): Herhangi bir araç veya `bulk-e0` katmanı işleyebilir.
- `E2` (Proje/İç) ve `E3` (Kişisel Özet): Varsayılan `allow_external_ai: false`; açık kullanıcı izni olmadan harici/üçüncü taraf havuzlara gönderilmez. Kendi hesabınla kullandığın yapay zekâ CLI'ları iç ajandır, bu içeriği alabilir.
- `E4` (Özel — `ozel/`, `.depolar/`, sırlar, etiketsiz notlar): **Fail-closed kapalıdır.** Ajanlar okumaz, yazmaz, loglamaz ve dışa aktarmaz.

### 5. Otonomi ve Git Politikası (Güvenli Varsayılanlar)
- **Git varsayılanı:** **Yerel commit + kullanıcı onaylı push** (`local_commit_confirm_push`). Varsayılan olarak asla otomatik `git push` veya `force-push` yapılmaz.
- **Sır kapısı:** push'tan önce sır taraması yapılır (ör. trufflehog kuruluysa: `trufflehog git file://. --branch <dal> --since-commit <uzak dal SHA> --results=verified,unknown --fail`). Bulgu ya da tarama hatası push'u durdurur; tarayıcı yoksa push öncesi kullanıcıya sorulur.
- Ortak (başkalarıyla paylaşılan) depoda ana dal ezilmez; kendi dalına push edilir, birleştirme ortaklarla yapılır.
- Birleştirme (ve varsa push) sonrası o işin worktree klasörü ve geçici dosyaları silinir.
- **Otonomi kipleri:**
  - `supervised` (Denetimli): Her önemli adımda kullanıcı onayı.
  - `semi_autonomous` (Yarı-otonom — **varsayılan**): Plan onaylı, yerel worktree içinde uygulama ve test serbest, push/yıkıcı işlem onaylı.
  - `chief` (Şef Modu — yalnız açık kullanıcı seçimiyle): Kota eşiğine kadar (varsayılan %90) iş paketlerini otonom yürütür, eşikte canlı devir notunu mühürler. Kullanıcı açıkça seçtiyse yalnız kendi private `origin` deposuna ve yalnız sır kapısı temizse push edebilir.

### 6. Şef masası, pano ve bitiş raporu
- Şef proje kodunu düzenlemez: dosya yazma, commit, test, derleme alt ajandadır; şef yalnız vault notlarını okur, `git status`/`git log` ile durum görür, panoyu günceller, ajan gönderir.
- **Pano kendiliğinden güncellenir** (`projeler/Yönetim/Yönetim - devir.md`): ajan göndermeden önce `çalışıyor` satırı, dönünce `test bekliyor` / `bitti` / `hata`, bitince "Biten görevler"e taşıma. Pencere açılışında `çalışıyor` kalmış satır yarıda kalmış iştir.
- Alt ajandan en çok ~300 kelimelik rapor istenir; ayrıntıyı ajan projenin devir notuna yazar.
- **Kanıtlı yönetici özeti:** (1) ne yapıldı, (2) kapatılan uç noktalar ve riskler, (3) bağımsız test kanıtı + commit hash'i, (4) bakılacak ekran görüntüsü/dosya, (5) varsa tek kritik karar sorusu.

---

## EN — Generic Chief & Multi-Agent Workflow

### 0. Principles
Context first (parallel read-only discovery before writers) · think in edge cases · the chief makes small/medium decisions and logs them, asks the user only for direction-changing ones while finishing independent work · spend the scarcest quota only on judgment and hard code · the author never approves its own work.

### 1. Detect + Configure
- No fixed vendor, model name, or external API pool is required.
- The application detects locally installed CLIs on `PATH` (`claude`, `codex`, `agy`, `gemini`, `opencode`, `ollama`, `git`, `gh`) without reading any secrets or credentials, and writes `data/kurulum/capabilities.json`.
- **Quota mode** (from `VAULT/.runtime/limit.json` if present, otherwise "normal"): < 50% plenty (≤4 parallel writers) · 50-80% normal (≤3) · 80-95% scarce (only code-writing work) · ≥ 95% seal (no new agents; save handoff notes and tell the user).

### 2. Abstract roles
Orchestration maps work to **5 abstract roles** instead of hardcoded model names:
- `scout`: Fast read-only discovery, codebase/document scanning, and context gathering.
- `builder`: Primary implementation, fixes, and unit/integration tests.
- `architect`: Complex design decisions, architecture planning, and edge-case analysis.
- `reviewer`: Adversarial independent audit (preferably a different CLI/model family or an isolated session from `builder`).
- `bulk-e0`: Bulk text/classification tasks strictly limited to `E0–E1` non-sensitive data (preferring local models when available).
- **Graceful Degradation:** When only a single AI CLI is installed, all abstract roles fall back to that CLI (with session isolation for `reviewer`). When no AI CLI is installed, the system runs cleanly in manual/guided mode without crashing.

### 3. Engineering Pipeline
1. **Discovery (`scout`):** Read-only inspection of existing code, tests, boundaries, and edge cases.
2. **Design (`architect`):** Split work into small, verifiable units with explicit acceptance criteria and file-ownership boundaries.
3. **Isolated Worktree Implementation (`builder`):** Implement each package in its own `git worktree` branch; never edit `main`/`master` directly.
4. **Adversarial Independent Audit (`reviewer`, ≤3 rounds):** The author never self-approves; an independent reviewer runs the tests and tries to break the change (security, edge cases, privacy, test integrity); at most 3 fix rounds, then escalate to the user.
5. **Verification & Live Checkpointing:** Work is only complete when tests and leak/secret gates are green; update `projeler/<Project>/<Project> - devir.md` after each meaningful milestone.

### 4. Privacy & Sensitivity Gate (E0–E4)
- `E0` (Public) and `E1` (General): Safe for any configured tool or `bulk-e0`.
- `E2` (Internal/Project) and `E3` (Personal Summary): `allow_external_ai: false` by default; never sent to third-party external pools without explicit consent. AI CLIs used with your own account count as internal agents.
- `E4` (Private — `ozel/`, `.depolar/`, secrets, unlabeled notes): **Fail-closed blocked.** Agents never read, write, log, or export E4 material.

### 5. Autonomy & Git Policy (Safe Defaults)
- **Default Git Policy:** **Local commit + approval-gated push** (`local_commit_confirm_push`). Never run automatic `git push` or `force-push` by default.
- **Secret gate:** scan before any push (e.g. trufflehog if installed); a finding or scan error blocks the push; without a scanner, ask the user first. Shared repositories: never overwrite the shared main branch. Remove the job's worktree after merge.
- **Autonomy Modes:**
  - `supervised`: User approval before every major step.
  - `semi_autonomous` (**default**): Plan approved upfront; local worktree edits and tests autonomous; push and destructive actions require explicit approval.
  - `chief` (opt-in only): Autonomous execution up to the configured quota threshold (default 90%), sealing live handoff notes before stopping.

### 6. Chief desk and reporting
The chief never edits project code itself; it reads vault notes, dispatches agents, keeps the `projeler/Yönetim/` task board up to date without being asked, requests ≤300-word reports, and finishes with an evidence-based summary (what changed, edge cases closed, independent test evidence + commit hash, files to review, one open decision).

Bağlantılar: [[AJAN-TALIMATI]] · [[AGENTS]] · [[{{GIRIS}}]]
