# Shibboleth login (DHBW @lehre.dhbw-stuttgart.de)

Students and instructors sign in with their `@lehre.dhbw-stuttgart.de` account. Databrix runs its own
Shibboleth **service provider** (SP); DHBW (via DFN-AAI) runs the **identity provider** (IdP).

```text
Browser ─► /auth/institutional/login/ (Django: state cookie) ─► /Shibboleth.sso/Login (SP) ─► DHBW IdP
        ◄─ SAML POST /Shibboleth.sso/SAML2/POST (SP) ◄──────────────────────────────────────┘
        ─► /auth/institutional/callback/ ─► SP checks session, sets X-Databrix-Sso-* + gateway secret ─► Django
```

| Piece | Where | Notes |
| --- | --- | --- |
| SP image | [deploy/shibboleth](../../deploy/shibboleth/Dockerfile) | Apache + mod_shib 3.5 (Debian), compose profile `sso` |
| Routing | [nginx.conf](../../deploy/nginx.conf) | `/Shibboleth.sso/` and the callback go **only** to the SP |
| Callback | `course/api/accounts.py` | Gateway secret, signed one-time state cookie, domain allowlist |
| Test IdP | [deploy/sso-sandbox](../../deploy/sso-sandbox/compose.yaml) | Keycloak, realm `dhbw-test`; local only |

## Rules Databrix applies

- `SSO_EMAIL_DOMAINS=lehre.dhbw-stuttgart.de`: other addresses are refused (HTTP 403).
- New accounts are **students**. An administrator promotes lecturers once under *Administration → Benutzer*.
- Returning users are found by issuer + subject (`subject-id`, or `pairwise-id`/persistent NameID via
  `SSO_SUBJECT_ATTRIBUTE`). Email is not the identity.
- Accounts the old Shibboleth login created (same `@lehre` address, no password, no identity yet) are linked
  automatically on the first login, keeping history and grades. Accounts with a password get HTTP 409;
  an administrator runs `python manage.py link_identity` after checking the person.
- The callback accepts identity headers only together with `SSO_GATEWAY_SECRET`; nginx sends that path to the SP,
  which overwrites any client-supplied `X-Databrix-Sso-*` header.

## Local test with the test IdP

```bash
bash scripts/sso-local.sh                                     # SSO_ENABLED, secret, domain into .env (not printed)
docker compose -f deploy/sso-sandbox/compose.yaml up -d --wait   # Keycloak on http://localhost:8445
docker compose --profile local --profile sso up -d --build --wait
docker compose restart proxy                                  # only if nginx.conf changed
```

Open <http://localhost:8080/de/login> (use `localhost`, not `127.0.0.1`: the callback returns to `PUBLIC_ORIGIN`)
and choose *Hochschul-Anmeldung*. Test accounts (password `dhbw-test-password`):

| Account | Expected |
| --- | --- |
| `lea.student@lehre.dhbw-stuttgart.de`, `max.muster@lehre.dhbw-stuttgart.de` | New student, lands on the dashboard |
| `dora.dozentin@lehre.dhbw-stuttgart.de` | Student until an admin promotes her to instructor |
| `eva.extern@example.org` | Refused: only @lehre accounts |

Browser check: `SSO_E2E=1 pnpm test:e2e -- sso`. Keycloak admin console: <http://localhost:8445/admin>
(`admin` / `IDP_ADMIN_PASSWORD`, default `local-idp-admin-password`). Never reuse these accounts or passwords.

## Production: two ways to connect to DHBW

| | A. Direct (bilateral) | B. DFN-AAI federation |
| --- | --- | --- |
| Who registers | DHBW IT adds the SP to their IdP | DHBW (as DFN-AAI member) registers the SP in the DFN metadata tool |
| Databrix trusts | DHBW's IdP metadata file (`SSO_IDP_METADATA_FILE`) | Signed DFN aggregate + signing certificate (`SSO_IDP_METADATA_SIGNING_CERT`) |
| Good for | DHBW only, fastest start | Several universities later; standard in Germany |

Either way the SP only ever sends people to DHBW's IdP (`SSO_IDP_ENTITY_ID`); there is no university chooser.
An `https` SP refuses to start without one of the two trust settings, and checks `validUntil` and the signature
of federation metadata. Take the aggregate URL and **current** certificate from the
[DFN metadata page](https://doku.tid.dfn.de/en:metadata) (it was rotated in March 2026); put the file in `SSO_TRUST_DIR`.

1. Public HTTPS origin, e.g. `https://databrix.dhbw-stuttgart.de`; `PUBLIC_ORIGIN` must match.
   SP entityID: `<PUBLIC_ORIGIN>/shibboleth`; SP metadata: `<PUBLIC_ORIGIN>/Shibboleth.sso/Metadata`.
2. Start the SP once and keep the `sso_keys` volume backed up: its certificate is part of the registration.
3. Send DHBW IT the SP metadata URL, a privacy statement link, a technical/support contact, and the attribute
   request: `mail`, `givenName`, `sn`, plus `subject-id` (or `pairwise-id`; set `SSO_SUBJECT_ATTRIBUTE`).
4. Set `SSO_ENABLED=true`, a 48-character `SSO_GATEWAY_SECRET`, `SSO_EMAIL_DOMAINS=lehre.dhbw-stuttgart.de`,
   `SSO_IDP_ENTITY_ID`, the trust setting of A or B, `SSO_SUPPORT_CONTACT` ([example](../../deploy/production.env.example)).
5. `docker compose -f compose.yaml -f compose.production.yaml --profile sso up -d --wait`; then test one student
   and one lecturer account, promote lecturers, and confirm legacy accounts link correctly.

Open: the SP image is built on the server; publish it through `images.yml` like the other images before go-live.

Local success proves the Databrix side and SAML handling, not the DHBW registration or attribute release.
