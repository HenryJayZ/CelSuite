# CelSuite PC — Desktop App

Native desktop shell for the CelSuite mini-website (Windows + Linux).

- **Display name:** CelSuite
- **Site:** https://henryjayz.github.io/CelSuite/
- **Icon:** CelSuite Rainbow

A PySide6 + Qt WebEngine window loading the live site: back/forward/reload/
home controls, address bar, same-host links stay in the app, external links
open in your browser.

## Update checks (ping / cache)

On startup and every minute the app pings the site and compares the response
`ETag` / `Last-Modified` validators (stored via QSettings):

- **Server copy changed** → HTTP cache is cleared and the page reloads fresh.
- **No change** → nothing happens; the cached page is kept.
- **Ping fails (offline)** → the old cached page is kept untouched.

## Run from source

```bash
pip install -r requirements.txt
python main.py
```

## Build packaged binaries

```bash
pip install nuitka
python build_nuitka.py --target standalone   # Linux (feeds the AppImage script)
python build_nuitka.py --target onefile --upx  # Windows single-file exe
bash tools/build_linux_appimage.sh           # Linux AppImage from the standalone dist
```

GitHub Actions (`.github/workflows/build-pc.yml` in the CelSuite repo) builds
both the Linux AppImage and the Windows exe as workflow artifacts.
