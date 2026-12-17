# İlham kaynakları: vault ve şef/alt ajan yönetimi

> Bu liste, Purrdesk vault şablonunun mimarisi ve çoklu ajan (şef) düzeni tasarlanırken bakılan herkese açık makale, repo, doküman, blog, forum ve video bağlantılarını toplar. Araç kurulum bağlantıları [kaynaklar.md](kaynaklar.md) içindedir; burada yalnız tasarım, fikir ve öğrenme kaynakları var (kurulum aracı olup tasarıma ilham verenler kısa atıfla).
> Bağlantılar tek tek açılıp doğrulanmadı; olduğu gibi kaydedildi (doğrulama durumu korunmuştur). Açıklamalar bağlamdan çıkarıldı, bağlam bulunamayanlarda "bağlam: ..." yazıyor. 
> "Nerede görüldü" sütunu: **VGA** = vault mimari araştırması; **UPR** = araç ve hafıza sistemleri karşılaştırma araştırması; **KAT** = hafıza/ajan repo kataloğu; **YAA** = şef masası araç adayları; **MGF** = masaüstü ajan paneli araştırması; "ajan oturumu" = bir çalışma oturumunda okunan sayfa.

## 1. Kişisel bilgi yönetimi / ikinci beyin (PKM, Zettelkasten, Obsidian, LLM-wiki)

- [Karpathy, LLM Wiki (gist)](https://gist.github.com/karpathy/442a6bf555914893e9891c11519de94f) — Ham kaynak + LLM'in bakımını yaptığı wiki + index/log/lint deseni, vault yapısının ana fikri; ayrıca "Karpathy LLM wiki pattern" diye arandı. — VGA, UPR
- [Matuschak, Evergreen notes should be atomic](https://notes.andymatuschak.org/Evergreen_notes_should_be_atomic) — Notların tek fikirli ve küçük tutulması ilkesi. — VGA
- [Forte, The Weekly Review is an Operating System](https://fortelabs.com/blog/the-weekly-review-is-an-operating-system/) — Haftalık gözden geçirme rutini (vault'taki haftalık rapor/bakım fikri). — VGA
- [Obsidian Bases (yardım)](https://obsidian.md/help/bases) — Frontmatter özelliklerinden veritabanı görünümü; Dataview alternatifi olarak baktık. — UPR
- [Obsidian Headless (yardım)](https://help.obsidian.md/headless) — Arayüzsüz Obsidian kullanımı (ajanların vault'u okuması). — UPR
- [obsidian-headless](https://github.com/obsidianmd/obsidian-headless) — Yukarıdakinin deposu. — UPR
- [r/ObsidianMD: Bases eklentisi ne işe yarar](https://www.reddit.com/r/ObsidianMD/comments/1mi767z/what_exactly_is_the_bases_plugin/) — Bases kullanıcı deneyimi. — UPR
- [r/ObsidianMD: Smart Connections alternatifi](https://www.reddit.com/r/ObsidianMD/comments/1qt4tt2/any_good_smart_connections_plugin_alternative/) — Semantik bağlantı eklentisi alternatifleri. — UPR
- [r/ObsidianMD: Basic Memory, Obsidian'ı okuyup yazan yapay zekâ](https://www.reddit.com/r/ObsidianMD/comments/1l9rdnb/basic_memory_obsidian_ai_that_reads_writes_and/) — Basic Memory kullanıcı yorumları. — UPR
- [Basic Memory (site)](https://basicmemory.com) — Markdown tabanlı yerel bilgi grafı + MCP; vault + ajan hafızası için en yakın hazır ürün olarak incelendi. — UPR
- [Basic Memory belgeleri](https://docs.basicmemory.com) — Ürün belgeleri. — UPR
- [Basic Memory hızlı başlangıç](https://docs.basicmemory.com/start-here/quickstart-local) — Yerel kurulum akışı. — UPR
- [basic-memory (GitHub)](https://github.com/basicmachines-co/basic-memory) — Kaynak kodu; sürümler için ayrıca [releases](https://github.com/basicmachines-co/basic-memory/releases). — UPR
- [obsidian-local-rest-api](https://github.com/coddingtonbear/obsidian-local-rest-api) — Obsidian'a REST üzerinden erişim; ajan entegrasyonu seçeneği. — UPR
- [obsidian-omnisearch](https://github.com/scambier/obsidian-omnisearch) — Obsidian için tam metin arama. — UPR
- [obsidian-dataview](https://github.com/blacksmithgu/obsidian-dataview) — Notları sorgulama eklentisi (pano/tablo üretimi için). — UPR
- [obsidian-smart-connections](https://github.com/brianpetro/obsidian-smart-connections) — Gömme tabanlı ilgili not bulma; sürüm notları için ayrıca [releases](https://github.com/brianpetro/obsidian-smart-connections/releases). — UPR
- [obsidian-copilot](https://github.com/logancyang/obsidian-copilot) — Obsidian içi sohbet/QA eklentisi. — UPR
- [obsidian-graph](https://github.com/drewburchfield/obsidian-graph) — Vault'ta grafik tabanlı keşif. — UPR
- [obsidian-mcp-server](https://github.com/cyanheads/obsidian-mcp-server) — Obsidian'ı MCP sunucusu olarak açar. — UPR
- [obsidian-mcp-tools](https://github.com/jacksteamdev/obsidian-mcp-tools) — Aynı amaçlı başka bir MCP eklentisi. — UPR
- [mcp-obsidian](https://github.com/MarkusPfundstein/mcp-obsidian) — Obsidian için MCP sunucusu. — UPR
- [mcpvault](https://github.com/bitbonsai/mcpvault) — Vault'a MCP erişimi. — UPR
- [obsidian-mind](https://github.com/breferrari/obsidian-mind) — Obsidian'ı ajan hafızası olarak kuran şablon; bağlam: katalogda geçti. — KAT
- [qmd](https://github.com/tobi/qmd) — Markdown koleksiyonlarında yerel arama aracı; vault araması için baktık. — UPR
- [khoj](https://github.com/khoj-ai/khoj) — Notlar üzerinde kişisel yapay zekâ yardımcısı; [belgeleri](https://docs.khoj.dev) de okundu. — UPR, KAT
- [fabric](https://github.com/danielmiessler/fabric) — Yeniden kullanılabilir prompt kalıpları kütüphanesi; tartışma: [Fabric #1454](https://github.com/danielmiessler/Fabric/discussions/1454). — UPR
- [SilverBullet](https://github.com/silverbulletmd/silverbullet) — Markdown tabanlı programlanabilir not sistemi; [site](https://silverbullet.md). Alternatif araçlar taramasında. — UPR
- [Logseq](https://github.com/logseq/logseq) — Alternatif not uygulaması. — UPR
- [Anytype](https://github.com/anyproto/anytype-ts) — Alternatif not uygulaması. — UPR
- [SiYuan](https://github.com/siyuan-note/siyuan) — Alternatif not uygulaması. — UPR
- [Foam](https://github.com/foambubble/foam) — VS Code tabanlı not grafiği. — UPR
- [Dendron](https://github.com/dendronhq/dendron) — Hiyerarşik not sistemi. — UPR
- [zk](https://github.com/zk-org/zk) — Komut satırı Zettelkasten aracı. — UPR

## 2. Ajan hafızası ve bağlam mühendisliği

### 2a. Yazılar ve belgeler
- [Anthropic, Components of agent memory](https://anthropic.com/research/components-of-agent-memory) — Ajan hafızasının bileşenleri; devir/bağlam/karar dosyası ayrımına temel. — VGA
- [Anthropic, Effective context engineering for AI agents](https://www.anthropic.com/engineering/effective-context-engineering-for-ai-agents) — Kısa, öncelikli bağlam ve "oturum başı ≈1-2K token" kuralı. — VGA
- [Manus, Context Engineering for AI Agents](https://manus.im/blog/Context-Engineering-for-AI-Agents-Lessons-from-Building-Manus) — Üretimdeki ajanlardan bağlam dersleri (dosya sistemini hafıza olarak kullanma). — VGA
- [Chroma, Context Rot](https://www.trychroma.com/research/context-rot) — Uzun bağlamda performans düşüşü; büyük notları baştan sona okutmama kuralı. — VGA
- [Letta, Sleep-time compute](https://letta.com/blog/sleep-time-compute) — Boşta zamanda hafıza düzenleme (bakım turu fikri). — VGA
- [Letta, Memory blocks](https://letta.com/blog/memory-blocks) — Sabit hafıza blokları (bağlam/devir dosyalarına benzer yapı). — VGA
- [Park vd., Generative Agents (ar5iv)](https://ar5iv.labs.arxiv.org/html/2304.03442) — Gözlem, yansıtma ve hafıza akışı; yansıma/özet adımının dayanağı. — VGA
- [Claude Code belgeleri: How Claude remembers your project](https://code.claude.com/docs/en/memory) — CLAUDE.md ve otomatik hafıza davranışı. — VGA
- [Reddit r/AI_Agents: Context rot is why your agent falls apart halfway](https://www.reddit.com/r/AI_Agents/comments/1vmemo3/context_rot_is_why_your_agent_falls_apart_halfway/) — Bağlam çürümesi tartışması. — UPR
- [Reddit r/AI_Agents: 8 ajan hafıza sistemini 2176 soruyla denedim](https://www.reddit.com/r/AI_Agents/comments/1veeix3/i_ran_8_ai_agent_memory_systems_through_2176/) — Hafıza sistemleri karşılaştırması. — UPR
- [Reddit r/ClaudeCode: Claude Code'un hafızası fazla genelleştiriyor](https://www.reddit.com/r/ClaudeCode/comments/1wxqu67/claude_codes_memory_overgeneralizes_and_this_is/) — Otomatik hafızanın riskleri; hafızayı elle yönetme kararı. — UPR
- [Reddit r/ClaudeAI: Uzun soluklu ajan işleri için en iyi araç](https://www.reddit.com/r/ClaudeAI/comments/1q7mp8m/what_is_the_best_tool_for_longrunning_agentic/) — Uzun süren ajan işlerinde hafıza araçları. — UPR
- [Reddit r/ClaudeAI: Ajanım için hafıza sistemi kurarken öğrendiklerim](https://www.reddit.com/r/ClaudeAI/comments/1r1w1m6/what_i_learned_building_a_memory_system_for_my/) — Pratik hafıza tasarımı dersleri. — UPR
- [Reddit r/LocalLLaMA: Graphiti ile yerel LLM'lerde zamansal bilgi grafı](https://www.reddit.com/r/LocalLLaMA/comments/1hft9va/graphiti_temporal_knowledge_graph_with_local_llms/) — Zamansal grafik hafıza. — UPR
- [Hacker News: tartışma 41445445](https://news.ycombinator.com/item?id=41445445) — bağlam: UPR forum kaynaklarında (ajan/bağlam konulu). — UPR
- [Hacker News: tartışma 40243168](https://news.ycombinator.com/item?id=40243168) — bağlam: UPR forum kaynakları. — UPR
- [Hacker News: tartışma 47007379](https://news.ycombinator.com/item?id=47007379) — bağlam: UPR forum kaynakları. — UPR
- [Hacker News: tartışma 33843009](https://news.ycombinator.com/item?id=33843009) — bağlam: UPR forum kaynakları. — UPR
- [Hacker News: tartışma 47048731](https://news.ycombinator.com/item?id=47048731) — bağlam: UPR forum kaynakları. — UPR
- [Hacker News: tartışma 46487580](https://news.ycombinator.com/item?id=46487580) — bağlam: UPR forum kaynakları. — UPR
- [Hacker News: tartışma 36149505](https://news.ycombinator.com/item?id=36149505) — bağlam: UPR forum kaynakları. — UPR
- [Hacker News: tartışma 37895861](https://news.ycombinator.com/item?id=37895861) — bağlam: UPR forum kaynakları. — UPR
- [Hacker News: tartışma 37901902](https://news.ycombinator.com/item?id=37901902) — bağlam: UPR forum kaynakları. — UPR

### 2b. Hafıza çerçeveleri ve ürünleri
- [Letta (MemGPT)](https://github.com/letta-ai/letta) — Katmanlı ajan hafızası; [belgeleri](https://docs.letta.com). — UPR, KAT
- [Mem0](https://github.com/mem0ai/mem0) — Ajan hafıza katmanı; [belgeleri](https://docs.mem0.ai). — UPR, KAT
- [Graphiti (Zep)](https://github.com/getzep/graphiti) — Zamansal bilgi grafı; [Zep yardım](https://help.getzep.com). — UPR, KAT
- [Cognee](https://github.com/topoteretes/cognee) — Grafik tabanlı ajan hafızası; [belgeleri](https://docs.cognee.ai). — UPR
- [memary](https://github.com/kingjulio8238/memary) — Ajan hafıza katmanı örneği. — UPR
- [Hindsight](https://hindsight.vectorize.io) — Hafıza sistemi; [sürümler](https://github.com/vectorize-io/hindsight/releases). — UPR
- [supermemory](https://github.com/supermemoryai/supermemory) — Hafıza ürünü. — UPR
- [claude-mem](https://github.com/thedotmack/claude-mem) — Claude Code oturumlarını otomatik özetleyen hafıza eklentisi (otomatik hafıza yaklaşımının karşı örneği). — UPR
- [mcp-memory-service](https://github.com/doobidoo/mcp-memory-service) — MCP tabanlı hafıza servisi. — UPR
- [HippoRAG](https://github.com/OSU-NLP-Group/HippoRAG) — Hipokampüs esinli uzun dönem hafıza. — UPR
- [LightRAG](https://github.com/HKUDS/LightRAG) — Grafik destekli RAG; [tartışma #30](https://github.com/HKUDS/LightRAG/issues/30). — UPR
- [nano-graphrag](https://github.com/gusye1234/nano-graphrag) — Küçük GraphRAG gerçeklemesi. — UPR
- [Microsoft GraphRAG](https://github.com/microsoft/graphrag) — Grafik tabanlı RAG; bağlam: katalog ve UPR. — KAT, UPR
- [Graphify](https://github.com/Graphify-Labs/graphify) — Kod/vault'tan bilgi grafı çıkarma aracı (kurulum kaynaklar.md'de; grafik fikrine ilham). — KAT
- [beads](https://github.com/steveyegge/beads) — Ajanlar için görev/bellek izleyici (bağımlı görev panosu fikri). — UPR
- [Pydantic AI](https://github.com/pydantic/pydantic-ai) — Tür güvenli ajan çerçevesi; bağlam: katalog. — KAT
- [DSPy](https://github.com/stanfordnlp/dspy) — Prompt/program optimizasyonu; bağlam: katalog. — KAT

### 2c. Arama, gömme ve değerlendirme altyapısı
- [sqlite-vec](https://github.com/asg017/sqlite-vec) — SQLite içinde vektör arama; vault için "tek dosya, sunucusuz" arama seçeneği. Ek: [site](https://alexgarcia.xyz/sqlite-vec/), [metadata sürümü](https://alexgarcia.xyz/blog/2024/sqlite-vec-metadata-release/index.html), [kararlı sürüm](https://alexgarcia.xyz/blog/2024/sqlite-vec-stable-release/index.html), [PR'ler](https://github.com/asg017/sqlite-vec/pulls). — UPR, ajan oturumu
- [r/LocalLLaMA: sqlite-vec v0.1.0 duyurusu](https://www.reddit.com/r/LocalLLaMA/comments/1ehlazq/introducing_sqlitevec_v010_a_vector_search_sqlite/) — Topluluk tepkisi. — UPR
- [MySQL vektör fonksiyonları](https://dev.mysql.com/doc/refman/9.1/en/vector-functions.html) — MySQL Community'de vektör desteği var mı sorusu için okundu. — ajan oturumu
- [SQLite FTS5](https://sqlite.org/fts5.html) — Tam metin arama. — UPR
- [SQLite WAL](https://sqlite.org/wal.html) — Eşzamanlı yazma güvenliği. — UPR
- [SQLite busy_timeout](https://sqlite.org/pragma.html#pragma_busy_timeout) — Kilit bekleme ayarı. — UPR
- [LanceDB](https://github.com/lancedb/lancedb) — Gömülü vektör veritabanı; [hibrit arama](https://docs.lancedb.com/enterprise/v1-12-0/search/hybrid-search), [Qdrant karşılaştırması](https://www.lancedb.com/lp/vs-qdrant). — UPR, KAT
- [Qdrant](https://github.com/qdrant/qdrant) — Vektör veritabanı; [başlangıç dersi](https://qdrant.tech/course/beginners/module-0/building-simple-vector-search/), [hibrit sorgular](https://qdrant.tech/documentation/search/hybrid-queries/), [reranking + hibrit](https://qdrant.tech/documentation/tutorials-basics/reranking-hybrid-search/). — UPR, KAT
- [FastEmbed](https://github.com/qdrant/fastembed) — Hafif yerel gömme; [belgeler](https://qdrant.tech/documentation/fastembed/), [reranker](https://qdrant.tech/documentation/fastembed/fastembed-rerankers/). — UPR
- [DuckDB vektör benzerlik araması](https://duckdb.org/2024/05/03/vector-similarity-search-vss) — DuckDB VSS yazısı; ayrıca [tam metin arama](https://duckdb.org/docs/stable/core_extensions/full_text_search), [duckdb-vss](https://github.com/duckdb/duckdb-vss). — UPR
- [pgvector](https://github.com/pgvector/pgvector) — PostgreSQL vektör eklentisi; bağlam: katalog. — KAT
- [Chroma](https://github.com/chroma-core/chroma) — Vektör veritabanı; bağlam: katalog ve UPR. — KAT, UPR
- [usearch](https://github.com/unum-cloud/usearch) — Hafif ANN arama. — UPR
- [hnswlib](https://github.com/nmslib/hnswlib) — HNSW dizini. — UPR
- [FAISS](https://github.com/facebookresearch/faiss) — Vektör arama kütüphanesi. — UPR
- [bm25s](https://github.com/xhluca/bm25s) — Hızlı BM25 (anahtar sözcük araması); [kıyaslama](https://github.com/xhluca/bm25-benchmarks). — UPR
- [FlashRank](https://github.com/PrithivirajDamodaran/FlashRank) — Hafif yeniden sıralayıcı. — UPR
- [fts5-snowball](https://github.com/abiliojr/fts5-snowball) — FTS5 için kök bulma (Türkçe için aday). — UPR
- [zeyrek](https://github.com/obulat/zeyrek) — Türkçe morfoloji. — UPR
- [zemberek-nlp](https://github.com/ahmetaa/zemberek-nlp) — Türkçe NLP. — UPR
- [mteb_tr](https://github.com/selmanbaysan/mteb_tr) — Türkçe gömme kıyaslaması. — UPR
- [MTEB sıralaması](https://huggingface.co/spaces/mteb/leaderboard) — Gömme modeli seçimi. — UPR
- [Açık kaynak gömme modelleri rehberi (BentoML)](https://www.bentoml.com/blog/a-guide-to-open-source-embedding-models) — Model seçim rehberi. — UPR
- [BGE-M3 (Hugging Face)](https://huggingface.co/BAAI/bge-m3) — Çok dilli gömme modeli (Türkçe için). — KAT
- [multilingual-e5-small](https://huggingface.co/intfloat/multilingual-e5-small) — Küçük çok dilli gömme. — KAT
- [Reciprocal Rank Fusion (Cormack vd.)](https://cormack.uwaterloo.ca/cormacksigir09-rrf.pdf) — Hibrit arama birleştirme yöntemi (BM25 + vektör). — UPR
- [RetriEval](https://github.com/ashvardanian/RetriEval) — Geri getirme kıyaslama aracı. — UPR
- [reranker-simple-benchmark](https://github.com/instructkr/reranker-simple-benchmark) — Reranker kıyaslaması. — UPR
- [VectorDBBench](https://github.com/zilliztech/VectorDBBench) — Vektör DB kıyaslaması. — UPR
- [Firecrawl: en iyi vektör veritabanları](https://www.firecrawl.dev/blog/best-vector-databases) — Genel karşılaştırma. — UPR
- [r/Rag: Hangi vektör veritabanını seviyoruz](https://www.reddit.com/r/Rag/comments/1r3y4ys/which_vector_database_do_we_like_for/) — Topluluk görüşü. — UPR
- [Chonkie](https://github.com/feyninc/chonkie) — Parçalama (chunking) kütüphanesi; [PyPI](https://pypi.org/project/chonkie/). — UPR
- [LangChain MarkdownHeaderTextSplitter](https://reference.langchain.com/python/langchain-text-splitters/markdown/MarkdownHeaderTextSplitter) — Başlığa göre Markdown bölme. — UPR
- [python-frontmatter](https://github.com/eyeseast/python-frontmatter) — Frontmatter okuma. — UPR
- [ruamel.yaml](https://pypi.org/project/ruamel.yaml/) — YAML'ı yorumları bozmadan yazma. — UPR
- [markdown-it-py](https://github.com/executablebooks/markdown-it-py) — Markdown ayrıştırıcı. — UPR
- [tree-sitter-markdown](https://github.com/tree-sitter-grammars/tree-sitter-markdown) — Yapısal Markdown ayrıştırma. — UPR
- [watchdog](https://github.com/gorakhargosh/watchdog) — Dosya izleme; [notlar](https://blog.svenar.nl/posts/python_watch_files_with_watchdog/). — UPR
- [watchfiles](https://github.com/samuelcolvin/watchfiles) — Alternatif dosya izleyici; [belgeler](https://watchfiles.helpmanual.io/). — UPR
- [filelock](https://github.com/tox-dev/filelock) — Dosya kilidi (iki ajan aynı dosyaya yazmasın diye). — UPR
- [portalocker](https://github.com/wolph/portalocker/releases) — Çapraz platform dosya kilidi. — UPR
- [NetworkX Leiden](https://networkx.org/documentation/stable/reference/algorithms/generated/networkx.algorithms.community.leiden.leiden_communities.html) — Not kümeleme için topluluk bulma. — UPR
- [BERTopic](https://github.com/MaartenGr/BERTopic) — Konu modelleme. — UPR
- Makaleler (arXiv ve diğer): [BGE-M3](https://arxiv.org/abs/2402.03216), [Qwen3-Embedding](https://arxiv.org/abs/2506.05176), [TR-MTEB](https://aclanthology.org/2025.findings-emnlp.1173/), [Turkish OpenQA](https://arxiv.org/html/2401.03590v1), [Leiden](https://arxiv.org/abs/1810.08473), [LightRAG](https://arxiv.org/abs/2410.05779), [Zep/Graphiti](https://arxiv.org/abs/2501.13956), [Cognee](https://arxiv.org/abs/2505.24478), [MS GraphRAG](https://arxiv.org/abs/2404.16130), [LongMemEval](https://arxiv.org/abs/2410.10813), [LoCoMo](https://arxiv.org/abs/2402.17753), [MemBench](https://arxiv.org/abs/2506.21605), [A-MEM](https://arxiv.org/abs/2502.12110), [MemGPT](https://arxiv.org/abs/2310.08560), [Mem0](https://arxiv.org/abs/2504.19413), [Hindsight](https://arxiv.org/abs/2512.12818), [HNSW](https://arxiv.org/abs/1603.09320), [BEIR](https://arxiv.org/abs/2104.08663). Hafıza ve arama tasarımını dayandırmak için okundu. — UPR
- Bağlamı net olmayan arXiv kayıtları (UPR'de hafıza/arama makale listesinde): [2303.06729](https://arxiv.org/abs/2303.06729), [2203.05794](https://arxiv.org/abs/2203.05794), [2405.14831](https://arxiv.org/abs/2405.14831), [2502.14802](https://arxiv.org/abs/2502.14802), [2411.12924](https://arxiv.org/abs/2411.12924), [2405.15793](https://arxiv.org/abs/2405.15793), [2603.05344](https://arxiv.org/abs/2603.05344), [2603.06976](https://arxiv.org/html/2603.06976v1), [2604.01733](https://arxiv.org/html/2604.01733v1), [2606.00881](https://arxiv.org/html/2606.00881v1), [2609.01617](https://arxiv.org/abs/2609.01617). — UPR
- YouTube (bağlam: UPR video kaynakları; başlıklar kaydedilmemiş): [lm_ovXEhrKo](https://www.youtube.com/watch?v=lm_ovXEhrKo), [nWUQbK8KlOo](https://www.youtube.com/watch?v=nWUQbK8KlOo), [qD_5iCe1s1E](https://www.youtube.com/watch?v=qD_5iCe1s1E), [E0k9Ppq6yXY](https://www.youtube.com/watch?v=E0k9Ppq6yXY), [sgD-sw0RW78](https://www.youtube.com/watch?v=sgD-sw0RW78), [iXd0t60YmMw](https://www.youtube.com/watch?v=iXd0t60YmMw), [mGqpqPBEf-8](https://www.youtube.com/watch?v=mGqpqPBEf-8), [Vm-Df_kSbOM](https://www.youtube.com/watch?v=Vm-Df_kSbOM), [F1fXREO9CWE](https://www.youtube.com/watch?v=F1fXREO9CWE), [ys1AFKA8VYM](https://www.youtube.com/watch?v=ys1AFKA8VYM), [gSKTfG1GXYQ](https://www.youtube.com/watch?v=gSKTfG1GXYQ), [tmMCyeR2k8s](https://www.youtube.com/watch?v=tmMCyeR2k8s), [UVf-hLVbdrQ](https://www.youtube.com/watch?v=UVf-hLVbdrQ), [KghDstjwwNA](https://www.youtube.com/watch?v=KghDstjwwNA), [TlX_ft_PQIM](https://www.youtube.com/watch?v=TlX_ft_PQIM), [miwH4xgiOoo](https://www.youtube.com/watch?v=miwH4xgiOoo), [rpEU9DNbXA4](https://www.youtube.com/watch?v=rpEU9DNbXA4). — UPR

## 3. Çok ajanlı orkestrasyon / şef ve alt ajan yapısı

- [Paperclip](https://github.com/paperclipai/paperclip) — Ajan ekiplerini org şeması, bütçe ve zamanlanmış heartbeat ile yöneten sunucu + panel; şef panosu, bütçe ve limit modları için karşılaştırma (öneri: referans). — YAA, ajan oturumu
- [Agent Substrate](https://github.com/agent-substrate/substrate) — Ajanları gVisor/microVM içinde yalıtan çalışma ortamı; "aynı depoya iki ajan" yalıtımı için mimari fikir (kurulmadı, worktree yeterli bulundu). — YAA, ajan oturumu
- [OpenHands](https://github.com/OpenHands/OpenHands) — Çok ajanlı kontrol merkezi ("Agent Canvas"), ajan sunucusu ayrımı; eski adresiyle de görüldü: [All-Hands-AI/OpenHands](https://github.com/All-Hands-AI/OpenHands). — MGF, KAT
- [Agent Client Protocol](https://agentclientprotocol.com/overview/introduction) — Editör/ajan arası JSON-RPC; tek istemciyle Claude Code, Codex, Gemini CLI, OpenCode yönetimi için; ayrıca [ana sayfa](https://agentclientprotocol.com) ve [şartname deposu](https://github.com/agentclientprotocol/agent-client-protocol). — MGF, UPR
- [Zed: harici ajanlar](https://zed.dev/docs/ai/external-agents) — ACP'nin pratik kullanımı. — UPR
- [VS Code Copilot ajanlar genel bakış](https://code.visualstudio.com/docs/copilot/agents/overview) — Çok ajanlı IDE yaklaşımı. — UPR
- [Claude Agent SDK (Python)](https://github.com/anthropics/claude-agent-sdk-python) — Programatik ajan sürme. — UPR
- [claude-squad](https://github.com/smtg-ai/claude-squad) — Birden çok Claude oturumunu yönetme arayüzü. — UPR
- [vibe-kanban](https://github.com/BloopAI/vibe-kanban) — Ajanlar için kanban panosu. — UPR
- [ccmanager](https://github.com/kbwo/ccmanager) — Worktree başına ajan oturumu yönetimi. — UPR
- [emdash](https://github.com/generalaction/emdash) — Paralel ajan çalışma alanı. — UPR
- [cmux](https://github.com/manaflow-ai/cmux) — Ajanlar için terminal çoklayıcı. — UPR
- [crystal](https://github.com/stravu/crystal) — Çoklu Claude oturum yöneticisi. — UPR
- [Paradev](https://github.com/ParadevAI/Paradev) — Ajan yönetim aracı; masaüstü ajan paneli karşılaştırmasında görüldü. — UPR
- [Roo Code](https://github.com/RooCodeInc/Roo-Code) — Rol tabanlı kod ajanı; eski adresiyle de: [RooVetGit/Roo-Code](https://github.com/RooVetGit/Roo-Code). — UPR, KAT
- [Cline](https://github.com/cline/cline) — Kod ajanı; bağlam: katalog. — KAT
- [Temporal](https://github.com/temporalio/temporal) — Dayanıklı iş akışı motoru (yarıda kesilen iş devamı fikri); [belgeler](https://docs.temporal.io). — UPR
- [Prefect](https://github.com/PrefectHQ/prefect) — İş akışı zamanlama. — UPR
- [E2B](https://github.com/e2b-dev/E2B) — Ajanlar için yalıtılmış kum havuzu. — UPR
- [LangGraph](https://github.com/langchain-ai/langgraph) — Durum makinesi tabanlı ajan grafı. — KAT
- [Agno](https://github.com/agno-agi/agno) — Çok ajanlı çerçeve. — KAT
- [bernstein](https://github.com/sipyourdrink-ltd/bernstein) — Ajan orkestratörü; bağlam: katalog. — KAT
- [OmniRoute](https://github.com/diegosouzapw/OmniRoute) — Model/sağlayıcı yönlendirme (limit modu ve kota dağıtımı fikri); bağlam: katalog. — KAT
- [LiteLLM](https://github.com/BerriAI/litellm) — Çoklu sağlayıcı ağ geçidi. — KAT
- [headroom](https://github.com/headroomlabs-ai/headroom) — Bağlam sıkıştırma/kota; bağlam: katalog. — KAT
- [OpenSpace](https://github.com/HKUDS/OpenSpace) — Ajan beceri evrimi/paylaşımı; bağlam: katalog. — KAT
- [ccusage](https://github.com/ccusage/ccusage) — Yerel token ve maliyet takibi; kota şeridi tasarımı için ([asıl depo](https://github.com/ryoppippi/ccusage)). — MGF, UPR
- [codeburn](https://github.com/getagentseal/codeburn) — Ajan maliyet takibi. — KAT
- [tokscale](https://github.com/junhoyeo/tokscale) — Token kullanım izleme. — UPR
- [OpenLLMetry](https://github.com/traceloop/openllmetry) — LLM gözlemlenebilirliği. — UPR
- [Langfuse](https://github.com/langfuse/langfuse) — LLM izleme. — KAT
- [Phoenix (Arize)](https://github.com/Arize-ai/phoenix) — LLM gözlem/değerlendirme. — KAT
- [promptfoo](https://github.com/promptfoo/promptfoo) — Prompt/ajan testi; bağımsız denetçi ajan fikrine yakın. — KAT
- [Free LLM API Resources](https://github.com/cheahjs/free-llm-api-resources) — Ücretsiz API havuzu için kaynak listesi. — KAT
- [Artificial Analysis: modeller](https://artificialanalysis.ai/models) — Model zekâ/fiyat/hız karşılaştırması; hangi iş hangi modele gitsin kararı için. — YAA, ajan oturumu
- [fastsh](https://github.com/QwinkleTee/fastsh) — Windows'ta hızlı komut çalıştırıcı + MCP; ajanların takılmadan komut koşması için (kurulum aracı, kısa atıf). — YAA, ajan oturumu
- [Model Context Protocol (ana site)](https://modelcontextprotocol.io/) — Ajan-araç protokolü. — UPR
- [MCP Streamable HTTP şartnamesi](https://modelcontextprotocol.io/specification/2026-07-28/basic/transports/streamable-http) — Ajanlar arası MCP taşıması. — UPR
- [MCP Python SDK](https://github.com/modelcontextprotocol/python-sdk) — MCP sunucusu yazma; ayrıca [servers](https://github.com/modelcontextprotocol/servers). — UPR, KAT
- [FastMCP](https://github.com/PrefectHQ/fastmcp) — Hızlı MCP sunucusu; [HTTP taşıma notları](https://gofastmcp.com/docs/python-sdk/fastmcp-client-transports-http), [güncellemeler](https://gofastmcp.com/updates). — UPR

## 4. Claude Code (CLAUDE.md, skill, hook, subagent, worktree)

- [Hooks başvurusu](https://code.claude.com/docs/en/hooks) — PermissionRequest/PreToolUse hook davranışı; okundu (ajan izinlerini programatik yönetmek için). — ajan oturumu
- [Hooks başvurusu (.md sürümü)](https://code.claude.com/docs/en/hooks.md) — Stdin JSON alanları ve Stop/Notification hook'ları; okundu. — ajan oturumu
- [Skills belgesi](https://code.claude.com/docs/en/skills.md) — Skill dosyası biçimi, canlı değişiklik algılama; okundu. — ajan oturumu
- [Belge haritası](https://code.claude.com/docs/en/claude_code_docs_map.md) — Skill ve hook sayfalarını bulmak için. — ajan oturumu
- [Hooks rehberi](https://code.claude.com/docs/en/hooks-guide) — Hook örnekleri; bağlam: araştırma filosunda. — araştırma filosu
- [Eski belge adresi: hooks](https://docs.claude.com/en/docs/claude-code/hooks) — Aynı konunun eski adresi. — araştırma filosu
- [Claude Code belgeleri: Memory](https://code.claude.com/docs/en/memory) — CLAUDE.md hiyerarşisi ve hafıza (bölüm 2a'da da var). — VGA
- [sync-agents-settings](https://github.com/Leoyang183/sync-agents-settings) — Ajan ayarlarını araçlar arasında eşitleme; yalnız mimari desen referansı (tek kaynak talimat dosyası fikri). — UPR
- [everything-claude-code](https://github.com/affaan-m/everything-claude-code) — Hazır ajan/skill/hook koleksiyonu; yapı ilhamı (kurulum kaynaklar.md'de). — KAT
- [Claude Code: yasal ve uyumluluk](https://code.claude.com/docs/en/legal-and-compliance) — bağlam: ajan otomasyonu kullanım koşulları. — araştırma filosu
- [Anthropic tüketici şartları](https://www.anthropic.com/legal/consumer-terms) — Kullanım koşulları. — araştırma filosu
- [Anthropic Kabul Edilebilir Kullanım Politikası](https://www.anthropic.com/legal/aup) — Kullanım politikası. — araştırma filosu

## 5. Diğer ajanlar (Antigravity/Gemini, Codex, OpenCode)

- [OpenCode belgeleri](https://opencode.ai/docs/) — Üçüncü sağlayıcı ajan; ayrıca [sunucu/API](https://opencode.ai/docs/server/), [sağlayıcılar](https://opencode.ai/docs/providers/), [ajanlar](https://opencode.ai/docs/agents/) (rol, izin, alt ajan). — MGF
- [OpenCode deposu](https://github.com/anomalyco/opencode) — Kaynak. — MGF
- [OpenAI Codex CLI](https://github.com/openai/codex) — Codex'i alt ajan olarak çalıştırma (kurulum kaynaklar.md'de; ACP/hook ilhamı). — MGF
- [Gemini modelleri](https://ai.google.dev/gemini-api/docs/models) — Güncel Gemini model kimlikleri; okundu (Antigravity/ücretsiz havuz seçimi). — ajan oturumu
- [Gemini kullanımdan kaldırmalar](https://ai.google.dev/gemini-api/docs/deprecations) — Model kapanış tarihleri. — ajan oturumu
- [AI Studio modeller](https://aistudio.google.com/docs/models) — Aynı bilgi, AI Studio tarafı. — ajan oturumu
- [AI Studio kullanımdan kaldırmalar](https://aistudio.google.com/docs/deprecations) — Aynı. — ajan oturumu
- WebSearch (URL değil, sorgu): "Codex CLI app-server approval request execCommandApproval JSON-RPC hooks" ve "Google Antigravity CLI hooks tool permission approve deny programmatic" — Diğer ajanlarda izin/hook köprüsü araştırması. — ajan oturumu

## 6. Skill kütüphaneleri

- [Agent Skills açık standardı](https://agentskills.io/home) — SKILL.md biçiminin belgeleri; [şartname deposu](https://github.com/agentskills/agentskills). — UPR, VGA
- [anthropics/skills](https://github.com/anthropics/skills) — Resmi örnek skill'ler. — UPR
- [Anthropic, Equipping agents for the real world with Agent Skills](https://www.anthropic.com/engineering/equipping-agents-for-the-real-world-with-agent-skills) — Skill'lerin aşamalı yüklenmesi ilkesi. — VGA
- [vercel-labs/skills](https://github.com/vercel-labs/skills) — Skill'leri araçlar arası kurma/paylaşma deseni. — UPR
- [superpowers](https://github.com/obra/superpowers) — Geliştirme iş akışı skill seti (plan, test, denetim); bağımsız denetçi/worktree yaklaşımına ilham (kurulum kaynaklar.md'de). — KAT
- [ponytail](https://github.com/DietrichGebert/ponytail) — Skill/ajan kalıbı; bağlam: katalog. — KAT
- [last30days-skill](https://github.com/mvanhorn/last30days-skill) — Güncel araştırma skill'i; bağlam: katalog. — KAT
- [humanizer](https://github.com/blader/humanizer) — Yazı üslubu skill'i; bağlam: katalog. — KAT

## 7. Güvenlik ve sır yönetimi

- [trufflehog](https://github.com/trufflesecurity/trufflehog) — Sızmış kimlik bilgisi tarama; push öncesi "sır kapısı" için. — YAA
- [gitleaks](https://github.com/gitleaks/gitleaks) — Git geçmişinde sır tarama; [site](https://gitleaks.org/). — UPR
- [detect-secrets](https://github.com/Yelp/detect-secrets) — Commit öncesi sır tarama. — UPR
- [Microsoft Presidio](https://github.com/microsoft/presidio) — Kişisel veri maskeleme (gizlilik sınıflandırması fikri); bağlam: katalog. — KAT
- [NeMo Guardrails](https://github.com/NVIDIA/NeMo-Guardrails) — Ajan çıktı/giriş korumaları; bağlam: katalog. — KAT
- [Guardrails AI](https://github.com/guardrails-ai/guardrails) — Çıktı doğrulama; bağlam: katalog. — KAT
- [pre-commit](https://github.com/pre-commit/pre-commit) — Commit öncesi kanca çerçevesi. — UPR
- WebSearch (sorgu): "age encryption sops git encrypted secrets personal notes repo vs git-crypt" ve "Cryptomator vs VeraCrypt vs age for encrypting a folder of personal documents synced to cloud" — Özel klasörün şifrelenmesi araştırması. — ajan oturumu
- WebSearch (sorgu): "restic rclone encrypted backup 3-2-1 Backblaze B2 pricing per TB 2026" — Yedekleme stratejisi. — ajan oturumu

## 8. Karar kaydı (ADR) ve dokümantasyon

- [Fowler, Architecture Decision Record](https://www.martinfowler.com/bliki/ArchitectureDecisionRecord.html) — Karar dosyasının mini-ADR biçimi (Durum/Bağlam/Karar). — VGA
- [Copier](https://github.com/copier-org/copier) — Proje şablonu ve güncellenebilir iskelet (yeni proje başlatma standardı için); [belgeler](https://copier.readthedocs.io/en/v5.1.0/), [tartışmalar](https://github.com/orgs/copier-org/discussions). — UPR
- [cruft](https://github.com/cruft/cruft/releases) — Şablon eşitleme alternatifi; [sorunlar](https://github.com/cruft/cruft/issues). — UPR
- [cookiecutter](https://github.com/cookiecutter/cookiecutter) — Şablon üreticisi. — UPR
- [chezmoi](https://github.com/twpayne/chezmoi) — Ayar dosyalarını yönetme ([site](https://www.chezmoi.io/)). — UPR
- [dotter](https://github.com/SuperCuber/dotter) — Alternatif ayar yöneticisi. — UPR

## 9. Diğer

- [Portable Markdown / pmd-rs](https://portablemarkdown.com/) — Tek dosyada içerik + düzen taşıyan biçim; paylaşılabilir not biçimi için baktık ([pmd-rs](https://github.com/portable-markdown/pmd-rs)). — YAA, ajan oturumu
- [uv belgeleri](https://docs.astral.sh/uv/) — Python ortamı yönetimi ("global paket kurma yok" kuralının dayanağı). — UPR
- [Dev Containers](https://containers.dev) — Yalıtılmış geliştirme ortamı. — UPR
- [Tauri sidecar](https://v2.tauri.app/develop/sidecar/) — Masaüstü uygulamada Python yan süreci çalıştırma deseni. — UPR
