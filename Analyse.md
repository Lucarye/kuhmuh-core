# Analyse V2

Stand: 2026-09-27

## 1. Geltungsbereich

Diese Datei dokumentiert ausschließlich den Ist-Stand des V2-Repositoryteils (`V2/`). V1 wird hier nicht mitgeführt; der V1-Ist-Stand steht in [`../V1/Analyse.md`](../V1/Analyse.md).

Der gemeinsame Stand vor der Repo-Trennung (27.09.2026) steht weiterhin im Archiv unter [`../Analyse.md`](../Analyse.md). Dort dokumentierte V2-Cogs, Architekturentscheidungen und offene Punkte (u. a. `V2/groupfinder`, `V2/logging`, `V2/adminhub`, `V2/kuhmuhupdate_v2`) gelten bis zum Trennungszeitpunkt unverändert fort und werden hier nicht erneut kopiert.

## 2. Fortführung

Ab dem Trennungszeitpunkt werden neue V2-spezifische Analyseergebnisse, Abweichungen und offene Entscheidungen ausschließlich hier ergänzt. Bestehende Einträge werden nicht gelöscht oder stillschweigend überschrieben.

## 3. Offene Punkte (übernommen aus dem Archiv)

- `V2/groupfinder` ist als MVP gekennzeichnet und noch keine vollständige Funktionsparität zu V1.
- `V2/main.py`, `V2/README.md` und `V2/requirements.txt` sind bislang leer.
- `V2/adminhub` benötigt für jede Aufnahme eines Cogs weiterhin das ausdrückliche Opt-in `ADMIN_HUB_ENABLED = True`.

## 4. Migration der sechs Cogs am 24.12.2026

Der Vergleich bezieht sich auf den V1-Quellstand `c623005` und den V2-Ausgangsstand `586a980`. Die [README](README.md) beschreibt nun die Pakete und die Umstellung. Die bisherigen V2-Cogs bleiben unverändert.

### Geprüfter Quellstand

- Reds Downloader erkennt `export`, `nachrichteninfo`, `willkommen`, `gruppenübersicht`, `gruppensuche` und `gruppensuche_test` anhand ihrer Metadaten als Cogs. Die Aufnahme aller sechs in den Admin-Hub ist bewusst zurückgestellt.
- Ein isolierter Import beider Stände ergab für `/export`, `/dashboard`, `/gruppensuche` und `/gs_test` dieselben Namen, Beschreibungen, Guild-IDs, Optionstypen, Pflichtfelder und Auswahlwerte. Die Namen, Aliase und Parameter der beiden Präfixbefehle stimmen ebenfalls überein.
- Die Suchvarianten teilen sich Assistent, Bearbeitung, Anzeige, Teilnahme, Speicherung und Benachrichtigungen. Der Test-Cog lädt die gemeinsamen Python-Dateien im eigenen Modulnamensraum. Der bestehende `groupfinder` mit `/gruppensuche_v2` bleibt ein separates Angebot. Eine Zusammenführung oder Abschaltung ist offen.
- Der Vergleich aller `*.py` direkt in den sechs Paketverzeichnissen ergibt 17.593 Zeilen in V1 und 6.983 in V2. Tests, Metadaten und Dokumentation sind ausgeklammert.

### Daten und Betrieb

| Red-Cog | Config-ID | Fortgeführte Daten |
| --- | --- | --- |
| `Gruppensuche`, `GruppensucheTest` | `935771234123` | Pro Cog und Guild getrennte `searches` mit Nachrichten-ID als Schlüssel, eigene persistente Buttons je Post |
| `Gruppenübersicht` | `935771234124` | Kanal- und Nachrichten-ID je Dashboard, persistenter DM-Schalter für Live und Test |
| `Willkommen` | `0x4B55484D554857` | Mitgliederhistorie in `welcome_users` und Zustand der letzten Begrüßung |

- Die Suche liest alte `waitlist`-, AP- und Altar-Felder ein. Erst beim nächsten Speichern des betreffenden Posts ersetzen die entsprechenden Reservistenfelder diese Schlüssel. Der ursprüngliche Erstellungszeitpunkt dient als Bezug für relative Startzeiten. Bei einer Terminänderung wird zusätzlich `start_reference` gesetzt.
- Das Dashboard entfernt eine Suchreferenz erst, wenn Discord die fehlende Nachricht erneut mit Code `10008` bestätigt, mindestens 15 Minuten vergangen sind und sich der geprüfte Datensatz nicht geändert hat. Fehlender Zugriff allein löst keine Bereinigung aus.
- Der DM-Verzicht folgt den jeweiligen Dashboard-Rollen für Live und Test. Die Rollen-Pings von `/gs_test` verwenden auch bei übernommenen Posts die Testrolle. Details und Hinweise zu echten Nutzerbenachrichtigungen stehen in der README.
- Im Export bleiben Rollen-IDs als Text erhalten. Doppelte Berechtigungsaliase werden zusammengefasst. Wer Spalten positionsabhängig auswertet, sollte die Zuordnung vor der Umstellung prüfen.

### Grenzen der Prüfung

Die lokale Umgebung verwendet Python 3.11.9 und das in V2 fixierte Red 3.5.24. Die in `AGENTS.md` genannte Version 3.5.22 wurde nicht separat getestet. Alle 61 lokalen Tests bestanden. Gegenüber dem unveränderten V2-Ausgangsstand kamen bei Ruff und Pyrefly keine neuen Fehler hinzu. Repo-weit bestehen weiterhin 82 Ruff-Befunde und 48 Pyrefly-Fehler.

Installierte Pakete und ihre Repo-Zuordnung, Red-Ladezustand, tatsächlich registrierte Discord-Befehle und Laufzeitverhalten auf dem Server sind ungeprüft. Insbesondere fehlen ein Test mit produktiven Daten, eine Kontrolle der Rollen- und Kanalrechte sowie der Abruf der Willkommensmedien. Es gab weder ein Deployment noch einen Slash-Sync.

## 5. Admin-Hub auf Basis von `ee18977` am 24.12.2026

Die Zurückstellung aus Abschnitt 4 gilt weiterhin für `gruppensuche` und `gruppensuche_test`. Für `export`, `nachrichteninfo`, `willkommen` und `gruppenübersicht` wurde die Aufnahme ausdrücklich freigegeben. Neben den vier neuen Seiten bleibt die bestehende Seite von `kuhmuhupdate_v2` verfügbar, wenn der Cog geladen ist.

Der Hub prüft beim Öffnen einer Seite und bei Aktionen den Server, die Hub-Rollen, den Red-Ladezustand und die jeweiligen Modulrechte. Der Zugriff auf Nachrichteninfo ist dem Bot-Owner vorbehalten. Für die Willkommenshistorie wertet Red die Regeln des Präfixbefehls mit der klickenden Person als Autor aus. Die Bestätigung im Hub gilt 60 Sekunden und kann einmal verwendet werden. Das Dashboard aktualisiert den gespeicherten Bereich oder wird nach ausdrücklicher Kanalauswahl durch einen Admin platziert.

Beim Laden und Entladen gleicht der Hub die Modulliste seiner gespeicherten Nachricht ab. Detailseiten erscheinen privat. Eine entladene oder ersetzte Cog-Instanz kann über ihre alten Aktionsbuttons keine neue Aktion starten. Die vorhandenen Konfigurationsschlüssel bleiben erhalten.

Die sieben Befehlsdefinitionen der sechs migrierten Cogs und von `adminhub` stimmen mit dem Migrationsstand überein. Alle vier freigegebenen Cogs ließen sich ohne Hub importieren. Lokal bestanden 74 Tests, davon 14 für den Hub. Die 28 geprüften Python-Dateien bestanden Ruff und Pyrefly ohne Fehler. Der Vergleich mit `ee18977` ergab repo-weit 77 statt 82 Ruff-Befunde und 42 statt 48 Pyrefly-Fehler. Es kamen keine neuen Fehler hinzu.

Offen bleibt die Prüfung auf dem Server mit den dortigen Rollen, Discord-Integrationsrechten und der gespeicherten Panel-Nachricht. Die lokale Prüfung hat keine Discord-Nachrichten verändert.

## 6. Zusammenführung der Gruppensuchen auf Basis von `d535e15` am 24.12.2026

### Bestand und Umstellung

Auf dem Ausgangsstand registrierte `groupfinder` den Guild-Befehl `/gruppensuche_v2` mit den Optionen `content_key`, `slots` und `title`. Für LIVE galt der Kanal `1486128654332203140` ohne zusätzliche Rollenbeschränkung. Der Groupfinder hielt den Suchzustand in einem Python-Dictionary. Eine neue Repository-Instanz hatte keinen Zugriff auf die Suche der vorherigen Instanz. Vor dem Entladen sind laufende Suchen abzuschließen oder für eine Neuerstellung zu sichern.

Der Branch `feature/groupfinder-gruppensuche` führt die Funktionalität in `gruppensuche` zusammen. Der separate Paketordner entfällt im Arbeitsbaum. Die vorherige parallele Verfügbarkeit beider Live-Befehle aus Abschnitt 4 gilt hier nicht mehr. Die Definitionen von `/gruppensuche` und `/gs_test` bleiben stabil. Die individuelle Discord-Konfiguration von `/gruppensuche_v2` geht bei seiner Entfernung durch den nächsten vollständigen manuellen Guild-Sync verloren.

### Vorlagen, Zugriff und Daten

Der Spielkatalog enthält eine freie Suche und den BDO-Assistenten mit fünf Kategorien. Einfache Spiele verwenden eine oder mehrere `SearchTemplate`-Vorlagen. Ein eigener Assistent wird über `open_wizard` eingetragen. Beide Wege nutzen dieselbe Veröffentlichung und Platzvergabe. Eine weitere Spielauswahl mit zwei Vorlagen ist im Test abgedeckt. Die Einrichtung erfolgt im Code. Die Aufnahme beider Such-Cogs in den Admin-Hub bleibt zurückgestellt.

Für neue Live-Posts prüft der Cog den bisherigen Groupfinder-Kanal und das Schreibrecht beim Öffnen und vor der Veröffentlichung. Bestehende Posts bleiben an ihre gespeicherten Kanäle gebunden. `/gs_test` verwendet den aktuellen beschreibbaren Textkanal und bei BDO die Testrolle. Der bisherige Groupfinder-Testkontext unter `/gruppensuche_v2` entfällt.

Die Red-Konfigurationen von `Gruppensuche` und `GruppensucheTest` behalten den Identifier `935771234123` und ihre getrennten Namensräume. Die Button-IDs bestehender BDO-Posts bleiben erhalten. Neue freie Suchen tragen `category="quick"`, Spiel- und Vorlagenschlüssel und eine gespeicherte Beschriftung. Sie haben keinen festen Termin. Bis zum manuellen Schließen erscheinen sie im jeweiligen Dashboard unter „Gruppen ohne Termin“. Der Ersteller einer freien Suche kann selbst beitreten.

`reservists` bleibt die Liste der angemeldeten Personen ohne aktiven Platz. Nur die geordnete Teilmenge `auto_queue` rückt bei freien Plätzen nach. Alte `waitlist`- und `reservists`-Einträge gelten ohne diesen Zusatz als freiwillige Reserve. Wechsel übernehmen AP und Altarstufe. Der Reservisten-Ping berücksichtigt nur freiwillig Eingetragene.

### Nachweise und offene Betriebsprüfung

Lokal bestanden 85 Tests mit Python 3.11.9 und Red 3.5.24. Ein zusätzlicher Prüflauf mit je 10.000 simulierten Aktionen für freie Suchen und Altar prüfte Kapazität, Reihenfolge, eindeutige Belegung und gespeicherte Werte. Das Beispiel im README, dessen lokale Links und die drei Red-Pakettypen wurden geprüft. Ruff, Formatprüfung und Pyrefly meldeten in den 38 geprüften Dateien keine Fehler. Gegenüber `d535e15` gingen die repo-weiten Ruff-Befunde von 77 auf 17 und die Pyrefly-Fehler von 42 auf 29 zurück. Es kam kein neuer Fehler hinzu.

Für den Server sind Paketquellen und Installation, Red-Ladezustand, registrierte Discord-Befehle, Integrationsrechte und Laufzeitverhalten weiter offen. Weder Deployment noch Synchronisation wurden ausgeführt. Die Schritte für den Wechsel stehen im [README](README.md).

## 7. Spielpakete und gemeinsamer Kern am 24.12.2026

Der Arbeitsstand aus Abschnitt 6 wurde im selben Branch weiter aufgeteilt. Von zuvor 25 Python-Dateien im Hauptordner bleiben `__init__.py`, `base.py` und `settings.py`. `core/` enthält Zugriff, Teilnahme, Warteliste und Zeitberechnungen. `posts/` übernimmt Veröffentlichung, gemeinsame Darstellung, Buttons und Benachrichtigungen.

`games/generic/` stellt die freie Suche und das Standardformular. Der Katalog lädt weitere Python-Unterpakete in `games/` mit einer exportierten `GAME`-Definition. Für einfache Spiele reichen Vorlagen. BDO ergänzt die gemeinsamen Klassen `GameRules`, `PublicPostView` und `SessionView` durch eigene Regeln, Buttons und Assistentenschritte in `games/bdo/`. AP, Altarstufen, Ping-Rollen und BDO-Kategorien liegen dort. Beide Such-Cogs verwenden jeweils ihren eigenen Katalog im eigenen Modulnamensraum.

Die Auswahl gespeicherter Posts erfolgt vorrangig über `game_key`. Bei älteren Datensätzen ohne Schlüssel ist die bisherige Kategorie maßgeblich. Eine Kategorie darf nur einem Spiel zugeordnet werden. Fehlt das zugehörige Spiel, überspringt die Gruppensuche dessen Datensätze beim Registrieren von Buttons und bei der Terminprüfung. Der Test mit entfernter Erweiterung bestätigte, dass die Daten dabei unverändert bleiben und nach Rückkehr des Spiels wieder verwendbar sind.

Die statische Prüfung fand außerhalb von `games/bdo/` keine BDO-Imports im Paket `gruppensuche`. Eine isolierte Kopie ohne BDO lud LIVE und TEST mit einer freien Suche und einem neuen Beispielspiel. Veröffentlichen und Nachrücken funktionierten mit simuliertem Discord. Das Paketbeispiel im README wurde zusätzlich mit BDO in beiden Namensräumen geprüft.

Im Vergleich mit dem Stand vor der Umordnung blieben die 57 bisherigen Einstellungen, die Schrittfolgen für elf BDO-Varianten und 35 von 36 Beispielposts gleich. Bei einem künstlichen Mischdatensatz zeigt die freie Suche jetzt keine fremden AP-Werte mehr an. Alle 90 Tests bestanden. Ruff, Formatprüfung und Pyrefly ergaben in den 47 geprüften Dateien keine Fehler. Die externen Befehlsdefinitionen und die offenen Betriebsprüfungen aus Abschnitt 6 bleiben unverändert.
