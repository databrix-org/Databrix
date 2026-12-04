# Authentication and external notebook access

## Databrix accounts

Django sessions are authoritative. Next.js forwards browser session cookies to the versioned API.
Unsafe API operations require CSRF protection, including anonymous login/invitation/reset endpoints.
Local accounts come from an invitation or from self-registration (`/account/register`) for people whose DHBW
sign-in does not work. A registration creates an inactive student (`approval_pending`), sends a verification link
and emails all reviewers (name + address, link to *Registrierungen*); sign-in requires a verified email **and**
acceptance. Reviewers are administrators plus instructors an administrator ticked *Darf Registrierungen prüfen*;
instructors manage student accounts only (accept, reject, deactivate, reactivate, history-safe delete), never roles.
Rejecting deletes the never-active account. Existing addresses get the same answer and no change (no enumeration); a still-pending, unconfirmed one gets its link again;
`session/register/` is throttled to 10/hour per client. An administrator invites a student or instructor, optionally into a course.
New local users choose a password and verify their email before login; passwords must satisfy Django validators.
Existing accounts must sign in before accepting an invitation for their address; account IDs/password hashes stay intact.
Password-reset responses do not disclose whether an email exists.
Users may edit names; administrator deactivation retains academic history. Each user has a `language` (de/en),
set at registration/sign-in from the UI and by the language switch; account emails and links use it. Deactivated accounts can be
reactivated (*Aktivieren*) or deleted permanently only when they have no enrollment, submission, progress, ticket,
teaching, file or grading record (otherwise HTTP 409). Re-registering a deactivated address changes nothing.
CourseStaff assignments and per-module teachers determine authorization independently of global instructor flags.

## Institutional SSO gateway

Shibboleth for @lehre.dhbw-stuttgart.de, the SP component and the local test IdP: [shibboleth.md](shibboleth.md).
`/auth/institutional/login/` sets a signed single-use state cookie and redirects to `SSO_LOGIN_URL`.
The authenticated gateway returns to `/auth/institutional/callback/?state=...` with:

- X-Databrix-Sso-Secret (shared runtime secret matching SSO_GATEWAY_SECRET)
- X-Databrix-Sso-Issuer and X-Databrix-Sso-Subject (stable verified institutional identifiers)
- X-Databrix-Sso-Email, X-Databrix-Sso-First-Name, X-Databrix-Sso-Last-Name

The callback requires the state and secret. Other routes never authenticate from identity headers.
The provided nginx strips those headers on public traffic and sends the callback only to the Shibboleth SP.
A deployment gateway must deliver the callback through a separate restricted internal ingress/location,
validate institutional authentication, set the headers itself, and prevent direct public access to that path.
Do not weaken the general proxy header stripping to make an untrusted callback work.
The local stack intentionally has SSO disabled; provider integration is an external acceptance gate.

Existing issuer/subject bindings resolve to the same Databrix user.
When an address already exists without a binding, Databrix returns 409 rather than merging identities, except
accounts the old Shibboleth login created (allowed domain, no password, no identity), which link once.
An authenticated user may link through the callback, or an operator may bind reviewed identities:

```bash
python manage.py link_identity --user-id 42 --issuer institution --subject verified-stable-subject
```

Do not invent historical subjects from an email address.
Django allauth supplies verified email records (its own signup stays closed); API workflows use the shared Django session.
Only the versioned account API is published; additional allauth headless endpoints are not exposed.

## Notebook access

Set NOTEBOOK_ALLOWED_HOSTS to exact allowed HTTPS hostnames.
For local rehearsal without DHBW, use the [notebook sandbox](notebook-sandbox.md) (`jupyter.localhost`).
Course owners set a course lab_url and can override a team's lab_url.
Old domain_name settings remain readable for compatibility, but every resolved URL is allowlisted.
Notebook access: with signed launches enrollment is enough (the Hub provisions accounts); staff may block one
enrollment. Only plain-link labs without a launch key still need a per-enrollment confirmation after DHBW setup.
The course management Students tab records confirmation; students see pending access until confirmed.
This confirmation is an operator assertion, not an automatic Hub provisioning or permissions check.
External/local Databrix accounts do not imply a DHBW account exists.
DHBW administrators control actual Hub identities, team sharing, kernels, and workspace recovery.
Students export saved notebooks and upload them in Databrix; there is no automatic filesystem synchronization.

Django `/admin/` is restricted to superuser inspection. Business changes use the API/UI so grades,
team constraints and immutable file history cannot be bypassed through generic model forms.
