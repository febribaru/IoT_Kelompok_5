fn main() {
    for env_key in [
        "IOT5_WIFI_SSID",
        "IOT5_WIFI_PASS",
        "IOT5_TB_HOST",
        "IOT5_TB_PORT",
        "IOT5_TB_TOKEN",
    ] {
        println!("cargo:rerun-if-env-changed={env_key}");
    }
    let target_arch = std::env::var("CARGO_CFG_TARGET_ARCH").unwrap_or_default();
    if target_arch == "xtensa" {
        linker_be_nice();
        // Pastikan linkall.x menjadi linker script terakhir untuk target esp-hal ESP32-S3.
        println!("cargo:rustc-link-arg=-Tlinkall.x");
    }
}

fn linker_be_nice() {
    let args: Vec<String> = std::env::args().collect();
    if args.len() > 1 {
        let kind = &args[1];
        let what = &args[2];

        match kind.as_str() {
            "undefined-symbol" => match what.as_str() {
                "_stack_start" => {
                    eprintln!();
                    eprintln!(
                        "Pastikan linker script `linkall.x` sudah disertakan pada build Xtensa."
                    );
                    eprintln!();
                }
                what if what.starts_with("esp_rtos_") => {
                    eprintln!();
                    eprintln!("`esp-radio` membutuhkan scheduler `esp-rtos` yang diinisialisasi.");
                    eprintln!();
                }
                "free"
                | "malloc"
                | "calloc"
                | "get_free_internal_heap_size"
                | "malloc_internal"
                | "realloc_internal"
                | "calloc_internal"
                | "free_internal" => {
                    eprintln!();
                    eprintln!(
                        "Pastikan dependency `esp-alloc` aktif apabila menggunakan alokasi heap."
                    );
                    eprintln!();
                }
                _ => (),
            },
            _ => {
                std::process::exit(1);
            }
        }

        std::process::exit(0);
    }

    println!(
        "cargo:rustc-link-arg=-Wl,--error-handling-script={}",
        std::env::current_exe().unwrap().display()
    );
}
