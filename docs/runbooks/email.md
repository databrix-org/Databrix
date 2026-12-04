# Email delivery (production)

Databrix sends confirmation links, password resets, invitations, acceptance notices and announcements.
The web request only queues a job; the **worker** sends it over SMTP. Locally everything lands in Mailpit
(<http://localhost:8025>), never in a real inbox. Production refuses to start with console or Mailpit settings.

## 1. Choose an SMTP relay

| Option | When | Notes |
| --- | --- | --- |
| DHBW mail relay | Preferred for `@lehre.dhbw-stuttgart.de` recipients | Ask DHBW IT for host, port, account and an allowed sender such as `databrix@dhbw-stuttgart.de` |
| EU transactional provider (e.g. Brevo, Mailjet, Postmark, Amazon SES `eu-central-1`) | Own domain, external students | Sign a data processing agreement (GDPR); choose EU data residency |

Do not use a personal Gmail/Outlook account: sending limits, app passwords and spam filtering make it unreliable.

## 2. Authenticate the sender domain (DNS)

Whoever owns the sender domain adds the records the relay provides:

- **SPF**: allows the relay to send for the domain.
- **DKIM**: signs each message; the provider gives one or more `TXT`/`CNAME` records.
- **DMARC**: e.g. `_dmarc` `TXT` `v=DMARC1; p=quarantine; rua=mailto:postmaster@<domain>`.

Without these, Gmail, Outlook and university filters reject or bury the messages.

## 3. Configure Databrix

In the production `.env` or orchestrator secrets (see [production.env.example](../../deploy/production.env.example)):

```text
EMAIL_BACKEND=django.core.mail.backends.smtp.EmailBackend
EMAIL_HOST=<relay host>          # e.g. smtp-relay.brevo.com
EMAIL_PORT=587
EMAIL_USE_TLS=true
EMAIL_HOST_USER=<relay login>
EMAIL_HOST_PASSWORD=<secret>     # secret store only, never committed or logged
DEFAULT_FROM_EMAIL=Databrix <databrix@<verified domain>>
SUPPORT_EMAIL=<support inbox>
PUBLIC_ORIGIN=https://<public host>   # links in every email are built from this
```

Restart backend, worker and dispatcher so they read the new values.

## 4. Verify

```bash
docker compose -f compose.yaml -f compose.production.yaml run --rm backend \
  python manage.py sendtestemail <your address>
```

Then register a test account, confirm the link from the real inbox, accept it as administrator, and sign in.
Check spam folders and message headers (`spf=pass`, `dkim=pass`, `dmarc=pass`). Failed sends stay visible as
`email` jobs with status and error in the database; the worker retries recoverable failures.

Local Mailpit success proves message content and links, not production delivery or provider acceptance.
