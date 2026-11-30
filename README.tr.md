<div align="center">

# MCP Agent Gateway

**Yapay zekâ ajanlarının kurumsal sistemleri Model Context Protocol üzerinden kullanmasını sağlayan güvenlik ağ geçidi — her araç çağrısında erişim denetimi, insan onayı, denetim kaydı ve yapay zekâ tabanlı tehdit tespiti.**

![Durum](https://img.shields.io/badge/durum-geli%C5%9Ftirme%20s%C3%BCr%C3%BCyor-4A63B5)
![CI](https://github.com/numanak-b221210105/mcp-agent-gateway/actions/workflows/ci.yml/badge.svg)
![Python](https://img.shields.io/badge/python-3.13-3776AB?logo=python&logoColor=white)
![MCP](https://img.shields.io/badge/protokol-MCP-1B2A6B)
![Lisans](https://img.shields.io/badge/lisans-MIT-1B2A6B)

[English](README.md) · **Türkçe**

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

<p align="center"><img src="docs/diagrams/architecture.png" alt="Sistem mimarisi" width="100%"></p>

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

## Bileşenler

| Bileşen | Açıklama |
|---|---|
| **Ağ geçidi çekirdeği** | MCP sunucusu (Streamable HTTP) — ajanlar için tek giriş noktası; araç çağrılarını bağlayıcılara yönlendirir |
| **Erişim denetimi** | Ajanı ve kullanıcıyı bağlayan imzalı belirteçler, araç ve işlem bazında rol tabanlı erişim, en az yetki — NIST SP 800-207 sıfır güven |
| **İnsan onayı** | Kritik işlemler yönetici karar verene kadar onay kuyruğunda bekler; talepler süre dolunca otomatik reddedilir |
| **Denetim kaydı** | Her çağrı kaydedilir: ajan, kullanıcı, araç, parametreler (maskeli), kararlar, sonuç, gecikme — yalnızca ekleme |
| **Enjeksiyon tespiti** | Serbest metin içeren araç çıktıları ajana ulaşmadan [Prompt Injection Detector](https://github.com/numanak-b221210105/prompt-injection-detector) ile taranır |
| **Anomali tespiti** | Ajan başına normal davranışı öğrenir; Isolation Forest ile LSTM dizi modeli karşılaştırılır |
| **Bağlayıcılar** | Salesforce Developer Edition (REST API) ve tekrarlanabilir testler için örnek ERP |
| **Yönetim paneli** | Roller ve politikalar, denetim kaydı, onay kuyruğu, uyarılar |

## Hızlı başlangıç

Şu ana kadar hazır olanlar: MCP uç noktası, Ed25519 ajan belirteçleri, etkin yetkili RBAC
(ajan rolü ∩ kullanıcı rolleri), ajan başına hız sınırı, kritik işlemler için onay akışı,
araç çıktılarında istem enjeksiyonu taraması (Gözcünin dedektörüyle), yalnızca eklemeli
denetim kaydı, örnek ERP ve e-posta bağlayıcıları.

```bash
python -m venv .venv && .venv\Scripts\activate     # Linux/macOS: source .venv/bin/activate
pip install -r requirements.txt
pytest                          # birim + entegrasyon testleri
python scripts/gen_keys.py      # bir kez: keys/ içine imza anahtarları + yönetici belirteci (commit edilmez)
docker run --rm -p 8000:8000 pidetect          # isteğe bağlı: prompt-injection-detector dedektörü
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
| İzlenebilirlik matrisi · Risk kaydı | [traceability.md](docs/analysis/traceability.md) · [risks.md](docs/analysis/risks.md) |
| Maliyet (prototip ve kurulum) ve enerji | [cost_energy.md](docs/analysis/cost_energy.md) |
| Diyagramlar (mimari, VAD, ER, UML, akış, arayüz, plan) | [docs/diagrams](docs/diagrams) |
| Karar günlüğü · Kaynaklar | [decisions.md](docs/decisions.md) · [references.md](docs/references.md) |
| Ara raporlar | [docs/reports](docs/reports) |

## Proje yapısı

```
mcp-agent-gateway/
├── gateway/         MCP sunucusu, kimlik doğrulama, erişim denetimi, onay, yönlendirme   (R3)
├── connectors/      Salesforce ve örnek ERP bağlayıcıları                                (R3)
├── anomaly/         Anomali tespit modelleri                                             (R4)
├── dashboard/       Yönetim arayüzü                                                      (R4)
├── tests/
└── docs/            Analiz, diyagramlar, kararlar, raporlar
```

## Yol haritası

| Aşama | Tarih | Durum |
|---|---|---|
| R1 — Öneri ve planlama | 25.10.2026 | ✅ Tamamlandı |
| R2 — Analiz ve tasarım | 22.11.2026 | ✅ Tamamlandı · 14.11.2026'da teslim edildi |
| R3 — Ağ geçidi çekirdeği, erişim denetimi, denetim kaydı, bağlayıcılar | 13.12.2026 | 🚧 Sürüyor |
| R4 — Anomali tespiti, panel, testler | 02.01.2027 | ⏳ Planlandı |
| Final — Tez ve sunum | 15.01.2027 | ⏳ Planlandı |

<p align="center"><img src="docs/diagrams/gantt.png" alt="İş planı" width="100%"></p>

Görev listesi: [ROADMAP.md](ROADMAP.md)

## Teknolojiler

Python 3.13 · MCP (Streamable HTTP, uyumluluk için SDK istemcisi) · FastAPI · PostgreSQL · JWT · scikit-learn · PyTorch · React ·
TypeScript · Docker Compose · pytest · k6 / Locust · GitHub Actions

## Akademik bağlam

| | |
|---|---|
| **Ders** | BSM498 Bitirme Çalışması |
| **Üniversite** | Sakarya Üniversitesi, Bilgisayar ve Bilişim Bilimleri Fakültesi |
| **Danışman** | Prof. Dr. Cemil Öz |
| **Hazırlayan** | Numan Ak |
| **Dönem** | 2026–2027 Güz |

## Lisans

[MIT](LICENSE)
