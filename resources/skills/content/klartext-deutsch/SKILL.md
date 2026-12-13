---
id: klartext-deutsch
aliases: [klartext-deutsch]
name: "Klartext Deutsch — modernes, souveränes Geschäftsdeutsch für jeden Text"
category: content
description: Sprachpass für jeden deutschen Text, der an Leser geht (Angebot, Deck, Mail, Bericht, Post) — klar und direkt wie ein kompetenter Partner im Gespräch, ohne KI-Stakkato, inflationäre Antithesen, Kalenderweisheiten und holprige Anglizismen; Fakten, Zahlen und Struktur bleiben exakt, Headlines nennen den Nutzen. Mit Prüfskript.
triggers: [deutscher text, auf deutsch, text überarbeiten, sprachlich überarbeiten, angebotstext, geschäftsdeutsch, klartext, korrekturlesen, klingt nach KI, KI-Stil, deutsch glätten, folientext, deutsche mail, deutsche version]
tags: [writing, german, style, anti-slop, proposals, decks]
related: ["[[plain-english]]", "[[communication-architecture]]", "[[proposal-challenger]]"]
status: active
version: 1
created: 2026-12-12
updated: 2026-12-12
scripts: [scripts/text_check.py]
---

# Klartext Deutsch

**Contract**
- **Input:** ein deutscher Text, der an einen Leser geht: Angebot, Folientext, Mail, Bericht, Memo, LinkedIn-Post, Konzept. Entweder fremder Text zum Überarbeiten oder der eigene Entwurf vor der Übergabe.
- **Output:** der überarbeitete Text an seinem Zielort (neue Version in `output/`, nie überschreiben) und eine Prüfzeile mit den Treffern von `scripts/text_check.py` vorher und nachher.
- **Allowed tools/artifacts:** Lesen, Schreiben, `scripts/text_check.py`.
- **Done when:** jede Prüfregel unten ist abgearbeitet, `text_check.py` zeigt nur noch begründete Treffer (Scope-Verneinungen, bewusst kurze Sätze), der Zahlenabgleich mit `--compare` ist leer oder jede Abweichung ist gewollt, und Fakten, Zahlen, Preise, Pakete und Struktur entsprechen dem Original.

**Triggers/Context**
- **Immer** (Charter §2, Sprachpass): bei jedem deutschen Text, den jemand anderes als der Principal im Chat liest. Das gilt für Deliverables, Decks, Angebote, Mails, Posts und Berichte, auch wenn niemand ausdrücklich darum bittet.
- Nicht für: das Gespräch mit dem Principal (dafür gilt Soul.md), Code, Zitate und eingelesene Texte (Quellen werden zitiert, nie umformuliert), wörtlich übernommene Vertragstexte.
- Englische Texte: [[plain-english]].

**Core Blueprint**

*Ton und Haltung*
1. Schreib so, wie ein kompetenter Partner im Kundengespräch redet: klar, konkret, ohne Marketing-Pathos. Leser sind Geschäftsführung und Fachbereich eines deutschen Industrieunternehmens (Mittelstand), du schreibst auf Augenhöhe.
2. **Anrede:** Standard ist „ihr/euer/euch", kleingeschrieben. „Sie" nur, wenn der Empfänger gesiezt wird; dann durchgehend. Die Form des vorliegenden Texts oder der bisherigen Korrespondenz gilt.
3. **Rhythmus:** flüssige, abwechslungsreiche Sätze. Zusammengehörige Gedanken verbindest du mit Komma, Relativsatz oder Konjunktion. Richtwert 8 bis 22 Wörter pro Satz, gemischt.

*Verbote*

4. **Kein KI-Stakkato.** Keine künstlich dramatischen Zwei- oder Drei-Wort-Sätze („Wissen sichern. Jetzt."). Keine Sätze, die nur für den Effekt mit „Und" beginnen („Das Team bestätigt. Und das System lernt mit."). Keine Doppel-Headlines aus zwei Kurzsätzen.
5. **Antithesen auf ein Minimum.** „Nicht X, sondern Y", „X statt Y", „kein X, sondern Y", „Wir behaupten nicht, wir messen" höchstens einmal pro Seite oder Folie. Sag direkt, was wir tun. **Ausnahme:** Eine Verneinung bleibt, wenn sie eine Zusage oder einen Umfang festlegt („Das System gibt nichts frei", „Konzept, kein Aufbau", „Keine Zusage ohne Freigabe").
6. **Keine Kalenderweisheiten.** Streichen oder auf den Fall konkretisieren. Beispiele: „Technologie allein verändert nichts", „Veränderung ist eine Frage der Menschen", „im alten Denkrahmen", „Der Mensch steht im Mittelpunkt", „Daten sind das neue Öl", „Gemeinsam mehr erreichen". Konkret heißt: „In diesem Projekt heißt das: Regelwerk, Rollen und Plattform entstehen zusammen."
7. **Keine holprigen Übersetzungen.** Wörtliche Anglizismen ersetzt du durch idiomatisches Deutsch:

   | statt | besser |
   |---|---|
   | euer Unterschied | euer Alleinstellungsmerkmal |
   | trägt (= erlaubt) | erlaubt, reicht aus |
   | erlebbar machen | greifbar machen, zeigen |
   | Sinn machen | sinnvoll sein |
   | adressieren (ein Problem) | angehen, lösen |
   | realisieren (= merken) | erkennen, bemerken |
   | Mehrwert liefern | Nutzen bringen |
   | Learnings, Insights | Erkenntnisse |
   | challengen | hinterfragen |
   | committen | zusagen |
   | proaktiv | frühzeitig, von sich aus |
   | Impact | Wirkung |
   | in 2027 | 2027, im Jahr 2027 |
   | am Ende des Tages | letztlich |
   | zahlt ein auf | hilft bei, stärkt |

   Englisch bleiben nur Fachbegriffe, die in der deutschen IT-Praxis üblich sind (Sandbox, MVP, Governance, Cloud, API, Go/No-Go, Time & Material) und Begriffe, die der Text als Namen eingeführt hat (z. B. „Knowledge Layer").
8. **Kein Marketing-Pathos:** revolutionär, nahtlos, ganzheitlich, Game Changer, maßgeschneidert, Reise (im übertragenen Sinn), spannend, innovativ, „auf das nächste Level heben".
9. **Typografie:** Gedankenstriche als Stilmittel höchstens einmal pro Seite, lieber Komma oder Punkt. Bindestrich-Bereiche (KW 4–6) sind kein Stilmittel. Fett nur für Einstiegswörter einer Aufzählung oder eine Kernzahl.

*Headlines*

10. Jede Headline ist ein Aussagesatz mit konkretem Nutzen statt einer Werbefloskel („In drei Wochen wisst ihr, ob es geht und was es kostet" statt „Discovery & Architektur").
11. Eine Headline verspricht keine Zahl und kein Ergebnis, das der Text nicht belegt, und widerspricht nicht dem Rest der Seite. Bei Simulationen oder Beispieldaten bleibt der Konjunktiv („So könnte …").
12. Die Headline passt in den Platz. Folien auf 16:9 mit 28 pt haben meist eine Zeile, das sind etwa 55 bis 60 Zeichen. Prüf das, bevor du sie lieferst.

*Was unverändert bleibt*

13. Alle fachlichen Inhalte, Zahlen, Preise, Daten, Pakete, Namen und die Struktur (Reihenfolge, Abschnitte, Folien) bleiben exakt. Kürzen darfst du, wo der Text aufgebläht ist.
14. Feste Begriffe bleiben: Produktnamen, eingeführte Fachbegriffe und alles, was in Grafiken, Screenshots oder Tabellenköpfen steht. Der Fließtext muss zu den Grafiken passen.
15. Vertraglich wirksame Formulierungen deutest du nicht um („bleiben bei euch" ist nicht „gehören euch", „Indikation" ist nicht „Festpreis").

*Vorgehen*

16. Original lesen, feste Begriffe und alle Zahlen notieren.
17. Abschnitt für Abschnitt überarbeiten, Headlines zuletzt.
18. Prüfen: `python3 resources/skills/content/klartext-deutsch/scripts/text_check.py --lang de NEU.md --compare ORIGINAL.md`. Jeden Treffer abarbeiten: streichen, umformulieren oder begründet stehen lassen. Der Zahlenabgleich zählt jede Zahl und muss leer sein oder nur gewollte Abweichungen zeigen. Vertauschte Werte (zwei Preise tauschen den Platz) erkennt er nicht: Preise, Daten und Zuordnungen liest du gegen das Original. Bei neu geschriebenem Text entfällt `--compare`.
19. Neue konkrete Inhalte, die du beim Konkretisieren ergänzt hast, nennst du bei der Übergabe ausdrücklich, damit der Principal sie streichen kann.
20. Übergabe mit der Zielgruppen-Zeile („Written for: …") und einer Prüfzeile, z. B. „text_check: 14 → 3 Treffer, alle Scope-Verneinungen; Zahlenabgleich leer, Preise gegengelesen."

**Optimizations/Gotchas**
- *(2026-12-12, Angebotsdeck mit 28 Folien)* Die meisten Folien haben Platz für eine einzeilige Headline. Ein Nutzen-Satz mit 90 Zeichen bricht um und überdeckt den Inhalt. Erst messen, dann schreiben.
- Passt ein überarbeiteter Text nicht in sein Feld, bleibt der Originaltext. Die Schrift wird nicht verkleinert.
- Verneinungen, die einen Umfang festlegen, sind keine Antithesen im Sinne von Regel 5. Wer sie streicht, verändert das Angebot.
- „Kleinerer Einstieg" in der Headline und „nicht günstiger geworden" im Fazit derselben Seite widersprechen sich. Headline und Fazit immer zusammen lesen.
- Das Prüfskript zählt Muster, es versteht keinen Sinn. Ein sauberer Lauf ersetzt nicht das Lesen. Ein Treffer ist auch kein Fehler, solange er begründet ist.
