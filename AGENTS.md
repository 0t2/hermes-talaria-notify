# Rules for agents

This plugin runs inside other people's Hermes. Keep it small enough to review in one sitting.

## Must stay true

- **Nothing here may stop Hermes from starting or block it.** `register()` catches everything. Network calls have a timeout and never run on Hermes' event loop.
- **Loopback only.** The relay binds `127.0.0.1`. No setting may change the address.
- **The plugin stops when Hermes unloads it.** `register()` hands `Relay.stop` to `ctx.on_unload`, so a plugin that was turned off or removed does not go on listening and sending in a process that keeps running.
- **The relay answers `/p/…` only with the token.** `store.relay_token()` is part of `relay_url`; any other path under `/p/` is `404`, with no older form kept beside it. The token counts as a key: it appears in `relay_url` behind the sign-in and nowhere else, not in the relay's `/status`, `doctor` or a log. It is made once under the store's lock and compared in constant time. A token file that cannot be opened is an error, never a reason to make a new one.
- **`/status` tells how the pushes went only to the plugin itself.** `doctor` and the routes show `store.status_key()`, which is made from the token: the token itself is never sent to the port, where another program may be listening. Without the key, `/status` says what `/health` says.
- **The relay refuses a browser, a proxy and itself.** No request with an `Origin`, a foreign `Host`, or a header a proxy adds (`X-Forwarded-…`, `Forwarded`, `Via`), and none whose `User-Agent` is the one `delivery.send` puts on what it sends: tests check each.
- **Nothing fails without saying so.** A file or a setting that cannot be read is not taken for one that is not there: `doctor` fails, the relay logs a warning, and nothing is made in its place.
- **No endpoint, key or message text in a log, an error message, a status answer or a test name.** A push server's host name is fine.
- **Only public Hermes surfaces.** Imports from Hermes are limited to what `hermes plugins validate` accepts (today: `hermes_constants`, `hermes_cli.config`, `hermes_cli.config_effective`). No reading of another plugin's files, with one exception: `doctor` reads the `version:` line of the Hermes Mobile plugin's `plugin.yaml` (`cli.connector_on_disk`), because Hermes has no call that gives another plugin's version. Nothing else of that plugin, and nothing of any other.
- **No declared Python dependencies.** `cryptography` comes with Hermes, which pins it exactly; a declared range that disagrees makes the plugin uninstallable.
- **No route parameter named `profile`**, in a path or a query. Hermes takes it as "route this to that profile's own plugins". The profile is `agent` here; a test checks it.
- **The message from the Hermes Mobile plugin is forwarded as it is.** Reading its `kind` is the limit.
- **`main` is what people install.** Hermes tracks the repository's HEAD. Everything goes through a pull request with the tests passing; `.github/workflows/test.yml` runs them, and counts a skipped test as a failure. Because two copies of one version can differ, the relay and the routes are told apart by `settings.BUILD`, not by `VERSION`.
- **`dashboard/plugin_api.py` is imported by Hermes alone, by path.** `settings.py` and `store.py` take no relative imports for that reason; the rest is loaded through the package the routes file sets up.

## When the behaviour changes

Update `README.md`, `docs/protocol.md` and `CHANGELOG.md` in the same change. The README is also kept in nine languages, `docs/README.<lang>.md` (`zh-TW`, `zh-CN`, `ja`, `ko`, `es`, `pt-BR`, `fr`, `de`, `it`): a change to `README.md` goes into each of them in the same change, with commands, file names and settings left as they are. The README keeps the same skeleton as the READMEs of Talaria for Android and Talaria for the web: the centred header (icon, title, tagline, two lines, language switcher, link row, licence badge), TL;DR and the note that Talaria is unofficial, then this plugin's own sections, and last Development, Status, Acknowledgements and License in that order. A change to a route or to what a device receives needs the Talaria apps to agree first: raise `PROTOCOL` only for a change an existing app cannot ignore.

## Checking a change

Talaria Notify supports and is tested on Hermes 0.23.6 and 1.0.0. Before opening a PR with a code change, run pytest and verify the plugin on both versions.

```sh
python -m pytest --no-skips    # needs pytest, cryptography, fastapi and httpx
hermes plugins validate .      # by hand: CI has no Hermes to run it with
```

In a throwaway container for each Hermes version, install the plugin, run `hermes talaria-notify doctor`, register a device against a local push server, and send one test notification with `hermes send -t push "test"`.
