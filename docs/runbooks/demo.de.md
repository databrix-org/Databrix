# Demo-Anleitung: Databrix mit lokalem Notebook-Labor

Diese Anleitung führt durch eine Live-Vorführung (ca. 20 Minuten) auf einem einzelnen Rechner.
Databrix läuft lokal in Docker; ein separater JupyterHub übernimmt die Rolle der DHBW-Infrastruktur.
Technische Details: [Docker-Leitfaden](docker.md) · [Notebook-Sandbox](notebook-sandbox.md) (englisch).

## Was gezeigt wird

```text
Studierende ──► Databrix (localhost:8080) ── Link ──► JupyterHub-Stellvertreter (jupyter.localhost:8443)
                   │  Kurse, Videos, Abgaben,             │  JupyterLab, Python-Kernel,
                   │  Bewertung, Feedback                 │  persönlicher Arbeitsordner
                   ◄────────── Notebook (.ipynb) herunterladen und hochladen ──┘
```

- **Databrix** verwaltet Kurse, Zugänge, Abgaben und Noten. Notebooks werden dort nie ausgeführt.
- **JupyterHub** (später bei der DHBW) führt die Notebooks aus. Databrix verlinkt nur dorthin.
- Abgaben sind unveränderliche Kopien: Spätere Änderungen im Labor verändern eine Abgabe nicht.

## Vorbereitung (30 Minuten vorher)

1. Docker Desktop starten: `open -a Docker`, warten bis die Engine läuft.
2. Im Repository-Ordner beide Umgebungen starten:

   ```bash
   docker compose --profile local up -d --wait
   docker compose -f deploy/notebook-sandbox/compose.yaml up -d --wait
   docker compose ps
   ```

   Alle Dienste müssen `healthy` melden.
3. Zwei Browserfenster vorbereiten, da Anmeldungen pro Browserprofil gelten:
   - **Fenster A (Lehrende):** normales Fenster, angemeldet als `instructor@example.invalid`.
   - **Fenster B (Studierende):** privates Fenster oder zweites Profil, angemeldet als `student@example.invalid`.
   - Passwort jeweils: Wert von `DEMO_PASSWORD` in der Datei `.env`.
4. In **beiden** Fenstern einmal <https://jupyter.localhost:8443/jupyterhub/> öffnen und die
   Zertifikatswarnung bestätigen (Chrome: *Erweitert → Weiter*). Danach im Labor wieder abmelden.
5. Für den Live-Effekt den Zugang zurücksetzen: In Fenster A unter
   <http://localhost:8080/de/courses/1/manage>, Reiter **Benutzer**, bei der Studentin
   *Notebook-Labor öffnen: ✓* anklicken, bis **—** angezeigt wird.
6. Browser-Zoom auf 125 % stellen, Benachrichtigungen ausschalten, nur die zwei Fenster teilen.

## Ablauf der Vorführung

### 1. Einstieg (2 Min.)
Das Schaubild oben zeigen: Lernplattform und Notebook-Umgebung sind bewusst getrennt.

### 2. Sicht der Studierenden (3 Min.), Fenster B
1. <http://localhost:8080/de/courses> öffnen, Kurs **Data Science Foundations** wählen.
2. Lektionen *Introduction* und *Video lesson* kurz zeigen (Fortschritt, privates Video).
3. Auf der Kursseite steht: *„Notebook-Zugang wartet auf Bestätigung durch die Kursbetreuung“*.
   Erklären: Erst wenn die DHBW das Konto angelegt hat, gibt die Kursbetreuung den Zugang frei.

### 3. Freigabe durch Lehrende (2 Min.), Fenster A
1. <http://localhost:8080/de/courses/1/manage> öffnen.
2. Reiter **Verwalten**: Feld *Notebook-Labor öffnen URL* zeigen
   (`https://jupyter.localhost:8443/jupyterhub/`). Nur freigegebene HTTPS-Adressen sind erlaubt.
3. Reiter **Benutzer**: bei der Studentin auf *Notebook-Labor öffnen: —* klicken → **✓**.

### 4. Arbeiten im Notebook-Labor (5 Min.), Fenster B
1. Kursseite neu laden: Statt des Hinweises erscheint **Notebook-Labor öffnen**. Anklicken.
2. Im JupyterHub mit Benutzername `student` und Passwort `local-notebook-password` anmelden.
3. In JupyterLab ein neues Notebook *Python 3* anlegen und ausführen:

   ```python
   import pandas as pd
   df = pd.DataFrame({"Monat": ["Jan", "Feb", "Mär"], "Umsatz": [120, 135, 150]})
   df.plot(x="Monat", y="Umsatz", title="Umsatzentwicklung")
   df.describe()
   ```

4. *File → Rename* zu `abgabe.ipynb`, speichern, dann *File → Download*.

### 5. Abgabe (3 Min.), Fenster B
1. Zurück in Databrix die Lektion **Notebook exercise** öffnen (maximal 10 Punkte).
2. **Dateien hochladen**: `abgabe.ipynb` wählen, **Arbeit einreichen**.
3. Status beobachten: *Wird geprüft* → *Angenommen*. Die Datei wird geprüft, aber nicht ausgeführt.

### 6. Bewertung (3 Min.), Fenster A
1. **Einreichungen** in der Navigation öffnen, die neue Abgabe auswählen.
2. Notebook-Vorschau zeigen, **Punkte** und **Feedback** eintragen, **Bewerten**.

### 7. Ergebnis für Studierende (1 Min.), Fenster B
Unter **Einreichungen** sind Punkte und Feedback sichtbar; die Bewertungshistorie bleibt erhalten.

### 8. Abschluss (1 Min.)
- Lokal gezeigt: kompletter Ablauf von Freigabe über Notebook bis Bewertung.
- Für die DHBW offen: Hochschul-Anmeldung, Benutzerkonten im Hub, Ressourcen, Teams, Backups.

## Falls etwas nicht klappt

| Problem | Lösung |
| --- | --- |
| Seite lädt nicht | `docker compose ps`; ggf. `docker compose --profile local up -d --wait` |
| Zertifikatswarnung im Labor | *Erweitert → Weiter*; Schritt 4 der Vorbereitung im privaten Fenster wiederholen |
| Weiterhin „wartet auf Bestätigung“ | In Fenster A Reiter **Benutzer** prüfen (✓), Fenster B neu laden |
| Fehler beim Öffnen des Labors | `.env` muss `NOTEBOOK_ALLOWED_HOSTS=jupyter.localhost` enthalten |
| Abgabe bleibt „Wird geprüft“ | `docker compose logs --tail=50 worker` |

## Nach der Demo

```bash
docker compose --profile local stop
docker compose -f deploy/notebook-sandbox/compose.yaml stop
```

Alle Daten bleiben erhalten. Demo-Abgaben verbleiben in der lokalen Datenbank; das ist für Folgetermine unkritisch.
Diese Vorführung belegt die lokale Funktion, nicht die Abnahme durch die DHBW oder einen Produktivbetrieb.
