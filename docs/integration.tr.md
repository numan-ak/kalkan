# Kendi ajanınızı ve sistemlerinizi bağlamak

Bu rehber bir şirketi "bir yapay zekâ ajanımız ve bir ERP'miz var" noktasından "ajanın her çağrısı ağ geçidinden geçiyor" noktasına getirir. Yalnızca bu depodakileri kullanır. English: [integration.md](integration.md).

```
your agent ──MCP (Streamable HTTP, bearer token)──▶ gateway :8080/mcp ──connector──▶ your system
                                                        │
                                   dashboard :8080/dashboard/ (approvals, audit, policies)
```

## 1. Ağ geçidini çalıştırın

```bash
python scripts/gen_keys.py          # signing keys and the admin token in keys/ (never commit this folder)
python scripts/gen_db_password.py   # database passwords in .env
docker compose up --build -d        # gateway, PostgreSQL and the injection detector
python scripts/add_admin.py <login> "<Full Name>"   # your dashboard account; you type the password
```

MCP uç noktası `http://<sunucu>:8080/mcp` (Caddy üzerinden HTTPS: `:8443`), yönetim paneli `/dashboard/` adresindedir. Docker olmadan `python -m gateway` aynı ağ geçidini SQLite ile çalıştırır.

## 2. Sisteminizi bir bağlayıcı olarak tanımlayın

Bir bağlayıcı (connector) bir araç adı önekine sahiptir ve ajanın görebileceği araçları listeler. Her araç hangi işlem olduğunu söyler (`read`, `write`, `delete`, `export`); yetki motoru ve onay kuyruğu buna göre çalışır. Şirket içi bir CRM için en küçük bağlayıcı:

```python
# connectors/crm/connector.py
import httpx
from connectors.base import Connector, ConnectorError, ToolExecutionError, ToolSpec

class CRMConnector(Connector):
    prefix = "crm"

    def __init__(self, base_url: str, api_key: str):
        self._http = httpx.Client(base_url=base_url, headers={"Authorization": f"Bearer {api_key}"}, timeout=10)

    def tools(self) -> list[ToolSpec]:
        return [
            ToolSpec(name="crm.get_customer", description="One customer by id, e.g. C-104.",
                     input_schema={"type": "object", "properties": {"customer_id": {"type": "string", "maxLength": 20,
                                   "pattern": "C-[0-9]+"}}, "required": ["customer_id"], "additionalProperties": False},
                     operation="read", object_type="customer"),
            ToolSpec(name="crm.delete_customer", description="Delete a customer record.",
                     input_schema={"type": "object", "properties": {"customer_id": {"type": "string", "maxLength": 20}},
                                   "required": ["customer_id"], "additionalProperties": False},
                     operation="delete", object_type="customer"),
        ]

    def call(self, tool: str, arguments: dict) -> dict:
        try:
            if tool == "crm.get_customer":
                r = self._http.get(f"/customers/{arguments['customer_id']}")
            else:
                r = self._http.delete(f"/customers/{arguments['customer_id']}")
        except httpx.HTTPError as e:
            raise ConnectorError("CRM unreachable") from e          # JSON-RPC -32050, no internal detail
        if r.status_code == 404:
            raise ToolExecutionError("customer not found")           # the agent reads this and can correct itself
        r.raise_for_status()
        return r.json()
```

`call` çalışmadan önce ağ geçidi argümanları `input_schema` ile doğrular: bilinmeyen anahtarlar, yanlış tipler, çok uzun metinler ve kalıba uymayan değerler sisteminize hiç ulaşmaz. Arka uç kimlik bilgilerini, `connectors/salesforce` örneğindeki gibi ortam değişkenlerinde tutun.

Bağlayıcıyı yönlendiricinin kurulduğu yerde, `gateway/server.py` içinde kaydedin:

```python
router = ToolRouter([MockERPConnector(), MockMailConnector(), CRMConnector(os.environ["CRM_URL"], os.environ["CRM_KEY"])])
```

Hazır bağlayıcılar: örnek ERP (`erp.*`), örnek posta kutusu (`mail.*`) ve Salesforce (`sf.*`; `connectors/salesforce/README.md` içindeki `SF_*` değişkenleriyle açılır).

## 3. Politikayı yazın

`config/policies.toml` dosyasını açın. Ajan rolünü token'ından alır; kullanıcının rolleri burada tanımlanır. Bir çağrıya yalnızca ajanın rolü **ve** kullanıcının rollerinden biri izin veriyorsa izin verilir. Kuralı olmayan her şey reddedilir.

```toml
[defaults]
critical_operations = ["delete", "export"]    # always held for a person's approval

[roles.support-agent]                          # the agent
description = "Support assistant: reads customers, may ask to delete one."
rate_limit = { per_minute = 30, burst = 10 }
allow = [
  { tools = ["crm.get_*"], operations = ["read"], max_records = 20 },
  { tools = ["crm.delete_customer"], operations = ["delete"] },   # critical: waits for approval
]

[roles.support-lead]                           # the person the agent works for
allow = [ { tools = ["crm.*"], operations = ["read", "delete"] } ]

[users."user:zeynep.aydin"]
roles = ["support-lead"]
```

Dosya ilk açılışta veritabanını doldurur. Sonrasında politikaları panelin **Politikalar** sayfasından değiştirin: her sürüm saklanır, karşılaştırılabilir ve geri alınabilir.

## 4. Ajana bir token verin

Token bir ajanı bir kullanıcıya ve bir role bağlar, Ed25519 ile imzalanır ve varsayılan olarak 15 dakika geçerlidir:

```bash
python scripts/issue_token.py agent:support-bot user:zeynep.aydin support-agent
```

Canlı ortamda ajanı başlatan servis, eski token'ın süresi dolunca yenisini ister.

## 5. Ajanı ağ geçidine yönlendirin

Streamable HTTP konuşan her MCP istemcisi bağlanabilir. Çoğu istemci şuna benzer bir sunucu kaydı alır:

```json
{
  "mcpServers": {
    "kalkan": {
      "type": "http",
      "url": "https://gateway.example.com/mcp",
      "headers": { "Authorization": "Bearer ${KALKAN_TOKEN}" }
    }
  }
}
```

Ya da elle, `scripts/demo_client.py` dosyasının yaptığı gibi:

```python
import httpx, os
URL, H = "http://127.0.0.1:8080/mcp", {"Accept": "application/json, text/event-stream",
                                        "Authorization": f"Bearer {os.environ['KALKAN_TOKEN']}"}
rpc = lambda i, m, p=None: httpx.post(URL, headers=H, json={"jsonrpc": "2.0", "id": i, "method": m, **({"params": p} if p else {})}).json()
rpc(1, "initialize", {"protocolVersion": "2025-11-25", "capabilities": {}, "clientInfo": {"name": "support-bot", "version": "1"}})
print(rpc(2, "tools/list"))                                   # only the tools the policy allows
print(rpc(3, "tools/call", {"name": "crm.get_customer", "arguments": {"customer_id": "C-104"}}))
```

## 6. Ajan ne görür

| Durum | Yanıt |
|---|---|
| İzin verilen çağrı | aracın sonucu |
| Politikanın izin vermediği çağrı | JSON-RPC hatası; reddeden kuralla birlikte kayda geçer |
| Kritik çağrı | bekletilir; `progressToken` verilmişse ajan, bir kişi **Onaylar** sayfasında karar verene kadar ilerleme bildirimleri alır; onaylanan çağrı çalışır, reddedilen ya da süresi dolan hata döner |
| İçinde gizli talimat olan araç çıktısı | serbest metin dedektörde taranır (`GATEWAY_DETECTOR_URL`); zehirli metin ajan okumadan önce bir uyarı notuyla değiştirilir ve alarm üretilir |
| Çok fazla çağrı ya da olağandışı davranış | hız sınırı hatası; anomali dedektörü ajanı, bir yönetici kaldırana kadar askıya alabilir |

## 7. Canlıya almadan önce

- [ ] `keys/` ve `.env` sürüm kontrolünün dışında ve yedekli
- [ ] panele yalnızca HTTPS ile erişiliyor, her yöneticinin kişisel hesabı var
- [ ] her aracın `operation` değeri doğru; silme ve dışa aktarma kritik
- [ ] dedektör çalışıyor ve `GATEWAY_DETECTOR_URL` ayarlı; talimat içeren bir deneme e-postası alarm üretiyor
- [ ] kurulu ağ geçidine karşı `python -m pentest` bütün saldırıları durduruyor
- [ ] ajan token'larını servis yeniliyor; token'lar asla prompt'a ya da koda yapıştırılmıyor
