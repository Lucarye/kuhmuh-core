# KuhMuh Core

Red-DiscordBot-Cogs für den KuhMuh-Server (`1198649628787212458`). Dieses Repository enthält die V2-Cogs und die sechs aus `kuhmuh-cogs` übernommenen Pakete.

## Migrierte Cogs

`[p]` steht für das konfigurierte Bot-Präfix. Die vier Slash-Befehle gelten nur für den KuhMuh-Server.

| Paket | Aufruf | Zugriff und Zweck |
| --- | --- | --- |
| [export](export/) | `/export` mit optionalem `format` | Owner-ID, Admin- oder Offiziersrolle. Erstellt eine XLSX-Datei mit Mitgliedern und Rollenrechten. |
| [nachrichteninfo](nachrichteninfo/) | `[p]nachrichteninfo <Link> [--json]` | Bot-Owner. Akzeptiert auch Kanal-ID und Nachrichten-ID als zwei Argumente. |
| [willkommen](willkommen/) | `[p]willkommen_initialisieren` | Red-Admin oder `manage_guild`. Markiert vorhandene Mitglieder ohne Versand. Die Begrüßung selbst reagiert auf Rollenänderungen. |
| [gruppensuche](gruppensuche/) | `/gruppensuche` | Mitglieder mit Schreibrecht im Live-Kanal `1486128654332203140`. Ersteller, Admins und Offiziere können die Suche verwalten. |
| [gruppensuche_test](gruppensuche_test/) | `/gs_test` | Gleiche Bedienung mit separaten Daten und eigener Testrolle. |
| [gruppenübersicht](gruppenübersicht/) | `/dashboard` mit `bereich` und `aktion` | Admins posten und verschieben das Dashboard. Admins und Offiziere aktualisieren es. |

## Gruppensuche

`/gruppensuche` öffnet eine private Spielauswahl. Der Live-Cog prüft beim Start und vor dem Veröffentlichen das Schreibrecht und den in [settings.py](gruppensuche/settings.py) hinterlegten Kanal `1486128654332203140`. Vorhandene Posts bleiben über ihre Buttons im ursprünglichen Kanal bedienbar. `/gs_test` nutzt dieselbe Auswahl im aktuellen beschreibbaren Textkanal mit eigenen Daten. Das Dashboard liest LIVE aus `Gruppensuche` und TEST aus `GruppensucheTest`.

- **Generisch** fragt nach Titel und Plätzen. Spiel oder Aktivität und Hinweise sind optional. Der Ersteller kann selbst beitreten. Freie Gruppen benötigen keine AP, lösen keine Rollen-Pings aus und bleiben bis zum manuellen Schließen oder Löschen offen. Das Dashboard zeigt sie unter „Gruppen ohne Termin“.
- **Black Desert Online** öffnet die bisherigen Vorlagen für Muhhelfer, Gruppenspots, Pila Fe, Altar des Blutes und Atoraxxion. Der Ersteller belegt wie bisher einen Platz. Die Termin-, AP- und Rollenregeln der jeweiligen Vorlage gelten weiter.

Ist die Gruppe voll, setzen „Beitreten“ und „Ich bin dabei“ das Mitglied auf die automatische Warteliste. Bei Austritt, Wechsel eines Teilnehmers in die Reserve oder Vergrößerung der Gruppe rücken Wartende in Anmeldereihenfolge nach. „Abmelden“ bzw. „Verlassen“ beendet auch einen Warteplatz. Der BDO-Button „Reservist“ bleibt freiwillig. Diese Personen rücken erst dann automatisch nach, wenn sie sich anschließend bei voller Gruppe über „Ich bin dabei“ auf die Warteliste setzen lassen. „Ping Reservisten“ erreicht nur die freiwillige Reserve.

### Aufbau

Im Hauptordner liegen der Cog-Einstieg, die Basisklasse, gemeinsame Einstellungen und die Paketmetadaten.

| Ordner | Aufgabe |
| --- | --- |
| [core/](gruppensuche/core/) | Zugriff, Teilnahme, Warteliste und Zeitberechnungen |
| [posts/](gruppensuche/posts/) | Veröffentlichung, gemeinsame Buttons, Anzeige und Benachrichtigungen |
| [games/](gruppensuche/games/) | Katalog, Spielauswahl, Vorlagen und Standardregeln |
| [games/generic/](gruppensuche/games/generic/) | Freie Suche und wiederverwendbares Formular für einfache Spiele |
| [games/bdo/](gruppensuche/games/bdo/) | Kategorien, Rollen, AP, Altarstufen, eigene Buttons und [Assistent](gruppensuche/games/bdo/wizard/) |

### Ein Spiel ergänzen

Pro Spiel reicht ein eigenes Python-Paket direkt unter `games/`. Beim Laden erkennt der [Katalog](gruppensuche/games/__init__.py) die Spielordner mit `__init__.py` automatisch. Das folgende Beispiel zeigt den vollständigen Inhalt von `gruppensuche/games/beispiel/__init__.py`. Es ist nur ein Beispiel und erscheint im ausgelieferten Menü nicht.

```python
from ..template import Game, SearchTemplate

GAME = Game(
    "beispiel",
    "Beispielspiel",
    "Duo oder Raid organisieren",
    templates=(
        SearchTemplate("duo", "Duo", default_slots=2, max_slots=2),
        SearchTemplate("raid", "Raid", default_slots=8),
    ),
)
```

Bei einer Vorlage öffnet sich direkt das Formular, bei mehreren zunächst eine Vorlagenauswahl. Die [Vorlagendefinition](gruppensuche/games/template.py) prüft eindeutige Schlüssel und die Grenzen der Discord-Auswahl. Spiel- und Vorlagenschlüssel für gespeicherte Suchen stabil halten. Bei Änderungen beide Suchpakete aus demselben Stand installieren und die geladenen Cogs neu laden.

Für Sonderregeln kann ein Spiel [GameRules](gruppensuche/games/rules.py) erweitern und die Instanz über `rules` an `Game` übergeben. So ergänzt [BDO](gruppensuche/games/bdo/rules.py) unter anderem Teilnehmerwerte, Buttons und die Anzeige im Post. Ein eigener Assistent startet über `open_wizard`. Freie Suche, Spielauswahl und gemeinsame Dienste benötigen keine Imports aus einzelnen Spielpaketen.

Bei fehlendem Spielpaket lässt die Gruppensuche dessen gespeicherte Posts unangetastet. Nach Wiederherstellung des Pakets und Neuladen können die Buttons wieder registriert werden. Frühere BDO-Posts ohne `game_key` werden über ihre bisherige Kategorie erkannt.

### Wechsel vom separaten Groupfinder

1. Im laufenden Red zuerst Repo-Zuordnung, installierte Pakete, geladene Cogs und registrierte Befehle prüfen. Offene Suchen aus `groupfinder` vorher abschließen oder deren Stand sichern und über `/gruppensuche` neu anlegen. Der bisherige Groupfinder hielt sie nur im Arbeitsspeicher. Sein Zustand geht beim Entladen verloren.
2. Falls vorhanden, den alten `groupfinder` entladen und seine automatische Ladung prüfen. Die aktualisierten Pakete `gruppensuche`, `gruppensuche_test` und `gruppenübersicht` installieren bzw. neu laden. Die gespeicherten Daten der beiden Gruppensuchen behalten.
3. Den lokalen Command-Tree auf Vollständigkeit prüfen. Sobald alle vorgesehenen Cogs geladen sind, den geänderten Befehlsbestand manuell mit `[p]slash sync 1198649628787212458` synchronisieren. **Dabei wird `/gruppensuche_v2` einschließlich seiner individuellen Discord-Berechtigungen dauerhaft entfernt.** `/gruppensuche` und `/gs_test` behalten ihre Definitionen.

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
3. Rollen, Kanalrechte, Mitglieder-Intent und Medienzugriff kontrollieren. Die IDs stehen in [gruppensuche/settings.py](gruppensuche/settings.py), [gruppensuche/games/bdo/settings.py](gruppensuche/games/bdo/settings.py), [gruppenübersicht/settings.py](gruppenübersicht/settings.py), [willkommen/settings.py](willkommen/settings.py) und [export/cog.py](export/cog.py). Für den DM-Schalter muss der Bot die jeweilige Opt-out-Rolle verwalten können.
4. Im vorgesehenen Testkanal `/gs_test` und das TEST-Dashboard mit freiwilligen Teilnehmern prüfen. **Der Test postet im aktuellen Kanal.** Rollen-Pings gehen an die Testrolle `1445018518562017373`. Teilnehmer- und Reservisten-Pings sowie Direktnachrichten können echte Mitglieder erreichen. Nach erneutem Laden auch die Buttons eines gespeicherten Posts prüfen.
5. Vor dem Live-Betrieb Stichproben bestehender Suchen, Dashboard-Ziele und Begrüßungshistorien vergleichen. `[p]willkommen_initialisieren` ändert die Historie für viele Mitglieder und ist kein regulärer Migrationsschritt.

Die sechs migrierten Befehlsdefinitionen entsprechen V1. Für den separaten V2-Befehl gilt der oben beschriebene Wechsel vom Groupfinder. Nur bei tatsächlich geänderten Definitionen und vollständig geladenem Command-Tree manuell mit `[p]slash sync 1198649628787212458` synchronisieren. Ein unvollständiger Guild-Sync kann Befehle und ihre individuellen Berechtigungen entfernen.

Details zu Datenformaten und offenen Betriebsfragen stehen in [Analyse.md](Analyse.md). Das technische Protokoll steht in [Änderungen.md](Änderungen.md).
