#!/usr/bin/env python3
"""CelSuite PC — native desktop shell for the CelSuite mini-website.

Loads https://henryjayz.github.io/CelSuite/ in a Qt WebEngine view.
Update policy: pings the site (ETag / Last-Modified, throttled to once per
minute, checked on startup and by a 60 s timer). If the server copy changed,
the HTTP cache is cleared and the page reloads fresh. If the ping fails
(offline), the old cached page is kept untouched.
"""

from __future__ import annotations

import argparse
import sys
import threading
import urllib.request
from pathlib import Path

from PySide6.QtCore import Q_ARG, QMetaObject, QSettings, Qt, QTimer, QUrl, Slot
from PySide6.QtGui import QDesktopServices, QIcon
from PySide6.QtWebEngineCore import QWebEnginePage, QWebEngineProfile
from PySide6.QtWidgets import (
    QApplication,
    QHBoxLayout,
    QLineEdit,
    QMainWindow,
    QProgressBar,
    QPushButton,
    QStyle,
    QToolBar,
    QVBoxLayout,
    QWidget,
)
from PySide6.QtWebEngineWidgets import QWebEngineView

SITE_URL = "https://henryjayz.github.io/CelSuite/"
VERSION = "2612.24.0"
PING_INTERVAL_MS = 60_000

THEME_QSS = """
QMainWindow, QWidget { background-color: #171310; color: #F2E7DC; }
QToolBar { background-color: #1F1A17; border: none; spacing: 6px; padding: 6px; }
QPushButton { background-color: #2A211B; color: #F2E7DC; border: 1px solid #3A332E;
              border-radius: 6px; padding: 5px 10px; font-size: 14px; }
QPushButton:hover { background-color: #3A2C22; }
QLineEdit { background-color: #1F1A17; color: #F2E7DC; border: 1px solid #3A332E;
            border-radius: 6px; padding: 5px 8px; }
QProgressBar { background-color: #171310; border: none; height: 3px; }
QProgressBar::chunk { background-color: #E8A15C; }
"""


class _Page(QWebEnginePage):
    """Keep same-host navigation in the view; open external links in the browser."""

    def acceptNavigationRequest(self, url, type_, is_main_frame):  # noqa: N803 - Qt naming
        host = url.host()
        if host.endswith("henryjayz.github.io") or host.endswith("github.com"):
            return True
        if type_ == QWebEnginePage.NavigationType.NavigationTypeLinkClicked:
            QDesktopServices.openUrl(url)
            return False
        return True


class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("CelSuite")
        self.resize(1280, 800)
        icon_path = Path(__file__).resolve().parent / "assets" / "icon.png"
        if icon_path.is_file():
            self.setWindowIcon(QIcon(str(icon_path)))

        self._settings = QSettings("HenryJayZ", "CelSuite")
        self._ping_in_flight = False

        central = QWidget(self)
        layout = QVBoxLayout(central)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)

        toolbar = QToolBar(self)
        toolbar.setMovable(False)
        style = self.style()
        self._back_btn = QPushButton(style.standardIcon(QStyle.StandardPixmap.SP_ArrowBack), "", self)
        self._back_btn.setToolTip("Back")
        self._forward_btn = QPushButton(style.standardIcon(QStyle.StandardPixmap.SP_ArrowForward), "", self)
        self._forward_btn.setToolTip("Forward")
        self._reload_btn = QPushButton(style.standardIcon(QStyle.StandardPixmap.SP_BrowserReload), "", self)
        self._reload_btn.setToolTip("Reload")
        self._home_btn = QPushButton("Home", self)
        self._home_btn.setToolTip("CelSuite home")
        self._url_bar = QLineEdit(self)
        self._url_bar.setPlaceholderText(SITE_URL)
        for widget in (self._back_btn, self._forward_btn, self._reload_btn, self._home_btn):
            toolbar.addWidget(widget)
        toolbar.addWidget(self._url_bar)
        layout.addWidget(toolbar)

        self._progress = QProgressBar(self)
        self._progress.setRange(0, 100)
        self._progress.setTextVisible(False)
        self._progress.setMaximumHeight(3)
        layout.addWidget(self._progress)

        profile = QWebEngineProfile.defaultProfile()
        self._profile = profile
        self._view = QWebEngineView(self)
        self._view.setPage(_Page(profile, self._view))
        self._view.setUrl(QUrl(SITE_URL))
        layout.addWidget(self._view, 1)
        self.setCentralWidget(central)
        self.setStyleSheet(THEME_QSS)

        self._back_btn.clicked.connect(self._view.back)
        self._forward_btn.clicked.connect(self._view.forward)
        self._reload_btn.clicked.connect(self._view.reload)
        self._home_btn.clicked.connect(lambda: self._view.setUrl(QUrl(SITE_URL)))
        self._url_bar.returnPressed.connect(self._navigate_from_bar)
        self._view.urlChanged.connect(lambda url: self._url_bar.setText(url.toString()))
        self._view.loadProgress.connect(self._progress.setValue)
        self._view.loadFinished.connect(lambda ok: self._progress.setValue(100 if ok else 0))

        self._ping_timer = QTimer(self)
        self._ping_timer.setInterval(PING_INTERVAL_MS)
        self._ping_timer.timeout.connect(self._maybe_ping)
        self._ping_timer.start()
        QTimer.singleShot(1000, self._maybe_ping)

    def _navigate_from_bar(self):
        text = self._url_bar.text().strip()
        if not text:
            return
        if "://" not in text:
            text = "https://" + text
        self._view.setUrl(QUrl(text))

    # -- update ping (ETag / Last-Modified vs stored validators) -------------
    def _maybe_ping(self):
        if self._ping_in_flight:
            return
        last_check = int(self._settings.value("last_check_ms", 0) or 0)
        if int(self._ping_timer.remainingTime()) == -1:
            pass  # timer state is informational only; throttle via stored time
        import time

        now_ms = int(time.time() * 1000)
        if now_ms - last_check < PING_INTERVAL_MS and last_check:
            return
        self._ping_in_flight = True
        threading.Thread(target=self._ping_worker, daemon=True).start()

    def _ping_worker(self):
        etag = ""
        last_modified = ""
        ok = False
        try:
            request = urllib.request.Request(
                SITE_URL,
                headers={"Cache-Control": "no-cache", "Pragma": "no-cache"},
                method="GET",
            )
            with urllib.request.urlopen(request, timeout=8) as response:
                if 200 <= response.status < 300:
                    ok = True
                    etag = response.headers.get("ETag", "") or ""
                    last_modified = response.headers.get("Last-Modified", "") or ""
        except Exception:
            ok = False
        QMetaObject.invokeMethod(
            self, "_ping_done", Qt.ConnectionType.QueuedConnection,
            Q_ARG(bool, ok), Q_ARG(str, etag), Q_ARG(str, last_modified),
        )

    @Slot(bool, str, str)
    def _ping_done(self, ok, etag, last_modified):
        import time

        self._ping_in_flight = False
        self._settings.setValue("last_check_ms", int(time.time() * 1000))
        if not ok:
            return  # offline: stick to the old cache
        old_etag = str(self._settings.value("etag", "") or "")
        old_modified = str(self._settings.value("last_modified", "") or "")
        had_previous = bool(old_etag or old_modified)
        changed = (etag and etag != old_etag) or (last_modified and last_modified != old_modified)
        if etag:
            self._settings.setValue("etag", etag)
        if last_modified:
            self._settings.setValue("last_modified", last_modified)
        self._settings.sync()
        if changed and had_previous:
            self._profile.clearHttpCache()
            self._view.setUrl(QUrl(SITE_URL))

    def closeEvent(self, event):
        self._settings.sync()
        super().closeEvent(event)


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description="CelSuite PC — desktop shell for the CelSuite website")
    parser.add_argument("--smoke-test", action="store_true", help="Boot the window, verify startup, then exit")
    args = parser.parse_args(argv)

    app = QApplication(sys.argv[:1])
    app.setApplicationName("CelSuite")
    app.setOrganizationName("HenryJayZ")
    window = MainWindow()
    window.show()
    if args.smoke_test:
        QTimer.singleShot(5000, app.quit)
    return int(app.exec())


if __name__ == "__main__":
    sys.exit(main())
