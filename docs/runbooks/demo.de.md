# Demo-Anleitung: Databrix mit lokalem Notebook-Labor

Diese Anleitung führt durch eine Live-Vorführung (ca. 20 Minuten) auf einem einzelnen Rechner.
Databrix läuft lokal in Docker; ein separater JupyterHub übernimmt die Rolle der DHBW-Infrastruktur.
Technische Details: [Docker-Leitfaden](docker.md) · [Notebook-Sandbox](notebook-sandbox.md) (englisch).

## Was gezeigt wird

```text
Studierende ──► Databrix-Kursseite (localhost:8080)
                  │  Kursdetails → Einführungsvideo → allein oder im Team → Notebook (neuer Tab)
                  │                                                     │ JupyterHub-Stellvertreter
                  ◄──── „Abgeben“ im Notebook ── Abgabe + Musterlösung ─┘ (DHBW-Rolle)
```

- **Databrix** verwaltet Kurse, Zugänge, Abgaben und Noten. Notebooks werden dort nie ausgeführt.
- **JupyterHub** (später bei der DHBW) führt die Notebooks aus; er läuft unabhängig auf eigener Adresse und öffnet sich in einem neuen Tab.
- Abgaben sind unveränderliche Kopien und endgültig; danach sehen Studierende die Musterlösung.

## Vorbereitung (30 Minuten vorher)

1. Docker Desktop starten: `open -a Docker`, warten bis die Engine läuft.
2. Im Repository-Ordner beide Umgebungen starten und die Demodaten auffrischen:

   ```bash
   docker compose --profile local up -d --wait
   docker compose -f deploy/notebook-sandbox/compose.yaml up -d --build --wait
   docker compose run --rm backend python manage.py setup_dev_media
   docker compose run --rm -v "$PWD/legacy/data:/legacy-data:ro" -e LEGACY_DATA_ROOT=/legacy-data \
     backend python manage.py setup_demo_materials
   ```

   Alle Dienste müssen `healthy` melden. Einmalig vorher: `bash scripts/notebook-keys.sh`.
3. Optional, für einen sauberen Arbeitsbereich (**löscht die lokalen Demo-Arbeitsordner**):
   `docker ps -q --filter name=jupyter- | xargs docker stop`, dann
   `docker volume ls -q --filter name=databrix-workspace | xargs docker volume rm`.
4. Drei Browserprofile vorbereiten, da Anmeldungen pro Profil gelten (Passwort: `DEMO_PASSWORD` aus `.env`):
   - **Fenster A (Lehrende):** `instructor@example.invalid`.
   - **Fenster B (Studierende):** `student@example.invalid` (Team 1 im Kurs *Data Science*).
   - **Fenster C (Teampartner):** `student2@example.invalid` (ebenfalls Team 1).
5. Browser-Zoom auf 125 % stellen, Benachrichtigungen ausschalten.

## Ablauf der Vorführung

### 1. Einstieg (1 Min.)
Das Schaubild oben zeigen: Lernplattform und Notebook-Umgebung sind getrennt, wirken aber wie eine Seite.

### 2. Dashboard und Kursdetails (3 Min.), Fenster B
1. <http://localhost:8080/de> zeigen: Kurse nach Niveau, mit Titelbild und **Lehrperson**.
2. Kurs **Data Science** öffnen: links Titel und Beschreibung, rechts die Kurskarte mit Einführungsvideo,
   Fakten (Dauer, Zeitaufwand, Tempo, Niveau, Lehrperson) und *Was du lernst*.

### 3. Geführter Start (3 Min.), Fenster B
1. Unter *Deine nächsten Schritte* ist nur **Schritt 1** offen: das Video in der Kurskarte abspielen.
2. Nach dem Video öffnet sich Schritt 2 *Allein oder im Team?*: Die Studentin ist in Team 1 (*Deine Wahl*).
   Erklären: *Allein arbeiten* ergibt einen eigenen, geschlossenen Arbeitsbereich mit eigener Abgabe.

### 4. Notebook im eigenen Tab (5 Min.), Fenster B und C
1. **Notebook öffnen**: JupyterLab öffnet sich in einem neuen Tab (`jupyter.localhost:8443`) direkt in `funnel.ipynb`.
   Beim ersten Mal das selbstsignierte Zertifikat im Browser akzeptieren.
   Im Dateibrowser liegen nur Notebooks, `.py`- und CSV-Dateien des aktuellen Projekts (City-Car), keine Ordner.
2. Erste Zellen ausführen. Die Import-Zelle ist von den Autor:innen gesperrt; gearbeitet wird in `customer_funnel`.
3. **Fenster C** (`student2`): ebenfalls *Notebook öffnen*. Änderungen erscheinen live mit Namen der Person.
4. Erklären: `student3` (Team 2) hat einen eigenen Arbeitsbereich; fremde Teams erhalten 403.

### 5. Abgeben und vergleichen (4 Min.), Fenster B
1. Oben rechts in der Notebook-Werkzeugleiste den blauen Knopf **Abgeben** → Hinweis „endgültig“ bestätigen.
2. Im Dialog **Mit Musterlösung vergleichen**: Die Abgabe ist *Angenommen*; Zellen mit **Δ** weichen von der
   Musterlösung ab, die übrigen stimmen überein. Die Datei wird geprüft, aber nie in Databrix ausgeführt.
3. Ein zweites *Abgeben* wird abgelehnt („Already submitted“). Beim nächsten Start folgt das Daimler-Projekt.

### 6. Bewertung (3 Min.), Fenster A
1. **Einreichungen** öffnen, die neue Abgabe wählen, Vorschau und Musterlösung nebeneinander zeigen.
2. **Punkte** und **Feedback** eintragen, **Bewerten**. In Fenster B sind beides sofort sichtbar.

### 7. Abschluss (1 Min.)
- Lokal gezeigt: Kursdetails, geführter Start, Labor im eigenen Tab, Abgabe aus Jupyter, Vergleich, Bewertung.
- Für die DHBW offen: Hub-Plugin und Abgabe-Erweiterung, eigene HTTPS-Domain, Ressourcen, Backups.

## Falls etwas nicht klappt

| Problem | Lösung |
| --- | --- |
| Seite lädt nicht | `docker compose ps`; ggf. `docker compose --profile local up -d --wait` |
| Schritt 2 bleibt gesperrt | Video bis zum Ende laufen lassen (Vorspulen zählt nicht) |
| Kein neuer Tab / Zertifikatsfehler | Pop-ups für localhost:8080 erlauben, Zertifikat akzeptieren; Hub-Log: `docker compose -f deploy/notebook-sandbox/compose.yaml logs --tail=50 hub` |
| Alte Ordner im Arbeitsbereich | Vorbereitung Schritt 3 (Arbeitsordner neu anlegen) |
| „Lehrperson muss Zugang freigeben“ | Reiter **Benutzer** → ✓; oder `bash scripts/notebook-keys.sh` fehlt |
| Kein *Abgeben*-Knopf | Sandbox mit `--build` neu starten, dann Vorbereitung Schritt 3 (erster Befehl) |
| Abgabe bleibt „Wird geprüft“ | `docker compose logs --tail=50 worker` |

## Nach der Demo

```bash
docker compose --profile local stop
docker compose -f deploy/notebook-sandbox/compose.yaml stop
```

Alle Daten bleiben erhalten. Demo-Abgaben sind endgültig; für einen neuen Durchlauf mit derselben Studentin ein
anderes Team oder einen neu registrierten Studierenden verwenden.
Diese Vorführung belegt die lokale Funktion, nicht die Abnahme durch die DHBW oder einen Produktivbetrieb.
