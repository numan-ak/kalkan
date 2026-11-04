<div align="center">

# MCP Agent Gateway

**Yapay zekâ ajanlarının kurumsal sistemlere Model Context Protocol üzerinden güvenli erişimini sağlayan; her araç çağrısında erişim kontrolü, insan onayı, denetim kaydı ve yapay zekâ tabanlı tehdit tespiti uygulayan bir ağ geçidi.**

![Durum](https://img.shields.io/badge/durum-geli%C5%9Ftiriliyor-F2B33D)
![Python](https://img.shields.io/badge/python-3.13-3776AB?logo=python&logoColor=white)
![MCP](https://img.shields.io/badge/protokol-MCP-1B2A6B)
![Lisans](https://img.shields.io/badge/lisans-MIT-1B2A6B)

[English](README.md) · **Türkçe**

</div>

---

## Genel Bakış

Kurumlar yapay zekâ ajanlarını CRM ve ERP sistemlerine bağlamaya başlamıştır. Uygulamada ajanlar çoğunlukla geniş yetkili tek bir servis hesabıyla çalışır. Bunun sonucunda:

- **hangi ajanın, kimin adına, hangi işlemi yaptığı** kayıt altına alınamaz,
- kayıt silme veya toplu dışa aktarma gibi kritik işlemler için **onay adımı yoktur**,
- manipüle edilen veya hatalı davranan bir ajan **fark edilmez**.

[Model Context Protocol (MCP)](https://modelcontextprotocol.io), ajanların araçlara erişimini standartlaştırmaktadır; ancak güncel çalışmalar MCP ekosisteminde ciddi güvenlik açıklarına dikkat çekmektedir. Bu proje, ajanlar ile kurumsal sistemler arasına **sıfır güven ilkesine dayalı bir politika uygulama noktası** yerleştirmektedir.

## Mimari

```mermaid
%%{init: {"theme":"base","themeVariables":{"primaryColor":"#F3F5FA","primaryBorderColor":"#1B2A6B","primaryTextColor":"#1B2A6B","lineColor":"#4A63B5","fontFamily":"arial"}}}%%
flowchart LR
    AG["Yapay zekâ ajanı<br/>(MCP istemcisi)"] --> AUTH

    subgraph GW["MCP Agent Gateway"]
        direction TB
        AUTH["Kimlik<br/>doğrulama"] --> RBAC["Rol tabanlı<br/>erişim kontrolü"]
        RBAC --> DET["Saldırı<br/>tespiti"]
        DET --> APR["İnsan onayı<br/>(kritik işlemler)"]
        APR --> RT["Bağlayıcı<br/>yönlendirici"]
    end

    RT --> SF["Salesforce<br/>REST API"]
    RT --> ERP["Örnek ERP<br/>servisi"]

    GW -. her karar .-> LOG[("Denetim kaydı<br/>PostgreSQL")]
    LOG --> AN["Anomali tespiti<br/>Isolation Forest · LSTM"]
    AN --> DB["Yönetim paneli"]
    APR <-. onay kuyruğu .-> DB

    style GW fill:#F3F5FA,stroke:#1B2A6B
    style DET fill:#1B2A6B,stroke:#1B2A6B,color:#FFFFFF
    style AN fill:#1B2A6B,stroke:#1B2A6B,color:#FFFFFF
```

## Bileşenler

| Bileşen | Açıklama |
|---|---|
| **Ağ geçidi çekirdeği** | Ajanlar için tek giriş noktası olan MCP sunucusu; araç çağrılarını ilgili bağlayıcıya yönlendirir |
| **Erişim kontrolü** | Token tabanlı kimlik doğrulama, rol tabanlı erişim kontrolü ve en az yetki ilkesi — NIST SP 800-207 sıfır güven ilkeleri |
| **İnsan onayı** | Kritik işlemler, yönetici onaylayana kadar onay kuyruğunda bekler |
| **Denetim kaydı** | Her araç çağrısı kaydedilir: ajan, kullanıcı, araç, parametreler, karar, sonuç, zaman |
| **Saldırı tespiti** | İçerikler ajana ulaşmadan önce [Prompt Injection Detector](https://github.com/numanak-b221210105/prompt-injection-detector) servisinden geçirilir |
| **Anomali tespiti** | Araç çağrısı dizilerinden olağan ajan davranışını öğrenir; Isolation Forest ile LSTM dizi modelini karşılaştırır |
| **Bağlayıcılar** | Salesforce Developer Edition (REST API) ve tekrarlanabilir testler için örnek ERP servisi |
| **Yönetim paneli** | Rol ve politikalar, denetim kayıtları, onay kuyruğu, anomali uyarıları |

## Değerlendirme Planı

| Test | Yöntem | Hedef |
|---|---|---|
| Sızma testi | AgentDojo ve InjecAgent'tan uyarlanan senaryolar | Ağ geçidiyle saldırı başarı oranında belirgin düşüş |
| Gecikme | Araç çağrısı başına eklenen süre | Ortalama < 100 ms |
| Yük testi | Eşzamanlı ajan oturumları (Locust) | Beklenen yük altında kararlı çalışma |
| Anomali tespiti | Kayıtlara eklenen olağan dışı davranışlar | İki modelin kesinlik / duyarlılık karşılaştırması |

## Proje Yapısı

```
mcp-agent-gateway/
├── gateway/         MCP sunucusu, kimlik doğrulama, erişim kontrolü, onay, yönlendirme
├── connectors/      Salesforce ve örnek ERP bağlayıcıları
├── anomaly/         Anomali tespit modelleri
├── dashboard/       Yönetim arayüzü
├── tests/
└── docs/            Raporlar ve diyagramlar
```

## Teknolojiler

Python · MCP Python SDK · FastAPI · PostgreSQL · JWT / OAuth 2.0 · scikit-learn · PyTorch · React · TypeScript · Docker Compose · pytest · Locust · GitHub Actions

## Yol Haritası

| Aşama | Tarih | Durum |
|---|---|---|
| R1 — Proje önerisi ve planlama | 25.10.2026 | ✅ Tamamlandı |
| R2 — Analiz ve tasarım | 22.11.2026 | 🔄 Devam ediyor |
| R3 — Uygulama ve geliştirme | 13.12.2026 | ⏳ Planlandı |
| R4 — Test ve değerlendirme | 02.01.2027 | ⏳ Planlandı |
| Final — Tez ve sunum | 15.01.2027 | ⏳ Planlandı |

Ayrıntılı görev listesi: [ROADMAP.md](ROADMAP.md)

## Akademik Bilgiler

| | |
|---|---|
| **Ders** | BSM498 Bitirme Çalışması |
| **Üniversite** | Sakarya Üniversitesi, Bilgisayar ve Bilişim Bilimleri Fakültesi |
| **Danışman** | Prof. Dr. Cemil ÖZ |
| **Hazırlayan** | Numan AK |
| **Dönem** | 2026–2027 Güz |

## Lisans

[MIT](LICENSE)
