# Protocol

What an app does to receive notifications through this plugin. Protocol version 1.

All routes below are under `/api/plugins/talaria-notify/` on the Hermes dashboard or Webapp, behind its sign-in. A `404` on the status route means the plugin is not installed.

`{agent}` is the Hermes profile's name (`default` for the default profile). It is not called `profile`: Hermes hands a request with a parameter of that name to that profile's own copy of a plugin.

`{device_id}` is chosen by the app, 8 to 64 characters of `A-Z a-z 0-9 _ -`, stable for one installation of the app on one Hermes.

## Routes

### `POST private-inbox` (optional)

Enable `plugins.entries.talaria-notify.settings.private_inbox: true` on the dashboard, or set
`TALARIA_NOTIFY_PRIVATE_INBOX=1` in its environment. Without opt-in this route returns 404.
After the encrypted upload succeeds the paired CLI may send a JSON object with exactly two fields.
`recipient` is the first 16 lowercase hex digits of SHA-256 of the Android device ID (UTF-8).
`kid` is the 24 lowercase hex digits identifying the inbox key in the encrypted filename.
Neither field authorizes requests. The normal Hermes sign-in is required.

The route uses an existing registration. It sends once across matching profiles, respects the
`private-inbox` kind filter and resting devices, and refuses conflicting subscriptions (409).
Unknown recipients return 404 and invalid fields return 400. A Web Push encrypts the ASCII
string `talaria.inbox.v1.` followed by `kid`. Android checks the local pairing before showing
a generic reminder. No preview, path, pairing secret or message is supplied to this route.
`{"sent":true}` means the push server accepted the request. Failure does not retry the upload,
affect normal delivery counters or prevent manual retrieval through Hermes Files.

### `GET agents/{agent}/status`

```json
{
  "protocol": 1,
  "activity": true,
  "version": "0.1.0",
  "build": "3f9c2ab41d07",
  "relay": {"listening": true, "version": "0.1.0", "build": "3f9c2ab41d07", "restart_needed": false},
  "relay_url": "http://127.0.0.1:8377/p/default/Zq3…",
  "allow_http_endpoints": false,
  "registrations": "ok",
  "devices": [
    {"id": "…", "host": "ntfy.sh", "registered_at": 1796800000, "kinds": null,
     "last": {"at": 1796800100, "ok": true, "reason": "HTTP 201", "host": "ntfy.sh", "retrying": false, "removed": false},
     "last_ok_at": 1796800100, "failures": 0, "failing_since": null, "resting": false}
  ]
}
```

`last` is the latest push to the current registration since the relay started, or `null`. A new `PUT` starts fresh even if the endpoint is the same. A result that arrives late cannot remove the replacement or change its failure count. If the registrations file changes during a status request, `last` may be `null` for that response.

Only registered devices appear here. The relay also keeps the last push result for up to 32 recent automatic removals across all profiles for `doctor`. A device that registers again no longer shows its old result.

`restart_needed` is true after an update until the dashboard or gateway restarts. `build` names the copy of the plugin's code that answers: Hermes installs the repository's HEAD, so two copies of one `version` can differ, and `restart_needed` compares both. An app has no use for `build` beyond showing it.

During an upgrade, a dashboard still running the older routes can write registrations without an internal registration ID. The updated relay compares the registration time, endpoint, push keys and notification kinds for these records. It excludes delivery history, so a push does not invalidate other attempts. If the older dashboard writes identical values for one agent and device within the same second, the relay cannot distinguish the two registrations. A late result or retry can still affect the replacement in that case. If `restart_needed` is true, restart the process serving the older routes before registering again. Existing registrations remain readable.

Before the first attempt and each retry, the relay checks that the same registration is still in place. It skips the attempt if the registration is missing, has changed or cannot be read, or if the device has entered another quiet period. A successful test push on the same registration clears that quiet period and allows the queued attempt to proceed. The relay never redirects a queued notification to a replacement device. An attempt already in flight may still finish.

`registrations` is `"ok"`, `"damaged"` or `"unreadable"`: what the plugin can do with its file of registrations. In the last two `devices` is empty though devices may have registered, and nothing is forwarded. A `PUT` mends a damaged file (the devices in the old one have to register again); an unreadable one has to be put right on the Hermes host.

The plugin keeps three fields across restarts. `last_ok_at` records the latest successful push (written at most once an hour, `null` before the first), `failures` counts consecutive failed notifications, and `failing_since` records when that run began.

After 5 consecutive failures, `resting` is true for 15 minutes after each failure. The next notification after that interval tries the device once. While that attempt is queued or running, other notifications skip the device. A successful push, a successful test or a `PUT` for the device ends the run. After 30 days of failures the plugin removes the registration.

A push blocked by `allow_http_endpoints` or by an encryption error is reported in `last` without advancing the device's failure count or removing its registration.

When all name lookup slots are busy, `last.reason` reports `too many name lookups are in progress`. The usual retry limits apply, and this outcome leaves the device's failure count and registration unchanged.

The fields `build`, `relay.build`, `registrations`, `last_ok_at`, `failures`, `failing_since` and `resting` came after the first copies of protocol 1: an app treats them as absent when they are, and ignores fields it does not know.

`relay_url` is `http://127.0.0.1:<port>/p/<agent>/<token>`, at most 160 characters. Hand it to the Hermes Mobile plugin as it is and do not take it apart: the last part is a secret the plugin made for this Hermes, and the relay answers `404` to a path without it. Keep it out of logs. It changes when the port is changed or the token is made anew; a profile whose pairing holds another address than the one status gives now is to be paired again (step 4 below).

### `PUT agents/{agent}/devices/{device_id}`

Body: `{"endpoint": "<UnifiedPush endpoint>", "p256dh": "<base64url>", "auth": "<base64url>"}`, and optionally `"kinds": ["delivery", "approval"]` to receive only those kinds.

Answers `{"devices": <count>, "relay_url": "…"}`. `400` names the rule that was broken, never the value. Sending it again replaces the registration, which is what to do when the distributor gives a new endpoint.

Among the rules: the endpoint is `https://` (or `http://` where `allow_http_endpoints` is true), it is ASCII (a host name with other letters in its `xn--` form), it is not the plugin's own relay, an agent holds at most 16 devices, and at most 64 agents hold devices. `p256dh` is the 65 bytes of an uncompressed P-256 public key and `auth` 16 bytes, each as base64url with or without its padding and with nothing else in the text: 87 and 22 characters unpadded. A key that is not a point on the curve is refused.

`http://` endpoints are sent to only while `allow_http_endpoints` is true, whenever they registered.

### Optional live progress

A status response with `activity: true` advertises forwarding support. Check that the relay is listening and the builds agree before enabling it. This says nothing about how often the installed Hermes Mobile connector posts snapshots. Protocol 1 stays compatible with clients that omit the field.

Include `"activity": true` in the device PUT to opt in. Omit it on replacement to opt out. This switch is independent of `kinds`. The authenticated loopback path ending in `/activity` forwards the original body after the ASCII prefix `talaria.activity.v1.<Unix seconds>.` inside Web Push encryption. Snapshots have low urgency and a 300-second TTL. They are never retried, trimmed or counted toward delivery failures. Oversized snapshots are skipped.

Android accepts v1 snapshots, keeps the newest sequence per dashboard, profile and source in memory, and clears that source on an empty agent list or expiry. Progress does not open or complete a chat. Elapsed time for remote work starts at the connector’s reported start time. A local watch takes precedence and measures time since watching began.

### `DELETE agents/{agent}/devices/{device_id}`

Answers `{"devices": <remaining>}`.

`500` when the registrations file is damaged or unreadable. A deletion leaves the file in place.

### `POST agents/{agent}/devices/{device_id}/test`

Sends one test message to that device. Answers `{"sent": true, "reason": "HTTP 201", "host": "ntfy.sh", "removed": false}`.

`500` when `registrations` is not `"ok"`.

`"sent": true` says that the push server took the message, not that the device showed anything. The test message has no sealed part (the plugin does not hold the `preview_key`), so an app that follows "What arrives" below drops it. Talaria for Android does; what the route tells is that the endpoint and the server work.

## Turning notifications on

1. Register with the distributor; it gives the endpoint and the Web Push keys.
2. `GET …/status` for each profile; stop when it is `404`.
3. `PUT` the device for each profile.
4. Pair each profile with the Hermes Mobile plugin: `POST /api/plugins/hermes-mobile-app-connector/pair?profile=<name>` with `{"relay_url": "<relay_url from status>"}` and no install key. Keep the `install_id` and `preview_key` it returns. A second device pairing the same profile gets the same keys.

## Turning them off

1. `DELETE` the device for each profile.
2. Where the answer says `"devices": 0`, also `DELETE /api/plugins/hermes-mobile-app-connector/pair?profile=<name>`.

## What arrives

One delivery attempt has 10 seconds for name resolution, connection setup, sending and the push server's reply. Queued pushes are dropped when Hermes stops or unloads the plugin, and attempts in flight can be interrupted. Talaria's own check brings the report later.

A Web Push message (`aes128gcm`, RFC 8291) for the device's keys, sent without VAPID. A push service that requires an `Authorization` header, such as a browser push service, refuses it.

**Private inbox reminder.** Only the optional `POST private-inbox` route sends the ASCII marker described above. It can prompt a local notification for a matching installation. It never opens a message or supplies trusted content. Clients that do not support the marker should discard it.

All other decrypted pushes are JSON objects in one of the forms below.

**As the Hermes Mobile plugin sent it.** `kind` (`reply`, `delivery`, `approval`, `clarify`, `input`, `sudo`, `secret`, `turn_error`, `credits`, `system`), `hermes.session_id`, and `hermes.sealed.data`: base64, the first 12 bytes a nonce, the rest AES-256-GCM under the `preview_key`, with `hermes-preview-v1:` followed by the profile's `install_id` as associated data. The opened preview has `title`, `subtitle`, `body` and `hermes` (`profile`, `source`, `session_id`, `kind`).

Believe only what the sealed part holds. Anyone who learns the endpoint can have a message delivered, and the Web Push layer does not say who wrote it; the `preview_key` does. A message without a sealed part that one of the app's pairings opens is to be dropped, and this plugin sends no notification in the open. Talaria for Android takes `kind` from outside the seal and everything else from inside it.

**Trimmed.** `{"kind": …, "trimmed": true}` when the message did not fit one push; only `{"trimmed": true}` when its kind could not be read. It says that something was left out and carries nothing sealed, so it is dropped like any other unsealed message: Talaria for Android shows nothing for it today, and its own check brings the report later.

**Test.** `"kind": "test"` and `"talaria": {"test": true}`, from the test route. Not sealed either.
