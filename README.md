<div align="center">

<img src="docs/images/icon.svg" width="72" height="72" alt="">

# Talaria Notify

**Real-time notifications for Talaria**

A plugin for [Hermes Agent](https://github.com/NousResearch/hermes-agent) that sends notifications to the [Talaria](https://github.com/0t2/hermes-talaria-android) Android app as they happen.<br>
No server of its own: it runs inside the Hermes you already have.

<a href="README.md"><kbd>&nbsp;<b>English</b>&nbsp;</kbd></a>
<a href="docs/README.zh-TW.md"><kbd>&nbsp;繁體中文&nbsp;</kbd></a>
<a href="docs/README.zh-CN.md"><kbd>&nbsp;简体中文&nbsp;</kbd></a>
<a href="docs/README.ja.md"><kbd>&nbsp;日本語&nbsp;</kbd></a>
<a href="docs/README.ko.md"><kbd>&nbsp;한국어&nbsp;</kbd></a>
<a href="docs/README.es.md"><kbd>&nbsp;Español&nbsp;</kbd></a>
<a href="docs/README.pt-BR.md"><kbd>&nbsp;Português&nbsp;</kbd></a>
<a href="docs/README.fr.md"><kbd>&nbsp;Français&nbsp;</kbd></a>
<a href="docs/README.de.md"><kbd>&nbsp;Deutsch&nbsp;</kbd></a>
<a href="docs/README.it.md"><kbd>&nbsp;Italiano&nbsp;</kbd></a>

[Install](#install) · [Changelog](CHANGELOG.md) · [Talaria for Android](https://github.com/0t2/hermes-talaria-android) · [Talaria for the web](https://github.com/0t2/hermes-talaria-web)

[![License: MIT](https://img.shields.io/badge/license-MIT-blue)](LICENSE)

</div>

<br>

**TL;DR**

- One plugin on Hermes, the ntfy app on the phone, one switch in Talaria: notifications arrive in seconds instead of minutes.
- Nothing else to run. By default the push goes through the public `ntfy.sh`, which only ever sees an encrypted message.
- Optional: your own ntfy server inside a tailnet, so that nothing leaves your network and there is no daily limit.
- Not sure which? Give [the prompt below](#let-your-hermes-set-it-up) to your Hermes: it looks at your setup and suggests one.

> [!NOTE]
> Talaria is an unofficial client. It is not made, endorsed or supported by Nous Research.

Talaria works without this plugin: it checks for finished scheduled reports and replies by itself, a few minutes late. With the plugin installed on your Hermes, the notification arrives within seconds, on every device you registered.

## What you install

- **On the Hermes machine:** this plugin. It runs inside Hermes; there is no other service to start.
- **On each phone or tablet:** the [ntfy](https://ntfy.sh) app, which receives the push and hands it to Talaria.
- **No server of your own.** By default the push goes through the public `ntfy.sh`, which only ever sees an encrypted message. Running your own ntfy server is optional.

Only ntfy is supported for now. Talaria speaks [UnifiedPush](https://unifiedpush.org), so other distributors may work, but none has been tested.

Two ways to carry the push:

| | TL;DR | Choose it when |
|---|---|---|
| **`ntfy.sh`** (default) | Nothing to run or set. A daily message limit applies. | You want the least to maintain, or your phone is not on a tailnet. |
| **[Your own ntfy on Tailscale](#your-own-ntfy-server-on-tailscale)** | One container and one `tailscale serve` line. No limit, and nothing leaves your network. The phone has to stay on Tailscale. | The Hermes machine and your phone are already on the same tailnet. |

## Install

**TL;DR:** two commands on the Hermes machine, then one switch in the app.

Talaria Notify supports and is tested on Hermes 0.23.6 and 1.0.0. It needs the Hermes Mobile plugin (`hermes-mobile-app-connector`) enabled. Hermes installs and enables it by default when it can download it.

Hermes 0.23.6 gets the connector's entry from the live plugin catalog, so a fresh offline install has no connector. Hermes 1.0.0 includes the entry in its bundled catalog and still needs to download the plugin itself on a fresh install.

```sh
hermes plugins install 0t2/hermes-talaria-notify --enable
hermes talaria-notify doctor
```

The same two commands work on a host install and inside a Docker container. No restart is needed.

Run in a terminal, the install ends with a menu of the plugin's two settings. Choose **Done** (or press `q`): the defaults are right unless you run your own ntfy server without TLS.

Then, in Talaria on each device: Settings, Notifications, Real-time notifications. Once a device is registered, `hermes send -t push "test"` sends a notification through the whole path without calling a model.

On Android, **Live progress** is off by default. Turn it on per device to receive silent updates when Hermes Mobile sends `/activity`. They use your push quota. Older plugins still deliver regular notifications.

To update: `hermes plugins update talaria-notify`. Hermes 0.23.6 reloads the plugin by itself and says so; if it asks for a restart instead, run `hermes gateway restart` (and restart the dashboard, if you run one separately).

Updating from a copy installed before the relay's address carried a token (see [CHANGELOG.md](CHANGELOG.md)) always needs that restart, of the gateway and of a dashboard run separately: until then Hermes still hands the apps the old address, which the updated relay no longer answers. After the restart each profile has to be paired again. Talaria does that by itself the next time it syncs; opening the app, or turning real-time notifications off and on, does it at once. Until a device has done so, notifications arrive by the app's own check, a few minutes late.

To remove: turn real-time notifications off in the app first, then `hermes plugins remove talaria-notify`, then restart Hermes (`hermes gateway restart`, and a dashboard run separately). The plugin stops listening when Hermes unloads it; the restart makes sure of it on a Hermes that does not. What stays behind is `plugin-data/talaria-notify/` in the root Hermes home: `devices.json` (each device's push endpoint and public key), `relay-token`, and a `devices.json.lock` (plus `devices.json.corrupt` if the file was ever damaged). Delete the folder once the plugin is gone. The app comes first because a profile that is still paired keeps the relay's address in Hermes, where nothing answers any more.

### Let your Hermes set it up

**TL;DR:** paste this into a chat with your Hermes. It checks your setup, installs the plugin, recommends a push server for your environment and waits for your answer before it runs anything outside Hermes.

```text
Set up real-time notifications for Talaria on this Hermes. Read the README at
https://github.com/0t2/hermes-talaria-notify first, then work through the steps below.
Ask me before anything that changes this machine outside Hermes.

1. Check, and tell me what you found:
   - your Hermes version (the plugin is tested on 0.23.6 and 1.0.0) and whether the
     `hermes-mobile-app-connector` plugin is enabled;
   - whether you run on the host or inside a Docker container;
   - whether this machine has Tailscale (`tailscale status`) and Docker (`docker version`);
   - whether an ntfy server is already running here.

2. Install the plugin: `hermes plugins install 0t2/hermes-talaria-notify --enable`, then
   `hermes talaria-notify doctor`. Show me what doctor printed. If the install opens a
   settings menu, leave the defaults. Do not change any other Hermes setting.

3. Recommend one way to carry the push, in two or three sentences that name what you
   found in step 1, and wait for my answer:
   - The public `ntfy.sh`: nothing to run, a daily message limit, and the phone only
     needs the internet. Recommend it when this machine has no Tailscale or no Docker,
     or when I want the least to maintain.
   - My own ntfy inside my tailnet: one container and one `tailscale serve` line, no
     limit, nothing leaves my network, but the phone has to stay on Tailscale.
     Recommend it when this machine is on a tailnet and Docker is available, and ask
     whether my phone is on the same tailnet.
   - My own ntfy without HTTPS: only if I ask for it. It needs the plugin setting
     `allow_http_endpoints: true`.

4. If I choose my own ntfy, follow "Example: ntfy in Docker behind tailscale serve" in
   the README. Look at `tailscale serve status` first, pick an HTTPS port that is free
   and leave what is already served alone. Afterwards check `/v1/health` through the
   tailnet address. If you are inside a container and cannot run Docker or Tailscale,
   give me the commands filled in for this machine and wait until I say they ran. If
   Hermes runs in a container, also check from inside it that the ntfy address
   resolves and answers.

5. Finish with what I do on my phone, with the real address filled in: install the
   ntfy app; with my own server, set it as the default server in ntfy's settings; then
   in Talaria open Settings, Notifications, Real-time notifications and turn it on
   (off and on again if it was on). Tell me not to subscribe to a topic by hand.
   Then offer to run `hermes send -t push "test"`, and read the gateway log for the
   line `talaria-notify: sent to <host>` to confirm which server it went through.
```

## How it works

```
Hermes finishes a scheduled job or a reply
  -> the Hermes Mobile plugin posts the notification to this plugin, on loopback
  -> this plugin encrypts it for each registered device (Web Push, RFC 8291) and posts it
     to the device's ntfy endpoint
  -> the ntfy app on the device hands it to Talaria, which decrypts it and notifies
```

- The plugin listens on `127.0.0.1:8377` only. Nothing is opened to the network; it only makes outgoing requests.
- That listener answers programs on the Hermes machine only. It refuses a request made by a web page (one with an `Origin`, or a `Host` other than `127.0.0.1:8377` or `localhost:8377`), one that came through a proxy (`X-Forwarded-…`, `Forwarded` or `Via`), and one that the plugin itself sent, so that a device's endpoint cannot lead a notification back in. Do not put a proxy in front of it.
- The address Hermes posts notifications to ends in a random token, made on first use and kept in `plugin-data/talaria-notify/relay-token`, readable by you only. A request without it gets `404`, so a program run by another user of the machine cannot have anything sent to your devices, and is not told which devices there are or how the pushes went. Programs you run yourself can read that file, as they can read the rest of your Hermes home.
- This holds while Hermes holds the port. A program that listens on `127.0.0.1:8377` before Hermes does, or while the gateway is stopped, receives what Hermes posts there instead: the address with its token, and the notifications as Hermes encrypted them, which it cannot read. The plugin then says so in the log (`port 8377 is held by a program that does not answer as this plugin's relay`) and `doctor` fails. Any program on the machine can also keep the listener busy, so that notifications arrive late, by the app's own check. On a machine you share with people you do not trust, keep the gateway running, and look at `doctor` when notifications stop.
- It forwards what the Hermes Mobile plugin sends without reading it, apart from the notification's kind. The text of a notification is already encrypted by Hermes with a key only your devices hold, and is encrypted once more for each device.
- Which notifications exist, and when a job stays silent, is decided by the Hermes Mobile plugin, not here.
- A device registers through routes behind your Hermes sign-in. The registrations are kept in `plugin-data/talaria-notify/devices.json` in your Hermes home, readable by you only. They hold each device's push endpoint and public key.
- Deleting `relay-token` makes a new one. Every profile then has to be paired again, as after the update described under Install.
- Logs name the push server's host and the result, never an endpoint, a key or any text.

## Limits

- **`ntfy.sh` has a daily message limit** for free use. Every notification counts once per device. When the limit is reached the plugin does not retry; the app's own check still brings the report later. To stay under it, choose in the app which kinds of notification a device receives, or run your own ntfy server.
- **Not tried on Windows.** The listener takes the port for itself alone there, but nothing has been run on it.
- **A profile cannot be paired with the official Hermes Mobile app at the same time.** Hermes keeps one relay address per profile.
- **Under `plugins.isolation: host` there are no push notifications at all**, because the Hermes Mobile plugin itself cannot run there.
- An attempt to reach a push server has 10 seconds in all to look up the name, connect, send the push and read the answer. Temporary failures such as no connection, a timeout, `408`, a retryable `5xx` or all name lookup slots being busy can get up to three retries if the queue has room. Retries are due 1, 2 and 4 seconds after the preceding failure and run separately from first attempts, four at a time. With all three retries and no queue delay, immediate errors take about 7 seconds and repeated timeouts about 47. If the push still fails when retries end, the notification is dropped for that device. A full name lookup pool leaves the device's failure count unchanged.
- When Hermes stops or unloads the plugin, queued pushes are dropped and pushes still in flight can be interrupted. Talaria's own check brings the report later.
- ntfy answers `507` for a device whose ntfy app is not connected to it (uninstalled, or not yet set up). That is not retried, and the registration is kept.
- A device that five notifications in a row did not reach is tried once every 15 minutes instead of every time, until a push goes through; the status route says so and `doctor` notes it. While this check is queued or running, other notifications skip that device. After 30 days without a success its registration is removed, as it is at once when the push server says the endpoint is gone (`404`, `410`). The app registers again by itself the next time it syncs. A push that could not be encrypted or was blocked by `allow_http_endpoints` does not count toward these limits.
- A notification too long for one push (about 4 KB) is replaced by a short note without its text. Talaria shows nothing for that note; its own check brings the report later.
- At most 16 devices per profile, and 64 profiles with devices.
- `doctor` shows the latest push result for each current registration since the relay started. It also keeps the reasons for up to 32 recent automatic removals across all profiles. Registering again clears the previous result.
- Before the first attempt and each retry, the relay checks the registration. It skips that device if the registration was removed or replaced, or the device is resting. A successful test on the same registration lets the queued notification through. After an update, restart any dashboard still running the old code before registering again. With that code, the relay cannot tell identical registrations made in the same second apart.
- If `devices.json` is ever damaged, nothing is forwarded, the log says so at every notification and `doctor` fails. The next device to register starts a new file; the plugin keeps the old one as `devices.json.corrupt` beside it instead of writing over it. The devices in it have to turn real-time notifications off and on again. A `devices.json` or `relay-token` that cannot be opened (its owner or permissions changed) is left as it is and reported the same way: put the permissions right, nothing has to be paired again. Deleting a device returns an error while the file is damaged and leaves the file in place.

## Settings

In `config.yaml` of the root Hermes home, under `plugins.entries.talaria-notify.settings`:

| Key | Default | Meaning |
|---|---|---|
| `port` | `8377` | Loopback port of the relay |
| `private_inbox` | `false` | Allow optional Android private inbox reminders from `talaria-cli`. The push contains no message text or title. Use `talaria push NAME CODE` after pairing, or `talaria push NAME off` to stop. |
| `allow_http_endpoints` | `false` | Also send to `http://` endpoints: a self-hosted ntfy without TLS |

With `ntfy.sh` there is nothing to set: its endpoints are `https://` already, and Hermes needs no certificate for this plugin.

Restart Hermes after changing `port`: the listener moves only then, and the apps pair again with the new address at their next sync. `allow_http_endpoints` is read at every send: turned off, the plugin stops sending to the `http://` endpoints that registered while it was on. A setting that cannot be used (a port outside 1024 to 65535, a configuration that cannot be read) gives way to the default, and `doctor` fails until it is put right.

## Your own ntfy server on Tailscale

**TL;DR:** run ntfy next to Hermes, put it behind `tailscale serve` for HTTPS, point the ntfy app at it. The plugin needs no setting for this.

Optional. With an ntfy server inside your tailnet, notifications never leave your own network and `ntfy.sh` and its limits are out of the picture. This plugin needs no change for it: it sends to whatever endpoint the ntfy app hands to Talaria.

What it takes:

1. **Run ntfy** on a machine in your tailnet; the Hermes machine itself is fine. See [ntfy's install guide](https://docs.ntfy.sh/install/).
2. **Give it HTTPS through Tailscale**, so the plugin's default (`https://` endpoints only) holds. With MagicDNS and HTTPS certificates turned on for the tailnet, [`tailscale serve`](https://tailscale.com/kb/1312/serve) puts the ntfy port behind `https://<machine>.<tailnet>.ts.net` with a real certificate.
3. **Set ntfy's `base-url`** to that address, and `behind-proxy: true`. The endpoint a device gets is built from `base-url`; a wrong one sends Hermes to an address it cannot reach.
4. **If you turned on access control in ntfy**, let anyone publish to UnifiedPush topics: `ntfy access '*' 'up*' write-only`. The topic name is the secret, as on `ntfy.sh`.
5. **In the ntfy app on each device**, set that address as the default server, then turn real-time notifications in Talaria off and on, so each device registers an endpoint on your server.

### Example: ntfy in Docker behind tailscale serve

**TL;DR:** three commands on the Hermes machine, two settings on the phone.

This is a setup the plugin has been used with: Hermes installed directly on a Mac, ntfy in Docker on the same machine, and the phone on the same tailnet. Replace `<machine>.<tailnet>.ts.net` with the machine's tailnet name (`tailscale status` shows it), and `8447` with any HTTPS port `tailscale serve status` does not list yet.

```sh
# 1. ntfy, on loopback only, told which address devices will use
docker run -d --name ntfy --restart unless-stopped \
  -p 127.0.0.1:2586:80 \
  -v ntfy-cache:/var/cache/ntfy \
  -e NTFY_BASE_URL=https://<machine>.<tailnet>.ts.net:8447 \
  -e NTFY_BEHIND_PROXY=true \
  -e NTFY_CACHE_FILE=/var/cache/ntfy/cache.db \
  binwiederhier/ntfy serve

# 2. HTTPS inside the tailnet only, with Tailscale's certificate
tailscale serve --bg --https=8447 http://127.0.0.1:2586

# 3. Check it through the address the phone will use
curl https://<machine>.<tailnet>.ts.net:8447/v1/health    # {"healthy":true,...}
```

On the phone, with Tailscale connected:

1. In the ntfy app: the menu at the top right, Settings, Default server, `https://<machine>.<tailnet>.ts.net:8447`. Do not subscribe to a topic by hand: that does not change the default server, and Talaria makes its own.
2. In Talaria: Settings, Notifications, Real-time notifications. Turn it on, or off and on again if it was on, so the device registers on your server. A new entry for Talaria then appears in ntfy's list.

3. Optional: the ntfy app suggests WebSocket for a server that is not `ntfy.sh`, to use less battery. Accept its hint ("Use WebSockets"), or set it under Settings, Advanced, Connection protocol. Nothing changes on the server: `tailscale serve` passes WebSocket through (`/<topic>/ws` answers `101 Switching Protocols` through the tailnet address). If the app then reports a connection error, switch the same setting back.

To see where a notification went, look for the plugin's line in the Hermes gateway log: `talaria-notify: sent to <host>: HTTP 200`. While it still names `ntfy.sh`, the device has not registered on your server yet.

The server takes no sign-in here: any device in the tailnet can publish and subscribe, and the topic name is the secret, as on `ntfy.sh`. Nothing is reachable from outside the tailnet, because `tailscale serve` (unlike `tailscale funnel`) stays inside it. The plugin's `allow_http_endpoints` stays `false`: the address is `https://`.

To undo it: `tailscale serve --https=8447 off` and `docker rm -f ntfy`.

Not tried: Hermes in a Docker container reaching the tailnet address.

### Things to know

- **The device decides which server is used, not the plugin.** The plugin sends to the endpoint each device registered with. Changing servers happens in the ntfy app and by registering again from Talaria; updating or restarting the plugin does not move anything.
- **Each device has to stay connected to Tailscale.** While it is not, no push arrives; Talaria's own check still brings the report later. Android runs one VPN at a time.
- **The Hermes machine has to reach the ntfy address.** With Hermes in a Docker container, check from inside the container that the tailnet name resolves and answers.
- The ntfy app keeps its own connection open to a server that is not `ntfy.sh`, and shows a permanent notification while it does.
- Without HTTPS, set `allow_http_endpoints: true` instead of step 2. Tailscale already encrypts the connection, and each notification is encrypted for its device as well.

## What this plugin relies on

It sits behind Hermes' own Hermes Mobile plugin and depends on two things that plugin does today but does not document for third parties: it accepts a relay on loopback `http://`, and the shape of what it posts there. If either changes, real-time notifications stop and Talaria falls back to its own checks until this plugin is updated.

The plugin starts a small HTTP listener from inside Hermes. Hermes' plugin documentation neither offers nor forbids that.

## For app developers

Nothing in this plugin is tied to Talaria. Any app that receives UnifiedPush can get the same notifications:

1. Register with a UnifiedPush distributor, such as ntfy. It gives the app an endpoint and its Web Push keys.
2. Register the device with this plugin, through a route behind the Hermes sign-in.
3. Pair the profile with the Hermes Mobile plugin, giving it the relay address from this plugin's status route. Keep the `install_id` and `preview_key` it returns.
4. Decrypt each push (Web Push), then open its sealed part with the `preview_key`. Drop a message that has no sealed part.

The routes, the steps and the message format are in [docs/protocol.md](docs/protocol.md).

Before building on it:

- **No browser push.** Pushes carry no VAPID header, which the push services of browsers expect, so a web page cannot receive them through the browser's own push.
- **Only ntfy has been tried** as a distributor. UnifiedPush distributors exist for Android and Linux; iOS has none.
- **One relay per profile.** A profile paired through this plugin is no longer paired with the official Hermes Mobile app, and the other way round.

## Development

```sh
python -m pytest --no-skips    # needs pytest, cryptography, fastapi and httpx; without the last two the route tests are skipped
```

Every pull request runs the same on GitHub (`.github/workflows/test.yml`). Before opening a PR with a code change, run pytest and test on Hermes 0.23.6 and 1.0.0. On each version, install the plugin, run `hermes talaria-notify doctor`, and send one test notification to a device registered against a local push server with `hermes send -t push "test"`.

See [AGENTS.md](AGENTS.md) for what must stay true when changing the code.

## Status

Version 0.2.0. Private inbox reminders are off by default. It has been used on one Android phone, through `ntfy.sh` and through a self-hosted ntfy behind Tailscale ([the example above](#example-ntfy-in-docker-behind-tailscale-serve)), and against a local push server.

## Acknowledgements

Talaria is inspired by [hermes-conduit](https://github.com/kaishi00/hermes-conduit), the iOS client by kaishi00. It is a separate project, built from scratch against the native Hermes API: it shares no code with hermes-conduit and is not compatible with the Conduit plugin or its protocol. It is named after the winged sandals of Hermes. [Hermes Agent](https://github.com/NousResearch/hermes-agent) is by Nous Research. The pushes travel by [UnifiedPush](https://unifiedpush.org) and [ntfy](https://ntfy.sh).

## License

[MIT](LICENSE), as [hermes-conduit](https://github.com/kaishi00/hermes-conduit) is. The plugin bundles no third-party code: it uses the `cryptography` and FastAPI packages that come with Hermes.
