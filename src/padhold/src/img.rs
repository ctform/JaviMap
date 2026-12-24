// 内嵌配图下载与转码（后台工作线程，进程内完成，不拉起任何外部 exe 子进程）。
//
// 原方案由插件 spawn gta6-map-img.exe 子进程下载转码；在 larp 运行环境里游戏进程内创建的
// 子进程会被拦截（刚启动就以退出码 5 结束，进不了 main）。改为在插件自己的工作线程里：
//   WinHTTP 下载（读 Windows 系统代理，与浏览器一致）→ image 纯内存解码 WebP/JPEG/PNG →
//   缩放居中到 320x180 深色画布 → 编码 JPEG → 原子写成 i_<id>.jpg。
// 失败最多试 3 次（间隔 0.3s / 0.9s）；Lua 侧重试与重开面板机制不变。

use std::ffi::c_void;
use std::path::PathBuf;
use std::ptr::{null, null_mut};
use std::time::Duration;

use image::codecs::jpeg::JpegEncoder;
use image::imageops::FilterType;
use image::{Rgb, RgbImage};

type FnLogLine = unsafe extern "system" fn(*const u8);

#[link(name = "kernel32")]
extern "system" {
    fn GetLastError() -> u32;
}

#[link(name = "advapi32")]
extern "system" {
    fn RegGetValueW(
        hkey: isize,
        subkey: *const u16,
        value: *const u16,
        flags: u32,
        typ: *mut u32,
        data: *mut c_void,
        size: *mut u32,
    ) -> i32;
}

#[link(name = "winhttp")]
extern "system" {
    fn WinHttpOpen(Agent: *const u16, AccessType: u32, ProxyW: *const u16, ProxyBypassW: *const u16, Flags: u32) -> *mut c_void;
    fn WinHttpCloseHandle(Internet: *mut c_void) -> i32;
    fn WinHttpSetTimeouts(Internet: *mut c_void, ResolveTimeout: i32, ConnectTimeout: i32, SendTimeout: i32, ReceiveTimeout: i32) -> i32;
    fn WinHttpConnect(Session: *mut c_void, ServerName: *const u16, ServerPort: u16, Reserved: u32) -> *mut c_void;
    fn WinHttpOpenRequest(Connect: *mut c_void, Verb: *const u16, ObjectName: *const u16, Version: *const u16, Referrer: *const u16, AcceptTypes: *const *const u16, Flags: u32) -> *mut c_void;
    fn WinHttpSendRequest(Request: *mut c_void, Optional: *const c_void, OptionalLength: u32, TotalLength: u32, Context: usize) -> i32;
    fn WinHttpReceiveResponse(Request: *mut c_void, Reserved: *mut c_void) -> i32;
    fn WinHttpQueryHeaders(Request: *mut c_void, InfoLevel: u32, Name: *const u16, Buffer: *mut c_void, BufferLength: *mut u32, Index: *mut u32) -> i32;
    fn WinHttpQueryDataAvailable(Request: *mut c_void, NumberOfBytesAvailable: *mut u32) -> i32;
    fn WinHttpReadData(Request: *mut c_void, Buffer: *mut c_void, NumberOfBytesToRead: u32, NumberOfBytesRead: *mut u32) -> i32;
}

const WINHTTP_ACCESS_TYPE_NO_PROXY: u32 = 1;
const WINHTTP_ACCESS_TYPE_NAMED_PROXY: u32 = 3;
const WINHTTP_FLAG_SECURE: u32 = 0x0080_0000;
const WINHTTP_QUERY_STATUS_CODE: u32 = 19;
const WINHTTP_QUERY_FLAG_NUMBER: u32 = 0x2000_0000;

struct WinHandle(*mut c_void);
impl Drop for WinHandle {
    fn drop(&mut self) {
        unsafe {
            if !self.0.is_null() {
                WinHttpCloseHandle(self.0);
            }
        }
    }
}

fn wide(s: &str) -> Vec<u16> {
    s.encode_utf16().chain(std::iter::once(0)).collect()
}

fn log_line(log_fn: usize, msg: &str) {
    if log_fn == 0 {
        return;
    }
    let f: FnLogLine = unsafe { std::mem::transmute(log_fn) };
    if let Ok(cs) = std::ffi::CString::new(msg.to_string()) {
        unsafe { f(cs.as_ptr() as *const u8) };
    }
}

fn valid_img_id(id: &str) -> bool {
    !id.is_empty()
        && id.len() <= 24
        && id.bytes().all(|b| b.is_ascii_lowercase() || b.is_ascii_digit() || b == b'_')
}

// 读 Windows 系统代理（HKCU Internet Settings），返回 host:port（去掉协议前缀）
fn system_proxy_hostport() -> Option<String> {
    unsafe {
        let sub = wide("Software\\Microsoft\\Windows\\CurrentVersion\\Internet Settings");
        let mut enable: u32 = 0;
        let mut sz: u32 = 4;
        let r = RegGetValueW(
            0x8000_0001isize, // HKCU
            sub.as_ptr(),
            wide("ProxyEnable").as_ptr(),
            0x0000_0010, // RRF_RT_REG_DWORD
            null_mut(),
            &mut enable as *mut u32 as *mut c_void,
            &mut sz,
        );
        if r != 0 || enable == 0 {
            return None;
        }
        let mut buf = [0u16; 512];
        let mut sz = (buf.len() * 2) as u32;
        let r = RegGetValueW(
            0x8000_0001isize,
            sub.as_ptr(),
            wide("ProxyServer").as_ptr(),
            0x0000_0002, // RRF_RT_REG_SZ
            null_mut(),
            buf.as_mut_ptr() as *mut c_void,
            &mut sz,
        );
        if r != 0 {
            return None;
        }
        let len = (sz as usize / 2).saturating_sub(1).min(buf.len());
        let s = String::from_utf16_lossy(&buf[..len]);
        let hostport = if s.contains('=') {
            s.split(';')
                .filter_map(|kv| kv.split_once('='))
                .find(|(k, _)| {
                    let k = k.trim();
                    k.eq_ignore_ascii_case("https") || k.eq_ignore_ascii_case("http")
                })
                .map(|(_, v)| v.trim().to_string())?
        } else {
            s.trim().to_string()
        };
        let hostport = hostport
            .trim_start_matches("http://")
            .trim_start_matches("https://")
            .to_string();
        if hostport.is_empty() { None } else { Some(hostport) }
    }
}

fn http_get(url: &str, proxy: Option<&str>) -> Result<Vec<u8>, String> {
    unsafe {
        let (is_https, rest) = if let Some(r) = url.strip_prefix("https://") {
            (true, r)
        } else if let Some(r) = url.strip_prefix("http://") {
            (false, r)
        } else {
            return Err("bad url scheme".into());
        };
        let (host_part, path_part) = match rest.find('/') {
            Some(i) => (&rest[..i], &rest[i..]),
            None => (rest, "/"),
        };
        let (host, port) = if let Some(i) = host_part.rfind(':') {
            let h = &host_part[..i];
            let p = host_part[i + 1..].parse::<u16>().map_err(|_| "bad port".to_string())?;
            (h, p)
        } else {
            (host_part, if is_https { 443 } else { 80 })
        };
        if host.is_empty() || host_part.contains('@') {
            return Err("bad host".into());
        }

        let ua = wide("Mozilla/5.0 (Windows NT 10.0; Win64; x64) gta6-map-img/1.3");
        let proxy_w;
        let proxy_ptr = match proxy {
            Some(p) => {
                proxy_w = wide(p);
                proxy_w.as_ptr()
            }
            None => null(),
        };
        let access = if proxy.is_some() { WINHTTP_ACCESS_TYPE_NAMED_PROXY } else { WINHTTP_ACCESS_TYPE_NO_PROXY };
        let h_session = WinHandle(WinHttpOpen(ua.as_ptr(), access, proxy_ptr, null(), 0));
        if h_session.0.is_null() {
            return Err(format!("WinHttpOpen err {}", GetLastError()));
        }
        WinHttpSetTimeouts(h_session.0, 8000, 8000, 10000, 15000);

        let host_w = wide(host);
        let h_conn = WinHandle(WinHttpConnect(h_session.0, host_w.as_ptr(), port, 0));
        if h_conn.0.is_null() {
            return Err(format!("WinHttpConnect err {}", GetLastError()));
        }

        let verb = wide("GET");
        let path_w = wide(path_part);
        let flags = if is_https { WINHTTP_FLAG_SECURE } else { 0 };
        let h_req = WinHandle(WinHttpOpenRequest(h_conn.0, verb.as_ptr(), path_w.as_ptr(), null(), null(), null_mut(), flags));
        if h_req.0.is_null() {
            return Err(format!("WinHttpOpenRequest err {}", GetLastError()));
        }
        if WinHttpSendRequest(h_req.0, null(), 0, 0, 0) == 0 {
            return Err(format!("WinHttpSendRequest err {}", GetLastError()));
        }
        if WinHttpReceiveResponse(h_req.0, null_mut()) == 0 {
            return Err(format!("WinHttpReceiveResponse err {}", GetLastError()));
        }
        let mut status: u32 = 0;
        let mut slen: u32 = 4;
        if WinHttpQueryHeaders(
            h_req.0,
            WINHTTP_QUERY_STATUS_CODE | WINHTTP_QUERY_FLAG_NUMBER,
            null(),
            &mut status as *mut u32 as *mut c_void,
            &mut slen,
            null_mut(),
        ) == 0
        {
            return Err(format!("query status err {}", GetLastError()));
        }
        if !(200..300).contains(&status) {
            return Err(format!("http status {status}"));
        }

        let mut out: Vec<u8> = Vec::with_capacity(64 * 1024);
        let mut chunk = vec![0u8; 65536];
        loop {
            let mut avail: u32 = 0;
            if WinHttpQueryDataAvailable(h_req.0, &mut avail) == 0 {
                return Err(format!("query data avail err {}", GetLastError()));
            }
            if avail == 0 {
                break;
            }
            let to_read = avail.min(chunk.len() as u32);
            let mut read: u32 = 0;
            if WinHttpReadData(h_req.0, chunk.as_mut_ptr() as *mut c_void, to_read, &mut read) == 0 {
                return Err(format!("read data err {}", GetLastError()));
            }
            if read == 0 {
                break;
            }
            out.extend_from_slice(&chunk[..read as usize]);
            if out.len() > 8 * 1024 * 1024 {
                return Err("body over 8MB".into());
            }
        }
        if out.len() < 100 {
            return Err(format!("body too small {}B", out.len()));
        }
        Ok(out)
    }
}

fn convert_jpeg(bytes: &[u8]) -> Result<Vec<u8>, String> {
    // 隔离第三方解码器的意外 panic（profile 已配 panic=unwind）
    let res = std::panic::catch_unwind(|| -> Result<Vec<u8>, String> {
        let img = image::load_from_memory(bytes).map_err(|e| format!("decode {e}"))?;
        let resized = img.resize(320, 180, FilterType::Triangle);
        let mut canvas = RgbImage::from_pixel(320, 180, Rgb([20, 11, 36]));
        let x = (320i64 - resized.width() as i64) / 2;
        let y = (180i64 - resized.height() as i64) / 2;
        image::imageops::overlay(&mut canvas, &resized.to_rgb8(), x, y);
        let mut out = Vec::with_capacity(32 * 1024);
        let mut enc = JpegEncoder::new_with_quality(&mut out, 80);
        enc.encode_image(&canvas).map_err(|e| format!("encode {e}"))?;
        Ok(out)
    });
    match res {
        Ok(r) => r,
        Err(_) => Err("decoder panicked".into()),
    }
}

fn fetch_one(dir: &PathBuf, id: &str, url: &str, log_fn: usize) {
    let final_path = dir.join(format!("i_{id}.jpg"));
    if final_path.exists() {
        return;
    }
    let tmp_path = dir.join(format!(".i_{id}.tmp"));
    let _ = std::fs::remove_file(&tmp_path);
    let proxy = system_proxy_hostport();

    let mut last_err = String::new();
    for attempt in 0..3 {
        let res = http_get(url, proxy.as_deref()).and_then(|b| convert_jpeg(&b)).and_then(|jpg| {
            std::fs::write(&tmp_path, &jpg).map_err(|e| format!("write tmp {e}"))?;
            let _ = std::fs::remove_file(&final_path);
            std::fs::rename(&tmp_path, &final_path).map_err(|e| format!("rename {e}"))
        });
        match res {
            Ok(()) => {
                log_line(log_fn, &format!("gta6-map-pad-hold: img fetch done ok=true id={id}"));
                return;
            }
            Err(e) => {
                last_err = e;
                if attempt == 0 {
                    std::thread::sleep(Duration::from_millis(300));
                } else if attempt == 1 {
                    std::thread::sleep(Duration::from_millis(900));
                }
            }
        }
    }
    let _ = std::fs::remove_file(&tmp_path);
    let line = format!("{id} {last_err}\n");
    let _ = std::fs::write(dir.join("img_errors.log"), line.as_bytes());
    log_line(log_fn, &format!("gta6-map-pad-hold: img fetch done ok=false id={id} err={last_err}"));
}

fn worker_loop(dir: PathBuf, log_fn: usize) {
    let req_path = dir.join("img_req.txt");
    let mut last_line = String::new();
    loop {
        if !crate::OPEN.load(std::sync::atomic::Ordering::Relaxed) {
            last_line.clear();
            std::thread::sleep(Duration::from_millis(250));
            continue;
        }
        let line = std::fs::read_to_string(&req_path).unwrap_or_default().trim().to_string();
        if line.is_empty() || line == last_line {
            std::thread::sleep(Duration::from_millis(150));
            continue;
        }
        last_line = line.clone();
        let mut it = line.split_whitespace();
        let id = it.next().unwrap_or("");
        let url = it.next().unwrap_or("");
        if !valid_img_id(id) || !(url.starts_with("https://") || url.starts_with("http://")) {
            log_line(log_fn, &format!("gta6-map-pad-hold: img req invalid id={id}"));
            continue;
        }
        fetch_one(&dir, id, url, log_fn);
    }
}

pub fn spawn_worker(dir: PathBuf, log_fn: usize) {
    let _ = std::thread::Builder::new()
        .name("gta6-map-img-worker".into())
        .spawn(move || worker_loop(dir, log_fn));
}
