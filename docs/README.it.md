<div align="center">

<img src="images/icon.svg" width="72" height="72" alt="">

# Talaria Notify

**Notifiche in tempo reale per Talaria**

Un plugin per [Hermes Agent](https://github.com/NousResearch/hermes-agent) che invia le notifiche all’app Android [Talaria](https://github.com/0t2/hermes-talaria-android) nel momento in cui avvengono.<br>
Nessun server proprio: funziona dentro l’Hermes che hai già.

<a href="../README.md"><kbd>&nbsp;English&nbsp;</kbd></a>
<a href="README.zh-TW.md"><kbd>&nbsp;繁體中文&nbsp;</kbd></a>
<a href="README.zh-CN.md"><kbd>&nbsp;简体中文&nbsp;</kbd></a>
<a href="README.ja.md"><kbd>&nbsp;日本語&nbsp;</kbd></a>
<a href="README.ko.md"><kbd>&nbsp;한국어&nbsp;</kbd></a>
<a href="README.es.md"><kbd>&nbsp;Español&nbsp;</kbd></a>
<a href="README.pt-BR.md"><kbd>&nbsp;Português&nbsp;</kbd></a>
<a href="README.fr.md"><kbd>&nbsp;Français&nbsp;</kbd></a>
<a href="README.de.md"><kbd>&nbsp;Deutsch&nbsp;</kbd></a>
<a href="README.it.md"><kbd>&nbsp;<b>Italiano</b>&nbsp;</kbd></a>

[Installazione](#installazione) · [Registro delle modifiche](../CHANGELOG.md) · [Talaria per Android](https://github.com/0t2/hermes-talaria-android) · [Talaria per il web](https://github.com/0t2/hermes-talaria-web)

[![License: MIT](https://img.shields.io/badge/license-MIT-blue)](../LICENSE)

</div>

<br>

**In breve**

- Un plugin su Hermes, l’app ntfy sul telefono, un interruttore in Talaria: le notifiche arrivano in pochi secondi invece che in qualche minuto.
- Nient’altro da tenere in esecuzione. Per impostazione predefinita il push passa per il `ntfy.sh` pubblico, che vede sempre e solo un messaggio cifrato.
- Facoltativo: un tuo server ntfy all’interno di una tailnet, così nulla esce dalla tua rete e non c’è alcun limite giornaliero.
- Non sai quale scegliere? Dai [il prompt qui sotto](#lascia-che-sia-il-tuo-hermes-a-configurarlo) al tuo Hermes: esamina la tua configurazione e te ne suggerisce uno.

> [!NOTE]
> Talaria è un client non ufficiale. Non è realizzato, approvato né supportato da Nous Research.

Talaria funziona anche senza questo plugin: controlla da solo se un’attività pianificata ha consegnato il suo rapporto o se una risposta è terminata, con qualche minuto di ritardo. Con il plugin installato sul tuo Hermes, la notifica arriva nel giro di pochi secondi, su ogni dispositivo che hai registrato.

## Che cosa installi

- **Sulla macchina di Hermes:** questo plugin. Viene eseguito dentro Hermes; non c’è nessun altro servizio da avviare.
- **Su ogni telefono o tablet:** l’app [ntfy](https://ntfy.sh), che riceve il push e lo consegna a Talaria.
- **Nessun server tuo.** Per impostazione predefinita il push passa per il `ntfy.sh` pubblico, che vede sempre e solo un messaggio cifrato. Gestire un tuo server ntfy è facoltativo.

Per ora è supportato solo ntfy. Talaria parla [UnifiedPush](https://unifiedpush.org), quindi altri distributori potrebbero funzionare, ma nessuno è stato testato.

Due modi per trasportare il push:

| | TL;DR | Sceglilo quando |
|---|---|---|
| **`ntfy.sh`** (predefinito) | Niente da eseguire né da impostare. Si applica un limite giornaliero di messaggi. | Vuoi il minimo di manutenzione, oppure il tuo telefono non è in una tailnet. |
| **[Un tuo ntfy su Tailscale](#il-tuo-server-ntfy-su-tailscale)** | Un container e una riga di `tailscale serve`. Nessun limite, e nulla esce dalla tua rete. Il telefono deve restare connesso a Tailscale. | La macchina di Hermes e il tuo telefono sono già nella stessa tailnet. |

## Installazione

**TL;DR:** due comandi sulla macchina di Hermes, poi un interruttore nell’app.

Talaria Notify supporta Hermes 0.23.6 e 1.0.0 ed è testato con entrambe le versioni. Richiede che il plugin Hermes Mobile (`hermes-mobile-app-connector`) sia attivo. Hermes lo installa e lo attiva per impostazione predefinita, quando riesce a scaricarlo.

Hermes 0.23.6 prende la voce del connettore dal catalogo online dei plugin, quindi una nuova installazione offline non ha il connettore. Hermes 1.0.0 include la voce nel suo catalogo integrato ma, in una nuova installazione, deve comunque scaricare il plugin vero e proprio.

```sh
hermes plugins install 0t2/hermes-talaria-notify --enable
hermes talaria-notify doctor
```

Gli stessi due comandi funzionano in un’installazione direttamente sull’host e dentro un container Docker. Non serve alcun riavvio.

Eseguita in un terminale, l’installazione termina con un menu delle due impostazioni del plugin. Scegli **Done** (o premi `q`): i valori predefiniti vanno bene, a meno che tu non gestisca un tuo server ntfy senza TLS.

Poi, in Talaria su ogni dispositivo: Impostazioni, Notifiche, Notifiche in tempo reale. Una volta registrato un dispositivo, `hermes send -t push "test"` invia una notifica lungo l’intero percorso senza chiamare un modello.

Su Android, **Avanzamento in tempo reale** è disattivato per impostazione predefinita. Attivalo sui singoli dispositivi per ricevere in silenzio gli aggiornamenti `/activity` di Hermes Mobile. Consumano la quota di notifiche push. Le versioni precedenti del plugin continuano a inviare le normali notifiche.

Per aggiornare: `hermes plugins update talaria-notify`. Hermes 0.23.6 ricarica il plugin da solo e lo comunica; se invece chiede un riavvio, esegui `hermes gateway restart` (e riavvia la dashboard, se ne esegui una separatamente).

L’aggiornamento da una copia installata prima che l’indirizzo del relay includesse un token (vedi [CHANGELOG.md](../CHANGELOG.md)) richiede sempre quel riavvio, del gateway e di una dashboard eseguita separatamente: fino ad allora Hermes continua a dare alle app il vecchio indirizzo, a cui il relay aggiornato non risponde più. Dopo il riavvio ogni profilo va abbinato di nuovo. Talaria lo fa da solo alla sincronizzazione successiva; aprire l’app, oppure disattivare e riattivare le notifiche in tempo reale, lo fa subito. Finché un dispositivo non l’ha fatto, le notifiche arrivano tramite il controllo dell’app stessa, con qualche minuto di ritardo.

Per rimuovere: prima disattiva le notifiche in tempo reale nell’app, poi esegui `hermes plugins remove talaria-notify`, poi riavvia Hermes (`hermes gateway restart`, e una dashboard eseguita separatamente). Il plugin smette di ascoltare quando Hermes lo rimuove dalla memoria; il riavvio lo garantisce su un Hermes che non lo fa. Ciò che resta è `plugin-data/talaria-notify/` nella home principale di Hermes: `devices.json` (l’endpoint di push e la chiave pubblica di ogni dispositivo), `relay-token` e un `devices.json.lock` (più `devices.json.corrupt`, se il file è mai stato danneggiato). Elimina la cartella una volta rimosso il plugin. L’app viene per prima perché un profilo ancora abbinato conserva in Hermes l’indirizzo del relay, dove non risponde più niente.

### Lascia che sia il tuo Hermes a configurarlo

**TL;DR:** incolla questo in una chat con il tuo Hermes. Controlla la tua configurazione, installa il plugin, consiglia un server di push per il tuo ambiente e aspetta la tua risposta prima di eseguire qualsiasi cosa al di fuori di Hermes.

```text
Configura le notifiche in tempo reale per Talaria su questo Hermes. Leggi prima il README
su https://github.com/0t2/hermes-talaria-notify e poi segui i passaggi qui sotto.
Prima di fare qualsiasi cosa che modifichi questa macchina al di fuori di Hermes,
chiedimelo.

1. Controlla, e dimmi che cosa hai trovato:
   - la tua versione di Hermes (il plugin è testato con 0.23.6 e 1.0.0) e se il plugin
     `hermes-mobile-app-connector` è attivo;
   - se sei in esecuzione sull’host o dentro un container Docker;
   - se questa macchina ha Tailscale (`tailscale status`) e Docker (`docker version`);
   - se qui è già in esecuzione un server ntfy.

2. Installa il plugin: `hermes plugins install 0t2/hermes-talaria-notify --enable`, poi
   `hermes talaria-notify doctor`. Mostrami che cosa ha stampato doctor. Se
   l’installazione apre un menu di impostazioni, lascia i valori predefiniti. Non
   modificare nessun’altra impostazione di Hermes.

3. Consiglia un modo per trasportare il push, in due o tre frasi che citino ciò che hai
   trovato al passaggio 1, e aspetta la mia risposta:
   - Il `ntfy.sh` pubblico: niente da eseguire, un limite giornaliero di messaggi, e al
     telefono basta Internet. Consiglialo quando questa macchina non ha Tailscale o non
     ha Docker, oppure quando voglio il minimo di manutenzione.
   - Un mio ntfy all’interno della mia tailnet: un container e una riga di
     `tailscale serve`, nessun limite, nulla esce dalla mia rete, ma il telefono deve
     restare connesso a Tailscale. Consiglialo quando questa macchina è in una tailnet e
     Docker è disponibile, e chiedimi se il mio telefono è nella stessa tailnet.
   - Un mio ntfy senza HTTPS: solo se lo chiedo io. Richiede l’impostazione del plugin
     `allow_http_endpoints: true`.

4. Se scelgo un mio ntfy, segui "Example: ntfy in Docker behind tailscale serve" nel
   README. Guarda prima `tailscale serve status`, scegli una porta HTTPS libera e non
   toccare ciò che è già servito. Poi controlla `/v1/health` tramite l’indirizzo della
   tailnet. Se sei dentro un container e non puoi eseguire Docker o Tailscale, dammi i
   comandi già compilati per questa macchina e aspetta che ti dica che sono stati
   eseguiti. Se Hermes gira in un container, controlla anche dal suo interno che
   l’indirizzo di ntfy venga risolto e risponda.

5. Concludi con ciò che faccio io sul telefono, con l’indirizzo reale già inserito:
   installare l’app ntfy; con un mio server, impostarlo come server predefinito nelle
   impostazioni di ntfy; poi in Talaria aprire Impostazioni, Notifiche, Notifiche in
   tempo reale e attivarle (disattivarle e riattivarle se erano già attive). Dimmi di
   non iscrivermi a un topic a mano.
   Poi proponi di eseguire `hermes send -t push "test"`, e leggi nel log del gateway la
   riga `talaria-notify: sent to <host>` per confermare da quale server è passata la
   notifica.
```

## Come funziona

```
Hermes termina un’attività pianificata o una risposta
  -> il plugin Hermes Mobile invia la notifica a questo plugin, su loopback
  -> questo plugin la cifra per ogni dispositivo registrato (Web Push, RFC 8291) e la invia
     all’endpoint ntfy del dispositivo
  -> l’app ntfy sul dispositivo la consegna a Talaria, che la decifra e ti avvisa
```

- Il plugin ascolta solo su `127.0.0.1:8377`. Non viene aperto nulla verso la rete; fa solo richieste in uscita.
- Quel listener risponde solo ai programmi sulla macchina di Hermes. Rifiuta una richiesta fatta da una pagina web (una con un `Origin`, o con un `Host` diverso da `127.0.0.1:8377` o `localhost:8377`), una passata da un proxy (`X-Forwarded-…`, `Forwarded` o `Via`) e una inviata dal plugin stesso, così che l’endpoint di un dispositivo non possa far rientrare una notifica. Non metterci davanti un proxy.
- L’indirizzo a cui Hermes invia le notifiche termina con un token casuale, creato al primo utilizzo e conservato in `plugin-data/talaria-notify/relay-token`, leggibile solo da te. Una richiesta senza il token riceve `404`, quindi un programma eseguito da un altro utente della macchina non può far inviare nulla ai tuoi dispositivi, e non viene a sapere quali dispositivi ci sono né com’è andato l’invio dei push. I programmi che esegui tu possono leggere quel file, così come possono leggere il resto della tua home di Hermes.
- Questo vale finché è Hermes a tenere la porta. Un programma che si mette in ascolto su `127.0.0.1:8377` prima di Hermes, o mentre il gateway è fermo, riceve al suo posto ciò che Hermes invia lì: l’indirizzo con il suo token, e le notifiche così come Hermes le ha cifrate, che non può leggere. Il plugin allora lo segnala nel log (`port 8377 is held by a program that does not answer as this plugin's relay`) e `doctor` fallisce. Qualsiasi programma sulla macchina può inoltre tenere occupato il listener, così che le notifiche arrivino in ritardo, tramite il controllo dell’app stessa. Su una macchina che condividi con persone di cui non ti fidi, tieni il gateway in esecuzione e guarda `doctor` quando le notifiche si fermano.
- Inoltra ciò che il plugin Hermes Mobile invia senza leggerlo, a parte il tipo di notifica. Il testo di una notifica è già cifrato da Hermes con una chiave che solo i tuoi dispositivi possiedono, e viene cifrato ancora una volta per ogni dispositivo.
- Quali notifiche esistono, e quando un’attività resta in silenzio, lo decide il plugin Hermes Mobile, non questo.
- Un dispositivo si registra tramite route protette dal tuo accesso a Hermes. Le registrazioni sono conservate in `plugin-data/talaria-notify/devices.json` nella tua home di Hermes, leggibile solo da te. Contengono l’endpoint di push e la chiave pubblica di ogni dispositivo.
- Eliminando `relay-token` ne viene creato uno nuovo. Ogni profilo va allora abbinato di nuovo, come dopo l’aggiornamento descritto in Installazione.
- I log riportano l’host del server di push e l’esito, mai un endpoint, una chiave o un testo.

## Limiti

- **`ntfy.sh` ha un limite giornaliero di messaggi** per l’uso gratuito. Ogni notifica conta una volta per dispositivo. Raggiunto il limite, il plugin non riprova; il controllo dell’app stessa porta comunque il rapporto più tardi. Per restare sotto il limite, scegli nell’app quali tipi di notifica riceve un dispositivo, oppure gestisci un tuo server ntfy.
- **Non provato su Windows.** Lì il listener prende la porta tutta per sé, ma non vi è stato eseguito nulla.
- **Un profilo non può essere abbinato contemporaneamente all’app ufficiale Hermes Mobile.** Hermes conserva un solo indirizzo di relay per profilo.
- **Con `plugins.isolation: host` non c’è alcuna notifica push**, perché lì il plugin Hermes Mobile stesso non può funzionare.
- Ogni tentativo ha 10 secondi in tutto per risolvere il nome del server, connettersi, inviare il push e leggere la risposta. In caso di problemi temporanei, come una connessione mancata, un timeout, un `408`, un `5xx` per cui è previsto un nuovo tentativo o la saturazione delle richieste di risoluzione dei nomi, si può riprovare fino a tre volte se c’è posto nella coda. I nuovi tentativi sono programmati 1, 2 e 4 secondi dopo il fallimento precedente e vengono eseguiti separatamente dai primi tentativi, quattro alla volta. Con tutti e tre i nuovi tentativi e senza attesa in coda, servono circa 7 secondi in caso di errori immediati e circa 47 in caso di timeout a ogni tentativo. Se il push continua a fallire quando i tentativi finiscono, la notifica viene scartata per quel dispositivo. La saturazione delle richieste di risoluzione dei nomi lascia invariato il contatore degli errori del dispositivo.
- Quando Hermes si arresta o scarica il plugin, i push in coda vengono scartati e quelli in corso possono essere interrotti. Il controllo di Talaria recupera il rapporto più tardi.
- ntfy risponde `507` per un dispositivo la cui app ntfy non è connessa al server (disinstallata, o non ancora configurata). In quel caso non si riprova, e la registrazione viene mantenuta.
- Per un dispositivo che cinque notifiche di fila non hanno raggiunto si prova una volta ogni 15 minuti anziché ogni volta, finché un push non va a buon fine; la route di stato lo indica e `doctor` lo segnala. Finché questa verifica è in coda o in corso, le altre notifiche saltano quel dispositivo. Dopo 30 giorni senza un successo la sua registrazione viene rimossa, come avviene subito quando il server di push dice che l’endpoint non esiste più (`404`, `410`). L’app si registra di nuovo da sola alla sincronizzazione successiva. I push che il plugin non riesce a cifrare o che `allow_http_endpoints` blocca non rientrano in questi limiti.
- Una notifica troppo lunga per un solo push (circa 4 KB) viene sostituita da una breve nota senza il suo testo. Talaria non mostra nulla per quella nota; il suo controllo porta il rapporto più tardi.
- Al massimo 16 dispositivi per profilo, e 64 profili con dispositivi.
- `doctor` mostra l’ultimo esito per ogni registrazione attiva dall’avvio del relay e i motivi delle ultime 32 rimozioni automatiche tra tutti i profili. Registrare di nuovo un dispositivo cancella il risultato precedente.
- Il relay controlla la registrazione prima del primo tentativo e di ogni successivo tentativo. Salta il dispositivo se la registrazione è stata eliminata o sostituita o se il dispositivo è in pausa. Se un test con la stessa registrazione va a buon fine, il relay invia la notifica in coda. Dopo un aggiornamento, riavvia le dashboard che usano ancora il vecchio codice prima di registrare di nuovo il dispositivo. Con quel codice il relay non distingue registrazioni identiche effettuate nello stesso secondo.
- Se `devices.json` dovesse danneggiarsi, non viene inoltrato nulla, il log lo segnala a ogni notifica e `doctor` fallisce. Il prossimo dispositivo che si registra inizia un nuovo file; il plugin conserva quello vecchio accanto come `devices.json.corrupt` invece di sovrascriverlo. I dispositivi che conteneva devono disattivare e riattivare le notifiche in tempo reale. Un `devices.json` o un `relay-token` che non si riesce ad aprire (proprietario o permessi cambiati) viene lasciato com’è e segnalato allo stesso modo: sistema i permessi, non c’è nulla da abbinare di nuovo. Se il file è danneggiato, la rimozione di un dispositivo restituisce un errore e lascia il file al suo posto.

## Impostazioni

Nel `config.yaml` della home principale di Hermes, sotto `plugins.entries.talaria-notify.settings`:

| Chiave | Valore predefinito | Significato |
|---|---|---|
| `port` | `8377` | Porta di loopback del relay |
| `private_inbox` | `false` | Consente gli avvisi di `talaria-cli` per la posta privata di Android senza testo né titolo. Dopo l’abbinamento usa `talaria push NAME CODE` per attivarli o `talaria push NAME off` per disattivarli. |
| `allow_http_endpoints` | `false` | Invia anche agli endpoint `http://`: un ntfy ospitato in proprio senza TLS |

Con `ntfy.sh` non c’è nulla da impostare: i suoi endpoint sono già `https://`, e a Hermes non serve alcun certificato per questo plugin.

Riavvia Hermes dopo aver cambiato `port`: il listener si sposta solo allora, e le app si abbinano di nuovo con il nuovo indirizzo alla loro sincronizzazione successiva. `allow_http_endpoints` viene letto a ogni invio: una volta disattivato, il plugin smette di inviare agli endpoint `http://` che si erano registrati mentre era attivo. Un’impostazione inutilizzabile (una porta fuori dall’intervallo da 1024 a 65535, una configurazione che non si riesce a leggere) lascia il posto al valore predefinito, e `doctor` fallisce finché non viene corretta.

## Il tuo server ntfy su Tailscale

**TL;DR:** esegui ntfy accanto a Hermes, mettilo dietro `tailscale serve` per l’HTTPS, fai puntare l’app ntfy a quel server. Il plugin non ha bisogno di alcuna impostazione per questo.

Facoltativo. Con un server ntfy all’interno della tua tailnet, le notifiche non escono mai dalla tua rete, e `ntfy.sh` e i suoi limiti escono di scena. Questo plugin non richiede alcuna modifica: invia a qualunque endpoint l’app ntfy consegni a Talaria.

Che cosa serve:

1. **Esegui ntfy** su una macchina della tua tailnet; va bene la macchina di Hermes stessa. Vedi la [guida all’installazione di ntfy](https://docs.ntfy.sh/install/).
2. **Dagli l’HTTPS tramite Tailscale**, così resta valido il comportamento predefinito del plugin (solo endpoint `https://`). Con MagicDNS e i certificati HTTPS attivati per la tailnet, [`tailscale serve`](https://tailscale.com/kb/1312/serve) mette la porta di ntfy dietro `https://<machine>.<tailnet>.ts.net` con un certificato vero.
3. **Imposta il `base-url` di ntfy** su quell’indirizzo, e `behind-proxy: true`. L’endpoint che un dispositivo riceve è costruito a partire da `base-url`; se è sbagliato, Hermes viene mandato a un indirizzo che non può raggiungere.
4. **Se in ntfy hai attivato il controllo degli accessi**, permetti a chiunque di pubblicare sui topic UnifiedPush: `ntfy access '*' 'up*' write-only`. Il nome del topic è il segreto, come su `ntfy.sh`.
5. **Nell’app ntfy su ogni dispositivo**, imposta quell’indirizzo come server predefinito, poi disattiva e riattiva le notifiche in tempo reale in Talaria, così ogni dispositivo registra un endpoint sul tuo server.

### Esempio: ntfy in Docker dietro tailscale serve

**TL;DR:** tre comandi sulla macchina di Hermes, due impostazioni sul telefono.

È una configurazione con cui il plugin è stato usato: Hermes installato direttamente su un Mac, ntfy in Docker sulla stessa macchina e il telefono nella stessa tailnet. Sostituisci `<machine>.<tailnet>.ts.net` con il nome della macchina nella tailnet (lo mostra `tailscale status`), e `8447` con una qualsiasi porta HTTPS che `tailscale serve status` non elenca ancora.

```sh
# 1. ntfy, solo su loopback, a cui si indica l’indirizzo che useranno i dispositivi
docker run -d --name ntfy --restart unless-stopped \
  -p 127.0.0.1:2586:80 \
  -v ntfy-cache:/var/cache/ntfy \
  -e NTFY_BASE_URL=https://<machine>.<tailnet>.ts.net:8447 \
  -e NTFY_BEHIND_PROXY=true \
  -e NTFY_CACHE_FILE=/var/cache/ntfy/cache.db \
  binwiederhier/ntfy serve

# 2. HTTPS solo all’interno della tailnet, con il certificato di Tailscale
tailscale serve --bg --https=8447 http://127.0.0.1:2586

# 3. Controllalo tramite l’indirizzo che userà il telefono
curl https://<machine>.<tailnet>.ts.net:8447/v1/health    # {"healthy":true,...}
```

Sul telefono, con Tailscale connesso:

1. Nell’app ntfy: il menu in alto a destra, Impostazioni (Settings), Server predefinito (Default server), `https://<machine>.<tailnet>.ts.net:8447`. Non iscriverti a un topic a mano: questo non cambia il server predefinito, e Talaria crea il proprio.
2. In Talaria: Impostazioni, Notifiche, Notifiche in tempo reale. Attivale, oppure disattivale e riattivale se erano già attive, così il dispositivo si registra sul tuo server. Nell’elenco di ntfy compare allora una nuova voce per Talaria.

3. Facoltativo: l’app ntfy suggerisce WebSocket per un server diverso da `ntfy.sh`, per consumare meno batteria. Accetta il suo suggerimento («Use WebSockets»), oppure impostalo in Impostazioni, Avanzate (Advanced), Protocollo di connessione (Connection protocol). Sul server non cambia nulla: `tailscale serve` lascia passare WebSocket (`/<topic>/ws` risponde `101 Switching Protocols` tramite l’indirizzo della tailnet). Se poi l’app segnala un errore di connessione, riporta la stessa impostazione com’era.

Per vedere dove è andata una notifica, cerca la riga del plugin nel log del gateway di Hermes: `talaria-notify: sent to <host>: HTTP 200`. Finché vi compare ancora `ntfy.sh`, il dispositivo non si è ancora registrato sul tuo server.

Qui il server non richiede alcun accesso: qualsiasi dispositivo della tailnet può pubblicare e iscriversi, e il nome del topic è il segreto, come su `ntfy.sh`. Nulla è raggiungibile dall’esterno della tailnet, perché `tailscale serve` (a differenza di `tailscale funnel`) resta al suo interno. L’impostazione `allow_http_endpoints` del plugin resta `false`: l’indirizzo è `https://`.

Per annullare: `tailscale serve --https=8447 off` e `docker rm -f ntfy`.

Non provato: Hermes in un container Docker che raggiunge l’indirizzo della tailnet.

### Cose da sapere

- **È il dispositivo a decidere quale server viene usato, non il plugin.** Il plugin invia all’endpoint con cui ogni dispositivo si è registrato. Il server si cambia nell’app ntfy e registrandosi di nuovo da Talaria; aggiornare o riavviare il plugin non sposta nulla.
- **Ogni dispositivo deve restare connesso a Tailscale.** Finché non lo è, non arriva alcun push; il controllo di Talaria stesso porta comunque il rapporto più tardi. Android esegue una sola VPN alla volta.
- **La macchina di Hermes deve poter raggiungere l’indirizzo di ntfy.** Con Hermes in un container Docker, controlla dall’interno del container che il nome della tailnet venga risolto e risponda.
- L’app ntfy tiene aperta una propria connessione verso un server diverso da `ntfy.sh`, e nel frattempo mostra una notifica permanente.
- Senza HTTPS, imposta `allow_http_endpoints: true` al posto del passaggio 2. Tailscale cifra già la connessione, e ogni notifica è cifrata anche per il suo dispositivo.

## Su che cosa si basa questo plugin

Sta dietro il plugin Hermes Mobile di Hermes stesso e dipende da due cose che quel plugin oggi fa ma non documenta per terze parti: accetta un relay su `http://` in loopback, e la forma di ciò che vi invia. Se una delle due cambia, le notifiche in tempo reale si fermano e Talaria torna ai propri controlli finché questo plugin non viene aggiornato.

Il plugin avvia un piccolo listener HTTP dall’interno di Hermes. La documentazione dei plugin di Hermes non lo prevede né lo vieta.

## Per chi sviluppa app

Niente in questo plugin è legato a Talaria. Qualsiasi app che riceve UnifiedPush può ricevere le stesse notifiche:

1. Registrarsi presso un distributore UnifiedPush, come ntfy. Questo dà all’app un endpoint e le sue chiavi Web Push.
2. Registrare il dispositivo presso questo plugin, tramite una route protetta dall’accesso a Hermes.
3. Associare il profilo al plugin Hermes Mobile, dandogli l’indirizzo del relay fornito dalla route di stato di questo plugin. Conservare l’`install_id` e la `preview_key` che restituisce.
4. Decifrare ogni push (Web Push), poi aprirne la parte sigillata con la `preview_key`. Scartare un messaggio senza parte sigillata.

Le route, i passaggi e il formato dei messaggi sono in [docs/protocol.md](protocol.md).

Prima di costruirci sopra:

- **Niente push del browser.** I push non hanno l’intestazione VAPID, che i servizi push dei browser si aspettano, quindi una pagina web non può riceverli tramite il push del browser stesso.
- **È stato provato solo ntfy** come distributore. Esistono distributori UnifiedPush per Android e Linux; per iOS nessuno.
- **Un relay per profilo.** Un profilo associato tramite questo plugin non è più associato all’app ufficiale Hermes Mobile, e viceversa.

## Sviluppo

```sh
python -m pytest --no-skips    # richiede pytest, cryptography, fastapi e httpx; senza gli ultimi due i test delle route vengono saltati
```

Ogni pull request esegue lo stesso comando su GitHub (`.github/workflows/test.yml`). Prima di aprire una PR con una modifica al codice, esegui pytest e prova su Hermes 0.23.6 e 1.0.0. Su ciascuna versione installa il plugin, esegui `hermes talaria-notify doctor` e invia una notifica di prova con `hermes send -t push "test"` a un dispositivo registrato presso un server di push locale.

Vedi [AGENTS.md](../AGENTS.md) per ciò che deve restare vero quando si modifica il codice.

## Stato

Versione 0.2.0. Gli avvisi della posta in arrivo privata sono disattivati per impostazione predefinita. È stata usata su un solo telefono Android, tramite `ntfy.sh` e tramite un ntfy ospitato in proprio dietro Tailscale ([l’esempio qui sopra](#esempio-ntfy-in-docker-dietro-tailscale-serve)), e con un server di push locale.

## Ringraziamenti

Talaria si ispira a [hermes-conduit](https://github.com/kaishi00/hermes-conduit), il client iOS di kaishi00. È un progetto indipendente, scritto da zero sull’API nativa di Hermes: non condivide codice con hermes-conduit e non è compatibile con il plugin di Conduit né con il suo protocollo. Prende il nome dai calzari alati di Hermes. [Hermes Agent](https://github.com/NousResearch/hermes-agent) è opera di Nous Research. I push viaggiano tramite [UnifiedPush](https://unifiedpush.org) e [ntfy](https://ntfy.sh).

## Licenza

[MIT](../LICENSE), come [hermes-conduit](https://github.com/kaishi00/hermes-conduit). Il plugin non include codice di terze parti: usa i pacchetti `cryptography` e FastAPI forniti con Hermes.
