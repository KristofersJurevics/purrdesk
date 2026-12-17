# Kaynaklar

> Bu liste, Purrdesk vault şablonunun mimarisi ve çoklu ajan (şef) düzeni tasarlanırken bakılan herkese açık kaynaklardır. Bağlantıların doğrulama durumu korunmuştur: "(doğrulanmadı)" işaretliler henüz elle doğrulanmadı.

Biçim: ad — bağlantı — sistemde ne için — Zorunlu/Opsiyonel.
"(doğrulanmadı)" yazanların bağlantısı doğrulanmadı; kurmadan önce resmi sayfadan kontrol edin.

## 1) Temel
- Claude Code — https://claude.com/claude-code — Şef ve alt ajanların çalıştığı ana ajan CLI'si. — Zorunlu
- Obsidian — https://obsidian.md — Ortak hafıza (vault) not defteri; düz Markdown klasörüdür, başka bir araç da okuyabilir. — Zorunlu
- Git — https://git-scm.com — Her projede yerel sürüm kontrolü, worktree yalıtımı. — Zorunlu
- GitHub CLI (gh) — https://cli.github.com — Özel repo açma, push, release indirme. — Opsiyonel
- Python 3 (+ venv) — https://www.python.org — Vault betikleri (durum özeti, indeks, denetim, doktor); yalnız standart kütüphane, global paket kurulmaz. — Zorunlu
- PowerShell 7 — https://github.com/PowerShell/PowerShell — Purrdesk kurulum ve yardımcı betikleri. — Zorunlu (Windows'ta)
- Node.js — https://nodejs.org — Claude Code ve bazı CLI'lerin çalışması için. — Zorunlu
- sqlite-vec (Python paketi) — https://github.com/asg017/sqlite-vec (doğrulanmadı) — Vault arama indeksi için vektör eklentisi. — Opsiyonel
- PyYAML (Python paketi) — https://pypi.org/project/PyYAML/ — Purrdesk betikleri gerektirmez; yalnız bazı dış skill araçları ister. — Opsiyonel

## 2) Yapay zekâ ajanları / CLI'ler
- Google Antigravity (agy CLI) — https://antigravity.google (doğrulanmadı) — Uzun okuma, tarama, ikinci görüş; şefin "okuma işi" ajanı (Gemini modelleri). — Opsiyonel (önerilir)
- OpenAI Codex CLI — https://github.com/openai/codex — Kod yazma, ikinci görüş (ayrı kota). — Opsiyonel
- OpenCode — https://opencode.ai (doğrulanmadı) — Paralel/yüksek hacimli alt ajan; açık modellerle (DeepSeek vb.) çalışır. — Opsiyonel
- Gemini CLI — https://github.com/google-gemini/gemini-cli — Antigravity yoksa Gemini ile okuma işi için alternatif. — Opsiyonel

## 3) Claude Code eklentileri ve MCP sunucuları
- oh-my-claudecode (OMC) — https://github.com/Yeachan-Heo/oh-my-claudecode (doğrulanmadı) — Çoklu ajan orkestrasyonu, plan/execute/review/verify iş akışı ve ralph/team/autopilot kipleri. — Opsiyonel (önerilir)
- claude-plugins-official (eklenti mağazası) — https://github.com/anthropics/claude-plugins-official — Claude Code'un resmi eklenti dizini. — Opsiyonel
- Vault MCP sunucusu — Purrdesk ile gelmez, isteğe bağlı (basic-memory, mcp-obsidian gibi hazır sunucular ya da kendi betiğiniz) — Ajanların vault'ta arama yapması için yerel MCP. — Opsiyonel
- Model Context Protocol referans sunucuları — https://github.com/modelcontextprotocol/servers — Yeni MCP sunucusu eklerken örnek ve katalog. — Opsiyonel
- Claude.ai bağlayıcıları (Gmail, Takvim, Drive, Figma, Netlify vb.) — https://claude.ai — Hesap üstünden açılır, sistemin çekirdeği değildir. — Opsiyonel

## 4) Skill kaynakları (repolar)
Dış skill doğrudan etkinleştirilmez: önce karantinaya alınır, `skill-security-review` ile incelenir, sonra bağlanır.
- anthropics/skills — https://github.com/anthropics/skills — Resmi skill'ler (frontend-design, claude-api, mcp-builder, brand-guidelines vb.). — Opsiyonel
- agentskills/agentskills — https://github.com/agentskills/agentskills — Skill biçimi (SKILL.md) şartnamesi ve örnekler. — Opsiyonel
- obra/superpowers — https://github.com/obra/superpowers — Planlama, TDD, hata ayıklama disiplin skill'leri. — Opsiyonel
- affaan-m/everything-claude-code — https://github.com/affaan-m/everything-claude-code — Geniş skill/ajan koleksiyonu (orkestrasyon, ekip ajanı). — Opsiyonel
- dietrichgebert/ponytail — https://github.com/dietrichgebert/ponytail — Kod denetimi ve borç skill ailesi. — Opsiyonel
- Graphify-Labs/graphify — https://github.com/Graphify-Labs/graphify — Bilgi grafı çıkarma skill'i. — Opsiyonel
- ruvnet/ruflo — https://github.com/ruvnet/ruflo — Ajan sürüsü/orkestrasyon çerçevesi (incelenmeden etkinleştirmeyin). — Opsiyonel
- HKUDS/CLI-Anything — https://github.com/HKUDS/CLI-Anything — Uygulamaları ajana CLI olarak açma. — Opsiyonel
- Panniantong/agent-reach — https://github.com/Panniantong/agent-reach — Ajana web/sosyal kaynak erişimi. — Opsiyonel
- morluto/rea — https://github.com/morluto/rea — Topluluk skill'i (içeriği vault'ta incelenmedi). — Opsiyonel
- goodnight000/api-anything — https://github.com/goodnight000/api-anything — API'yi ajan aracına çevirme. — Opsiyonel
- cheaper-inference/OmniRoute — https://github.com/cheaper-inference/OmniRoute — Model yönlendirme/ucuz çıkarım. — Opsiyonel
- android/skills — https://github.com/android/skills — Android (ANR, R8, Play Billing) resmi skill'leri. — Opsiyonel
- Unity-Technologies/skills — https://github.com/Unity-Technologies/skills — Unity oyun geliştirme skill'leri. — Opsiyonel (oyun yapıyorsanız)
- mattpocock/skills — https://github.com/mattpocock/skills (doğrulanmadı) — Kod mimarisi, TDD, hata teşhisi skill'leri. — Opsiyonel
- kepano/obsidian-skills — https://github.com/kepano/obsidian-skills (doğrulanmadı) — Obsidian notları için skill'ler. — Opsiyonel (önerilir)
- coreyhaines31/marketingskills — https://github.com/coreyhaines31/marketingskills (doğrulanmadı) — Pazarlama skill'leri. — Opsiyonel
- shanraisshan/claude-code-best-practice — https://github.com/shanraisshan/claude-code-best-practice (doğrulanmadı) — Claude Code en iyi uygulama rehberi. — Opsiyonel

## 5) Güvenlik / yardımcı araçlar
- trufflehog — https://github.com/trufflesecurity/trufflehog — GitHub'a push'tan önce sır taraması (taşınabilir exe, SHA256 doğrulanır); kurulu değilse şef otomatik push yapmaz. — Opsiyonel (önerilir)
- PMD — https://pmd.github.io — Statik kod analizi (kod denetim hattında). — Opsiyonel
- Obsidian Git / senkron aracı — https://github.com/Vinzent03/obsidian-git — Vault yedeği ve çok cihaz. — Opsiyonel
- Windows Görev Zamanlayıcı — Windows ile gelir — Haftalık yedek betiği çalıştırmak için . — Opsiyonel

## 6) Ücretsiz LLM sağlayıcıları / havuzlar
Yalnız herkese açık, sır içermeyen işlere verilir. Anahtarlar kimseyle paylaşılmaz, her kişi kendi hesabını açar.
- OpenRouter — https://openrouter.ai — Ücretsiz model katmanı, yedek sağlayıcı. — Opsiyonel
- Groq — https://console.groq.com — Hızlı kısa işler. — Opsiyonel
- NVIDIA NIM (build.nvidia.com) — https://build.nvidia.com — Ücretsiz API ile açık modeller. — Opsiyonel
- Mistral (La Plateforme) — https://console.mistral.ai — Ücretsiz katman. — Opsiyonel
- Google AI Studio (Gemini API) — https://aistudio.google.com — Ücretsiz Gemini anahtarı. — Opsiyonel
- Birleştirici ücretsiz-API havuzu — Purrdesk ile gelmez, isteğe bağlı (kendi betiğinizi yazın) — Sağlayıcıları tek komutla sırayla dener, kota kontrolü yapar. — Opsiyonel

## 7) Faydalı siteler / dokümanlar
- Claude Code dokümanları — https://code.claude.com/docs — Hook, skill, MCP, ayar şemaları. — Zorunlu (referans)
- Claude API dokümanları — https://docs.claude.com — Model kimlikleri, fiyat, sınırlar. — Opsiyonel
- Agent Skills şartnamesi — https://github.com/agentskills/agentskills — SKILL.md yazım kuralı. — Opsiyonel
- Model Context Protocol — https://modelcontextprotocol.io — MCP kavramları ve sunucu yazımı. — Opsiyonel
- Artificial Analysis — https://artificialanalysis.ai — Model kalite/fiyat tablosu (model haritası için, üç ayda bir). — Opsiyonel
- Obsidian yardım — https://help.obsidian.md — Vault ve bağlantı yazımı. — Opsiyonel
