# Änderungen V2

> Diese Datei protokolliert ausschließlich technische Änderungen am V2-Repositoryteil (`V2/`). Änderungen am V1-Teil gehören nicht hierher, sondern in [`../V1/Änderungen.md`](../V1/Änderungen.md).

Der gemeinsame Verlauf vor der Repo-Trennung steht weiterhin im Archiv unter [`../Änderungen.md`](../Änderungen.md), unter anderem die Historie zu `V2/adminhub` und `V2/kuhmuhupdate_v2` bis 12.09.2026, 23:39:25 Uhr.

## 02.12.2026, 21:11:51 +01:00

- AKTIV: Das Cog-Verzeichnis `logging` in `kuhmuh_logging` umbenannt, damit es Pythons Standardmodul `logging` nicht mehr überschattet. Der Slash-Command `/logging` bleibt unverändert.
- `kuhmuhupdate_v2` importiert Admin-Hub-Paneltypen erst beim Erstellen des Panels. Der Admin-Hub registriert nun auch bereits geladene Opt-in-Cogs, damit die Lade-Reihenfolge keine fehlgeschlagenen Imports oder fehlenden Panels verursacht.
- Validierung: Python-Syntax, `info.json` und Standardbibliotheksauflösung von `logging` geprüft. Der fokussierte Unittest-Lauf war in der lokalen Python-3.13-Umgebung mangels `discord` nicht ausführbar; Pylance meldet keine Fehler in den geänderten Laufzeitdateien.

## 27.09.2026, 21:31:01 +02:00

- AKTIV: V1 und V2 als eigenständige Repositories dokumentiert. `Analyse.md`, `Änderungen.md` und `Patchnotes.md` für V2 unter `V2/` neu angelegt.
- Die bisherigen Root-Dateien `Analyse.md`, `Änderungen.md` und `Patchnotes.md` gelten ab sofort als eingefrorenes Archiv des gemeinsamen Standes vor der Trennung und werden nicht weiter fortgeschrieben.
- `V2 KUHMUH_RULEBOOK.md` und `V2 KUHMUH_WORKMODE.md` wurden entsprechend auf die lokalen V2-Dokumente umgestellt.
- Validierung: Inhaltsprüfung der neu angelegten und geänderten Dokumente; keine Codeänderung.

## 03.10.2026, 15:36:10 +02:00

- AKTIV: `pyproject.toml` angelegt. Projekt auf uv umgestellt (`requires-python ==3.11.*`, `Red-DiscordBot==3.5.22`, Dev-Gruppe `ruff`, `pyrefly`), `uv.lock` erzeugt, `requirements.txt` entfernt.
- AKTIV: Ruff-Konfiguration (py311, Zeilenlänge 100, Regeln E/W/F/I/B/UP/ASYNC/SIM/RUF) und Pyrefly-Konfiguration ergänzt. Keine Codeänderung; Befunde (75 Ruff, 40 Pyrefly) noch offen.
- AKTIV: `AGENTS.md` (gelesen von GitHub Copilot) und `CLAUDE.md` (importiert `AGENTS.md`, gelesen von Claude Code) aus `V2 KUHMUH_RULEBOOK.md` und `V2 KUHMUH_WORKMODE.md` abgeleitet. Die Quelldokumente bleiben unverändert bestehen.
- Validierung: `uv lock`, `uv sync`, `uv run ruff check --no-cache .` und `uv run pyrefly check` laufen; Inhaltsprüfung von `AGENTS.md` gegen die Quelldokumente.

## 03.10.2026, 16:02:58 +02:00

- AKTIV: Automatische Slash-Command-Syncs entfernt. Ursache: Jeder `tree.sync(guild=...)` überschreibt die komplette Guild-Command-Liste; fehlende Commands wurden gelöscht und mit neuer ID neu angelegt, wodurch die Berechtigungen aus den Server-Integrationen verloren gingen.
  - `adminhub/admin_cog.py`: Sync aus dem Startup-Task entfernt, Task heißt jetzt `_startup_register_view` (registriert nur noch `AdminHubView`).
  - `logging/logging_cog.py`: Startup-Task entfernt (enthielt nur den Sync).
  - Command-Namen unverändert, keine Datenformatänderung.
- AKTIV: `V2 KUHMUH_RULEBOOK.md` §4 und `AGENTS.md` (Slash-Commands) neu gefasst: kein Sync im Code, Sync nur manuell per `[p]slash sync <GUILD_ID>`, Command-Namen sind stabil.
- Parallel in V1 (`kuhmuh-cogs`): Syncs in `export`, `gruppensuche`, `gruppensuche_test`, `gruppenübersicht` entfernt, `kuhmuhupdate` gelöscht.
- Validierung: `uv run ruff check --no-cache --select F adminhub logging` ohne Befund; Grep über beide Repos findet keine `tree.sync`/`add_command`/`remove_command`-Aufrufe mehr.
- Offen: Runtime nicht getestet. Nach Deploy einmalig `[p]slash sync <GUILD_ID>` mit allen geladenen Cogs, danach Command-IDs vor/nach Neustart vergleichen. Berechtigungen der zuletzt neu angelegten Commands einmalig neu setzen.

## 02.12.2026, 16:16:35 +01:00

- AKTIV, Channel-Rechteänderungen angepasst am 02.12.2026, 16:29:15 +01:00: Channel-Rechteänderungen pro Ereignis und Mitglieds-Rollenänderungen zusammengefasst; große Ausgaben werden an Discord-Embed-Grenzen aufgeteilt. Audit-Log-Abfragen erfolgen einmal pro Änderungsereignis. Berechtigungs-Aliase werden nicht mehr doppelt protokolliert; Logging-Beispiele angepasst.
- Zielchannel und Logging-Kategorien bleiben unverändert. ÜBERHOLT seit 02.12.2026, 16:29:15 +01:00: Separate Discord-Ereignisse werden nicht zeitlich zusammengeführt.
- Validierung: sechs gezielte Tests, Python-Kompilierung, Pylance-Diagnose und `git diff --check` erfolgreich. Runtime auf Discord nicht getestet.

## 02.12.2026, 16:18:54 +01:00

- AKTIV: Die für die obige Validierung angelegte separate Testdatei auf Wunsch entfernt; die Cog-Änderung bleibt bestehen.

## 02.12.2026, 16:29:15 +01:00

- AKTIV: Channel-Rechteänderungen desselben Channels werden zusätzlich über ein festes Fünf-Sekunden-Fenster ereignisübergreifend gebündelt. Unterschiedliche Channels bleiben getrennt; wiederholte Zustandswechsel bleiben erhalten. Bei mehreren Ereignissen wird kein einzelner Ausführender behauptet.
- Validierung: gezielter Verhaltenstest ohne Testdatei für zeitversetzte Ereignisse, Channel-Trennung und Abbruch; Pylance-Syntaxprüfung und Diagnose sowie `git diff --check` erfolgreich. Runtime auf Discord nicht getestet.

## 02.12.2026, 17:24:40 +01:00

- AKTIV, Sichtbarkeit und Profildarstellung angepasst am 02.12.2026, 17:36:41 +01:00, Berechtigungen angepasst am 02.12.2026, 20:50:33 +01:00: Neues Cog `payout` mit privater, alphabetischer Mitgliederübersicht und dauerhaft gespeicherten Stufen 1–10; Zugriff für Owner und Admin-Rolle. Admin-Hub-Anbindung zurückgestellt. Herdengenosse wird gezählt, aber ohne weitere passende Rolle nicht angezeigt.
- AKTIV, rückwirkende Erfassung ergänzt am 02.12.2026, 18:02:23 +01:00: `logging` zählt Nachrichten, hinzugefügte Reaktionen und Voice-Beitritte je Mitglied getrennt für den aktuellen und den vorherigen 14-Tage-Zyklus. Referenz: 06.12.2026, 23:59 Uhr Europe/Berlin; keine rückwirkende Erfassung oder automatische Stufenänderung.
- Neuer Slash-Command `/payout`; nach dem Laden aller Cogs ist ein manueller Guild-Sync erforderlich. Members-Intent und geladenes Logging-Cog werden benötigt; Details und Betriebsgrenzen stehen in `payout/README.md`.
- Validierung: neun gezielte Verhaltenstests, Pylance-Syntaxprüfung und Importprüfung mit Red/discord.py erfolgreich. Discord-Runtime und tatsächliche Berechtigungen wurden nicht getestet.

## 02.12.2026, 17:36:41 +01:00

- AKTIV: Namenskonflikt beim Laden des Cogs `logging` behoben. Fehler bei der Erfassung von Reaktionen werden weiterhin über das Ereignis-Fehlerhandling gemeldet.
- AKTIV, Berechtigungen angepasst am 02.12.2026, 20:50:33 +01:00: `/payout` veröffentlicht die Übersicht im aufrufenden Channel. Die Mitglieder erscheinen als anklickbare Mentions ohne Benachrichtigung; Steuerung und Änderungen bleiben Owner und Admin vorbehalten.
- Validierung: zehn gezielte Verhaltenstests einschließlich Import unter dem tatsächlichen Paketnamen `logging`, Pylance-Syntaxprüfungen und `git diff --check` erfolgreich. Darstellung und Laden auf dem laufenden Discord-Bot nicht getestet; kein Slash-Sync erforderlich, da die Command-Definition unverändert ist.

## 02.12.2026, 17:44:52 +01:00

- AKTIV: Payout-Stufen fett formatiert; die vorherige Aktivitätszeile beginnt testweise mit `-#`.
- AKTIV: Seitenwechsel bestätigen Interaktionen sofort und verarbeiten schnelle Klicks pro Ansicht nacheinander. Die bestehende Ansicht wird weiterverwendet; bei fehlgeschlagener Bearbeitung bleibt die vorherige Seite aktiv.
- ÜBERHOLT seit 02.12.2026, 20:50:33 +01:00: Die Nachricht bleibt im Channel, die Buttons laufen nach drei Minuten Inaktivität ab und überleben keinen Bot-Neustart; beim Neuladen des Cogs ist ihre Funktion nicht garantiert. Persistente Buttons wurden nicht eingeführt.
- Validierung: zwölf gezielte Verhaltenstests einschließlich überlappender Klicks und fehlgeschlagener Bearbeitung, Pylance-Syntaxprüfung und `git diff --check` erfolgreich. Discord-Darstellung von `-#` und Runtime-Verhalten auf dem Bot sind noch zu prüfen.

## 02.12.2026, 18:02:23 +01:00

- ENTFERNT am 02.12.2026, 18:42:52 +01:00: `/payout-import` ergänzt einmalig historische Reaktionen und Voice-Beitritte aus den konfigurierten Logchannels ab 22.11.2026, 23:59 Uhr bis zum Beginn der laufenden Erfassung. Aktuelle Mitglieder außer Bots werden unabhängig von Rollen berücksichtigt; Nachrichten werden nicht nacherfasst.
- Ein gespeicherter Importmarker verhindert Doppelzählungen; parallele Live-Zähler bleiben erhalten. Bei fehlenden Rechten, ungültigen relevanten Logeinträgen oder Timeout wird nichts importiert. Die Payout-Übersicht kennzeichnet den Teilimport und mögliche Lücken.
- Validierung: 19 gezielte Verhaltenstests einschließlich Zeitgrenzen, Wiederholungsschutz, Fehlerfall, Rollenwahl und parallel eintreffender Ereignisse; Pylance-Syntaxprüfungen, Importprüfung und `git diff --check` erfolgreich. Laufender Bot und tatsächliche Loghistorie nicht geprüft. Nach Deployment und Laden aller Cogs ist für den neuen Command ein manueller Guild-Sync nötig.

## 02.12.2026, 18:42:52 +01:00

- AKTIV: Nur die Zahlen der Nachrichten-, Reaktions- und Voice-Zähler werden fett angezeigt.
- ENTFERNT: Der einmalige Slash-Command `/payout-import` und seine Importlogik. Bereits importierte Zähler und ihre Herkunftskennzeichnung bleiben erhalten; die laufende Erfassung bleibt unverändert.
- Der entfernte Command und seine Discord-Integrationsberechtigungen werden beim nächsten manuellen Guild-Sync gelöscht. Sync erst ausführen, wenn alle Cogs geladen sind.
- Validierung: 14 gezielte Verhaltenstests einschließlich bestehender Importdaten, Pylance-Syntaxprüfungen und `git diff --check` erfolgreich. Discord-Darstellung und Laufzeit auf dem Bot nicht geprüft.

## 02.12.2026, 20:50:33 +01:00

- AKTIV: Die Payout-Übersicht besitzt persistente Seitenbuttons und wird nach einem Bot-Neustart wieder registriert. Ein erneuter `/payout`-Aufruf ohne Optionen ersetzt die serverweit gespeicherte Übersicht; alte, vor dieser Änderung gepostete Nachrichten müssen einmalig manuell gelöscht werden.
- AKTIV: Cog-interne Rollen- und Owner-Prüfungen für `/payout` entfernt. Der Zugriff auf den Command wird über Discord-Server-Integrationen gesteuert; alle mit Channel-Zugriff dürfen die Seitenbuttons verwenden. Die Rollen zur Auswahl angezeigter Mitglieder bleiben unverändert.
- Validierung: 23 gezielte Verhaltenstests, darunter persistente Discord-View-Registrierung, Neustart, paralleles Neuposten und Fehlerfälle; Pylance-Syntaxprüfung, Red-Lifecycle-Prüfung und `git diff --check` erfolgreich. Laufender Discord-Bot nicht getestet; kein Slash-Sync erforderlich, da die Command-Definition unverändert ist.

## 24.12.2026, 16:56:18 +01:00

- AKTIV – Die V2-Umgebung enthält `tzdata==2026.5` für Europe/Berlin und `pip` in der Dev-Gruppe für den Import von Red. Red bleibt auf der im Projekt festgelegten Version 3.5.24.
- Geprüft mit Python 3.11.9, `uv lock --check`, Zeitzonen- und Red-Import und den 24 bestehenden V2-Tests. V1-Quellstand `c623005` separat importiert. Keine Änderung am laufenden Bot.

## 24.12.2026, 17:01:20 +01:00

- AKTIV – `/export` behält Guild, Berechtigungen und Option `format`. Datenaufbereitung und XLSX-Erstellung sind getrennt. Rollen-IDs bleiben als Text erhalten, unbekannte Beitrittsmethoden werden als solche ausgewiesen. Doppelte Alias-Spalten entfallen.
- Zwei Tests für Zugriff, Beitrittsdaten und XLSX/XML sowie Ruff und Pyrefly erfolgreich. Kein Live-Export.

## 24.12.2026, 17:01:25 +01:00

- AKTIV – Owner-Befehl `[p]nachrichteninfo` mit `--json` migriert. Nachrichtenlinks liefern Kanal- und Nachrichten-ID, Textausgaben lösen keine Erwähnungen aus. Die falsche Slash-Angabe aus den V1-Metadaten entfällt.
- Drei Tests für Eingaben, Textaufteilung und JSON sowie Ruff und Pyrefly erfolgreich. Kein Discord-Abruf.

## 24.12.2026, 17:01:31 +01:00

- AKTIV – Rollenereignisse und `[p]willkommen_initialisieren` mit unverändertem Config-Schlüssel migriert. Historie, Medienwahl und Ausgabe getrennt. Gleichzeitige Änderungen an der Guild-Historie werden nacheinander verarbeitet. Die Sonderbegrüßung hängt vom Zufallsentscheid ab.
- Drei Tests für Rückkehr, Initialisierung und parallele Ereignisse inklusive Versandfehler sowie Ruff und Pyrefly erfolgreich. Medien-Thread und Ersatzbild nicht live geprüft.

## 24.12.2026, 17:02:13 +01:00

- AKTIV – `/dashboard` mit Optionen, Rollen, persistenten Buttons, Config-ID und siebentägiger Ansicht migriert. Live und Test lesen ausschließlich die jeweilige Quelle. Bereinigung nur bei wiederholt bestätigter fehlender Nachricht und unverändertem Datensatz. Bei Berechtigungsfehlern bleiben Ziel und Daten erhalten.
- Fünf Tests für Rollen, Buttons, Anzeige, Quellentrennung und Bereinigung sowie Ruff und Pyrefly erfolgreich. Discord-Rechte im Ziel- und Logkanal nicht live geprüft.

## 24.12.2026, 17:26:49 +01:00

- AKTIV – `/gruppensuche` mit fünf Kategorien und unveränderten Command-, Config- und Button-IDs migriert. Assistent, Teilnahme, Anzeige, Bearbeitung, Speicherung und Benachrichtigungen getrennt. Gleichzeitige Änderungen werden pro Post serialisiert. Beim Absenden werden Rechte erneut geprüft und doppelte Posts aus derselben Sitzung verhindert.
- Alte Wartelisten werden beim nächsten Speichern übernommen. Relative Startzeiten beziehen sich auf die Erstellung oder nach einer Terminänderung auf das optionale Feld `start_reference`. Rollen für den DM-Verzicht entsprechen dem Dashboard. Es gibt keinen Ausweichversand in den Systemkanal.
- 21 Tests mit lokalem Red-JSON-Treiber und simuliertem Discord, Ruff und Pyrefly erfolgreich. Kein Live-Versand, keine automatische Slash-Synchronisation. Admin-Hub bewusst zurückgestellt.

## 24.12.2026, 17:29:28 +01:00

- AKTIV – `/gs_test` verwendet die Module des daneben installierten Pakets `gruppensuche` im eigenen Namensraum. Der Live-Cog muss nicht geladen sein. `GruppensucheTest` behält getrennte Config und Buttons pro Nachricht. Rollen-Pings sind auch für ältere Posts auf die Testrolle begrenzt. Test-DMs berücksichtigen die eigene Opt-out-Rolle.
- Drei Tests für isolierten Import, parallele Konfiguration, Opt-out und alte Rollen-IDs sowie Ruff und Pyrefly erfolgreich. Alle 61 Repo-Tests bestanden. Nutzer-Pings und DMs bleiben im Test möglich. Kein Live-Betrieb geprüft. Admin-Hub bewusst zurückgestellt.

## 24.12.2026, 17:31:47 +01:00

- AKTIV – `README.md` um Befehle, Rechte, Abhängigkeiten und Umstellung ergänzt. `Analyse.md` dokumentiert getrennte Config-Daten, die zusätzliche Gruppensuche im bestehenden V2-Cog, Kompatibilität, die für alle sechs Cogs zurückgestellte Admin-Hub-Aufnahme und offene Laufzeitprüfungen.
- Paketmetadaten mit Red, alle neuen lokalen Dokumentationslinks, Befehlsdefinitionen gegen V1, `uv lock --check` und `git diff --check` geprüft. 61 Tests erfolgreich. Alle 47 migrierten Python- und Testdateien bestehen Ruff, die Formatprüfung und Pyrefly ohne Fehler. Die 82 Ruff- und 48 Pyrefly-Befunde im übrigen Repo sind auf `586a980` reproduzierbar.

## 24.12.2026, 18:01:28 +01:00

- AKTIV – Auf `feature/admin-hub-integration` ist die im Eintrag vom 24.12.2026 um 17:31:47 +01:00 dokumentierte Zurückstellung für `export`, `nachrichteninfo`, `willkommen` und `gruppenübersicht` aufgehoben. `gruppensuche` und `gruppensuche_test` bleiben zurückgestellt.
- `/admin` bietet private Modulseiten mit XLSX-Export, Nachrichtenanalyse für Bot-Owner, bestätigter Initialisierung der Begrüßungshistorie und getrennter Dashboard-Steuerung für LIVE und TEST. Der Hub aktualisiert das gespeicherte Menü bei Änderungen des Ladezustands und prüft die Berechtigungen bei der Aktion erneut.
- Geprüft mit 74 lokalen Tests einschließlich 14 Hub-Tests, Ruff, Formatprüfung, Pyrefly und isolierten Importen. Alle sieben Befehlsdefinitionen gegenüber `ee18977` unverändert. Kein Live-Test, Deployment oder Slash-Sync.

## 24.12.2026, 22:48:33 +01:00

- AKTIV – `feature/groupfinder-gruppensuche` auf Basis von `d535e15` führt den bisherigen Groupfinder und die migrierte Gruppensuche zusammen. Dieser Folgeeintrag aktualisiert die Einstiege und Wartelisten aus den Einträgen vom 24.12.2026 um 17:26:49, 17:29:28 und 17:31:47 +01:00. Die Zurückstellung beider Suchen für den Admin-Hub bleibt bestehen.
- `/gruppensuche` ist der einzige Live-Einstieg. Kanal `1486128654332203140` und Schreibrecht werden beim Start und beim Absenden geprüft. `/gs_test` bleibt separat. Der Katalog unter `gruppensuche/games/` bietet freie Suchen und die fünf bisherigen BDO-Kategorien. Das Dashboard zeigt offene Gruppen ohne Termin gesondert an.
- Bei voller Gruppe führt ein Beitrittswunsch in die gespeicherte `auto_queue`. Bei frei werdenden Plätzen rücken Wartende in Anmeldereihenfolge mit ihren Werten nach. Freiwillige und bisherige Reservisten bleiben manuell. Die bestehenden Config-Namensräume und BDO-Button-IDs bleiben erhalten.
- Das Paket `groupfinder` und sein Befehl `/gruppensuche_v2` wurden bewusst aus dem Branch entfernt. **Beim nächsten vollständigen manuellen Guild-Sync wird dieser Befehl samt seinen individuellen Discord-Berechtigungen dauerhaft gelöscht.** Vor dem Entladen des alten Cogs laufende Groupfinder-Suchen abschließen oder deren Stand sichern, da sie nur im Arbeitsspeicher liegen. Kein automatischer Sync.
- 85 lokale Tests, 20.000 simulierte Aktionen, Ruff, Formatprüfung, Pyrefly, Red-Paketprüfung und Dokumentationsprüfung erfolgreich. Die Definitionen der sechs migrierten Befehle und von `/admin` stimmen mit `d535e15` überein. Keine neuen repo-weiten Fehler. Installation, Ladezustand, registrierte Befehle und Live-Verhalten auf dem Server ungeprüft. Kein Deployment oder Slash-Sync.

## 24.12.2026, 23:03:10 +01:00

- AKTIV – Folgeeintrag zur Zusammenführung vom 24.12.2026 um 22:48:33 +01:00. `gruppensuche` ist in `core/`, `posts/` und `games/` gegliedert. In der Paketwurzel verbleiben drei Python-Dateien. Gemeinsame Sitzungsprüfung für die Spielauswahl und den BDO-Assistenten.
- `games/generic/` stellt die freie Suche bereit. Spielpakete werden über ihre `GAME`-Definition geladen. `games/bdo/` ergänzt Regeln, AP- und Altarwerte, Buttons, Darstellung, Bearbeitung und Assistent. Gemeinsamer Code importiert keine BDO-Module. Bei fehlendem Spielpaket lässt die Gruppensuche dessen gespeicherte Posts unangetastet. Die freie Suche ignoriert versehentlich enthaltene BDO-Werte.
- `/gruppensuche`, `/gs_test`, Config-Namensräume und bestehende Button-IDs bleiben erhalten. Die Umordnung erfordert keinen zusätzlichen Slash-Sync. Der zuvor dokumentierte Wegfall von `/gruppensuche_v2` bleibt bestehen.
- 90 lokale Tests bestanden, darunter isolierter Betrieb ohne BDO mit zusätzlichem Spielpaket. README-Beispiel, Befehlsvergleich, Pakettypen, Ruff, Formatprüfung, Pyrefly und `git diff --check` geprüft. Keine neuen repo-weiten Fehler. Kein Deployment, Live-Test oder Slash-Sync.
