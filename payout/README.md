# Payout

- `/payout` zeigt die alphabetische Übersicht mit anklickbaren Profil-Mentions und jeweils zehn Mitgliedern pro Seite, ohne Benachrichtigungen auszulösen.
- Die Nachricht bleibt im Kanal stehen, ist aber eine Momentaufnahme. Die Seitenbuttons laufen drei Minuten nach der letzten Interaktion ab und überleben keinen Bot-Neustart; nach dem Neuladen des Cogs ist ihre Funktion nicht garantiert. Danach `/payout` erneut aufrufen.
- `/payout mitglied:<Mitglied> stufe:<1–10>` speichert eine Stufe dauerhaft. Ohne gespeicherten Wert gilt Stufe 1; Änderungen bleiben auch beim Zykluswechsel erhalten.
- Den Befehl und die Seitensteuerung dürfen ausschließlich der Owner und Mitglieder mit der Admin-Rolle bedienen. Die Übersicht ist für alle sichtbar, die den Kanal lesen können. Eine Admin-Hub-Anbindung ist vorerst zurückgestellt.
- Angezeigt werden Mitglieder mit mindestens einer der im Cog hinterlegten Rollen. Mitglieder, die ausschließlich die Rolle Herdengenosse haben, werden nicht angezeigt, aber ihre Aktivitäten werden mitgezählt.

## Aktivität

Das geladene Logging-Cog zählt Nachrichten, hinzugefügte Reaktionen und Voice-Beitritte getrennt. Channel-Wechsel, entfernte Reaktionen und Bots zählen nicht. Es werden nur Ereignisse während des Betriebs und zum Ereigniszeitpunkt berechtigte Rollen berücksichtigt; weder frühere Ereignisse noch Ausfallzeiten werden nacherfasst.

Der erste neue Zyklus beginnt am 06.12.2026 um 23:59 Uhr in `Europe/Berlin`; danach beginnt alle 14 Tage zur gleichen lokalen Uhrzeit ein neuer Zyklus. Angezeigt werden der laufende und der unmittelbar vorherige Zyklus. Ältere Zähler werden beim nächsten Ereignis, beim Öffnen der Übersicht oder beim Laden des Logging-Cogs entfernt. Zeiträume vor Beginn der Erfassung sind unvollständig.

Das Logging-Cog muss installiert und geladen sein; sonst erscheint ein Hinweis statt der Zähler. Der Bot benötigt den Members-Intent und Zugriff auf die betreffenden Ereignisse. Nach dem Laden aller Cogs den neuen Slash-Command einmalig mit `[p]slash sync 1198649628787212458` synchronisieren.
