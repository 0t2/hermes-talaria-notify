<div align="center">

<img src="images/icon.svg" width="72" height="72" alt="">

# Talaria Notify

**Notificaciones en tiempo real para Talaria**

Un complemento para [Hermes Agent](https://github.com/NousResearch/hermes-agent) que envía las notificaciones a la app Android de [Talaria](https://github.com/0t2/hermes-talaria-android) en el momento en que se producen.<br>
Sin servidor propio: se ejecuta dentro del Hermes que ya tienes.

<a href="../README.md"><kbd>&nbsp;English&nbsp;</kbd></a>
<a href="README.zh-TW.md"><kbd>&nbsp;繁體中文&nbsp;</kbd></a>
<a href="README.zh-CN.md"><kbd>&nbsp;简体中文&nbsp;</kbd></a>
<a href="README.ja.md"><kbd>&nbsp;日本語&nbsp;</kbd></a>
<a href="README.ko.md"><kbd>&nbsp;한국어&nbsp;</kbd></a>
<a href="README.es.md"><kbd>&nbsp;<b>Español</b>&nbsp;</kbd></a>
<a href="README.pt-BR.md"><kbd>&nbsp;Português&nbsp;</kbd></a>
<a href="README.fr.md"><kbd>&nbsp;Français&nbsp;</kbd></a>
<a href="README.de.md"><kbd>&nbsp;Deutsch&nbsp;</kbd></a>
<a href="README.it.md"><kbd>&nbsp;Italiano&nbsp;</kbd></a>

[Instalación](#instalación) · [Registro de cambios](../CHANGELOG.md) · [Talaria para Android](https://github.com/0t2/hermes-talaria-android) · [Talaria para la web](https://github.com/0t2/hermes-talaria-web)

[![License: MIT](https://img.shields.io/badge/license-MIT-blue)](../LICENSE)

</div>

<br>

**En resumen**

- Un complemento en Hermes, la app ntfy en el teléfono y un interruptor en Talaria: las notificaciones llegan en segundos en lugar de minutos.
- No hay nada más que poner en marcha. De forma predeterminada el push pasa por el `ntfy.sh` público, que solo llega a ver un mensaje cifrado.
- Opcional: tu propio servidor ntfy dentro de una tailnet, para que nada salga de tu red y no haya límite diario.
- ¿No sabes cuál elegir? Dale [el prompt de más abajo](#deja-que-tu-hermes-lo-configure) a tu Hermes: examina tu instalación y te sugiere una opción.

> [!NOTE]
> Talaria es un cliente no oficial. Nous Research no lo ha creado, ni lo respalda ni ofrece soporte para él.

Talaria funciona sin este complemento: busca por su cuenta los informes programados y las respuestas que han terminado, con unos minutos de retraso. Con el complemento instalado en tu Hermes, la notificación llega en cuestión de segundos a todos los dispositivos que hayas registrado.

## Qué instalas

- **En el equipo de Hermes:** este complemento. Se ejecuta dentro de Hermes; no hay ningún otro servicio que iniciar.
- **En cada teléfono o tablet:** la app [ntfy](https://ntfy.sh), que recibe el push y se lo entrega a Talaria.
- **Ningún servidor propio.** De forma predeterminada el push pasa por el `ntfy.sh` público, que solo llega a ver un mensaje cifrado. Tener tu propio servidor ntfy es opcional.

Por ahora solo se admite ntfy. Talaria habla [UnifiedPush](https://unifiedpush.org), así que puede que otros distribuidores funcionen, pero no se ha probado ninguno.

Dos formas de transportar el push:

| | TL;DR | Elígela cuando |
|---|---|---|
| **`ntfy.sh`** (predeterminada) | Nada que poner en marcha ni que configurar. Se aplica un límite diario de mensajes. | Quieres el mínimo mantenimiento, o tu teléfono no está en una tailnet. |
| **[Tu propio ntfy en Tailscale](#tu-propio-servidor-ntfy-en-tailscale)** | Un contenedor y una línea de `tailscale serve`. Sin límite, y nada sale de tu red. El teléfono tiene que permanecer en Tailscale. | El equipo de Hermes y tu teléfono ya están en la misma tailnet. |

## Instalación

**TL;DR:** dos comandos en el equipo de Hermes y luego un interruptor en la app.

Talaria Notify es compatible con Hermes 0.23.6 y 1.0.0 y se prueba con ambas versiones. Necesita que el complemento Hermes Mobile (`hermes-mobile-app-connector`) esté activado. Hermes lo instala y lo activa de forma predeterminada cuando puede descargarlo.

Hermes 0.23.6 obtiene la entrada del conector del catálogo de complementos en línea, así que una instalación nueva sin conexión no tiene conector. Hermes 1.0.0 incluye la entrada en su catálogo integrado, pero en una instalación nueva sigue teniendo que descargar el complemento en sí.

```sh
hermes plugins install 0t2/hermes-talaria-notify --enable
hermes talaria-notify doctor
```

Los mismos dos comandos sirven en una instalación en el host y dentro de un contenedor Docker. No hace falta reiniciar.

Si se ejecuta en una terminal, la instalación termina con un menú con los dos ajustes del complemento. Elige **Done** (o pulsa `q`): los valores predeterminados son los adecuados salvo que uses tu propio servidor ntfy sin TLS.

Después, en Talaria, en cada dispositivo: Ajustes, Notificaciones, Notificaciones en tiempo real. Una vez registrado un dispositivo, `hermes send -t push "test"` envía una notificación por todo el recorrido sin llamar a ningún modelo.

En Android, **Progreso en vivo** está desactivado por defecto. Actívalo en cada dispositivo para recibir en silencio las actualizaciones de `/activity` de Hermes Mobile. Consumen cuota de notificaciones push. Las versiones anteriores del complemento siguen enviando las notificaciones habituales.

Para actualizar: `hermes plugins update talaria-notify`. Hermes 0.23.6 recarga el complemento por sí solo y lo indica; si en su lugar pide un reinicio, ejecuta `hermes gateway restart` (y reinicia el panel, si lo ejecutas por separado).

Al actualizar desde una copia instalada antes de que la dirección del relé llevara un token (consulta [CHANGELOG.md](../CHANGELOG.md)), ese reinicio hace falta siempre, tanto de la pasarela como de un panel que se ejecute por separado: hasta entonces Hermes sigue dando a las apps la dirección antigua, a la que el relé actualizado ya no responde. Después del reinicio hay que volver a vincular cada perfil. Talaria lo hace por su cuenta la próxima vez que sincroniza; abrir la app, o desactivar y volver a activar las notificaciones en tiempo real, lo hace al momento. Hasta que un dispositivo lo haya hecho, las notificaciones llegan por la comprobación propia de la app, con unos minutos de retraso.

Para eliminarlo: desactiva primero las notificaciones en tiempo real en la app, luego `hermes plugins remove talaria-notify`, y después reinicia Hermes (`hermes gateway restart`, y un panel que se ejecute por separado). El complemento deja de escuchar cuando Hermes lo descarga de memoria; el reinicio lo garantiza en un Hermes que no lo haga. Lo que queda es `plugin-data/talaria-notify/` en el directorio raíz de Hermes: `devices.json` (el endpoint de push y la clave pública de cada dispositivo), `relay-token` y un `devices.json.lock` (más `devices.json.corrupt` si el archivo se dañó alguna vez). Borra la carpeta cuando el complemento ya no esté. La app va primero porque un perfil que sigue vinculado conserva en Hermes la dirección del relé, donde ya no responde nada.

### Deja que tu Hermes lo configure

**TL;DR:** pega esto en un chat con tu Hermes. Revisa tu instalación, instala el complemento, recomienda un servidor de push para tu entorno y espera tu respuesta antes de ejecutar nada fuera de Hermes.

```text
Configura las notificaciones en tiempo real de Talaria en este Hermes. Lee primero el
README de https://github.com/0t2/hermes-talaria-notify y luego sigue los pasos de abajo.
Pregúntame antes de hacer cualquier cosa que cambie este equipo fuera de Hermes.

1. Comprueba, y dime qué has encontrado:
   - tu versión de Hermes (el complemento se prueba con 0.23.6 y 1.0.0) y si el
     complemento `hermes-mobile-app-connector` está activado;
   - si te ejecutas en el host o dentro de un contenedor Docker;
   - si este equipo tiene Tailscale (`tailscale status`) y Docker (`docker version`);
   - si aquí ya hay un servidor ntfy en marcha.

2. Instala el complemento: `hermes plugins install 0t2/hermes-talaria-notify --enable` y
   después `hermes talaria-notify doctor`. Enséñame lo que ha mostrado doctor. Si la
   instalación abre un menú de ajustes, deja los valores predeterminados. No cambies
   ningún otro ajuste de Hermes.

3. Recomienda una forma de transportar el push, en dos o tres frases que mencionen lo
   que encontraste en el paso 1, y espera mi respuesta:
   - El `ntfy.sh` público: nada que poner en marcha, un límite diario de mensajes, y el
     teléfono solo necesita internet. Recomiéndalo cuando este equipo no tenga
     Tailscale o no tenga Docker, o cuando yo quiera el mínimo mantenimiento.
   - Mi propio ntfy dentro de mi tailnet: un contenedor y una línea de
     `tailscale serve`, sin límite, nada sale de mi red, pero el teléfono tiene que
     permanecer en Tailscale. Recomiéndalo cuando este equipo esté en una tailnet y
     haya Docker disponible, y pregúntame si mi teléfono está en la misma tailnet.
   - Mi propio ntfy sin HTTPS: solo si lo pido. Necesita el ajuste del complemento
     `allow_http_endpoints: true`.

4. Si elijo mi propio ntfy, sigue "Example: ntfy in Docker behind tailscale serve" del
   README. Mira primero `tailscale serve status`, elige un puerto HTTPS que esté libre
   y no toques lo que ya se sirve. Después comprueba `/v1/health` a través de la
   dirección de la tailnet. Si estás dentro de un contenedor y no puedes ejecutar
   Docker ni Tailscale, dame los comandos ya rellenados para este equipo y espera a
   que te diga que se han ejecutado. Si Hermes se ejecuta en un contenedor, comprueba
   también desde dentro de él que la dirección de ntfy se resuelve y responde.

5. Termina con lo que hago yo en el teléfono, con la dirección real ya rellenada:
   instalar la app ntfy; con mi propio servidor, definirlo como servidor predeterminado
   en los ajustes de ntfy; después, en Talaria, abrir Ajustes, Notificaciones,
   Notificaciones en tiempo real y activarlo (desactivarlo y volver a activarlo si ya
   estaba activado). Dime que no me suscriba a un tema a mano. Luego ofréceme ejecutar
   `hermes send -t push "test"`, y lee el log de la pasarela en busca de la línea
   `talaria-notify: sent to <host>` para confirmar por qué servidor ha pasado.
```

## Cómo funciona

```
Hermes termina una tarea programada o una respuesta
  -> el complemento Hermes Mobile envía la notificación a este complemento, por loopback
  -> este complemento la cifra para cada dispositivo registrado (Web Push, RFC 8291) y la
     envía al endpoint de ntfy del dispositivo
  -> la app ntfy del dispositivo se la entrega a Talaria, que la descifra y la muestra
```

- El complemento escucha solo en `127.0.0.1:8377`. No se abre nada a la red; solo hace peticiones salientes.
- Ese listener solo responde a programas del equipo de Hermes. Rechaza una petición hecha por una página web (una con `Origin`, o con un `Host` distinto de `127.0.0.1:8377` o `localhost:8377`), una que haya llegado a través de un proxy (`X-Forwarded-…`, `Forwarded` o `Via`) y una que haya enviado el propio complemento, para que el endpoint de un dispositivo no pueda hacer que una notificación vuelva a entrar. No pongas un proxy delante.
- La dirección a la que Hermes envía las notificaciones termina en un token aleatorio, creado en el primer uso y guardado en `plugin-data/talaria-notify/relay-token`, que solo tú puedes leer. Una petición sin él recibe un `404`, de modo que un programa ejecutado por otro usuario del equipo no puede hacer que se envíe nada a tus dispositivos, ni se le dice qué dispositivos hay ni cómo fueron los push. Los programas que ejecutas tú sí pueden leer ese archivo, igual que pueden leer el resto de tu directorio de Hermes.
- Esto se cumple mientras Hermes ocupe el puerto. Un programa que escuche en `127.0.0.1:8377` antes que Hermes, o mientras la pasarela está detenida, recibe en su lugar lo que Hermes envía ahí: la dirección con su token, y las notificaciones tal como las cifró Hermes, que no puede leer. El complemento lo indica entonces en el log (`port 8377 is held by a program that does not answer as this plugin's relay`) y `doctor` falla. Además, cualquier programa del equipo puede mantener ocupado el listener, de modo que las notificaciones llegan tarde, por la comprobación propia de la app. En un equipo que compartes con personas en las que no confías, mantén la pasarela en marcha y mira `doctor` cuando dejen de llegar notificaciones.
- Reenvía lo que envía el complemento Hermes Mobile sin leerlo, salvo el tipo de la notificación. El texto de una notificación ya viene cifrado por Hermes con una clave que solo tienen tus dispositivos, y se cifra una vez más para cada dispositivo.
- Qué notificaciones existen, y cuándo una tarea se queda en silencio, lo decide el complemento Hermes Mobile, no este.
- Un dispositivo se registra a través de rutas protegidas por tu inicio de sesión de Hermes. Los registros se guardan en `plugin-data/talaria-notify/devices.json`, en tu directorio de Hermes, y solo tú puedes leerlos. Contienen el endpoint de push y la clave pública de cada dispositivo.
- Si borras `relay-token`, se crea uno nuevo. Entonces hay que volver a vincular todos los perfiles, como tras la actualización descrita en Instalación.
- Los logs nombran el host del servidor de push y el resultado, nunca un endpoint, una clave ni ningún texto.

## Límites

- **`ntfy.sh` tiene un límite diario de mensajes** para el uso gratuito. Cada notificación cuenta una vez por dispositivo. Cuando se alcanza el límite, el complemento no reintenta; la comprobación propia de la app sigue trayendo el informe más tarde. Para no superarlo, elige en la app qué tipos de notificación recibe un dispositivo, o usa tu propio servidor ntfy.
- **No se ha probado en Windows.** Allí el listener se queda el puerto para él solo, pero no se ha ejecutado nada en ese sistema.
- **Un perfil no puede estar vinculado al mismo tiempo con la app oficial Hermes Mobile.** Hermes guarda una sola dirección de relé por perfil.
- **Con `plugins.isolation: host` no hay ninguna notificación push**, porque el propio complemento Hermes Mobile no puede ejecutarse ahí.
- Cada intento de envío dispone de 10 segundos en total para resolver el nombre del servidor, conectarse, enviar el push y leer la respuesta. Los fallos transitorios, como la falta de conexión, un tiempo de espera agotado, un `408`, un `5xx` que admite reintentos o la saturación de las consultas de nombres, permiten hasta tres reintentos si hay sitio en la cola. Los reintentos se programan 1, 2 y 4 segundos después del fallo anterior, respectivamente, y se ejecutan aparte de los primeros intentos, cuatro a la vez. Con los tres reintentos y sin espera en la cola, los errores inmediatos llevan unos 7 segundos y los tiempos de espera agotados en cada intento, unos 47. Si el push sigue fallando cuando terminan los reintentos, se descarta la notificación para ese dispositivo. La saturación de las consultas de nombres deja intacto el contador de fallos del dispositivo.
- Cuando Hermes se detiene o descarga el complemento, los envíos en cola se descartan y los que están en curso pueden interrumpirse. La comprobación de Talaria trae el informe más tarde.
- ntfy responde `507` para un dispositivo cuya app ntfy no está conectada a él (desinstalada, o aún sin configurar). Eso no se reintenta, y el registro se conserva.
- A un dispositivo al que no llegaron cinco notificaciones seguidas se le intenta enviar una vez cada 15 minutos en lugar de cada vez, hasta que un push llega; la ruta de estado lo indica y `doctor` lo señala. Mientras esa comprobación esté en cola o en curso, las demás notificaciones omiten ese dispositivo. Tras 30 días sin ningún envío correcto su registro se elimina, igual que se elimina de inmediato cuando el servidor de push dice que el endpoint ya no existe (`404`, `410`). La app se registra de nuevo por su cuenta la próxima vez que sincroniza. Los envíos que no se pudieron cifrar o que bloqueó `allow_http_endpoints` quedan fuera de estos límites.
- Una notificación demasiado larga para un solo push (unos 4 KB) se sustituye por una nota breve sin su texto. Talaria no muestra nada por esa nota; su propia comprobación trae el informe más tarde.
- Como máximo 16 dispositivos por perfil, y 64 perfiles con dispositivos.
- Desde que se inició el relé, `doctor` muestra el último resultado de cada registro activo y los motivos de las últimas 32 bajas automáticas entre todos los perfiles. Al volver a registrar un dispositivo se borra su resultado anterior.
- El relé comprueba el registro antes del primer intento y de cada reintento. Omite el dispositivo si el registro se eliminó o se sustituyó, o si el dispositivo está en pausa. Si una prueba con el mismo registro tiene éxito, el relé envía la notificación en cola. Tras una actualización, reinicia cualquier panel que aún ejecute el código anterior antes de volver a registrar el dispositivo. Con ese código, el relé no puede distinguir dos registros idénticos hechos en el mismo segundo.
- Si `devices.json` se daña alguna vez, no se reenvía nada, el log lo dice en cada notificación y `doctor` falla. El siguiente dispositivo que se registre inicia un archivo nuevo; el complemento conserva el antiguo a su lado como `devices.json.corrupt` en lugar de sobrescribirlo. Los dispositivos que figuraban en él tienen que desactivar y volver a activar las notificaciones en tiempo real. Un `devices.json` o un `relay-token` que no se puede abrir (cambió su propietario o sus permisos) se deja como está y se avisa del mismo modo: corrige los permisos, no hay que volver a vincular nada. Si el archivo está dañado, eliminar un dispositivo devuelve un error y deja el archivo en su sitio.

## Ajustes

En el `config.yaml` del directorio raíz de Hermes, bajo `plugins.entries.talaria-notify.settings`:

| Clave | Valor predeterminado | Significado |
|---|---|---|
| `port` | `8377` | Puerto de loopback del relé |
| `private_inbox` | `false` | Permite avisos de `talaria-cli` para la bandeja privada de Android sin texto ni título. Tras vincular el dispositivo, usa `talaria push NAME CODE` para activarlos o `talaria push NAME off` para desactivarlos. |
| `allow_http_endpoints` | `false` | Enviar también a endpoints `http://`: un ntfy autoalojado sin TLS |

Con `ntfy.sh` no hay nada que configurar: sus endpoints ya son `https://`, y Hermes no necesita ningún certificado para este complemento.

Reinicia Hermes después de cambiar `port`: el listener solo se mueve entonces, y las apps se vinculan de nuevo con la nueva dirección en su siguiente sincronización. `allow_http_endpoints` se lee en cada envío: al desactivarlo, el complemento deja de enviar a los endpoints `http://` que se registraron mientras estaba activado. Un ajuste que no se puede usar (un puerto fuera del intervalo de 1024 a 65535, una configuración que no se puede leer) deja paso al valor predeterminado, y `doctor` falla hasta que se corrija.

## Tu propio servidor ntfy en Tailscale

**TL;DR:** ejecuta ntfy junto a Hermes, ponlo detrás de `tailscale serve` para tener HTTPS y apunta la app ntfy hacia él. El complemento no necesita ningún ajuste para esto.

Opcional. Con un servidor ntfy dentro de tu tailnet, las notificaciones nunca salen de tu propia red, y `ntfy.sh` y sus límites dejan de intervenir. Este complemento no necesita ningún cambio para ello: envía al endpoint que la app ntfy le entregue a Talaria, sea cual sea.

Qué hace falta:

1. **Ejecuta ntfy** en un equipo de tu tailnet; el propio equipo de Hermes sirve. Consulta [la guía de instalación de ntfy](https://docs.ntfy.sh/install/).
2. **Dale HTTPS a través de Tailscale**, para que valga el comportamiento predeterminado del complemento (solo endpoints `https://`). Con MagicDNS y los certificados HTTPS activados en la tailnet, [`tailscale serve`](https://tailscale.com/kb/1312/serve) pone el puerto de ntfy detrás de `https://<machine>.<tailnet>.ts.net` con un certificado real.
3. **Define el `base-url` de ntfy** con esa dirección, y `behind-proxy: true`. El endpoint que recibe un dispositivo se construye a partir de `base-url`; uno incorrecto envía a Hermes a una dirección a la que no puede llegar.
4. **Si activaste el control de acceso en ntfy**, permite que cualquiera publique en los temas de UnifiedPush: `ntfy access '*' 'up*' write-only`. El nombre del tema es el secreto, como en `ntfy.sh`.
5. **En la app ntfy de cada dispositivo**, define esa dirección como servidor predeterminado y luego desactiva y vuelve a activar las notificaciones en tiempo real en Talaria, para que cada dispositivo registre un endpoint en tu servidor.

### Ejemplo: ntfy en Docker detrás de tailscale serve

**TL;DR:** tres comandos en el equipo de Hermes, dos ajustes en el teléfono.

Esta es una configuración con la que se ha usado el complemento: Hermes instalado directamente en un Mac, ntfy en Docker en el mismo equipo y el teléfono en la misma tailnet. Sustituye `<machine>.<tailnet>.ts.net` por el nombre del equipo en la tailnet (lo muestra `tailscale status`) y `8447` por cualquier puerto HTTPS que `tailscale serve status` no liste todavía.

```sh
# 1. ntfy, solo en loopback, sabiendo qué dirección usarán los dispositivos
docker run -d --name ntfy --restart unless-stopped \
  -p 127.0.0.1:2586:80 \
  -v ntfy-cache:/var/cache/ntfy \
  -e NTFY_BASE_URL=https://<machine>.<tailnet>.ts.net:8447 \
  -e NTFY_BEHIND_PROXY=true \
  -e NTFY_CACHE_FILE=/var/cache/ntfy/cache.db \
  binwiederhier/ntfy serve

# 2. HTTPS solo dentro de la tailnet, con el certificado de Tailscale
tailscale serve --bg --https=8447 http://127.0.0.1:2586

# 3. Compruébalo a través de la dirección que usará el teléfono
curl https://<machine>.<tailnet>.ts.net:8447/v1/health    # {"healthy":true,...}
```

En el teléfono, con Tailscale conectado:

1. En la app ntfy: el menú de arriba a la derecha, Ajustes (Settings), Servidor predeterminado (Default server), `https://<machine>.<tailnet>.ts.net:8447`. No te suscribas a un tema a mano: eso no cambia el servidor predeterminado, y Talaria crea el suyo.
2. En Talaria: Ajustes, Notificaciones, Notificaciones en tiempo real. Actívalo, o desactívalo y vuelve a activarlo si ya estaba activado, para que el dispositivo se registre en tu servidor. Entonces aparece una entrada nueva para Talaria en la lista de ntfy.

3. Opcional: la app ntfy sugiere WebSocket para un servidor que no sea `ntfy.sh`, para gastar menos batería. Acepta su sugerencia («Use WebSockets») o defínelo en Ajustes, Avanzado (Advanced), Protocolo de conexión (Connection protocol). En el servidor no cambia nada: `tailscale serve` deja pasar WebSocket (`/<topic>/ws` responde `101 Switching Protocols` a través de la dirección de la tailnet). Si después la app informa de un error de conexión, vuelve a dejar ese mismo ajuste como estaba.

Para ver adónde fue una notificación, busca la línea del complemento en el log de la pasarela de Hermes: `talaria-notify: sent to <host>: HTTP 200`. Mientras siga nombrando `ntfy.sh`, el dispositivo aún no se ha registrado en tu servidor.

Aquí el servidor no pide inicio de sesión: cualquier dispositivo de la tailnet puede publicar y suscribirse, y el nombre del tema es el secreto, como en `ntfy.sh`. No se puede llegar a nada desde fuera de la tailnet, porque `tailscale serve` (a diferencia de `tailscale funnel`) no sale de ella. El `allow_http_endpoints` del complemento sigue en `false`: la dirección es `https://`.

Para deshacerlo: `tailscale serve --https=8447 off` y `docker rm -f ntfy`.

No se ha probado: que Hermes, en un contenedor Docker, llegue a la dirección de la tailnet.

### Cosas que conviene saber

- **El servidor que se usa lo decide el dispositivo, no el complemento.** El complemento envía al endpoint con el que se registró cada dispositivo. Cambiar de servidor se hace en la app ntfy y registrándose de nuevo desde Talaria; actualizar o reiniciar el complemento no mueve nada.
- **Cada dispositivo tiene que seguir conectado a Tailscale.** Mientras no lo esté, no llega ningún push; la comprobación propia de Talaria sigue trayendo el informe más tarde. Android solo mantiene una VPN a la vez.
- **El equipo de Hermes tiene que poder llegar a la dirección de ntfy.** Con Hermes en un contenedor Docker, comprueba desde dentro del contenedor que el nombre de la tailnet se resuelve y responde.
- La app ntfy mantiene abierta su propia conexión con un servidor que no sea `ntfy.sh`, y muestra una notificación permanente mientras lo hace.
- Sin HTTPS, define `allow_http_endpoints: true` en lugar del paso 2. Tailscale ya cifra la conexión, y además cada notificación se cifra para su dispositivo.

## De qué depende este complemento

Se sitúa detrás del complemento Hermes Mobile del propio Hermes y depende de dos cosas que ese complemento hace hoy pero no documenta para terceros: que acepta un relé en `http://` por loopback, y la forma de lo que envía ahí. Si cualquiera de las dos cambia, las notificaciones en tiempo real se detienen y Talaria vuelve a sus propias comprobaciones hasta que este complemento se actualice.

El complemento inicia un pequeño listener HTTP desde dentro de Hermes. La documentación de complementos de Hermes ni lo ofrece ni lo prohíbe.

## Para desarrolladores de apps

Nada en este complemento está atado a Talaria. Cualquier app que reciba UnifiedPush puede recibir las mismas notificaciones:

1. Registrarse con un distribuidor de UnifiedPush, como ntfy. Este le da a la app un endpoint y sus claves de Web Push.
2. Registrar el dispositivo en este complemento, mediante una ruta protegida por el inicio de sesión de Hermes.
3. Vincular el perfil con el complemento Hermes Mobile, dándole la dirección del relay que da la ruta de estado de este complemento. Guardar el `install_id` y el `preview_key` que devuelve.
4. Descifrar cada push (Web Push) y luego abrir su parte sellada con el `preview_key`. Descartar los mensajes sin parte sellada.

Las rutas, los pasos y el formato de los mensajes están en [docs/protocol.md](protocol.md).

Antes de construir sobre esto:

- **Sin push del navegador.** Los push no llevan cabecera VAPID, que los servicios de push de los navegadores esperan, así que una página web no puede recibirlos por el push del propio navegador.
- **Solo se ha probado ntfy** como distribuidor. Hay distribuidores de UnifiedPush para Android y Linux; para iOS no hay ninguno.
- **Un relay por perfil.** Un perfil vinculado a través de este complemento deja de estar vinculado con la app oficial Hermes Mobile, y al revés.

## Desarrollo

```sh
python -m pytest --no-skips    # necesita pytest, cryptography, fastapi y httpx; sin los dos últimos se omiten las pruebas de rutas
```

Cada pull request ejecuta lo mismo en GitHub (`.github/workflows/test.yml`). Antes de abrir un PR con un cambio de código, ejecuta pytest y prueba en Hermes 0.23.6 y 1.0.0. En cada versión, instala el complemento, ejecuta `hermes talaria-notify doctor` y envía una notificación de prueba a un dispositivo registrado en un servidor de push local con `hermes send -t push "test"`.

Consulta [AGENTS.md](../AGENTS.md) para saber qué debe seguir cumpliéndose al cambiar el código.

## Estado

Versión 0.2.0. Los avisos del buzón privado están desactivados de forma predeterminada. Se ha usado en un teléfono Android, a través de `ntfy.sh` y de un ntfy autoalojado detrás de Tailscale ([el ejemplo de más arriba](#ejemplo-ntfy-en-docker-detrás-de-tailscale-serve)), y con un servidor de push local.

## Agradecimientos

Talaria se inspira en [hermes-conduit](https://github.com/kaishi00/hermes-conduit), el cliente para iOS de kaishi00. Es un proyecto independiente, escrito desde cero sobre la API nativa de Hermes: no comparte código con hermes-conduit ni es compatible con el complemento de Conduit o su protocolo. Debe su nombre a las sandalias aladas de Hermes. [Hermes Agent](https://github.com/NousResearch/hermes-agent) es obra de Nous Research. Los push viajan por [UnifiedPush](https://unifiedpush.org) y [ntfy](https://ntfy.sh).

## Licencia

[MIT](../LICENSE), igual que [hermes-conduit](https://github.com/kaishi00/hermes-conduit). El complemento no incluye código de terceros: usa los paquetes `cryptography` y FastAPI que vienen con Hermes.
