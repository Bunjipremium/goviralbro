# Viral Remix

Ein deutschsprachiger Skill für Codex und Claude Code. Er arbeitet mit [rea-video](https://github.com/JuneYaooo/rea-video/tree/79840bd201216ffa040a9ac93d4eaf1a0cda0266) und dem Agenten in deiner Sitzung. rea-video liefert die Analyse. Der Agent liest die Bilder, entwickelt neue Szenen und steuert den Export. Die Python-Befehle allein führen jeweils einen Teilschritt aus.

**Beispiele ansehen** · [Limette](examples/Limette.mp4) · [Grapefruit](examples/Grapefruit.mp4)

Der mitgelieferte Stil **spritz** funktioniert ohne Trendzugang. Schreibe beispielsweise `$viral-remix Mach im Stil spritz ein neues Video über selbst gemachten Pfirsich-Eistee.`

Beide Illustrationen haben den Schnitt des [Beispielclips von rea-video](https://github.com/JuneYaooo/rea-video/blob/79840bd201216ffa040a9ac93d4eaf1a0cda0266/docs/cases/videos/v11_tiktok_original.mp4). Das sind 14 Einstellungen in 20,7 Sekunden. Das Archiv enthält die gemessenen Schnittzeiten und eigene Illustrationen mit Instrumentalton. Die kleinen Vorschauen haben 540 × 960 Pixel. Der Export erzeugt 1080 × 1920 Pixel.

## Start

Im Checkout dieses Branches mit Git, Python 3.10+ (getestet mit 3.12), FFmpeg samt libass, libx264 und ffprobe sowie DejaVu Sans ausführen. Für das Beispiel unter Linux wird fonts-dejavu-core verwendet.

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r skills/viral-remix/requirements.txt
rea-video --help
```

Danach Codex oder Claude Code im Projekt starten. Codex findet den Skill über den Link in `.agents/skills`. Für OCR und lokale Spracherkennung optional die [Upstream-Anleitung](https://github.com/JuneYaooo/rea-video/tree/79840bd201216ffa040a9ac93d4eaf1a0cda0266/skills/rea-video/references) für die Extras ocr und asr beachten. Der erste Lauf kann Modelle herunterladen. Der Basismodus verzichtet auf externe VLMs, OCR, Transkription und Spurtrennung. Das visuelle Urteil übernimmt der Agent anhand des Storyboards. Für Deutsch oder weitere Sprachen bei Bedarf ein lokales mehrsprachiges Whisper-Modell einsetzen.

| In Codex schreiben | In Claude Code |
|---|---|
| `$viral-remix Nimm den stärksten aktuellen Trend und produziere ihn auf Deutsch.` | `/viral:auto` |
| `$viral-remix Zeig mir die fünf stärksten Trends.` | `/viral:trends` |
| `$viral-remix Analysiere ./clip.mp4 als espresso und mach eine Version über Matcha.` | `/viral:remix ./clip.mp4 espresso` |
| `$viral-remix Welche Stile habe ich?` | `/viral:styles` |
| `$viral-remix Mach im Stil espresso eins über Cold Brew.` | `/viral:create espresso Cold Brew` |
| `$viral-remix Produziere im Stil espresso drei neue Ideen.` | `/viral:batch espresso 3` |
| `$viral-remix Merke für den letzten Lauf, dass die Auflösung früher kommen soll.` | `/viral:learn LAUF Auflösung früher zeigen` |

## Trendquellen und Kosten

Links oder eigene Dateien benötigen keinen Chartzugang. Für öffentliche TikTok-Links verwendet das Werkzeug yt-dlp. Bei regionalen Sperren oder entfernten Videos bleibt der Dateiimport.

Für die automatische Suche in der lokalen `.env` einen `SOCQ_API_KEY` und z. B. `VIRAL_RESULTS_PER_MARKET=5` eintragen. Das aktiviert kostenpflichtige Abrufe über [SocQ Top Videos](https://github.com/SocQAPI/tiktok-creative-center-api#tiktok-creative-center-top-videos-api). Standardmärkte sind USA, Großbritannien, Brasilien und Japan. Über `VIRAL_MARKETS=US,GB,BR,JP` anpassen. Jeder Aufruf von auto oder trends fragt jeden Markt einmal ab. Mit 0 bleibt der Dienst aus.

Verglichen werden die neuesten verfügbaren Tagescharts. Die Zahl der Aufrufe im Chartzeitraum hat Vorrang, danach der Tagesrang, bei Gleichstand die USA. Lebenszeitaufrufe zählen nicht. Abrufe älter als 24 Stunden werden abgelehnt. Soweit vorhanden muss das Chartdatum heute oder gestern in UTC sein. Ein unbekanntes Chartdatum bleibt offen. Das Ergebnis ist eine Momentaufnahme der erfassten Märkte. Für vertrauliche Exporte ohne SocQ im Prompt den Pfad zur JSON-Datei angeben. Beispielschema für `auto --feed DATEI` mit Platzhaltern:

```json
{"collected_at":"<Abrufzeit als ISO 8601 mit Zeitzone>","items":[
  {"market":"US","url":"https://www.tiktok.com/@name/video/123","period_views":235000,"rank":1}
]}
```

Für lokale Szenen und eigene Aufnahmen ist kein fal-Zugang nötig. Optionale KI-Clips über MiniMax H3 Max bei fal verwenden `FAL_KEY` und `VIRAL_FAL_SECONDS` als Obergrenze neuer Generierungssekunden **pro Aufruf**. Beim Ausführen mit `--execute` fallen Kosten an. Die Sekundengrenze ist kein Geldlimit. Der Anbieter erhält die neu verfassten Szenenprompts. Der Adapter lädt keine Vorlage hoch. Standardwert 0. Die optionale Sprachproduktion im Agenten ist separat. Ohne Sprachdatei entsteht eigene Instrumentalmusik mit Akzenten an den Schnitten.

## Lokaler Probelauf ohne Schlüssel

```bash
source .venv/bin/activate
vr=skills/viral-remix/scripts/viral.py
run=$(python "$vr" create spritz "Pink Grapefruit")
python skills/viral-remix/examples/spritz.py "$run"
python "$vr" render "$(basename "$run")"
python -m unittest discover -s skills/viral-remix/tests -v
```

Beim nächsten Lauf direkt ab `create` mit „Limette“ wiederholen. Das Demo-Skript zeichnet diese zwei Getränke. Für eigene Themen den Skill im Agenten verwenden. Für einen echten Analyseversuch mit dem fertigen Video eignet sich `python "$vr" remix "$run/final.mp4" mein-stil`.

## Speicher und Wiederaufnahme

- Unter `data/viral-remix/styles` bleiben Messwerte, Gestaltungsregeln und Feedback im jeweiligen Checkout erhalten. Für einen anderen Rechner dieses private Datenverzeichnis samt work und runs mitnehmen. Extern importierte Analyseordner bleiben am ursprünglichen Pfad.
- Jeder Lauf hat ein eigenes Verzeichnis unter `data/viral-remix/runs`. Der Agent schreibt das Drehbuch und die Clipnamen in plan.json. Das Rendern zentriert und beschneidet Eingaben auf 9:16. Rohclips müssen lang genug sein. Die Verwendung von `audio` ersetzt die lokale Musik durch die komplette gewünschte Tonmischung. Das Ergebnis besteht aus final.mp4, de.srt, review.jpg und quality.json.
- Unterbrochene Aufträge mit derselben Lauf-ID fortsetzen. `generate LAUF` zeigt den Bedarf. `generate LAUF --execute` verwendet gespeicherte fal-Auftragsnummern erneut. Wenn der Verbindungsabbruch genau beim Einreichen passiert ist, den Auftrag in der fal-Historie verifizieren und request_id sowie status queued in jobs.json nachtragen. Kein zweiter Auftrag auf Verdacht. Nur einen Prozess je Lauf starten.
- Das Feedback der letzten zehn Einträge fließt in neue Drehbücher ein. Kennzahlen kommen vom Nutzer. Es gibt keinen automatischen Upload zu TikTok.
