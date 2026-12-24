# CelSuite PC — Desktop App (Rust)

Native desktop shell for the CelSuite mini-website (Windows + Linux), built
with Rust (`tao` + `wry` — WebView2 on Windows, WebKitGTK on Linux).

- **Display name:** CelSuite
- **Site:** https://henryjayz.github.io/CelSuite/
- **Icon:** CelSuite Rainbow (embedded in the binary: window/taskbar icon on
  Linux, exe resource icon on Windows, AppImage desktop icon)

## Update checks (ping / cache)

A background thread pings the site every 60 s and compares the response
`ETag` / `Last-Modified` validators (stored in the user config dir):

- **Server copy changed** → the page reloads with a cache-busting URL.
- **No change** → nothing happens; the cached page is kept.
- **Ping fails (offline)** → the old cached page is kept untouched.

## Run from source

```bash
cargo run --release
./target/release/celsuite --smoke-test   # boot check used by CI/AppImage tests
```

Linux build deps: `libwebkit2gtk-4.1-dev libgtk-3-dev libsoup-3.0-dev librsvg2-dev`.

## Build packaged binaries

```bash
cargo build --release
bash tools/build_linux_appimage.sh   # Linux AppImage from target/release/celsuite
```

Windows: `cargo build --release` produces `target\release\celsuite.exe` with
the Rainbow icon embedded via `winresource` (see `build.rs`).
GitHub Actions (`.github/workflows/build-pc.yml` in the CelSuite repo) builds
both the Linux AppImage and the Windows exe as workflow artifacts.
