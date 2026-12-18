<div align="center">

<img src="images/icon.svg" width="72" height="72" alt="">

# Talaria Notify

**Echtzeit-Benachrichtigungen für Talaria**

Ein Plugin für [Hermes Agent](https://github.com/NousResearch/hermes-agent), das Benachrichtigungen an die Android-App [Talaria](https://github.com/0t2/hermes-talaria-android) sendet, sobald sie entstehen.<br>
Kein eigener Server: Es läuft in dem Hermes, den Sie bereits haben.

<a href="../README.md"><kbd>&nbsp;English&nbsp;</kbd></a>
<a href="README.zh-TW.md"><kbd>&nbsp;繁體中文&nbsp;</kbd></a>
<a href="README.zh-CN.md"><kbd>&nbsp;简体中文&nbsp;</kbd></a>
<a href="README.ja.md"><kbd>&nbsp;日本語&nbsp;</kbd></a>
<a href="README.ko.md"><kbd>&nbsp;한국어&nbsp;</kbd></a>
<a href="README.es.md"><kbd>&nbsp;Español&nbsp;</kbd></a>
<a href="README.pt-BR.md"><kbd>&nbsp;Português&nbsp;</kbd></a>
<a href="README.fr.md"><kbd>&nbsp;Français&nbsp;</kbd></a>
<a href="README.de.md"><kbd>&nbsp;<b>Deutsch</b>&nbsp;</kbd></a>
<a href="README.it.md"><kbd>&nbsp;Italiano&nbsp;</kbd></a>

[Installation](#installation) · [Änderungsprotokoll](../CHANGELOG.md) · [Talaria für Android](https://github.com/0t2/hermes-talaria-android) · [Talaria für das Web](https://github.com/0t2/hermes-talaria-web)

[![License: MIT](https://img.shields.io/badge/license-MIT-blue)](../LICENSE)

</div>

<br>

**Kurz gesagt**

- Ein Plugin auf Hermes, die ntfy-App auf dem Telefon, ein Schalter in Talaria: Benachrichtigungen kommen in Sekunden statt in Minuten an.
- Sonst muss nichts laufen. Standardmäßig geht der Push über das öffentliche `ntfy.sh`, das immer nur eine verschlüsselte Nachricht sieht.
- Optional: ein eigener ntfy-Server in einem Tailnet, damit nichts Ihr Netzwerk verlässt und es kein Tageslimit gibt.
- Unsicher, welcher Weg passt? Geben Sie [den Prompt weiter unten](#hermes-die-einrichtung-überlassen) Ihrem Hermes: Er sieht sich Ihre Umgebung an und schlägt einen vor.

> [!NOTE]
> Talaria ist ein inoffizieller Client. Er wird von Nous Research weder entwickelt noch unterstützt oder empfohlen.

Talaria funktioniert auch ohne dieses Plugin: Es sieht selbst nach, ob Berichte geplanter Aufgaben und Antworten fertig sind, mit einigen Minuten Verzögerung. Ist das Plugin auf Ihrem Hermes installiert, kommt die Benachrichtigung innerhalb von Sekunden an, auf jedem Gerät, das Sie registriert haben.

## Was Sie installieren

- **Auf dem Hermes-Rechner:** dieses Plugin. Es läuft innerhalb von Hermes; es muss kein weiterer Dienst gestartet werden.
- **Auf jedem Telefon oder Tablet:** die App [ntfy](https://ntfy.sh), die den Push empfängt und an Talaria weitergibt.
- **Kein eigener Server.** Standardmäßig geht der Push über das öffentliche `ntfy.sh`, das immer nur eine verschlüsselte Nachricht sieht. Ein eigener ntfy-Server ist optional.

Derzeit wird nur ntfy unterstützt. Talaria spricht [UnifiedPush](https://unifiedpush.org), andere Verteiler können also funktionieren, getestet wurde aber keiner.

Zwei Wege für den Push:

| | TL;DR | Geeignet, wenn |
|---|---|---|
| **`ntfy.sh`** (Standard) | Nichts zu betreiben oder einzustellen. Es gilt ein Tageslimit für Nachrichten. | Sie möglichst wenig Wartungsaufwand möchten oder Ihr Telefon in keinem Tailnet ist. |
| **[Eigenes ntfy über Tailscale](#ihr-eigener-ntfy-server-über-tailscale)** | Ein Container und eine Zeile `tailscale serve`. Kein Limit, und nichts verlässt Ihr Netzwerk. Das Telefon muss mit Tailscale verbunden bleiben. | der Hermes-Rechner und Ihr Telefon bereits im selben Tailnet sind. |

## Installation

**TL;DR:** Zwei Befehle auf dem Hermes-Rechner, dann ein Schalter in der App.

Talaria Notify unterstützt Hermes 0.23.6 und 1.0.0 und wird mit beiden Versionen getestet. Es benötigt das aktivierte Plugin Hermes Mobile (`hermes-mobile-app-connector`). Hermes installiert und aktiviert es standardmäßig, sofern sich das Plugin herunterladen lässt.

Hermes 0.23.6 bezieht den Eintrag des Connectors aus dem online abgerufenen Plugin-Katalog, eine frische Offline-Installation hat also keinen Connector. Hermes 1.0.0 bringt den Eintrag in seinem mitgelieferten Katalog mit, muss das Plugin selbst bei einer frischen Installation aber trotzdem herunterladen.

```sh
hermes plugins install 0t2/hermes-talaria-notify --enable
hermes talaria-notify doctor
```

Dieselben zwei Befehle funktionieren bei einer Installation direkt auf dem Host und in einem Docker-Container. Ein Neustart ist nicht nötig.

Im Terminal ausgeführt, endet die Installation mit einem Menü der beiden Einstellungen des Plugins. Wählen Sie **Done** (oder drücken Sie `q`): Die Standardwerte passen, sofern Sie keinen eigenen ntfy-Server ohne TLS betreiben.

Danach in Talaria auf jedem Gerät: Einstellungen, Benachrichtigungen, Echtzeit-Benachrichtigungen. Sobald ein Gerät registriert ist, schickt `hermes send -t push "test"` eine Benachrichtigung über den gesamten Weg, ohne ein Modell aufzurufen.

Auf Android ist **Live-Fortschritt** standardmäßig aus. Aktiviere ihn pro Gerät, um die `/activity`-Updates von Hermes Mobile lautlos zu empfangen. Sie zählen zum Push-Kontingent. Ältere Plugins senden weiterhin die üblichen Benachrichtigungen.

Zum Aktualisieren: `hermes plugins update talaria-notify`. Hermes 0.23.6 lädt das Plugin selbst neu und meldet das; wird stattdessen ein Neustart verlangt, führen Sie `hermes gateway restart` aus (und starten Sie das Dashboard neu, falls Sie eines getrennt betreiben).

Ein Update von einer Kopie, die installiert wurde, bevor die Adresse des Relays ein Token enthielt (siehe [CHANGELOG.md](../CHANGELOG.md)), braucht diesen Neustart immer, für das Gateway und für ein getrennt betriebenes Dashboard: Bis dahin gibt Hermes den Apps noch die alte Adresse, auf die das aktualisierte Relay nicht mehr antwortet. Nach dem Neustart muss jedes Profil neu gekoppelt werden. Talaria erledigt das bei der nächsten Synchronisierung von selbst; das Öffnen der App oder das Aus- und Wiedereinschalten der Echtzeit-Benachrichtigungen erledigt es sofort. Bis ein Gerät das getan hat, kommen Benachrichtigungen über die eigene Prüfung der App, einige Minuten später.

Zum Entfernen: Schalten Sie zuerst die Echtzeit-Benachrichtigungen in der App aus, führen Sie dann `hermes plugins remove talaria-notify` aus und starten Sie danach Hermes neu (`hermes gateway restart`, dazu ein getrennt betriebenes Dashboard). Das Plugin hört auf zu lauschen, wenn Hermes es entlädt; der Neustart stellt das auf einem Hermes sicher, der das nicht tut. Zurück bleibt `plugin-data/talaria-notify/` im obersten Hermes-Home-Verzeichnis: `devices.json` (Push-Endpunkt und öffentlicher Schlüssel jedes Geräts), `relay-token` und eine `devices.json.lock` (dazu `devices.json.corrupt`, falls die Datei einmal beschädigt war). Löschen Sie den Ordner, sobald das Plugin entfernt ist. Die App kommt zuerst, weil ein noch gekoppeltes Profil die Adresse des Relays in Hermes behält, unter der dann nichts mehr antwortet.

### Hermes die Einrichtung überlassen

**TL;DR:** Fügen Sie dies in einen Chat mit Ihrem Hermes ein. Er prüft Ihre Umgebung, installiert das Plugin, empfiehlt einen Push-Server für Ihre Situation und wartet auf Ihre Antwort, bevor er etwas außerhalb von Hermes ausführt.

```text
Richte auf diesem Hermes Echtzeit-Benachrichtigungen für Talaria ein. Lies zuerst die
README unter https://github.com/0t2/hermes-talaria-notify und arbeite dann die Schritte
unten ab. Frag mich, bevor du etwas tust, das diesen Rechner außerhalb von Hermes
verändert.

1. Prüfe und sag mir, was du gefunden hast:
   - deine Hermes-Version (das Plugin ist mit 0.23.6 und 1.0.0 getestet) und ob das
     Plugin `hermes-mobile-app-connector` aktiviert ist;
   - ob du auf dem Host oder in einem Docker-Container läufst;
   - ob dieser Rechner Tailscale (`tailscale status`) und Docker (`docker version`) hat;
   - ob hier bereits ein ntfy-Server läuft.

2. Installiere das Plugin: `hermes plugins install 0t2/hermes-talaria-notify --enable`,
   dann `hermes talaria-notify doctor`. Zeig mir, was doctor ausgegeben hat. Falls die
   Installation ein Einstellungsmenü öffnet, lass die Standardwerte stehen. Ändere keine
   andere Hermes-Einstellung.

3. Empfiehl einen Weg für den Push, in zwei oder drei Sätzen, die nennen, was du in
   Schritt 1 gefunden hast, und warte auf meine Antwort:
   - Das öffentliche `ntfy.sh`: nichts zu betreiben, ein Tageslimit für Nachrichten, und
     das Telefon braucht nur Internet. Empfiehl es, wenn dieser Rechner kein Tailscale
     oder kein Docker hat oder wenn ich möglichst wenig Wartungsaufwand möchte.
   - Mein eigenes ntfy in meinem Tailnet: ein Container und eine Zeile
     `tailscale serve`, kein Limit, nichts verlässt mein Netzwerk, aber das Telefon muss
     mit Tailscale verbunden bleiben. Empfiehl es, wenn dieser Rechner in einem Tailnet
     ist und Docker verfügbar ist, und frag, ob mein Telefon im selben Tailnet ist.
   - Mein eigenes ntfy ohne HTTPS: nur, wenn ich danach frage. Es braucht die
     Plugin-Einstellung `allow_http_endpoints: true`.

4. Wenn ich mein eigenes ntfy wähle, folge "Example: ntfy in Docker behind tailscale serve"
   in der README. Sieh dir zuerst `tailscale serve status` an, wähle einen freien
   HTTPS-Port und lass unberührt, was bereits bereitgestellt wird. Prüfe danach
   `/v1/health` über die Tailnet-Adresse. Wenn du in einem Container bist und Docker oder
   Tailscale nicht ausführen kannst, gib mir die Befehle, für diesen Rechner ausgefüllt,
   und warte, bis ich sage, dass sie gelaufen sind. Wenn Hermes in einem Container läuft,
   prüfe außerdem aus dem Container heraus, ob die ntfy-Adresse aufgelöst wird und
   antwortet.

5. Schließe mit dem ab, was ich auf meinem Telefon tue, mit der echten Adresse
   eingesetzt: die ntfy-App installieren; bei einem eigenen Server diesen in den
   Einstellungen von ntfy als Standardserver festlegen; dann in Talaria Einstellungen,
   Benachrichtigungen, Echtzeit-Benachrichtigungen öffnen und einschalten (aus- und
   wieder einschalten, falls sie schon an waren). Sag mir, dass ich kein Topic von Hand
   abonnieren soll.
   Biete dann an, `hermes send -t push "test"` auszuführen, und lies im Gateway-Log die
   Zeile `talaria-notify: sent to <host>`, um zu bestätigen, über welchen Server die
   Benachrichtigung ging.
```

## So funktioniert es

```
Hermes beendet eine geplante Aufgabe oder eine Antwort
  -> das Plugin Hermes Mobile sendet die Benachrichtigung an dieses Plugin, über Loopback
  -> dieses Plugin verschlüsselt sie für jedes registrierte Gerät (Web Push, RFC 8291) und sendet sie
     an den ntfy-Endpunkt des Geräts
  -> die ntfy-App auf dem Gerät gibt sie an Talaria weiter, das sie entschlüsselt und Sie benachrichtigt
```

- Das Plugin lauscht nur auf `127.0.0.1:8377`. Zum Netzwerk hin wird nichts geöffnet; es stellt nur ausgehende Anfragen.
- Dieser Listener antwortet nur Programmen auf dem Hermes-Rechner. Er lehnt eine Anfrage ab, die von einer Webseite stammt (eine mit einem `Origin` oder mit einem anderen `Host` als `127.0.0.1:8377` oder `localhost:8377`), eine, die über einen Proxy kam (`X-Forwarded-…`, `Forwarded` oder `Via`), und eine, die das Plugin selbst gesendet hat, damit der Endpunkt eines Geräts eine Benachrichtigung nicht wieder hineinleiten kann. Stellen Sie keinen Proxy davor.
- Die Adresse, an die Hermes Benachrichtigungen sendet, endet auf ein zufälliges Token, das bei der ersten Verwendung erzeugt und in `plugin-data/talaria-notify/relay-token` aufbewahrt wird, nur für Sie lesbar. Eine Anfrage ohne dieses Token erhält `404`. Ein Programm, das ein anderer Benutzer des Rechners ausführt, kann also nichts an Ihre Geräte senden lassen und erfährt weder, welche Geräte es gibt, noch, wie die Pushes verlaufen sind. Programme, die Sie selbst ausführen, können diese Datei lesen, so wie sie auch den Rest Ihres Hermes-Home-Verzeichnisses lesen können.
- Das gilt, solange Hermes den Port hält. Ein Programm, das vor Hermes auf `127.0.0.1:8377` lauscht oder während das Gateway gestoppt ist, erhält stattdessen, was Hermes dorthin sendet: die Adresse mit ihrem Token und die Benachrichtigungen so, wie Hermes sie verschlüsselt hat; lesen kann es sie nicht. Das Plugin meldet das dann im Log (`port 8377 is held by a program that does not answer as this plugin's relay`), und `doctor` schlägt fehl. Jedes Programm auf dem Rechner kann außerdem den Listener beschäftigt halten, sodass Benachrichtigungen verspätet ankommen, über die eigene Prüfung der App. Lassen Sie auf einem Rechner, den Sie mit Personen teilen, denen Sie nicht vertrauen, das Gateway laufen, und sehen Sie sich `doctor` an, wenn Benachrichtigungen ausbleiben.
- Es leitet weiter, was das Plugin Hermes Mobile sendet, ohne es zu lesen, abgesehen von der Art der Benachrichtigung. Der Text einer Benachrichtigung ist bereits von Hermes mit einem Schlüssel verschlüsselt, den nur Ihre Geräte besitzen, und wird für jedes Gerät noch einmal verschlüsselt.
- Welche Benachrichtigungen es gibt und wann eine Aufgabe still bleibt, entscheidet das Plugin Hermes Mobile, nicht dieses Plugin.
- Ein Gerät registriert sich über Routen, die hinter Ihrer Hermes-Anmeldung liegen. Die Registrierungen werden in `plugin-data/talaria-notify/devices.json` in Ihrem Hermes-Home-Verzeichnis aufbewahrt, nur für Sie lesbar. Sie enthalten den Push-Endpunkt und den öffentlichen Schlüssel jedes Geräts.
- Wird `relay-token` gelöscht, entsteht ein neues. Jedes Profil muss dann neu gekoppelt werden, wie nach dem unter „Installation“ beschriebenen Update.
- Logs nennen den Host des Push-Servers und das Ergebnis, nie einen Endpunkt, einen Schlüssel oder irgendeinen Text.

## Grenzen

- **`ntfy.sh` hat ein Tageslimit für Nachrichten** bei kostenloser Nutzung. Jede Benachrichtigung zählt einmal pro Gerät. Ist das Limit erreicht, versucht es das Plugin nicht erneut; die eigene Prüfung der App bringt den Bericht trotzdem später. Um darunter zu bleiben, wählen Sie in der App, welche Arten von Benachrichtigungen ein Gerät erhält, oder betreiben Sie einen eigenen ntfy-Server.
- **Unter Windows nicht ausprobiert.** Der Listener nimmt den Port dort für sich allein, aber ausgeführt wurde unter Windows nichts.
- **Ein Profil kann nicht gleichzeitig mit der offiziellen App Hermes Mobile gekoppelt sein.** Hermes speichert pro Profil eine einzige Relay-Adresse.
- **Unter `plugins.isolation: host` gibt es überhaupt keine Push-Benachrichtigungen**, weil das Plugin Hermes Mobile selbst dort nicht laufen kann.
- Für jeden Push-Versuch stehen insgesamt 10 Sekunden zur Verfügung, um den Servernamen aufzulösen, eine Verbindung aufzubauen, den Push zu senden und die Antwort zu lesen. Bei vorübergehenden Fehlern wie einer fehlenden Verbindung, einer Zeitüberschreitung, `408`, einem `5xx`-Fehler, der einen erneuten Versuch zulässt oder vollständig belegten Plätzen für die Namensauflösung sind bis zu drei Wiederholungen möglich, wenn die Warteschlange Platz hat. Sie sind 1, 2 und 4 Sekunden nach dem jeweils letzten Fehlschlag fällig und laufen getrennt von ersten Versuchen, vier gleichzeitig. Mit allen drei Wiederholungen und ohne Wartezeit in der Warteschlange dauert es bei sofortigen Fehlermeldungen etwa 7 Sekunden, bei wiederholten Zeitüberschreitungen etwa 47. Schlägt der Push nach Ende der Wiederholungen weiterhin fehl, wird die Benachrichtigung für dieses Gerät verworfen. Sind alle Plätze für die Namensauflösung belegt, bleibt der Fehlerzähler des Geräts unverändert.
- Wenn Hermes beendet oder das Plugin entladen wird, werden wartende Push-Nachrichten verworfen und laufende Übertragungen können abgebrochen werden. Talaria ruft den Bericht später bei seiner eigenen Prüfung ab.
- ntfy antwortet mit `507` für ein Gerät, dessen ntfy-App nicht mit dem Server verbunden ist (deinstalliert oder noch nicht eingerichtet). Einen erneuten Versuch gibt es dann nicht, und die Registrierung bleibt bestehen.
- Bei einem Gerät, das fünf Benachrichtigungen in Folge nicht erreicht haben, wird es nur noch einmal alle 15 Minuten versucht statt jedes Mal, bis ein Push durchgeht; die Statusroute zeigt das an, und `doctor` vermerkt es. Solange diese Prüfung aussteht oder läuft, überspringen weitere Benachrichtigungen das betreffende Gerät. Nach 30 Tagen ohne Erfolg wird seine Registrierung entfernt, so wie es sofort geschieht, wenn der Push-Server meldet, dass es den Endpunkt nicht mehr gibt (`404`, `410`). Die App registriert sich bei der nächsten Synchronisierung von selbst neu. Push-Nachrichten, die sich nicht verschlüsseln lassen oder die `allow_http_endpoints` blockiert, zählen bei diesen Grenzen nicht mit.
- Eine Benachrichtigung, die für einen einzelnen Push zu lang ist (etwa 4 KB), wird durch einen kurzen Hinweis ohne ihren Text ersetzt. Talaria zeigt für diesen Hinweis nichts an; seine eigene Prüfung bringt den Bericht später.
- Höchstens 16 Geräte pro Profil und 64 Profile mit Geräten.
- `doctor` zeigt seit dem Start des Relays das letzte Ergebnis jeder aktiven Registrierung und die Gründe für die letzten 32 automatischen Löschungen über alle Profile hinweg an. Eine erneute Registrierung löscht das vorherige Ergebnis.
- Vor dem ersten und jedem weiteren Versuch prüft das Relay die Registrierung. Es überspringt das Gerät, wenn die Registrierung gelöscht oder ersetzt wurde oder die Ruhezeit noch läuft. Ein erfolgreicher Test mit derselben Registrierung lässt die wartende Benachrichtigung durch. Läuft das Dashboard nach einem Update noch mit dem alten Code, starten Sie es vor einer erneuten Registrierung neu. Mit dem alten Code kann das Relay identische Registrierungen aus derselben Sekunde nicht unterscheiden.
- Sollte `devices.json` einmal beschädigt sein, wird nichts weitergeleitet, das Log meldet das bei jeder Benachrichtigung, und `doctor` schlägt fehl. Das nächste Gerät, das sich registriert, beginnt eine neue Datei; das Plugin behält die alte als `devices.json.corrupt` daneben, statt sie zu überschreiben. Die darin enthaltenen Geräte müssen die Echtzeit-Benachrichtigungen aus- und wieder einschalten. Eine `devices.json` oder ein `relay-token`, das sich nicht öffnen lässt (Besitzer oder Berechtigungen wurden geändert), bleibt, wie es ist, und wird auf dieselbe Weise gemeldet: Bringen Sie die Berechtigungen in Ordnung, neu gekoppelt werden muss nichts. Wenn die Datei beschädigt ist, gibt das Löschen eines Geräts einen Fehler zurück und lässt die Datei an ihrem Platz.

## Einstellungen

In der `config.yaml` im obersten Hermes-Home-Verzeichnis, unter `plugins.entries.talaria-notify.settings`:

| Schlüssel | Standard | Bedeutung |
|---|---|---|
| `port` | `8377` | Loopback-Port des Relays |
| `private_inbox` | `false` | Android-Hinweise von `talaria-cli` für den privaten Posteingang ohne Text und Titel erlauben. Nach dem Koppeln mit `talaria push NAME CODE` aktivieren oder mit `talaria push NAME off` ausschalten. |
| `allow_http_endpoints` | `false` | Auch an `http://`-Endpunkte senden: ein selbst gehostetes ntfy ohne TLS |

Bei `ntfy.sh` gibt es nichts einzustellen: Dessen Endpunkte sind bereits `https://`, und Hermes braucht für dieses Plugin kein Zertifikat.

Starten Sie Hermes neu, nachdem Sie `port` geändert haben: Erst dann zieht der Listener um, und die Apps koppeln sich bei ihrer nächsten Synchronisierung mit der neuen Adresse neu. `allow_http_endpoints` wird bei jedem Senden gelesen: Ist es ausgeschaltet, sendet das Plugin nicht mehr an die `http://`-Endpunkte, die sich registriert haben, während es eingeschaltet war. Eine Einstellung, die sich nicht verwenden lässt (ein Port außerhalb von 1024 bis 65535, eine Konfiguration, die nicht gelesen werden kann), weicht dem Standardwert, und `doctor` schlägt fehl, bis sie korrigiert ist.

## Ihr eigener ntfy-Server über Tailscale

**TL;DR:** Betreiben Sie ntfy neben Hermes, stellen Sie es für HTTPS hinter `tailscale serve`, und lassen Sie die ntfy-App darauf zeigen. Das Plugin braucht dafür keine Einstellung.

Optional. Mit einem ntfy-Server in Ihrem Tailnet verlassen Benachrichtigungen nie Ihr eigenes Netzwerk, und `ntfy.sh` samt seinen Limits spielt keine Rolle mehr. Dieses Plugin muss dafür nicht geändert werden: Es sendet an den Endpunkt, den die ntfy-App an Talaria übergibt, egal, welcher das ist.

Was dafür nötig ist:

1. **Betreiben Sie ntfy** auf einem Rechner in Ihrem Tailnet; auch der Hermes-Rechner selbst eignet sich. Siehe die [Installationsanleitung von ntfy](https://docs.ntfy.sh/install/).
2. **Geben Sie ihm HTTPS über Tailscale**, damit der Standard des Plugins (nur `https://`-Endpunkte) bestehen bleibt. Sind MagicDNS und HTTPS-Zertifikate für das Tailnet eingeschaltet, stellt [`tailscale serve`](https://tailscale.com/kb/1312/serve) den ntfy-Port mit einem echten Zertifikat hinter `https://<machine>.<tailnet>.ts.net`.
3. **Setzen Sie `base-url` von ntfy** auf diese Adresse und `behind-proxy: true`. Der Endpunkt, den ein Gerät erhält, wird aus `base-url` gebildet; ein falscher Wert schickt Hermes an eine Adresse, die für Hermes nicht erreichbar ist.
4. **Falls Sie in ntfy die Zugriffskontrolle eingeschaltet haben**, erlauben Sie allen, in UnifiedPush-Topics zu veröffentlichen: `ntfy access '*' 'up*' write-only`. Der Name des Topics ist das Geheimnis, wie bei `ntfy.sh`.
5. **In der ntfy-App auf jedem Gerät** legen Sie diese Adresse als Standardserver fest und schalten dann die Echtzeit-Benachrichtigungen in Talaria aus und wieder ein, damit jedes Gerät einen Endpunkt auf Ihrem Server registriert.

### Beispiel: ntfy in Docker hinter tailscale serve

**TL;DR:** Drei Befehle auf dem Hermes-Rechner, zwei Einstellungen auf dem Telefon.

Mit diesem Aufbau wurde das Plugin verwendet: Hermes direkt auf einem Mac installiert, ntfy in Docker auf demselben Rechner und das Telefon im selben Tailnet. Ersetzen Sie `<machine>.<tailnet>.ts.net` durch den Tailnet-Namen des Rechners (`tailscale status` zeigt ihn an) und `8447` durch einen beliebigen HTTPS-Port, den `tailscale serve status` noch nicht aufführt.

```sh
# 1. ntfy, nur auf Loopback, mit der Adresse, die die Geräte verwenden werden
docker run -d --name ntfy --restart unless-stopped \
  -p 127.0.0.1:2586:80 \
  -v ntfy-cache:/var/cache/ntfy \
  -e NTFY_BASE_URL=https://<machine>.<tailnet>.ts.net:8447 \
  -e NTFY_BEHIND_PROXY=true \
  -e NTFY_CACHE_FILE=/var/cache/ntfy/cache.db \
  binwiederhier/ntfy serve

# 2. HTTPS nur innerhalb des Tailnets, mit dem Zertifikat von Tailscale
tailscale serve --bg --https=8447 http://127.0.0.1:2586

# 3. Über die Adresse prüfen, die das Telefon verwenden wird
curl https://<machine>.<tailnet>.ts.net:8447/v1/health    # {"healthy":true,...}
```

Auf dem Telefon, mit Tailscale verbunden:

1. In der ntfy-App: das Menü oben rechts, Einstellungen (Settings), Standardserver (Default server), `https://<machine>.<tailnet>.ts.net:8447`. Abonnieren Sie kein Topic von Hand: Das ändert den Standardserver nicht, und Talaria legt sein eigenes an.
2. In Talaria: Einstellungen, Benachrichtigungen, Echtzeit-Benachrichtigungen. Schalten Sie sie ein, oder aus und wieder ein, falls sie schon an waren, damit sich das Gerät auf Ihrem Server registriert. In der Liste von ntfy erscheint dann ein neuer Eintrag für Talaria.

3. Optional: Die ntfy-App schlägt für einen Server, der nicht `ntfy.sh` ist, WebSocket vor, um weniger Akku zu verbrauchen. Nehmen Sie den Hinweis an („Use WebSockets“), oder stellen Sie es unter Einstellungen, Erweitert (Advanced), Verbindungsprotokoll (Connection protocol) ein. Am Server ändert sich nichts: `tailscale serve` reicht WebSocket durch (`/<topic>/ws` antwortet über die Tailnet-Adresse mit `101 Switching Protocols`). Meldet die App danach einen Verbindungsfehler, stellen Sie dieselbe Einstellung zurück.

Um zu sehen, wohin eine Benachrichtigung ging, suchen Sie im Log des Hermes-Gateways nach der Zeile des Plugins: `talaria-notify: sent to <host>: HTTP 200`. Solange sie noch `ntfy.sh` nennt, hat sich das Gerät noch nicht auf Ihrem Server registriert.

Der Server verlangt hier keine Anmeldung: Jedes Gerät im Tailnet kann veröffentlichen und abonnieren, und der Name des Topics ist das Geheimnis, wie bei `ntfy.sh`. Von außerhalb des Tailnets ist nichts erreichbar, weil `tailscale serve` (anders als `tailscale funnel`) innerhalb des Tailnets bleibt. Die Plugin-Einstellung `allow_http_endpoints` bleibt `false`: Die Adresse ist `https://`.

Zum Rückgängigmachen: `tailscale serve --https=8447 off` und `docker rm -f ntfy`.

Nicht ausprobiert: dass Hermes aus einem Docker-Container die Tailnet-Adresse erreicht.

### Wissenswertes

- **Das Gerät entscheidet, welcher Server verwendet wird, nicht das Plugin.** Das Plugin sendet an den Endpunkt, mit dem sich das jeweilige Gerät registriert hat. Der Server wird in der ntfy-App gewechselt und durch erneutes Registrieren aus Talaria; ein Update oder Neustart des Plugins verschiebt nichts.
- **Jedes Gerät muss mit Tailscale verbunden bleiben.** Solange es das nicht ist, kommt kein Push an; die eigene Prüfung von Talaria bringt den Bericht trotzdem später. Android betreibt immer nur ein VPN gleichzeitig.
- **Der Hermes-Rechner muss die ntfy-Adresse erreichen können.** Läuft Hermes in einem Docker-Container, prüfen Sie von innerhalb des Containers, ob der Tailnet-Name aufgelöst wird und antwortet.
- Die ntfy-App hält zu einem Server, der nicht `ntfy.sh` ist, eine eigene Verbindung offen und zeigt währenddessen eine dauerhafte Benachrichtigung an.
- Ohne HTTPS setzen Sie `allow_http_endpoints: true`, statt Schritt 2 auszuführen. Tailscale verschlüsselt die Verbindung bereits, und jede Benachrichtigung ist zusätzlich für ihr Gerät verschlüsselt.

## Worauf sich dieses Plugin verlässt

Es sitzt hinter dem Hermes-eigenen Plugin Hermes Mobile und hängt von zwei Dingen ab, die jenes Plugin heute tut, aber nicht für Dritte dokumentiert: dass es ein Relay über `http://` auf Loopback akzeptiert, und von der Form dessen, was es dorthin sendet. Ändert sich eines von beiden, bleiben die Echtzeit-Benachrichtigungen aus, und Talaria fällt auf seine eigenen Prüfungen zurück, bis dieses Plugin aktualisiert ist.

Das Plugin startet aus Hermes heraus einen kleinen HTTP-Listener. Die Plugin-Dokumentation von Hermes sieht das weder vor, noch verbietet sie es.

## Für App-Entwickler

Nichts an diesem Plugin ist an Talaria gebunden. Jede App, die UnifiedPush empfängt, kann dieselben Benachrichtigungen bekommen:

1. Sich bei einem UnifiedPush-Distributor wie ntfy registrieren. Er gibt der App einen Endpoint und dessen Web-Push-Schlüssel.
2. Das Gerät bei diesem Plugin registrieren, über eine Route hinter der Hermes-Anmeldung.
3. Das Profil mit dem Plugin Hermes Mobile koppeln und ihm dabei die Relay-Adresse aus der Status-Route dieses Plugins geben. Die zurückgegebenen `install_id` und `preview_key` aufbewahren.
4. Jeden Push entschlüsseln (Web Push) und dann seinen versiegelten Teil mit dem `preview_key` öffnen. Eine Nachricht ohne versiegelten Teil verwerfen.

Die Routen, die Schritte und das Nachrichtenformat stehen in [docs/protocol.md](protocol.md).

Bevor Sie darauf aufbauen:

- **Kein Browser-Push.** Die Pushes tragen keinen VAPID-Header, den die Push-Dienste der Browser erwarten. Eine Webseite kann sie daher nicht über den Push des Browsers selbst empfangen.
- **Nur ntfy wurde ausprobiert** als Distributor. UnifiedPush-Distributoren gibt es für Android und Linux, für iOS keinen.
- **Ein Relay pro Profil.** Ein über dieses Plugin gekoppeltes Profil ist nicht mehr mit der offiziellen App Hermes Mobile gekoppelt, und umgekehrt.

## Entwicklung

```sh
python -m pytest --no-skips    # braucht pytest, cryptography, fastapi und httpx; ohne die letzten beiden werden die Routentests übersprungen
```

Jeder Pull Request führt dasselbe auf GitHub aus (`.github/workflows/test.yml`). Bevor Sie einen PR mit einer Codeänderung öffnen, führen Sie pytest aus und testen Sie mit Hermes 0.23.6 und 1.0.0. Installieren Sie auf jeder Version das Plugin, führen Sie `hermes talaria-notify doctor` aus und senden Sie mit `hermes send -t push "test"` eine Testbenachrichtigung an ein Gerät, das bei einem lokalen Push-Server registriert ist.

In [AGENTS.md](../AGENTS.md) steht, was bei Änderungen am Code erhalten bleiben muss.

## Status

Version 0.2.0. Hinweise auf neue Nachrichten im privaten Posteingang sind standardmäßig deaktiviert. Sie wurde auf einem einzigen Android-Telefon verwendet, über `ntfy.sh` und über ein selbst gehostetes ntfy hinter Tailscale ([das Beispiel weiter oben](#beispiel-ntfy-in-docker-hinter-tailscale-serve)), sowie gegen einen lokalen Push-Server.

## Danksagung

Talaria ist von [hermes-conduit](https://github.com/kaishi00/hermes-conduit) inspiriert, dem iOS-Client von kaishi00. Es ist ein eigenständiges Projekt, von Grund auf für die native Hermes-API geschrieben: Es teilt keinen Code mit hermes-conduit und ist weder mit dem Conduit-Plugin noch mit dessen Protokoll kompatibel. Benannt ist es nach den geflügelten Sandalen des Hermes. [Hermes Agent](https://github.com/NousResearch/hermes-agent) stammt von Nous Research. Die Pushes laufen über [UnifiedPush](https://unifiedpush.org) und [ntfy](https://ntfy.sh).

## Lizenz

[MIT](../LICENSE), wie [hermes-conduit](https://github.com/kaishi00/hermes-conduit). Das Plugin bündelt keinen Code von Drittanbietern: Es nutzt die Pakete `cryptography` und FastAPI, die Hermes mitbringt.
