fn main() {
    println!("cargo:rerun-if-changed=build.rs");
    println!("cargo:rerun-if-changed=Cargo.toml");
    // About and Diagnostics show the pins themselves, not a hand-kept copy.
    // (Not Cargo.lock: corgi's sandbox hides it.)
    let manifest = std::fs::read_to_string("Cargo.toml").expect("read Cargo.toml");
    for (var, name) in [("LAB_GPUI_KIT", "gpui-kit"), ("LAB_GPUI", "gpui")] {
        let version = pin(&manifest, name, "version");
        let rev = pin(&manifest, name, "rev");
        println!("cargo:rustc-env={var}={} ({})", version.trim_start_matches('='), &rev[..7]);
    }
    let rev = pin(&manifest, "gpui-mobile", "rev");
    println!("cargo:rustc-env=LAB_GPUI_MOBILE=Bombatomica64/gpui-mobile {}", &rev[..7]);

    // Android's packed relocations (API 23+) shrink .rela.dyn by ~1.3 MB.
    // Release only: dev builds keep plain relocations for the hot-patch tools.
    let android = std::env::var("CARGO_CFG_TARGET_OS").as_deref() == Ok("android");
    if android && std::env::var("PROFILE").as_deref() == Ok("release") {
        println!("cargo:rustc-cdylib-link-arg=-Wl,--pack-dyn-relocs=android");
    }
}

/// The value of `key` in the manifest's one-line `name = { … }` entries:
/// the dependency, or its `[patch]` (which holds gpui's `rev`).
fn pin<'a>(manifest: &'a str, name: &str, key: &str) -> &'a str {
    manifest
        .lines()
        .filter(|line| line.starts_with(&format!("{name} = {{")))
        .find_map(|line| line.split_once(&format!(" {key} = \""))?.1.split('"').next())
        .unwrap_or_else(|| panic!("no {key} for {name} in Cargo.toml"))
}
