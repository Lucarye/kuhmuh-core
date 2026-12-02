# Payout

- `/payout` zeigt die alphabetische Übersicht mit Profil-Links und jeweils zehn Mitgliedern pro Seite.
- `/payout mitglied:<Mitglied> stufe:<1–10>` speichert eine Stufe dauerhaft. Ohne gespeicherten Wert gilt Stufe 1; Änderungen bleiben auch beim Zykluswechsel erhalten.
- Zugriff haben ausschließlich der Owner und Mitglieder mit der Admin-Rolle. Die Übersicht ist nur für die ausführende Person sichtbar. Eine Admin-Hub-Anbindung ist vorerst zurückgestellt.
- Angezeigt werden Mitglieder mit mindestens einer der im Cog hinterlegten Rollen. Mitglieder, die ausschließlich die Rolle Herdengenosse haben, werden nicht angezeigt, aber ihre Aktivitäten werden mitgezählt.

## Aktivität

Das geladene Logging-Cog zählt Nachrichten, hinzugefügte Reaktionen und Voice-Beitritte getrennt. Channel-Wechsel, entfernte Reaktionen und Bots zählen nicht. Es werden nur Ereignisse während des Betriebs und zum Ereigniszeitpunkt berechtigte Rollen berücksichtigt; weder frühere Ereignisse noch Ausfallzeiten werden nacherfasst.

Der erste neue Zyklus beginnt am 06.12.2026 um 23:59 Uhr in `Europe/Berlin`; danach beginnt alle 14 Tage zur gleichen lokalen Uhrzeit ein neuer Zyklus. Angezeigt werden der laufende und der unmittelbar vorherige Zyklus. Ältere Zähler werden beim nächsten Ereignis, beim Öffnen der Übersicht oder beim Laden des Logging-Cogs entfernt. Zeiträume vor Beginn der Erfassung sind unvollständig.

Das Logging-Cog muss installiert und geladen sein; sonst erscheint ein Hinweis statt der Zähler. Der Bot benötigt den Members-Intent und Zugriff auf die betreffenden Ereignisse. Nach dem Laden aller Cogs den neuen Slash-Command einmalig mit `[p]slash sync 1198649628787212458` synchronisieren.
