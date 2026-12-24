# CelSuite App — Android

Native Android shell for the CelSuite mini-website.

- **App ID:** `HenryJayZ.CelSuite.App`
- **Display name:** CelSuite
- **Icon:** CelSuite Rainbow (from `Uploads/CelSuite Rainbow.webp`)
- **Site:** https://henryjayz.github.io/CelSuite/

The app is a single-activity WebView wrapper (Java, zero dependencies beyond
the Android framework): JavaScript + DOM storage enabled, same-host links stay
in the WebView, external links open in the browser, back button walks WebView
history, and a themed offline error page with retry is shown on load failure.

## Update checks (ping / cache)

On launch and on resume (throttled to once per minute) the app pings
`https://henryjayz.github.io/CelSuite/` and compares the response
`ETag` / `Last-Modified` validators (stored in SharedPreferences):

- **Server copy changed** → WebView cache is cleared and the page reloads fresh.
- **No change** → nothing happens; the WebView keeps serving its cache.
- **Ping fails (offline)** → the old cached page is kept untouched.

## Build

Requires JDK 17+ and Android SDK 35 (`platforms;android-35`, `build-tools;35.0.0`).

```bash
export ANDROID_HOME=/path/to/android-sdk
./gradlew assembleRelease
# APK: app/build/outputs/apk/release/app-release.apk
```

Release signing reads `keystore.properties` + `cel-suite-release.keystore`
in the project root (both gitignored — keep the local copies safe; losing
them means future updates need a fresh install).

## Install

Download the APK from the CelSuite repo releases, allow "install unknown
apps" for your browser/file manager, and open the APK. Internet is required
to load the live site.
