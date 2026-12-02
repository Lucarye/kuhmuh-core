# Payout

- `/payout` zeigt die alphabetische Übersicht mit anklickbaren Profil-Mentions und jeweils zehn Mitgliedern pro Seite, ohne Benachrichtigungen auszulösen.
- Die Übersicht und ihre Seitenbuttons bleiben auch nach einem Bot-Neustart nutzbar. Die Anzeige ist eine Momentaufnahme und wird beim Blättern aktualisiert.
- Serverweit wird eine Übersicht verwaltet: Ein erneuter `/payout`-Aufruf ohne Optionen ersetzt die bisherige Nachricht, auch in einem anderen Channel. Bereits vor dieser Funktion gepostete Übersichten müssen einmalig manuell gelöscht werden.
- `/payout mitglied:<Mitglied> stufe:<1–10>` speichert eine Stufe dauerhaft. Ohne gespeicherten Wert gilt Stufe 1; Änderungen bleiben auch beim Zykluswechsel erhalten.
- Den Zugriff auf `/payout` – einschließlich des Änderns von Stufen – steuern die Discord-Server-Integrationen. In der öffentlichen Übersicht können alle mit Zugriff auf den Channel blättern; Discord-Command-Berechtigungen gelten nicht für Buttons. Eine Admin-Hub-Anbindung ist vorerst zurückgestellt.
- Angezeigt werden Mitglieder mit mindestens einer der im Cog hinterlegten Rollen. Mitglieder, die ausschließlich die Rolle Herdengenosse haben, werden nicht angezeigt, aber ihre Aktivitäten werden mitgezählt.

## Aktivität

Das geladene Logging-Cog zählt Nachrichten, hinzugefügte Reaktionen und Voice-Beitritte getrennt. Channel-Wechsel, entfernte Reaktionen und Bots zählen nicht. Die laufende Erfassung berücksichtigt nur Ereignisse während des Betriebs und zum Ereigniszeitpunkt berechtigte Rollen; Ausfallzeiten werden nicht nacherfasst.

Der erste neue Zyklus beginnt am 06.12.2026 um 23:59 Uhr in `Europe/Berlin`; danach beginnt alle 14 Tage zur gleichen lokalen Uhrzeit ein neuer Zyklus. Angezeigt werden der laufende und der unmittelbar vorherige Zyklus. Ältere Zähler werden beim nächsten Ereignis, beim Öffnen der Übersicht oder beim Laden des Logging-Cogs entfernt. Zeiträume vor Beginn der Erfassung sind unvollständig.

## Historische Werte

Bereits importierte Reaktionen und Voice-Beitritte ab 22.11.2026, 23:59 Uhr bleiben in den gespeicherten Zählern erhalten und sind in der Übersicht gekennzeichnet. Die historischen Werte berücksichtigen die zum Importzeitpunkt vorhandenen Mitglieder außer Bots, unabhängig von ihren Rollen. Nachrichten wurden nicht rückwirkend gezählt.

Fehlende, gelöschte oder erst nach Beginn der laufenden Erfassung gepostete Logs können Lücken verursachen. Die einmalige Importfunktion wurde entfernt.

Das Logging-Cog muss installiert und geladen sein; sonst erscheint ein Hinweis statt der Zähler. Der Bot benötigt den Members-Intent und Zugriff auf die betreffenden Ereignisse.
