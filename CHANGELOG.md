# Changelog

## [Unreleased]

### Changed

- Require Hermes 1.0.0 or later.

### Added

- Forward Hermes Mobile activity snapshots to devices that opt in, with short-lived, low-priority delivery.

## [0.2.0] - 2026-12-15

### Added

- Optional private inbox reminders for Android. Enable `private_inbox` to let talaria-cli request one generic Web Push after an encrypted upload. The plugin has no access to the message through this route.

### Changed

- The relay checks each device before the first attempt and every retry. Queued notifications skip a device that was removed, registered again or put on hold after repeated failures. A successful test on the same registration lets a queued notification through.
- The relay keeps the latest outcome for each current registration and up to 32 recent automatic removals across all profiles. Late results leave replacements alone. For registrations written by older dashboards, the relay can detect a changed time, endpoint, key or notification filter, but cannot distinguish identical registrations made in the same second.
- Status checks copy the results without encoding and decoding the entire history while holding the relay lock.
- When a device is due for its 15-minute check, simultaneous notifications now trigger just one attempt. Other devices still receive each notification.
- The relay trims oversized notifications once before queuing them, so retries keep only the short note.
- README: how other apps can receive the same notifications, and what limits them (no browser push, since pushes carry no VAPID header; only ntfy tried; one relay per profile).

## [0.1.0] - 2026-12-10

- The 10-second push deadline covers name resolution, connection setup and the HTTP exchange. A silent address leaves time to try the others.
- Pushes that find all name lookup slots busy can now be retried within the existing queue limits. This outcome leaves the device's failure count unchanged.
- Unloading the plugin stops its listener, drops queued first attempts and retries, and interrupts active sends. Pending pushes no longer delay Hermes process exit.
- Pushes blocked by `allow_http_endpoints` or an encryption error no longer count toward resting or forgetting a device. The latest push outcome still shows the reason.
- Deleting a device from a damaged registrations file returns an error and leaves the file in place. Registering a device keeps the damaged file as `devices.json.corrupt` and starts a new one.
- First version: the loopback relay behind the Hermes Mobile plugin, several devices per profile, Web Push encryption, retries, the sign-in gated routes and `hermes talaria-notify doctor`.
- README: the settings menu at the end of an install in a terminal, and how to use an ntfy server of your own inside a tailnet.
- README: a TL;DR for each part, a worked example of ntfy in Docker behind `tailscale serve`, and a prompt that lets your Hermes check your setup and recommend one.
- README: in nine more languages (`docs/README.<lang>.md`), with the same header, Status, Acknowledgements and License sections as the READMEs of Talaria for Android and Talaria for the web.
- `doctor` says that its Webapp note does not apply when the phone uses the dashboard.
- `doctor` shows the Hermes Mobile plugin's version, fails when it is older than 2.x, notes when it is newer, and tells a plugin that is not installed apart from one that is only turned off.
- The relay refuses what the plugin itself sent, and a device cannot register the relay's own address as its endpoint: an endpoint that led back to the relay had each notification send itself again without end.
- The relay refuses requests made by a web page (an `Origin` header, or a `Host` that is not the relay's loopback address).
- `doctor` fails when the relay that answers is the `doctor` command itself, which is the case when the gateway is not running. It used to pass.
- The relay handles at most 16 requests at once (one more is answered `503`), drops a caller that stays silent for 10 seconds, and sends from one set of 8 threads instead of a new set for each notification.
- A device that answers late no longer turns the answer for the devices that were reached into a failure.
- A notification too long for one push is replaced by `{"kind": …, "trimmed": true}` and nothing else; the session and event ids are no longer copied out of the message.
- `devices.json` is written to disk before it replaces the old file. A damaged one is kept as `devices.json.corrupt` instead of being written over, and one that cannot be opened is left alone.
- At most 64 agents hold registrations.
- `docs/protocol.md`: an app believes only the sealed part of a message. The open form is gone, and the trimmed form and the test message are described as what they are: unsealed, and dropped by Talaria for Android.
- **The relay's address carries a random token**: `relay_url` is now `http://127.0.0.1:8377/p/<agent>/<token>`, and the relay answers `404` to any `/p/…` path without the token, the old `/p/<agent>/notify` included. The token is made on first use and kept in `plugin-data/talaria-notify/relay-token`, readable by the Hermes user only. **After this update, restart Hermes** (`hermes gateway restart`, and a dashboard run separately): until then the routes still give the old address. Each profile then has to be paired again; the Talaria app does so by itself at its next sync, and until then notifications come by the app's own check. No change to the protocol version: an app that hands `relay_url` on as it is needs no update.
- **The plugin stops when it is turned off or removed.** It used to go on listening and sending until Hermes restarted. The README says what stays on disk after a removal.
- **"Restart needed" no longer depends on the version number.** Hermes installs the repository's HEAD, so two copies of version 0.1.0 can differ; an update that was only half loaded was reported as fine. The status route and `doctor` now compare a hash of the code each part loaded (`build`).
- **A file that cannot be read is no longer taken for one that is not there.** With a damaged or unreadable `devices.json`, `doctor` reported "no device is registered yet" and passed; it now fails, and the relay logs a warning at each notification. A `relay-token` that could not be opened was silently replaced by a new one, which unpaired every profile; it is now left alone and reported. A new token made in place of a file that held none is logged.
- `doctor` fails when the plugin's settings cannot be read or `port` cannot be used; the defaults used to apply without a word. The README says that a change of `port` needs a restart.
- **The relay's `/status` tells how the pushes went only to the plugin itself.** Any program on the machine could read the profiles' names, the device ids, the push servers' hosts and the time of every push. `/health` is unchanged; `/status` without the plugin's key now says the same as `/health`.
- The relay refuses a request that came through a proxy (`X-Forwarded-…`, `Forwarded`, `Via`), answers `411` to a `POST` without `Content-Length` (a body sent in chunks was forwarded as an empty message), drops a request that is cut off half-way, and gives a caller 10 seconds for its whole request, not for each byte of it.
- The relay logs a warning when another program holds its port, and takes the port for itself alone on Windows too (not tried there).
- **Retries no longer wait for each other.** One push server that did not answer held up every other device's retries, 10 seconds at a time. Retries now run four at a time, apart from first attempts, and one attempt ends after 10 seconds however slowly the answer comes. The README gives the times as they are.
- **A device that keeps failing is tried less often, and forgotten in the end.** After 5 notifications in a row it is tried once every 15 minutes; after 30 days its registration is removed. Before, only a `404` or `410` ever removed one, and a push server that was gone was tried four times for every notification. The status route says how each device is doing (`last_ok_at`, `failures`, `failing_since`, `resting`).
- ntfy's `507` (no subscriber for the device now) is not retried within seconds.
- A device's keys are taken only as base64url of the right length, and the public key has to be a point on the curve; text of any length that happened to decode to the right bytes used to be stored. Endpoints are ASCII.
- `allow_http_endpoints` is checked at every send: turned off, it also stops what registered while it was on.
- `doctor` and the status route ask the relay directly, whatever proxy the environment names. With `http_proxy` set they used to report that no relay was listening.
- Tests run on every pull request (`.github/workflows/test.yml`), and a skipped test fails the run.

[Unreleased]: https://github.com/0t2/hermes-talaria-notify/compare/v0.2.0...HEAD
[0.2.0]: https://github.com/0t2/hermes-talaria-notify/compare/v0.1.0...v0.2.0
[0.1.0]: https://github.com/0t2/hermes-talaria-notify/releases/tag/v0.1.0
