# SteamBooster Linux launcher

Linux CDP host adapter for `@steambalance/booster-framework`. It connects to
the Steam client, injects the framework into the `SharedJSContext`, main shell,
and eligible web pages, then loads plugin bundles supplied with `--dev-plugin`.
The release installer starts the launcher in attach mode after launching Steam
with CDP enabled.

## Build

Requirements: Node.js 22+ and npm.

```bash
npm ci
npm run build
```

Build the framework bundle first from the framework repository root:

```bash
bun install
SB_PRODUCTION=1 bun run build
```

The IIFE bundle is emitted at `../out/booster-framework.js`.

## Run

```bash
node dist/index.js --wait-for-steam --framework ../out/booster-framework.js \
  --dev-plugin /path/to/booster-plugin.js
```

`--dev-plugin` can be repeated. The launcher reads a neighboring `.meta.json`
file when present; its context kinds, URL patterns, and network host allow-list
control where the bundle is injected. Without a sidecar, the plugin is treated
as a development-only main-context plugin.

The default CDP port is `8080`. It can be changed with `--cdp-port` or
`SB_CDP_PORT`; `SB_STEAM_PATH` and `SB_FRAMEWORK_PATH` can override the Steam
executable and framework bundle paths.

## Linux-specific behavior and limits

- The catalog link bridge routes game links through the current Steam client
  page rather than opening a separate browser window.
- The launcher forwards plugin bus messages between injected contexts and
  serves `net_fetch` only for hosts declared by that plugin's metadata.
- Store-country reads and writes are handled by the Linux adapter. Steam user,
  library, and navigation data are relayed through the framework's
  `SharedJSContext` bridge.
- Windows-native page-target discovery and tab-title override operations are
  not available on Linux. They are non-fatal and do not block normal catalog,
  checkout, or market flows.
- The native bridge is polled at a bounded interval and a target's previous
  poller is stopped when that target is reinjected.

This launcher is a community Linux integration, not an official Valve or
SteamBalance release. Payment and key-activation actions remain real user
actions; the launcher does not retry them automatically.
