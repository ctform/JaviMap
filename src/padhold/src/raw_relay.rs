use std::{
    ffi::c_void,
    io::Read,
    os::windows::process::CommandExt,
    path::PathBuf,
    process::{Command, Stdio},
    sync::{atomic::Ordering, mpsc},
    time::{Duration, Instant},
};
type H = *mut c_void;
#[link(name = "kernel32")]
extern "system" {
    fn GetModuleHandleExW(flags: u32, name: *const u16, module: *mut H) -> i32;
    fn GetModuleFileNameW(module: H, path: *mut u16, size: u32) -> u32;
}
fn reader_path() -> Option<PathBuf> {
    unsafe {
        let mut module = std::ptr::null_mut();
        if GetModuleHandleExW(6, start as *const () as *const u16, &mut module) == 0 {
            return None;
        }
        let mut buf = [0u16; 32768];
        let n = GetModuleFileNameW(module, buf.as_mut_ptr(), buf.len() as u32) as usize;
        if n == 0 || n >= buf.len() {
            return None;
        }
        Some(
            PathBuf::from(String::from_utf16_lossy(&buf[..n]))
                .with_file_name("javimap-raw-reader.exe"),
        )
    }
}
pub fn start(_: usize, emit_event: usize, log_line: usize) {
    if emit_event == 0 {
        return;
    }
    let emit: unsafe extern "system" fn(*const u8, *const u8) -> i32 =
        unsafe { std::mem::transmute(emit_event) };
    let log: unsafe extern "system" fn(*const u8) = unsafe { std::mem::transmute(log_line) };
    let generation = crate::GENERATION.load(Ordering::Acquire);
    let _ = std::thread::spawn(move || {
        let report = |s: &str| {
            if let Ok(c) = std::ffi::CString::new(s) {
                unsafe { log(c.as_ptr() as *const u8) }
            }
        };
        let Some(path) = reader_path() else {
            report("JaviMap raw reader: path unavailable");
            return;
        };
        let child = Command::new(path)
            .arg(std::process::id().to_string())
            .stdout(Stdio::piped())
            .stdin(Stdio::null())
            .stderr(Stdio::null())
            .creation_flags(0x08000000)
            .spawn();
        let Ok(mut child) = child else {
            report("JaviMap raw reader: launch failed");
            return;
        };
        let Some(mut stream) = child.stdout.take() else {
            return;
        };
        let (tx, rx) = mpsc::sync_channel::<[i32; 6]>(256);
        std::thread::spawn(move || {
            let mut buf = [0u8; 24];
            while stream.read_exact(&mut buf).is_ok() {
                let mut packet = [0i32; 6];
                for i in 0..6 {
                    packet[i] = i32::from_le_bytes(buf[i * 4..i * 4 + 4].try_into().unwrap());
                }
                if tx.send(packet).is_err() {
                    break;
                }
            }
        });
        report("JaviMap raw reader: relay started");
        let mut nx = 0.5f32;
        let mut ny = 0.5f32;
        let mut was_open = false;
        let mut lc = 0u32;
        let mut rc = 0u32;
        let mut left = false;
        let mut right = false;
        let mut wheel = 0i32;
        let mut last = Instant::now();
        loop {
            if crate::GENERATION.load(Ordering::Acquire) != generation {
                break;
            }
            let packet = match rx.recv_timeout(Duration::from_millis(8)) {
                Ok(p) => Some(p),
                Err(mpsc::RecvTimeoutError::Timeout) => None,
                Err(_) => {
                    report("JaviMap raw reader: relay stopped");
                    break;
                }
            };
            if crate::GENERATION.load(Ordering::Acquire) != generation {
                break;
            }
            if packet.is_some_and(|p| p[0] == i32::MIN && p[1..].iter().all(|&v| v == 0)) {
                crate::raw_filter::READER_READY.store(true, Ordering::Release);
                report("JaviMap raw reader: registration confirmed");
                continue;
            }
            let open = crate::OPEN.load(Ordering::Relaxed);
            if !open {
                was_open = false;
                wheel = 0;
                continue;
            }
            if !was_open {
                nx = 0.5;
                ny = 0.5;
                left = false;
                right = false;
                was_open = true
            }
            if let Some([dx, dy, flags, w, wid, hei]) = packet {
                if wid > 0 && hei > 0 {
                    nx = (nx + dx as f32 * 1.35 / wid as f32).clamp(0.0, 1.0);
                    ny = (ny + dy as f32 * 1.35 / hei as f32).clamp(0.0, 1.0);
                }
                if flags & 1 != 0 {
                    lc = lc.wrapping_add(1);
                    left = true
                }
                if flags & 2 != 0 {
                    left = false
                }
                if flags & 4 != 0 {
                    rc = rc.wrapping_add(1);
                    right = true
                }
                if flags & 8 != 0 {
                    right = false
                }
                wheel = wheel.saturating_add(w);
            }
            if packet.is_some() || last.elapsed() >= Duration::from_millis(120) {
                let json = format!(
                    r#"{{"x":{:.6},"y":{:.6},"d":{},"l":{},"r":{},"lc":{},"rc":{}}}"#,
                    nx, ny, wheel, left as u8, right as u8, lc, rc
                );
                if let Ok(c) = std::ffi::CString::new(json) {
                    unsafe {
                        emit(b"gta6map:mouse\0".as_ptr(), c.as_ptr() as *const u8);
                    }
                }
                wheel = 0;
                last = Instant::now();
            }
        }
        if crate::GENERATION.load(Ordering::Acquire) == generation {
            crate::raw_filter::READER_READY.store(false, Ordering::Release);
        }
        let _ = child.kill();
        let _ = child.wait();
    });
}
