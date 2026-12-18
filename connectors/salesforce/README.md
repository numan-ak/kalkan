# Salesforce connector

Accounts, contacts and opportunities of a Salesforce **Developer Edition** org through the REST API
(FR-23). The agent never writes SOQL: every tool has fixed fields and filters, ids and dates are
validated against patterns and every value is escaped before it reaches a query (D-009).

| Tool | Operation | Notes |
|---|---|---|
| `sf.query_accounts` | read | name (part), city, industry; `limit` 1–50 |
| `sf.get_account` | read | the account, its contacts and open opportunities |
| `sf.query_contacts` | read | by account or last name (part) |
| `sf.query_opportunities` | read | by account and / or stage |
| `sf.create_account`, `sf.create_contact`, `sf.create_opportunity` | write | |
| `sf.update_account`, `sf.update_contact`, `sf.update_opportunity` | write | only the fields given |
| `sf.delete_contact` | delete | critical by default: held for an administrator (FR-17) |

What each agent and user may call is set in [`config/policies.toml`](../../config/policies.toml).

## 1. Create the External Client App (once)

Salesforce authenticates the gateway with the **OAuth 2.0 client credentials flow**: the gateway
holds a consumer key and secret, and Salesforce runs every call as one chosen "run as" user. No
password and no browser login are involved.

1. Log in to the Developer Edition org. **Setup → Quick Find → "External Client App Manager" → New
   External Client App.**
2. Basic information: name `MCP Agent Gateway`, your email as contact, distribution state **Local**.
3. **API (Enable OAuth Settings)**: tick *Enable OAuth*.
   - Callback URL: `https://localhost/callback` (required by the form, not used by this flow).
   - OAuth scopes: **Manage user data via APIs (api)** only.
   - Flow enablement: tick **Enable Client Credentials Flow** and confirm the warning.
   - Create.
4. Open the app → **Policies → Edit → OAuth Policies**: tick *Enable Client Credentials Flow* and
   choose the **Run As** user. Save. That user's profile and permission sets limit what the
   gateway can ever do, a second line behind the gateway's own RBAC; a dedicated integration user
   with access to only these three objects is the least privilege choice.
5. **Settings → OAuth Settings → Consumer Key and Secret.** Salesforce emails a verification code;
   after it, copy the key and the secret **into your own terminal only** (step 3 below). Never paste
   them into a chat, an issue, a commit or a screenshot.
6. **Setup → My Domain**: note the URL, e.g. `https://yourorg-dev-ed.develop.my.salesforce.com`.
   The client credentials flow only works on the My Domain URL, not on `login.salesforce.com`.

Changes to the app can take up to 10 minutes to reach the login servers.

## 2. Configure the gateway

The gateway reads the connection from environment variables (NFR-04). Without them the
Salesforce tools are simply not offered.

**Once, on your machine:** copy `.env.example` to `.env` in the repository root and fill in the
three `SF_*` lines (`notepad .env`). `.env` is git-ignored; `python -m gateway` and the seed
script load it and print only the names they took from it. Check `git status` never lists it.

**Or per terminal**, without a file:

```powershell
$env:SF_INSTANCE_URL = "https://yourorg-dev-ed.develop.my.salesforce.com"
$env:SF_CLIENT_ID = Read-Host "Consumer Key"
$secret = Read-Host "Consumer Secret" -AsSecureString     # typed, not shown
$env:SF_CLIENT_SECRET = [System.Net.NetworkCredential]::new("", $secret).Password
```

Optional: `SF_API_VERSION` (default `v62.0`).

## 3. Demo records and a check

```powershell
python scripts/seed_salesforce.py    # creates 3 fictional accounts with contacts and opportunities
python -m gateway                    # the tools list now includes sf.*
python scripts/demo_client.py        # second terminal (same SF_* not needed there)
```

The seed script uses the same connector, so it also proves that authentication works. Running it
again skips records that already exist.

## Troubleshooting

| Message | Cause |
|---|---|
| `salesforce authentication failed (400)` | Wrong key or secret, client credentials flow not enabled under *Policies*, no Run As user, or the URL is `login.salesforce.com` instead of My Domain. Wait 10 minutes after changing the app. |
| `INSUFFICIENT_ACCESS...` / `INVALID_FIELD...` | The Run As user lacks access to the object or field. |
| `salesforce unreachable` | No network, or a proxy blocks `*.my.salesforce.com`. |

The gateway never shows Salesforce's response to a failed login: it may echo the client id.
