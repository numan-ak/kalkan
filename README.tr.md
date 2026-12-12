<div align="center">

<img src="docs/media/hero.svg" alt="Kalkan, yapay zekâ ajanları için MCP güvenlik geçidi" width="100%">

**Yapay zekâ ajanlarının kurumsal sistemleri Model Context Protocol üzerinden kullanmasını sağlayan güvenlik ağ geçidi — her araç çağrısında erişim denetimi, insan onayı, denetim kaydı ve yapay zekâ tabanlı tehdit tespiti.**

![Durum](https://img.shields.io/badge/durum-aktif%20geli%C5%9Ftirme-4A63B5)
![CI](https://github.com/numan-ak/kalkan/actions/workflows/ci.yml/badge.svg)
![Python](https://img.shields.io/badge/python-3.13-3776AB?logo=python&logoColor=white)
![MCP](https://img.shields.io/badge/protokol-MCP-1B2A6B)
![Lisans](https://img.shields.io/badge/lisans-MIT-1B2A6B)

[English](README.md) · **Türkçe**

**▶ Deneme alanını açın: [numan-ak.github.io/kalkan](https://numan-ak.github.io/kalkan/)** (gerçek geçidin kaydedilmiş bir çalıştırmasını tarayıcıda adım adım izleyin)

**▶ Yönetim panelini deneyin: [numan-ak.github.io/kalkan/panel](https://numan-ak.github.io/kalkan/panel/)** (ajanların kritik işlemlerini onaylayın ya da reddedin, canlı trafiği ve enjeksiyon uyarılarını izleyin; tarayıcınızda canlandırılır, herhangi bir kullanıcı adıyla girilir)

</div>

---

## Genel bakış

Şirketler LLM ajanlarını CRM ve ERP sistemlerine bağlıyor. Pratikte ajan çoğu zaman tek ve geniş
yetkili bir servis hesabıyla çalışıyor; bu da şu anlama geliyor:

- **hangi ajanın, kimin adına ne yaptığının** kaydı yok,
- kayıt silme ya da toplu dışa aktarma gibi kritik işlemlerde **onay adımı yok**,
- okuduğu içerikle manipüle edilen (istem enjeksiyonu) bir ajan **fark edilmiyor**.

[Model Context Protocol (MCP)](https://modelcontextprotocol.io), ajanların araçlara erişimini
standartlaştırıyor; güncel araştırmalar bu ekosistemde ciddi güvenlik açıklarını belgeliyor.
Üreticiler artık kendi MCP sunucularını sunuyor: Salesforce'un barındırılan MCP sunucuları Nisan
2026'da genel kullanıma açıldı ve Salesforce, farklı üreticiler arasında merkezi yönetim için bir
**MCP ağ geçidi** kullanılmasını öneriyor. Bu proje o ağ geçidini geliştiriyor: ajanlar ile kurumsal
sistemler arasında **sıfır güven** ilkesine dayalı bir politika uygulama noktası.

**Tasarım ilkesi:** Sahibi güvenilir olsa bile ajana güvenilmez. Zehirli bir e-postayı okuyan ajan,
saldırganın kontrolündeki bir içeriden kişi gibi davranır.

## Mimari

<p align="center"><img src="docs/diagrams/architecture.svg" alt="Sistem mimarisi" width="100%"></p>

Her araç çağrısı altı adımdan geçer: **al → kimliği doğrula → yetkilendir → kritikse onaya gönder →
kurumsal sistemi çağır → dönen serbest metni ajana ulaşmadan tara**. Her karar, anomali dedektörünü
besleyen ve yalnızca ekleme yapılabilen denetim kaydına yazılır.

<details>
<summary><b>Bir araç çağrısı, adım adım (UML sıralama diyagramı)</b></summary>
<p align="center"><img src="docs/diagrams/sequence.png" alt="Sıralama diyagramı" width="100%"></p>
</details>

<details>
<summary><b>Yönetim paneli taslakları</b></summary>

| Genel bakış | Onay kuyruğu |
|---|---|
| ![Genel bakış](docs/diagrams/wireframe_overview.png) | ![Onay kuyruğu](docs/diagrams/wireframe_approvals.png) |
| **Denetim kayıtları** | **Politikalar** |
| ![Denetim kayıtları](docs/diagrams/wireframe_audit.png) | ![Politikalar](docs/diagrams/wireframe_policies.png) |

</details>

## Çalışırken

<p align="center"><img src="docs/media/demo.svg" alt="Yerel Kalkan geçidine karşı demo istemcisi" width="100%"></p>

`scripts/demo_client.py` dosyasının yerel geçide karşı çıktısının özeti: izin verilen bir çağrı, engellenen üç saldırı, bir RBAC reddi, yöneticinin onayladığı ve reddettiği iki kritik işlem ve ajan başına hız sınırı. Enjeksiyon taraması için [Gözcü](https://github.com/numan-ak/gozcu) geçidin yanında çalışıyor olmalı. Kaydedilmiş bir çalıştırmanın her isteği, yanıtı ve denetim satırı [deneme alanında](https://numan-ak.github.io/kalkan/) adım adım incelenebilir; yeni bir kayıt için `scripts/record_demo.py` kullanılır.

### Yönetim paneli (tasarım prototipi)

<p align="center"><img src="docs/media/dashboard.svg" alt="Yönetim paneli tasarım prototipi" width="100%"></p>

Planlanan yönetim panelinin tasarım prototipi. Arkasındaki onay API'si, uyarı API'si ve denetim kaydı çalışıyor; ekranın kendisi henüz yazılmadı ve sayılar örnek veridir.

## Bileşenler

| Bileşen | Açıklama |
|---|---|
| **Ağ geçidi çekirdeği** | MCP sunucusu (Streamable HTTP) — ajanlar için tek giriş noktası; araç çağrılarını bağlayıcılara yönlendirir |
| **Erişim denetimi** | Ajanı ve kullanıcıyı bağlayan imzalı belirteçler, araç ve işlem bazında rol tabanlı erişim, en az yetki — NIST SP 800-207 sıfır güven |
| **İnsan onayı** | Kritik işlemler yönetici karar verene kadar onay kuyruğunda bekler; talepler süre dolunca otomatik reddedilir |
| **Denetim kaydı** | Her çağrı kaydedilir: ajan, kullanıcı, araç, parametreler (maskeli), kararlar, sonuç, gecikme — yalnızca ekleme |
| **Enjeksiyon tespiti** | Serbest metin içeren araç çıktıları ajana ulaşmadan Türkçe ve İngilizce istem enjeksiyonu dedektörüm [Gözcü](https://github.com/numan-ak/gozcu) ile taranır |
| **Anomali tespiti** *(planlandı)* | Ajan başına normal davranışı öğrenir; Isolation Forest ile LSTM dizi modeli karşılaştırılır |
| **Bağlayıcılar** | Tekrarlanabilir testler için örnek ERP ve e-posta bağlayıcıları; sırada Salesforce Developer Edition (REST API) var |
| **Yönetim paneli** *(planlandı)* | Roller ve politikalar, denetim kaydı, onay kuyruğu, uyarılar |

## Hızlı başlangıç

Şu ana kadar hazır olanlar: MCP uç noktası, Ed25519 ajan belirteçleri, etkin yetkili RBAC
(ajan rolü ∩ kullanıcı rolleri), ajan başına hız sınırı, kritik işlemler için onay akışı,
araç çıktılarında istem enjeksiyonu taraması (Gözcü ile), yalnızca eklemeli
denetim kaydı, örnek ERP ve e-posta bağlayıcıları.

```bash
python -m venv .venv && .venv\Scripts\activate     # Linux/macOS: source .venv/bin/activate
pip install -r requirements.txt
pytest                          # birim + entegrasyon testleri
python scripts/gen_keys.py      # bir kez: keys/ içine imza anahtarları + yönetici belirteci (commit edilmez)
docker run --rm -p 8000:8000 pidetect          # isteğe bağlı: Gözcü dedektörü
$env:GATEWAY_DETECTOR_URL = "http://127.0.0.1:8000"   # PowerShell; Linux/macOS: export ...
python -m gateway               # ağ geçidi http://127.0.0.1:8080/mcp adresinde
python scripts/demo_client.py   # ikinci terminal: izinli çağrılar, onaylar, engellenen saldırılar
python scripts/approvals.py     # yönetici: bekleyen onaylar; `approve <id>` / `reject <id>`
```

Politikalar: [`config/policies.toml`](config/policies.toml) · kararlar: [D-005 – D-008](docs/decisions.md)

## Güvenlik analizi

[Tehdit modeli](docs/analysis/threat_model.md) 5 güven sınırını, 4 saldırgan tipini ve 18 STRIDE
tehdidini kapsar; her tehdit bir gereksinime ve onu sınayacak sızma testine bağlıdır. OWASP LLM
Top 10 kapsamı: LLM01 İstem Enjeksiyonu, LLM02 Hassas Bilgi İfşası, LLM05 Hatalı Çıktı İşleme,
LLM06 Aşırı Yetki, LLM10 Sınırsız Tüketim.

## Değerlendirme planı

| Test | Yöntem | Hedef |
|---|---|---|
| Sızma | Belirteç sahteciliği, RBAC atlatma, onay tekrarı, istem enjeksiyonu seti, OWASP ZAP | Her STRIDE tehdidi sınanır; doğrudan bağlantıya göre saldırı başarısı belirgin düşer |
| Gecikme | Araç çağrısı başına ek süre | Ortalama < 100 ms |
| Yük | 50 eşzamanlı ajan oturumu (k6 / Locust) | Kararlı çalışma |
| Anomali tespiti | Normal ve anormal çağrı dizilerinin yeniden oynatılması | Kesinlik / duyarlılık, Isolation Forest ve LSTM |
| Kullanılabilirlik | Onay akışı ve panel üzerinde 2–3 kullanıcı | Görev tamamlama, geri bildirim |

## Belgeler

| Konu | Belge |
|---|---|
| Gereksinimler (30 işlevsel, 12 işlevsel olmayan, 9 kullanım durumu) | [requirements.md](docs/analysis/requirements.md) |
| Tehdit modeli — STRIDE, OWASP LLM eşlemesi | [threat_model.md](docs/analysis/threat_model.md) |
| MCP uç noktası ve yönetim API'si | [api_design.md](docs/analysis/api_design.md) |
| İzlenebilirlik matrisi | [traceability.md](docs/analysis/traceability.md) |
| Diyagramlar (mimari, VAD, ER, UML, akış, arayüz) | [docs/diagrams](docs/diagrams) |
| Karar günlüğü · Kaynaklar | [decisions.md](docs/decisions.md) · [references.md](docs/references.md) |

## Proje yapısı

```
kalkan/
├── gateway/         MCP sunucusu, kimlik doğrulama, erişim denetimi, onay, tarama, denetim kaydı
├── connectors/      Örnek ERP ve e-posta bağlayıcıları (sırada Salesforce var)
├── anomaly/         Anomali tespit modelleri (planlandı)
├── dashboard/       Yönetim arayüzü (planlandı)
├── tests/           128 birim ve entegrasyon testi
└── docs/            Analiz, diyagramlar, kararlar
```

## Durum

**Çalışan kısımlar:** MCP uç noktası (`initialize`, `tools/list`, `tools/call`), Ed25519 ajan belirteçleri,
etkin yetkili RBAC ve ajan başına hız sınırı, kritik işlemler için SSE ilerleme bildirimli onay akışı ve
yönetim API'si, araç çıktılarında Gözcü ile istem enjeksiyonu taraması, yalnızca eklemeli denetim kaydı,
örnek ERP ve e-posta bağlayıcıları, Ruff ve pytest ile CI.

**Sırada:** Salesforce bağlayıcısı, PostgreSQL üzerinde kalıcı onay kuyruğu, anomali tespiti (Isolation
Forest ve LSTM karşılaştırması), yönetim paneli, sızma ve yük testleri.

## Teknolojiler

**Kullanılan:** Python 3.13 · FastAPI · MCP (Streamable HTTP, resmi SDK istemcisiyle doğrulandı) ·
Ed25519 imzalı JWT (PyJWT, cryptography) · SQLite · pytest · Ruff · GitHub Actions

**Planlanan:** PostgreSQL · scikit-learn · PyTorch · React · TypeScript · Docker Compose · k6 / Locust

## Geliştiren

**Numan Ak** · [GitHub](https://github.com/numan-ak) · [LinkedIn](https://www.linkedin.com/in/numan-ak-b93555210)

## Lisans

[MIT](LICENSE)
