//! GPUI Kit Mobile Lab: an on-device component gallery for GPUI Kit.

extern crate gpui_mobile;

mod app;
pub mod diagnostics;
#[cfg(target_os = "android")]
mod host;
mod matrix;
mod nav;
mod screens;
mod ui;

use gpui::{App, AppContext as _, TaskExt as _, WindowOptions};

// What About and Diagnostics show; build.rs reads them from Cargo.toml.
pub const GPUI_KIT_VERSION: &str = env!("LAB_GPUI_KIT");
pub const GPUI_VERSION: &str = env!("LAB_GPUI");
pub const GPUI_MOBILE_REVISION: &str = env!("LAB_GPUI_MOBILE");

/// Runs on the GPUI render thread once the first surface exists.
pub fn launch(cx: &mut App) {
    log::info!("launch: initializing GPUI Kit {GPUI_KIT_VERSION}");
    gpui_kit::init(cx);
    app::init(cx);
    screens::init(cx);
    gpui_hot::init(cx);
    cx.activate(true);
}

/// Opens the catalog in a new host Activity's window, on the GPUI render thread.
pub fn open_window(cx: &mut App) {
    let window = gpui_kit::open_window(WindowOptions::default(), cx, |window, cx| {
        screens::themes::apply_saved(window, cx);
        cx.new(|cx| app::LabApp::new(window, cx))
    });
    cx.spawn(async move |_| {
        window.await?;
        log::info!("launch: window open, catalog is live");
        anyhow::Ok(())
    })
    .detach_and_log_err(cx);
}

/// `android-activity` (pulled in by gpui-mobile) links against this symbol even
/// though the lab never starts through NativeActivity.
#[cfg(target_os = "android")]
#[unsafe(no_mangle)]
fn android_main(_app: android_activity::AndroidApp) {
    log::error!("android_main called: this app is hosted by LabActivity, not NativeActivity");
}
