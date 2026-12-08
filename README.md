# Talaria Notify

Real-time notifications for [Talaria](https://github.com/0t2/hermes-talaria-android), the Android client for [Hermes Agent](https://github.com/NousResearch/hermes-agent).

Talaria works without this plugin: it checks for finished scheduled reports and replies by itself, a few minutes late. With the plugin installed on your Hermes, the notification arrives within seconds, on every device you registered.

Status: first version, not released yet. It has been tested against a local push server only, not yet on a phone through `ntfy.sh`.

## What you install

- **On the Hermes machine:** this plugin. It runs inside Hermes; there is no other service to start.
- **On each phone or tablet:** the [ntfy](https://ntfy.sh) app, which receives the push and hands it to Talaria.
- **No server of your own.** By default the push goes through the public `ntfy.sh`, which only ever sees an encrypted message. Running your own ntfy server is optional.

Only ntfy is supported for now. Talaria speaks [UnifiedPush](https://unifiedpush.org), so other distributors may work, but none has been tested.

## Install

Hermes 0.23.6 or later, with the built-in Hermes Mobile plugin (`hermes-mobile-app-connector`) enabled, which is the default.

```sh
hermes plugins install 0t2/hermes-talaria-notify --enable
hermes talaria-notify doctor
```

The same two commands work on a host install and inside a Docker container. No restart is needed.

Or give your Hermes this prompt:

> Install the Talaria notification plugin for me. First check that your version is 0.23.6 or later and that the `hermes-mobile-app-connector` plugin is enabled. Run `hermes plugins install 0t2/hermes-talaria-notify --enable`, then run `hermes talaria-notify doctor` and tell me what it printed. Do not change any other setting.

Then, in Talaria on each device: Settings, Notifications, Real-time notifications. Once a device is registered, `hermes send -t push "test"` sends a notification through the whole path without calling a model.

To update: `hermes plugins update talaria-notify`, then `hermes gateway restart` (and restart the dashboard, if you run one separately). To remove: turn real-time notifications off in the app first, then `hermes plugins remove talaria-notify`.

## How it works

```
Hermes finishes a scheduled job or a reply
  -> the Hermes Mobile plugin posts the notification to this plugin, on loopback
  -> this plugin encrypts it for each registered device (Web Push, RFC 8291) and posts it
     to the device's ntfy endpoint
  -> the ntfy app on the device hands it to Talaria, which decrypts it and notifies
```

- The plugin listens on `127.0.0.1:8377` only. Nothing is opened to the network; it only makes outgoing requests.
- It forwards what the Hermes Mobile plugin sends without reading it, apart from the notification's kind. The text of a notification is already encrypted by Hermes with a key only your devices hold, and is encrypted once more for each device.
- Which notifications exist, and when a job stays silent, is decided by the Hermes Mobile plugin, not here.
- A device registers through routes behind your Hermes sign-in. The registrations are kept in `plugin-data/talaria-notify/devices.json` in your Hermes home, readable by you only. They hold each device's push endpoint and public key.
- Logs name the push server's host and the result, never an endpoint, a key or any text.

## Limits

- **`ntfy.sh` has a daily message limit** for free use. Every notification counts once per device. When the limit is reached the plugin does not retry; the app's own check still brings the report later. To stay under it, choose in the app which kinds of notification a device receives, or run your own ntfy server.
- **A profile cannot be paired with the official Hermes Mobile app at the same time.** Hermes keeps one relay address per profile.
- **Under `plugins.isolation: host` there are no push notifications at all**, because the Hermes Mobile plugin itself cannot run there.
- A push that could not be delivered is retried after 1, 2 and 4 seconds, then dropped.

## Settings

In `config.yaml` of the root Hermes home, under `plugins.entries.talaria-notify.settings`:

| Key | Default | Meaning |
|---|---|---|
| `port` | `8377` | Loopback port of the relay |
| `allow_http_endpoints` | `false` | Also send to `http://` endpoints: a self-hosted ntfy without TLS |

With `ntfy.sh` there is nothing to set: its endpoints are `https://` already, and Hermes needs no certificate for this plugin.

## What this plugin relies on

It sits behind Hermes' own Hermes Mobile plugin and depends on two things that plugin does today but does not document for third parties: it accepts a relay on loopback `http://`, and the shape of what it posts there. If either changes, real-time notifications stop and Talaria falls back to its own checks until this plugin is updated.

The plugin starts a small HTTP listener from inside Hermes. Hermes' plugin documentation neither offers nor forbids that.

## For app developers

The routes and the message format are in [docs/protocol.md](docs/protocol.md).

## Development

```sh
python -m pytest        # needs pytest and cryptography; the route tests also need fastapi and httpx
```

See [AGENTS.md](AGENTS.md) for what must stay true when changing the code.

## Licence

MIT.
