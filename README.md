# KuhMuh Core

Red-DiscordBot-Cogs für den KuhMuh-Server (`1198649628787212458`). Dieses Repository enthält die V2-Cogs und die sechs aus `kuhmuh-cogs` übernommenen Pakete.

## Migrierte Cogs

`[p]` steht für das konfigurierte Bot-Präfix. Die vier Slash-Befehle gelten nur für den KuhMuh-Server.

| Paket | Aufruf | Zugriff und Zweck |
| --- | --- | --- |
| [export](export/) | `/export` mit optionalem `format` | Owner-ID, Admin- oder Offiziersrolle. Erstellt eine XLSX-Datei mit Mitgliedern und Rollenrechten. |
| [nachrichteninfo](nachrichteninfo/) | `[p]nachrichteninfo <Link> [--json]` | Bot-Owner. Akzeptiert auch Kanal-ID und Nachrichten-ID als zwei Argumente. |
| [willkommen](willkommen/) | `[p]willkommen_initialisieren` | Red-Admin oder `manage_guild`. Markiert vorhandene Mitglieder ohne Versand. Die Begrüßung selbst reagiert auf Rollenänderungen. |
| [gruppensuche](gruppensuche/) | `/gruppensuche` | Mitglieder mit Schreibrecht im Textkanal. Ersteller, Admins und Offiziere können die Suche verwalten. |
| [gruppensuche_test](gruppensuche_test/) | `/gs_test` | Gleiche Bedienung mit separaten Daten und eigener Testrolle. |
| [gruppenübersicht](gruppenübersicht/) | `/dashboard` mit `bereich` und `aktion` | Admins posten und verschieben das Dashboard. Admins und Offiziere aktualisieren es. |

Der bestehende V2-Cog [groupfinder](groupfinder/) bietet separat `/gruppensuche_v2` an. Das migrierte Dashboard verwendet für LIVE ausschließlich `Gruppensuche` und für TEST ausschließlich `GruppensucheTest`.

## Admin-Hub

Mit `/admin` posten der hinterlegte Owner, Admins oder Offiziere das [Hauptmenü](adminhub/) im aktuellen Textkanal. Beim erneuten Posten ersetzt es das bisherige Panel. Der Hub aktualisiert die gespeicherte Nachricht beim Start und beim Laden oder Entladen freigegebener Cogs. Das Menü ist im Kanal sichtbar. Modulseiten, Eingaben und Antworten erscheinen nur für die Person, die den Button angeklickt hat.

Für jede Aktion gelten zusätzlich die Rechte des jeweiligen Moduls.

| Modul | Aktionen im Hub |
| --- | --- |
| Export | XLSX-Datei mit Mitgliedern und Rollenrechten herunterladen. |
| Nachrichteninfo | Als Bot-Owner eine Nachricht über Link oder ID-Paar untersuchen. Für eine zusätzliche Datei `--json` anhängen. |
| Willkommen | Mit Reds Berechtigung für `[p]willkommen_initialisieren` die Mitgliederhistorie initialisieren. Der Hub fordert vor der Änderung eine Bestätigung an, die nach 60 Sekunden abläuft. |
| Gruppenübersicht | LIVE oder TEST aktualisieren. Admins können das Dashboard über eine Kanalauswahl posten oder verschieben. |

`kuhmuhupdate_v2` behält seine bestehende Modulseite. Die Aufnahme von `gruppensuche` und `gruppensuche_test` bleibt zurückgestellt. Die ursprünglichen Befehle aller sechs Cogs funktionieren weiterhin ohne den Hub.

Bei der Umstellung zuerst den aktualisierten Hub und dann die vier freigegebenen Cogs installieren oder neu laden. Bereits geladene Module erkennt der Hub ebenfalls. Für die neuen Buttons ist kein Slash-Sync erforderlich.

## Lokale Prüfung

Für den in [pyproject.toml](pyproject.toml) und [uv.lock](uv.lock) festgelegten Stand werden Python 3.11 und Red-DiscordBot 3.5.24 verwendet. Die Tests simulieren Discord und nutzen für die Gruppensuche unter anderem Reds JSON-Treiber in einem temporären Verzeichnis.

```sh
uv sync --locked
uv run python -m unittest discover -s tests
```

## Wechsel von V1

1. Red-Daten sichern. Bisherige Repo-Zuordnung, installierte Pakete, geladene Cogs und registrierte Befehle getrennt erfassen. Vor dem Austausch gleichnamige V1-Cogs entladen und die Paketquelle auf den vorgesehenen V2-Stand umstellen. Die vorhandenen Cog-Daten behalten.
2. Beide Suchpakete aus demselben Stand nebeneinander installieren. `gruppensuche_test` benötigt die Dateien von `gruppensuche`, kann aber bei entladenem Live-Cog laufen. Nach Änderungen des gemeinsamen Codes beide geladenen Cogs neu laden. Für jedes Dashboard muss die zugehörige Suche geladen sein.
3. Rollen, Kanalrechte, Mitglieder-Intent und Medienzugriff kontrollieren. Die IDs stehen in [gruppensuche/settings.py](gruppensuche/settings.py), [gruppenübersicht/settings.py](gruppenübersicht/settings.py), [willkommen/settings.py](willkommen/settings.py) und [export/cog.py](export/cog.py). Für den DM-Schalter muss der Bot die jeweilige Opt-out-Rolle verwalten können.
4. Im vorgesehenen Testkanal `/gs_test` und das TEST-Dashboard mit freiwilligen Teilnehmern prüfen. **Der Test postet im aktuellen Kanal.** Rollen-Pings gehen an die Testrolle `1445018518562017373`. Teilnehmer- und Reservisten-Pings sowie Direktnachrichten können echte Mitglieder erreichen. Nach erneutem Laden auch die Buttons eines gespeicherten Posts prüfen.
5. Vor dem Live-Betrieb Stichproben bestehender Suchen, Dashboard-Ziele und Begrüßungshistorien vergleichen. `[p]willkommen_initialisieren` ändert die Historie für viele Mitglieder und ist kein regulärer Migrationsschritt.

Die migrierten Befehlsdefinitionen entsprechen V1. Nur bei tatsächlich geänderten Definitionen und vollständig geladenem Command-Tree manuell mit `[p]slash sync 1198649628787212458` synchronisieren. Ein unvollständiger Guild-Sync kann Befehle und ihre individuellen Berechtigungen entfernen.

Details zu Datenformaten und offenen Betriebsfragen stehen in [Analyse.md](Analyse.md). Das technische Protokoll steht in [Änderungen.md](Änderungen.md).
