"""Account emails in the recipient's language, with links to the matching UI locale."""

from django.conf import settings

LANGUAGES = ("de", "en")

TEXTS = {
    "verify": {
        "de": ("Databrix: E-Mail bestätigen", "Bestätige deine E-Mail-Adresse für Databrix (48 Stunden gültig):\n{url}"),
        "en": ("Databrix: confirm your email", "Confirm your email address for Databrix (valid for 48 hours):\n{url}"),
    },
    "reset": {
        "de": (
            "Databrix: Passwort zurücksetzen",
            "Neues Passwort festlegen:\n{url}\n\nDu hast das nicht angefordert? Dann ignoriere diese E-Mail.",
        ),
        "en": (
            "Databrix: reset your password",
            "Choose a new password:\n{url}\n\nDidn't ask for this? You can ignore this email.",
        ),
    },
    "accepted": {
        "de": ("Databrix: Registrierung angenommen", "Deine Registrierung wurde angenommen. Jetzt anmelden:\n{url}"),
        "en": ("Databrix: registration accepted", "Your registration was accepted. Sign in now:\n{url}"),
    },
    "reactivated": {
        "de": ("Databrix: Konto reaktiviert", "Dein Konto ist wieder aktiv. Jetzt anmelden:\n{url}"),
        "en": ("Databrix: account reactivated", "Your account is active again. Sign in now:\n{url}"),
    },
    "review": {
        "de": (
            "Databrix: neue Registrierung von {name}",
            "{name} ({email}) hat sich registriert und wartet auf Annahme oder Ablehnung:\n{url}",
        ),
        "en": (
            "Databrix: new registration from {name}",
            "{name} ({email}) registered and is waiting to be accepted or rejected:\n{url}",
        ),
    },
}


def language_of(request):
    """The UI language the person is using: explicit body value, the app's locale cookie, then the browser."""
    data = request.data if hasattr(request, "data") else {}
    for candidate in (data.get("locale") if hasattr(data, "get") else None, request.COOKIES.get("locale")):
        if candidate in LANGUAGES:
            return candidate
    accept = request.headers.get("Accept-Language", "").lower()
    return "en" if accept.startswith("en") else "de"


def link(language, path):
    return f"{settings.PUBLIC_ORIGIN}/{language if language in LANGUAGES else 'de'}/{path.lstrip('/')}"


def send(kind, language, recipients, path, **values):
    """Queue one email of `kind` in `language`; `path` is the UI path (without locale) the link opens."""
    from course.services.submissions import queue_job

    language = language if language in LANGUAGES else "de"
    subject, body = TEXTS[kind][language]
    values["url"] = link(language, path)
    queue_job(
        "email",
        {
            # Names are user-chosen: collapse whitespace/control characters so they cannot break the header.
            "subject": " ".join(subject.format(**values).split())[:200],
            "body": body.format(**values),
            "recipients": list(recipients),
        },
    )
