//! CelSuite PC — native desktop shell for the CelSuite mini-website.
//!
//! Loads https://henryjayz.github.io/CelSuite/ in the system WebView
//! (WebKitGTK on Linux, WebView2 on Windows) via wry/tao.
//!
//! Update policy: a background thread pings the site every 60 s and compares
//! ETag / Last-Modified validators (stored next to the user config). If the
//! server copy changed, the page reloads with a cache-busting query. If the
//! ping fails (offline), the old cached page is kept untouched.

use std::fs;
use std::path::PathBuf;
use std::process::Command;
use std::thread;
use std::time::{Duration, Instant, SystemTime, UNIX_EPOCH};

use tao::dpi::LogicalSize;
use tao::event::{Event, WindowEvent};
use tao::dpi::{PhysicalPosition, Position, Size};
use tao::event_loop::{ControlFlow, EventLoopBuilder, EventLoopProxy};
use tao::window::{Icon, WindowBuilder};

const SITE_URL: &str = "https://henryjayz.github.io/CelSuite/";
const VERSION: &str = "2612.24.0";
const PING_INTERVAL: Duration = Duration::from_secs(60);

enum UserEvent {
    SiteChanged,
}

fn config_dir() -> PathBuf {
    #[cfg(windows)]
    {
        if let Some(appdata) = std::env::var_os("APPDATA") {
            return PathBuf::from(appdata).join("HenryJayZ").join("CelSuite");
        }
    }
    #[cfg(not(windows))]
    {
        if let Some(xdg) = std::env::var_os("XDG_CONFIG_HOME") {
            if !xdg.is_empty() {
                return PathBuf::from(xdg).join("HenryJayZ").join("CelSuite");
            }
        }
        if let Some(home) = std::env::var_os("HOME") {
            return PathBuf::from(home).join(".config").join("HenryJayZ").join("CelSuite");
        }
    }
    PathBuf::from(".celsuite-config")
}

fn validators_path() -> PathBuf {
    config_dir().join("validators.txt")
}

fn load_validators() -> (String, String) {
    let mut etag = String::new();
    let mut last_modified = String::new();
    if let Ok(text) = fs::read_to_string(validators_path()) {
        for line in text.lines() {
            if let Some(v) = line.strip_prefix("etag=") {
                etag = v.to_string();
            } else if let Some(v) = line.strip_prefix("last_modified=") {
                last_modified = v.to_string();
            }
        }
    }
    (etag, last_modified)
}

fn save_validators(etag: &str, last_modified: &str) {
    let dir = config_dir();
    let _ = fs::create_dir_all(&dir);
    let _ = fs::write(
        validators_path(),
        format!("etag={etag}\nlast_modified={last_modified}\n"),
    );
}

fn ping_site() -> Option<(String, String)> {
    let agent = ureq::AgentBuilder::new()
        .timeout_connect(Duration::from_secs(8))
        .timeout_read(Duration::from_secs(8))
        .build();
    let response = agent
        .get(SITE_URL)
        .set("Cache-Control", "no-cache")
        .set("Pragma", "no-cache")
        .call()
        .ok()?;
    if !(200..300).contains(&response.status()) {
        return None;
    }
    let etag = response.header("ETag").unwrap_or("").to_string();
    let last_modified = response.header("Last-Modified").unwrap_or("").to_string();
    Some((etag, last_modified))
}

fn spawn_ping_thread(proxy: EventLoopProxy<UserEvent>) {
    thread::spawn(move || loop {
        if let Some((etag, last_modified)) = ping_site() {
            let (old_etag, old_modified) = load_validators();
            let had_previous = !old_etag.is_empty() || !old_modified.is_empty();
            let changed = (!etag.is_empty() && etag != old_etag)
                || (!last_modified.is_empty() && last_modified != old_modified);
            if !etag.is_empty() || !last_modified.is_empty() {
                save_validators(&etag, &last_modified);
            }
            if changed && had_previous {
                let _ = proxy.send_event(UserEvent::SiteChanged);
            }
        }
        // Offline / ping failed: keep the old cache, just retry later.
        thread::sleep(PING_INTERVAL);
    });
}

fn host_of(url: &str) -> &str {
    url.split("://")
        .nth(1)
        .unwrap_or("")
        .split('/')
        .next()
        .unwrap_or("")
        .split(':')
        .next()
        .unwrap_or("")
}

fn open_external(url: &str) {
    #[cfg(target_os = "windows")]
    {
        let _ = Command::new("cmd").args(["/C", "start", "", url]).spawn();
    }
    #[cfg(target_os = "macos")]
    {
        let _ = Command::new("open").arg(url).spawn();
    }
    #[cfg(all(not(target_os = "windows"), not(target_os = "macos")))]
    {
        let _ = Command::new("xdg-open").arg(url).spawn();
    }
}

fn load_window_icon() -> Option<Icon> {
    let bytes = include_bytes!("../assets/icon.png");
    let image = image::load_from_memory(bytes).ok()?;
    let rgba = image.to_rgba8();
    let (width, height) = rgba.dimensions();
    Icon::from_rgba(rgba.into_raw(), width, height).ok()
}

fn main() {
    let smoke = std::env::args().any(|a| a == "--smoke-test");

    let event_loop = EventLoopBuilder::<UserEvent>::with_user_event().build();
    let proxy = event_loop.create_proxy();
    spawn_ping_thread(proxy);

    let mut builder = WindowBuilder::new()
        .with_title("CelSuite")
        .with_inner_size(LogicalSize::new(1280.0, 800.0));
    if let Some(icon) = load_window_icon() {
        builder = builder.with_window_icon(Some(icon));
    }
    let window = match builder.build(&event_loop) {
        Ok(w) => w,
        Err(e) => {
            eprintln!("failed to create window: {e}");
            std::process::exit(1);
        }
    };

    let webview = match wry::WebViewBuilder::new(&window)
        .with_url(SITE_URL)
        .with_navigation_handler(|url: String| {
            let host = host_of(&url);
            if host.ends_with("henryjayz.github.io") || host.ends_with("github.com") {
                true
            } else {
                open_external(&url);
                false
            }
        })
        .build()
    {
        Ok(w) => w,
        Err(e) => {
            eprintln!("failed to create webview: {e}");
            std::process::exit(1);
        }
    };

    if smoke {
        println!("SMOKE_OK CelSuite PC window and webview created (v{VERSION})");
        // Smoke-only hard exit: the GTK/WebKit main loop may not deliver a
        // timely wakeup for WaitUntil, so exit from a timer thread instead.
        thread::spawn(move || {
            thread::sleep(Duration::from_secs(5));
            println!("SMOKE_OK exiting after boot check");
            std::process::exit(0);
        });
    }
    let smoke_deadline = if smoke {
        Some(Instant::now() + Duration::from_secs(5))
    } else {
        None
    };

    event_loop.run(move |event, _target, control_flow| {
        *control_flow = match smoke_deadline {
            Some(deadline) => ControlFlow::WaitUntil(deadline),
            None => ControlFlow::Wait,
        };
        match event {
            Event::UserEvent(UserEvent::SiteChanged) => {
                let ts = SystemTime::now()
                    .duration_since(UNIX_EPOCH)
                    .map(|d| d.as_secs())
                    .unwrap_or(0);
                let fresh = format!("{SITE_URL}?v={ts}");
                let _ = webview.load_url(&fresh);
            }
            Event::WindowEvent {
                event: WindowEvent::CloseRequested,
                ..
            } => {
                *control_flow = ControlFlow::Exit;
            }
            Event::WindowEvent {
                event: WindowEvent::Resized(size),
                ..
            } => {
                let _ = webview.set_bounds(wry::Rect {
                    position: Position::Physical(PhysicalPosition { x: 0, y: 0 }),
                    size: Size::Physical(size),
                });
            }
            Event::MainEventsCleared => {
                if let Some(deadline) = smoke_deadline {
                    if Instant::now() >= deadline {
                        *control_flow = ControlFlow::Exit;
                    }
                }
            }
            _ => {}
        }
    });
}
