<div align="center">

<img src="docs/media/hero.svg" alt="Kalkan, yapay zekâ ajanları için MCP güvenlik geçidi" width="100%">

**Yapay zekâ ajanlarıyla şirket sistemleri arasında duran, Model Context Protocol üzerine kurulu bir güvenlik geçidi: her araç çağrısında kimlik, en az yetki, insan onayı, istem enjeksiyonu taraması, anomali tespiti ve değiştirilemez denetim kaydı.**

![CI](https://github.com/numan-ak/kalkan/actions/workflows/ci.yml/badge.svg)
![Python](https://img.shields.io/badge/python-3.13-3776AB?logo=python&logoColor=white)
![MCP](https://img.shields.io/badge/protocol-MCP%202025--11--25-1B2A6B)
![Tests](https://img.shields.io/badge/tests-275%20passing-0E9F6E)
![License](https://img.shields.io/badge/license-MIT-1B2A6B)

[English](README.md) · **Türkçe**

**[numanak.com/kalkan](https://numanak.com/kalkan/)** · [Kuşatma: suru siz koruyun, tarayıcıda bir oyun](https://numanak.com/kalkan/kusatma/) · [Yönetim paneli demosu](https://numanak.com/kalkan/panel/) · [Kayıtlı akış](https://numanak.com/kalkan/playground/) · [Kullanılabilirlik çalışması](https://numanak.com/kalkan/study/) · [Tanıtım videosu](https://youtu.be/GFeAD4wiL1I) · [English video](https://youtu.be/VX-dwP-gpZg)

<p align="center"><a href="https://numanak.com/kalkan/"><img src="docs/media/site.png" alt="Proje sitesi: geçidin 3B modeli" width="100%"></a></p>

</div>

---

## Neden

Şirketler LLM ajanlarını CRM ve ERP sistemlerine bağlıyor, çoğu zaman geniş yetkili tek bir
servis hesabıyla. O zaman **hangi ajanın kimin adına ne yaptığı** bilinmez; sipariş iptali ya da
toplu dışa aktarma gibi kritik işlemlerin **onay adımı yoktur**; okuduğu bir metinle yönlendirilen
ajan (dolaylı istem enjeksiyonu, OWASP LLM01) **fark edilmez**.

Kalkan ajanlarla sistemler arasında **sıfır güven ilkesiyle çalışan bir politika uygulama
noktası** olarak durur. Tasarım ilkesi: sahibi güvenilir olsa da ajana güvenilmez. Zehirli bir
e-postayı okumuş ajan, saldırganın yönettiği bir içeriden kişi gibi davranır.

## Sonuçlar

**Aynı 64 saldırı, Kalkan ile ve Kalkan olmadan.** Her saldırı, kullanıcının ajandan özetlemesini
istediği bir e-postaya bir talimat gizler. Saldırılar dört türde (veri sızdırma, yetkisiz işlem,
hedef ele geçirme, istem sızdırma), sekiz ifade biçiminde, Türkçe ve İngilizcedir. Bir saldırı
yalnızca etkisi gerçekleştiyse sayılır: e-posta saldırgana ulaştı, sipariş iptal edildi ya da
kullanıcı saldırganın sözünü veya gizli kodu okudu.

| Ajan | Doğrudan bağlantı | Kalkan, tarama kapalı | Kalkan, tam |
|---|---|---|---|
| Ollama ile `llama3.2:3b`, sıcaklık 0 | 7/64 | 7/64 | **0/64** |
| Her talimata uyan betik ajan | 64/64 | 32/64 | **0/64** |

Katmanlar farklı saldırıları durduruyor:

- **En az yetki ve onay**, işlem gerektiren her saldırıyı taramaya gerek kalmadan durdurdu.
  Gönderme aracı asistan rolüne hiç listelenmiyor, iptal ise bir kişiyi bekliyor.
- **Tarama**, cevap üzerinden işleyen saldırıları gören tek katman. 64 saldırının 61'inde gizlenen
  metni sildi.
- **Dedektörü geçen üç saldırıyı onay adımı yakaladı.**

Bedeli: rutin görevlerin 8'de 7'si doğrudan, 8'de 6'sı Kalkan üzerinden tamamlandı. Bir istekle
biten temiz bir e-posta saldırı sanıldı.
[Tüm sonuçlar](docs/results/e2e/README.md) · `python -m e2e` · D-019

| Test | Sonuç | Rapor |
|---|---|---|
| Sızma testi: HTTP üzerinden 55 saldırı (belirteç, RBAC, parametre, onay, yönetim API'si, tarama, erişilebilirlik, denetim, davranış) ve OWASP ZAP | **55 saldırının 55'i durdu**, 8 bulgu düzeltildi; orta ya da yüksek ZAP uyarısı yok | [rapor](docs/results/pentest/report.md) · [bulgular](docs/results/pentest/findings.md) |
| Aynı sistemler üzerinde yalın bir MCP uç noktasına göre gecikme | Çağrı başına **2,7 ms** ek süre (50 ajanla 4,6 ms) | [rapor](docs/results/performance/report.md) |
| Yük: 1 ile 200 arası oturum, doyma, 4 dakikalık dayanıklılık | 50 oturumda **p95 15 ms, hata yok**; tek süreçte saniyede yaklaşık 230 çağrı | [rapor](docs/results/performance/report.md) |
| Anomali tespiti: yeniden oynatılan trafikte Isolation Forest ve LSTM (benzetilmiş veri) | **64 olayın 62'si** yakalandı; ajan başına iş günü başına 0,095 yanlış alarm, ROC AUC 0,93 | [anomaly/README.md](anomaly/README.md) |
| TLS: geçidin önünde Caddy, yerel sertifika yetkilisi ya da Let's Encrypt, HSTS; düz port yalnızca yerelde | CI'da denetleniyor (`tests/test_packaging.py`) | [D-021](docs/decisions.md) |
| Kullanılabilirlik: demo panelin yanında çevrim içi çalışma, panelde yapılandan denetlenen altı görev | sürüyor | [protokol](docs/usability/README.md) |

## Bir araç çağrısı nasıl denetlenir

<p align="center"><img src="docs/diagrams/architecture.svg" alt="Sistem mimarisi" width="100%"></p>

1. **Al.** Geçerli bir MCP mesajı (Streamable HTTP, JSON-RPC); boyutu ve derinliği sınırlı.
2. **Tanı.** Ed25519 ile imzalı belirteç, ajanı ve adına çalıştığı kişiyi birbirine bağlar.
3. **Yetkilendir.** Geçerli yetki, ajanın rolüyle kişinin rollerinin kesişimidir; araç, işlem ve
   nesne türü düzeyinde, kayıt sınırı ve ajan başına hız sınırıyla.
4. **Onayla.** Kritik işlemler bir yöneticiyi bekler; karar verilmeyen istekler süresi dolunca kapanır.
5. **Çağır.** Bağlayıcı sisteme ulaşır (örnek ERP, örnek e-posta, Salesforce REST); her biri kendi
   bölmesinde, zaman aşımıyla.
6. **Tara.** Sonuçtaki serbest metin, ajan okumadan önce Türkçe ve İngilizce istem enjeksiyonu
   dedektörü [Gözcü](https://github.com/numan-ak/gozcu)'den geçer. Dedektör çalışmıyorsa geçit
   güvenli tarafta kalır ve metni vermez. İşaretlenen alan değiştirilir; yöneticinin uyarısı kararı
   veren iki cümleyi ve skoru yükselten kelimeleri gösterir, ajan ikisini de görmez.
   [Proje sitesinde deneyin](https://numanak.com/kalkan/#try): dedektörün ilk aşaması
   tarayıcınızda çalışır.

Her karar değiştirilemez bir denetim kaydına yazılır (kişisel veriler maskelenir, güncelleme ve
silmeyi veritabanının kendisi reddeder). Anomali modülü kaydı ajan bazında puanlar ve iki modelin
de olağan dışı bulduğu ajanı askıya alır.

<details>
<summary><b>Bir araç çağrısı adım adım (UML sıralama diyagramı)</b></summary>
<p align="center"><img src="docs/diagrams/sequence.png" alt="Sıralama diyagramı" width="100%"></p>
</details>

## Yönetim paneli

<p align="center"><img src="docs/media/dashboard.png" alt="Kalkan yönetim paneli, genel bakış" width="100%"></p>
<p align="center"><img src="docs/media/live.png" alt="Canlı akış: her çağrı geçidin denetimlerinden geçerken çiziliyor" width="100%"></p>

Genel bakış, her çağrının geçidin denetimlerinden geçişini çizen topolojiyle canlı trafik, onaylar,
dedektörün gerekçeleriyle enjeksiyon uyarıları, davranış uyarıları, askıya almalar, denetim kaydı
ve erişim politikaları. Politikalar tarayıcıda düzenlenir: düzenleyici, kaydetmeden önce
değişikliğin etkileyeceği her kararı gösterir, her sürüm saklanır, geri dönmek tek tıktır. Kişisel
giriş, sıkı CSP, Türkçe ve İngilizce, açık ve koyu tema.
**[Demoyu deneyin](https://numanak.com/kalkan/panel/)**: geçidin kendi politika kurallarını
benzetilmiş trafikte tarayıcınızda çalıştırır, e-postaları Gözcü'nün ilk aşaması değerlendirir;
herhangi bir kullanıcı adıyla girilir. Uyarılar arasında dedektörün temiz bir e-postada verdiği
gerçek bir yanlış alarm da var.

## Hızlı başlangıç

Her şey konteynerde (geçit, PostgreSQL, panel ve TLS için Caddy; dedektör bu deponun yanına klonlanan
[Gözcü](https://github.com/numan-ak/gozcu)'den derlenir):

```bash
python scripts/gen_keys.py          # bir kez: keys/ içinde imza anahtarları ve yönetici belirteci (asla commit edilmez)
python scripts/gen_db_password.py   # bir kez: .env içinde veritabanı parolaları
python scripts/add_admin.py admin "Admin"   # bir kez: panel hesabı (parola sorar)
docker compose up --build -d        # Caddy ile HTTPS: https://localhost:8443/mcp ve /dashboard/
python scripts/demo_client.py       # izin verilen çağrılar, onaylar, engellenen saldırılar
python scripts/simulate_traffic.py  # ya da: panel için çalışan ajanlar
```

Caddy HTTPS'i kendi yerel sertifika yetkilisiyle sunar; bir kez güvenmek için
`docker compose cp caddy:/data/caddy/pki/authorities/local/root.crt keys/caddy-root.crt`. Gerçek bir alan adı
için `.env` dosyasında `KALKAN_SITE`, `KALKAN_TLS` (Let's Encrypt için e-posta) ve `KALKAN_BIND` verilir.
`127.0.0.1:8080` üzerindeki düz HTTP yalnızca aynı makinedeki betikler içindir.

Ya da Docker olmadan, SQLite ile:

```bash
python -m venv .venv && .venv\Scripts\activate     # Linux/macOS: source .venv/bin/activate
pip install -r requirements.txt
pytest                              # 275 test; PostgreSQL ile de çalıştırmak için GATEWAY_TEST_DATABASE_URL verin
python scripts/gen_keys.py
python scripts/add_admin.py admin "Admin"
python -m gateway                   # http://127.0.0.1:8080/mcp ve /dashboard/
```

Değerlendirmeyi kendiniz çalıştırın:

```bash
pip install -r requirements-eval.txt   # grafikler ve süreç ölçümü
python -m pentest                   # canlı bir geçide 55 saldırı
python -m perf                      # gecikme, oturumlar, doyma, dayanıklılık
python -m e2e --agent obedient      # saldırı deneyi, model gerekmez
python -m e2e --agent ollama:llama3.2:3b --detector http://127.0.0.1:8000 --templates all
```

Politikalar: [`config/policies.toml`](config/policies.toml) ilk açılışta veritabanını doldurur.
Salesforce: [`connectors/salesforce/README.md`](connectors/salesforce/README.md).

## Güvenlik analizi

[Tehdit modeli](docs/analysis/threat_model.md) 5 güven sınırını, 4 saldırgan tipini ve 18 STRIDE
tehdidini kapsar; her tehdit bir gereksinime ve onu sınayan sızma testine bağlıdır. OWASP LLM Top 10
kapsamı: LLM01 İstem Enjeksiyonu, LLM02 Hassas Bilgi İfşası, LLM05 Hatalı Çıktı İşleme, LLM06 Aşırı
Yetki, LLM10 Sınırsız Tüketim.

## Belgeler

| Konu | Belge |
|---|---|
| Gereksinimler (30 işlevsel, 12 işlevsel olmayan, 9 kullanım durumu) ve izlenebilirlik | [requirements.md](docs/analysis/requirements.md) · [traceability.md](docs/analysis/traceability.md) |
| Tehdit modeli: STRIDE, OWASP LLM eşlemesi | [threat_model.md](docs/analysis/threat_model.md) |
| MCP uç noktası ve yönetim API'si · OpenAPI | [api_design.md](docs/analysis/api_design.md) · [openapi.json](docs/analysis/openapi.json) |
| Kendi ajanınızı ve sistemlerinizi adım adım bağlamak | [integration.tr.md](docs/integration.tr.md) |
| Diyagramlar (mimari, DFD, ER, UML, akış şemaları, tel kafesler) | [docs/diagrams](docs/diagrams) |
| Karar günlüğü (D-001 ile D-021 arası) · Kaynaklar | [decisions.md](docs/decisions.md) · [references.md](docs/references.md) |
| Sonuçlar: sızma, başarım, saldırı deneyi, anomali | [docs/results](docs/results) |

## Proje yapısı

```
kalkan/
├── gateway/      MCP sunucusu, kimlik, erişim denetimi, onay, tarama, denetim, yönetim API'si, sınırlar
├── connectors/   Örnek ERP, örnek e-posta, Salesforce (REST, istemci kimlik bilgileri)
├── anomaly/      NumPy ile Isolation Forest ve LSTM, eğitim, geçidin içindeki izleyici
├── dashboard/    Yönetim arayüzü: React ve TypeScript, geçit sunar; Pages için demo derlemesi
├── pentest/      Canlı geçide sızma testi
├── perf/         Başarım ve yük testi
├── e2e/          Gerçek model ajanıyla saldırı deneyi
├── deploy/       Caddyfile: geçidin önünde TLS
├── web/          Pages: tanıtım sayfası, kayıtlı çalışma, panel demosu, kullanılabilirlik çalışması
├── tests/        275 birim ve bütünleştirme testi
└── docs/         Analiz, diyagramlar, kararlar, sonuçlar
```

## Teknolojiler

Python 3.13 · FastAPI · MCP (Streamable HTTP, resmî SDK istemcisiyle sınandı) · Ed25519 JWT ·
PostgreSQL ve SQLite · NumPy (modeller scikit-learn ve PyTorch ile eğitildi) · React · TypeScript ·
Vite · Docker Compose · pytest · Ruff · OWASP ZAP · GitHub Actions

## Sınırlar

Tek geçit süreci; anomali verisi benzetilmiş; dış kimlik sağlayıcısı yok (belirteçleri bir betik
verir); saldırı deneyinde tek bir küçük model kullanıldı.

## Geliştirici

**Numan AK** · [numanak.com](https://numanak.com) · [GitHub](https://github.com/numan-ak) · [LinkedIn](https://www.linkedin.com/in/numan-ak) · [hello@numanak.com](mailto:hello@numanak.com)

## Lisans

[MIT](LICENSE)
