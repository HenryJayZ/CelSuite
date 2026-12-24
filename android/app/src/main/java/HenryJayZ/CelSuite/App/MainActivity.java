package HenryJayZ.CelSuite.App;

import android.app.Activity;
import android.content.Context;
import android.content.Intent;
import android.content.SharedPreferences;
import android.graphics.Color;
import android.net.Uri;
import android.os.Bundle;
import android.os.Handler;
import android.os.Looper;
import android.view.View;
import android.view.ViewGroup;
import android.webkit.WebChromeClient;
import android.webkit.WebResourceError;
import android.webkit.WebResourceRequest;
import android.webkit.WebView;
import android.webkit.WebViewClient;
import android.widget.FrameLayout;
import android.widget.ProgressBar;

import java.net.HttpURLConnection;
import java.net.URL;
import java.util.concurrent.Executors;

/**
 * CelSuite native shell: loads the live CelSuite mini-website in a WebView.
 *
 * Update policy: on launch/resume the app pings the site (ETag /
 * Last-Modified). If the server copy changed, the WebView cache is cleared
 * and the page reloads fresh. If the ping fails (offline), the old cached
 * page is kept untouched.
 */
public class MainActivity extends Activity {

    private static final String SITE_URL = "https://henryjayz.github.io/CelSuite/";
    private static final String PREFS_NAME = "celsuite_prefs";
    private static final long PING_INTERVAL_MS = 60_000L;

    private WebView webView;
    private ProgressBar progressBar;
    private final Handler mainHandler = new Handler(Looper.getMainLooper());
    private boolean pingInFlight = false;

    @Override
    protected void onCreate(Bundle savedInstanceState) {
        super.onCreate(savedInstanceState);

        FrameLayout root = new FrameLayout(this);
        root.setBackgroundColor(Color.parseColor("#171310"));

        webView = new WebView(this);
        webView.setLayoutParams(new FrameLayout.LayoutParams(
                ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.MATCH_PARENT));
        webView.setBackgroundColor(Color.parseColor("#171310"));

        progressBar = new ProgressBar(this, null, android.R.attr.progressBarStyleHorizontal);
        progressBar.setMax(100);
        progressBar.setLayoutParams(new FrameLayout.LayoutParams(
                ViewGroup.LayoutParams.MATCH_PARENT, 6));

        root.addView(webView);
        root.addView(progressBar);
        setContentView(root);

        var settings = webView.getSettings();
        settings.setJavaScriptEnabled(true);
        settings.setDomStorageEnabled(true);
        settings.setLoadWithOverviewMode(true);
        settings.setUseWideViewPort(true);
        settings.setBuiltInZoomControls(true);
        settings.setDisplayZoomControls(false);
        settings.setAllowFileAccess(false);
        settings.setAllowContentAccess(false);
        settings.setMixedContentMode(android.webkit.WebSettings.MIXED_CONTENT_NEVER_ALLOW);
        settings.setCacheMode(android.webkit.WebSettings.LOAD_DEFAULT);

        webView.setWebViewClient(new WebViewClient() {
            @Override
            public boolean shouldOverrideUrlLoading(WebView view, WebResourceRequest request) {
                Uri uri = request.getUrl();
                String host = uri.getHost();
                if (host != null && (host.endsWith("henryjayz.github.io") || host.endsWith("github.com"))) {
                    return false;
                }
                try {
                    startActivity(new Intent(Intent.ACTION_VIEW, uri));
                } catch (Exception ignored) {
                }
                return true;
            }

            @Override
            public void onReceivedError(WebView view, WebResourceRequest request, WebResourceError error) {
                if (request.isForMainFrame()) {
                    showErrorPage(view, error);
                }
            }
        });

        webView.setWebChromeClient(new WebChromeClient() {
            @Override
            public void onProgressChanged(WebView view, int newProgress) {
                progressBar.setProgress(newProgress);
                progressBar.setVisibility(newProgress >= 100 ? View.GONE : View.VISIBLE);
            }
        });

        if (savedInstanceState != null) {
            webView.restoreState(savedInstanceState);
        } else {
            webView.loadUrl(SITE_URL);
        }
        maybePingForUpdates();
    }

    @Override
    protected void onResume() {
        super.onResume();
        maybePingForUpdates();
    }

    /**
     * Ping the site for a newer copy (throttled to once per minute). Changed
     * validators clear the cache and reload; a failed ping keeps the cache.
     */
    private void maybePingForUpdates() {
        if (pingInFlight || webView == null) {
            return;
        }
        SharedPreferences prefs = getSharedPreferences(PREFS_NAME, Context.MODE_PRIVATE);
        long lastCheck = prefs.getLong("last_check_ms", 0L);
        if (System.currentTimeMillis() - lastCheck < PING_INTERVAL_MS) {
            return;
        }
        pingInFlight = true;
        Executors.newSingleThreadExecutor().execute(() -> {
            String etag = null;
            String lastModified = null;
            boolean success = false;
            HttpURLConnection connection = null;
            try {
                connection = (HttpURLConnection) new URL(SITE_URL).openConnection();
                connection.setRequestMethod("GET");
                connection.setConnectTimeout(8000);
                connection.setReadTimeout(8000);
                connection.setRequestProperty("Cache-Control", "no-cache");
                connection.setRequestProperty("Pragma", "no-cache");
                int code = connection.getResponseCode();
                if (code >= 200 && code < 300) {
                    success = true;
                    etag = connection.getHeaderField("ETag");
                    lastModified = connection.getHeaderField("Last-Modified");
                }
            } catch (Exception ignored) {
                success = false;
            } finally {
                if (connection != null) {
                    connection.disconnect();
                }
            }
            final boolean pingOk = success;
            final String newEtag = etag;
            final String newLastModified = lastModified;
            mainHandler.post(() -> {
                pingInFlight = false;
                SharedPreferences.Editor editor = prefs.edit();
                editor.putLong("last_check_ms", System.currentTimeMillis());
                if (pingOk) {
                    String oldEtag = prefs.getString("etag", null);
                    String oldLastModified = prefs.getString("last_modified", null);
                    boolean hadPrevious = oldEtag != null || oldLastModified != null;
                    boolean changed = (newEtag != null && !newEtag.equals(oldEtag))
                            || (newLastModified != null && !newLastModified.equals(oldLastModified));
                    if (newEtag != null) {
                        editor.putString("etag", newEtag);
                    }
                    if (newLastModified != null) {
                        editor.putString("last_modified", newLastModified);
                    }
                    editor.apply();
                    if (changed && hadPrevious && webView != null) {
                        webView.clearCache(true);
                        webView.loadUrl(SITE_URL);
                    }
                } else {
                    // Offline / server unreachable: stick to the old cache.
                    editor.apply();
                }
            });
        });
    }

    private void showErrorPage(WebView view, WebResourceError error) {
        String html = "<html><head><meta name='viewport' content='width=device-width, initial-scale=1'>"
                + "<style>body{background:#171310;color:#F2E7DC;font-family:sans-serif;"
                + "display:flex;flex-direction:column;align-items:center;justify-content:center;"
                + "height:100vh;margin:0;text-align:center;padding:24px}"
                + "h1{color:#E8A15C}a{color:#E8A15C}</style></head><body>"
                + "<h1>CelSuite</h1><p>Could not load the site (" + error.getErrorCode() + ").</p>"
                + "<p>Check your internet connection, then <a href='" + SITE_URL + "'>tap here to retry</a>.</p>"
                + "</body></html>";
        view.loadDataWithBaseURL(SITE_URL, html, "text/html", "UTF-8", null);
    }

    @SuppressWarnings("deprecation")
    @Override
    public void onBackPressed() {
        if (webView != null && webView.canGoBack()) {
            webView.goBack();
        } else {
            super.onBackPressed();
        }
    }

    @Override
    protected void onSaveInstanceState(Bundle outState) {
        super.onSaveInstanceState(outState);
        if (webView != null) {
            webView.saveState(outState);
        }
    }

    @Override
    protected void onDestroy() {
        if (webView != null) {
            webView.destroy();
            webView = null;
        }
        super.onDestroy();
    }
}
