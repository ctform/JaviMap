// 内容地图助手的手柄 + 鼠标宿主插件。
//
// 两件事：
// 1. 订阅 Lua 模组发来的 "gta6map:panel" 事件（{"open":true/false}），面板打开期间每帧调用
//    holdGamePad 保留除 START 外的全部按钮、扳机和双摇杆；同时用 blockGameInput 拦住鼠标的点击、
//    滚轮与视角移动（VH_BLOCK_MOUSE | VH_BLOCK_MOUSE_POINTER），并读取 getMouseState 把鼠标
//    位置、左右键状态和滚轮增量通过事件 "gta6map:mouse" 发给 Lua 模组。面板关闭下一帧全部释放。
// 2. 面板打开期间把系统剪贴板里的文字同步到模组目录的 clip.txt（Ctrl+V 粘贴用），并把鼠标
//    点击、滚轮和视角移动拦在面板里；同时后台线程内嵌下载并转码配图，不启动外部子进程。
//
// 不链接 ViceHook.lib，全部导出函数用 GetProcAddress 动态取，版本不够时静默退出并写日志。
//
// 加载方式有两种：
// 1. ViceHook 自己加载：DllMain 之后调 ViceHookOnLoad。
// 2. 被 launcher 的 layer / 普通 ASI loader 提前加载：ViceHook 看到模块已在进程里，不再加载也不调
//    ViceHookOnLoad（日志 "already loaded ... not loaded again"）。所以注册必须在进程附加时做：
//    CRT 初始化器起一个线程，等到 ViceHook.dll 出现后自己调 eventSubscribe + scriptRegister。

#![allow(non_snake_case)]

use std::ffi::c_void;
use std::os::windows::ffi::OsStringExt;
use std::path::PathBuf;
use std::ptr::null_mut;
use std::sync::atomic::{AtomicBool, AtomicPtr, Ordering};

type Hmodule = *mut c_void;
type FnScriptMain = unsafe extern "system" fn();
type FnScriptRegister = unsafe extern "system" fn(Hmodule, FnScriptMain);
type FnScriptWait = unsafe extern "system" fn(u32);
type FnHoldGamePad = unsafe extern "system" fn(Hmodule, *const u8, u32) -> i32;
type FnEventHandler = unsafe extern "system" fn(*const u8, *const u8, *mut c_void);
type FnEventSubscribe = unsafe extern "system" fn(Hmodule, *const u8, FnEventHandler, *mut c_void) -> i32;
type FnLogLine = unsafe extern "system" fn(*const u8);
type FnBlockGameInput = unsafe extern "system" fn(u32);

#[link(name = "kernel32")]
extern "system" {
    fn GetModuleHandleW(name: *const u16) -> Hmodule;
    fn GetModuleHandleExW(flags: u32, addr: *const u16, out: *mut Hmodule) -> i32;
    fn GetProcAddress(module: Hmodule, name: *const u8) -> *const c_void;
    fn GetModuleFileNameW(module: Hmodule, buf: *mut u16, len: u32) -> u32;
    fn GetUserDefaultUILanguage() -> u16;
    fn CreateThread(attrs: *mut c_void, stack: usize, start: extern "system" fn(*mut c_void) -> u32,
                    param: *mut c_void, flags: u32, tid: *mut u32) -> *mut c_void;
    fn CloseHandle(h: *mut c_void) -> i32;
    fn Sleep(ms: u32);
    fn GlobalLock(h: *mut c_void) -> *mut c_void;
    fn GlobalUnlock(h: *mut c_void) -> i32;
    fn WideCharToMultiByte(cp: u32, flags: u32, wide: *const u16, wlen: i32, out: *mut u8,
                           outlen: i32, def: *const u8, used: *mut i32) -> i32;
}

#[link(name = "user32")]
extern "system" {
    fn OpenClipboard(hwnd: *mut c_void) -> i32;
    fn CloseClipboard() -> i32;
    fn IsClipboardFormatAvailable(fmt: u32) -> i32;
    fn GetClipboardData(fmt: u32) -> *mut c_void;
    fn GetClipboardSequenceNumber() -> u32;
}

pub(crate) static GENERATION: std::sync::atomic::AtomicU64 = std::sync::atomic::AtomicU64::new(0);
pub(crate) static OPEN: AtomicBool = AtomicBool::new(false);
static FAIL_LOGGED: AtomicBool = AtomicBool::new(false);
static REGISTERED: AtomicBool = AtomicBool::new(false);
static SUB_FAIL_LOGGED: AtomicBool = AtomicBool::new(false);
pub(crate) static OWN_MODULE: AtomicPtr<c_void> = AtomicPtr::new(null_mut());
static IMG_WORKER_STARTED: AtomicBool = AtomicBool::new(false);
static RAW_MOUSE_STARTED: AtomicBool = AtomicBool::new(false);

mod img;
mod raw_mouse;
mod raw_filter;
mod raw_relay;
mod vodka_keys;

const EVENT_NAME: &[u8] = b"gta6map:panel\0";
const OWNER_NAME: &[u8] = b"gta6-map-panel\0";

// XInput 全部按钮（不含 START）+ 扳机 + 双摇杆 + L3/R3
// dpad 0x000F | back 0x0020 | L3 0x0040 | R3 0x0080 | LB 0x0100 | RB 0x0200 |
// A 0x1000 | B 0x2000 | X 0x4000 | Y 0x8000 | LT 0x10000 | RT 0x20000 |
// 左摇杆 0x40000 | 右摇杆 0x80000 = 0x000FF3EF
const PAD_MASK: u32 = 0x000F_F3EF;

fn wide(name: &str) -> Vec<u16> {
    name.encode_utf16().chain(std::iter::once(0)).collect()
}

unsafe fn proc(vh: Hmodule, name: &str) -> *const c_void {
    // GetProcAddress takes a narrow (ANSI) name, not UTF-16
    let mut b = name.as_bytes().to_vec();
    b.push(0);
    GetProcAddress(vh, b.as_ptr())
}

unsafe fn log_line(f: Option<FnLogLine>, text: &str) {
    if let Some(f) = f {
        let mut b = text.as_bytes().to_vec();
        b.push(0);
        f(b.as_ptr());
    }
}

fn json_has_true(s: &[u8]) -> bool {
    s.windows(4).any(|w| w == b"true")
}

const CF_UNICODETEXT: u32 = 13;

unsafe fn read_clipboard_utf8() -> Option<Vec<u8>> {
    let mut opened = false;
    for _ in 0..8 {
        if OpenClipboard(null_mut()) != 0 {
            opened = true;
            break;
        }
        std::thread::sleep(std::time::Duration::from_millis(2));
    }
    if !opened {
        return None;
    }
    let mut out = None;
    if IsClipboardFormatAvailable(CF_UNICODETEXT) != 0 {
        let h = GetClipboardData(CF_UNICODETEXT);
        if !h.is_null() {
            let p = GlobalLock(h) as *const u16;
            if !p.is_null() {
                let mut len = 0usize;
                while len < 2048 && *p.add(len) != 0 {
                    len += 1;
                }
                let mut buf = vec![0u8; 2048];
                let n = WideCharToMultiByte(65001, 0, p, len as i32, buf.as_mut_ptr(),
                                            buf.len() as i32, std::ptr::null(), std::ptr::null_mut());
                if n > 0 {
                    buf.truncate(n as usize);
                    out = Some(buf);
                }
                GlobalUnlock(h);
            }
        }
    }
    CloseClipboard();
    out
}

// 换行变空格、压缩连续空格、最多 64 个字符（Lua 侧再按显示宽度截 28）
fn clean_clip_text(raw: &[u8]) -> String {
    let s = String::from_utf8_lossy(raw);
    let mut out = String::new();
    let mut n = 0usize;
    let mut last_space = true;
    for ch in s.chars() {
        if n >= 64 {
            break;
        }
        let c = if ch == '\r' || ch == '\n' || ch == '\t' { ' ' } else { ch };
        if c == ' ' {
            if last_space {
                continue;
            }
            last_space = true;
        } else {
            last_space = false;
        }
        out.push(c);
        n += 1;
    }
    out.trim().to_string()
}

// 由插件自身位置推出 mods 目录和模组数据目录（mods/scripts/random-event-tracker）
unsafe fn module_dirs(module: Hmodule) -> Option<(PathBuf, PathBuf)> {
    let mut buf = [0u16; 512];
    let n = GetModuleFileNameW(module, buf.as_mut_ptr(), buf.len() as u32) as usize;
    if n == 0 || n >= buf.len() {
        return None;
    }
    let mut p = PathBuf::from(std::ffi::OsString::from_wide(&buf[..n]));
    p.pop(); // mods 目录
    let mods = p.clone();
    p.push("scripts");
    p.push("random-event-tracker");
    Some((mods, p))
}

unsafe fn clip_path(module: Hmodule) -> Option<PathBuf> {
    module_dirs(module).map(|(_, mut p)| {
        p.push("clip.txt");
        p
    })
}

unsafe fn sync_clipboard(path: &PathBuf) {
    let text = read_clipboard_utf8()
        .map(|b| clean_clip_text(&b))
        .unwrap_or_default();
    let tmp = path.with_extension("tmp");
    if std::fs::write(&tmp, text.as_bytes()).is_ok() {
        let _ = std::fs::rename(&tmp, path);
    }
}

unsafe extern "system" fn on_event(_name: *const u8, json: *const u8, _ctx: *mut c_void) {
    if json.is_null() {
        return;
    }
    let mut buf = [0u8; 96];
    let mut n = 0usize;
    while n < buf.len() - 1 {
        let b = *json.add(n);
        if b == 0 {
            break;
        }
        buf[n] = b;
        n += 1;
    }
    OPEN.store(json_has_true(&buf[..n]), Ordering::Relaxed);
}

unsafe fn script_main_impl() {
    let vh = GetModuleHandleW(wide("ViceHook.dll").as_ptr());
    if vh.is_null() {
        return;
    }
    let hold: FnHoldGamePad = match proc(vh, "holdGamePad") {
        p if !p.is_null() => std::mem::transmute(p),
        _ => return,
    };
    let wait: FnScriptWait = match proc(vh, "scriptWait") {
        p if !p.is_null() => std::mem::transmute(p),
        _ => return,
    };
    let log: FnLogLine = match proc(vh, "logLine") {
        p if !p.is_null() => std::mem::transmute(p),
        _ => return,
    };
    let block_input: Option<FnBlockGameInput> = {
        let p = proc(vh, "blockGameInput");
        if p.is_null() { None } else { Some(std::mem::transmute(p)) }
    };
    let emit_ptr = {
        let p = proc(vh, "eventEmit");
        if p.is_null() { 0 } else { p as usize }
    };
    let module = OWN_MODULE.load(Ordering::Relaxed);
    let clip = clip_path(module);
    let dirs = module_dirs(module);
    let data_dir = dirs.as_ref().map(|(_, d)| d.clone());
    if let Some(d) = &data_dir {
        let langid = unsafe { GetUserDefaultUILanguage() };
        let lang = match langid { 0x0804 | 0x0404 | 0x0C04 | 0x1404 | 0x1004 => "zh", _ => "en" };
        let tmp = d.join("sys_lang.tmp");
        let out = d.join("sys_lang.txt");
        if std::fs::write(&tmp, lang.as_bytes()).is_ok() {
            let _ = std::fs::rename(&tmp, &out);
        }
        log_line(Some(log), &format!("gta6-map-pad-hold: sys locale langid=0x{:04X} -> {}", langid, lang));
    }
    if let Some(d) = data_dir {
        if !IMG_WORKER_STARTED.swap(true, Ordering::AcqRel) {
            img::spawn_worker(d, log as usize);
        }
    }
    
    if !RAW_MOUSE_STARTED.swap(true, Ordering::AcqRel) {
        let gm_p = proc(vh, "getMouseState") as usize;
        if raw_filter::is_vodka() {
            raw_relay::start(gm_p, emit_ptr, log as usize);
        } else {
            raw_mouse::start(gm_p, emit_ptr, log as usize);
        }
    }
    let mut was = false;
    let filter_count = if raw_filter::is_vodka() { raw_filter::install() } else { 0 };
    if raw_filter::is_vodka() {
        log_line(Some(log), &format!("JaviMap raw filter: installed {} VODKA imports", filter_count));
    }
    let mut filter_log_at = std::time::Instant::now();
    let mut clip_synced = false;
    let mut clip_seq = 0u32;
    loop {
        let open = OPEN.load(Ordering::Relaxed);
        if filter_count > 0 && open && filter_log_at.elapsed() >= std::time::Duration::from_secs(2) {
            let (reports, motion) = raw_filter::take_counts();
            log_line(Some(log), &format!("JaviMap raw filter: {} reports, {} motion reports blocked", reports, motion));
            filter_log_at = std::time::Instant::now();
        }
        if open {
            // 鼠标完整隔离：点击、滚轮与视角移动都不进游戏（鼠标坐标由 raw_mouse 线程独立采集）
            if let Some(block) = block_input {
                block(4 | 8);
            }
            let ok = hold(module, OWNER_NAME.as_ptr(), PAD_MASK);
            if ok == 0 && !FAIL_LOGGED.swap(true, Ordering::Relaxed) {
                log_line(Some(log), "gta6-map-pad-hold: holdGamePad refused (ViceHook too old, or [input] pad_holds=0)");
            }
            // 面板打开期间把系统剪贴板同步到 clip.txt（打开时先同步一次，之后剪贴板一变就同步）
            let seq = GetClipboardSequenceNumber();
            if !clip_synced || seq != clip_seq {
                clip_synced = true;
                clip_seq = seq;
                if let Some(path) = &clip {
                    sync_clipboard(path);
                }
            }
        } else {
            clip_synced = false;
        }
        if open != was {
            was = open;
            if open {
                if raw_filter::is_vodka() && !vodka_keys::release_cursor() {
                    log_line(Some(log), "JaviMap: VODKA cursor state unavailable or F6 could not be sent");
                }
                log_line(Some(log), "gta6-map-pad-hold: panel hold ON (pad except START + mouse isolated)");
            } else {
                log_line(Some(log), "gta6-map-pad-hold: panel hold OFF");
            }
        }
        wait(0);
    }
}

unsafe extern "C" fn on_unload() {
    OPEN.store(false, Ordering::Release);
    raw_filter::READER_READY.store(false, Ordering::Release);
    RAW_MOUSE_STARTED.store(false, Ordering::Release);
    REGISTERED.store(false, Ordering::Release);
    GENERATION.fetch_add(1, Ordering::AcqRel);
}

unsafe extern "system" fn script_main() {
    script_main_impl();
}

// 拿齐导出后订阅面板事件并注册脚本；两个入口（后台线程、ViceHookOnLoad）都走这里，只注册一次。
unsafe fn try_register(vh: Hmodule) -> bool {
    if REGISTERED.load(Ordering::Acquire) {
        return true;
    }
    let module = OWN_MODULE.load(Ordering::Relaxed);
    if module.is_null() {
        return false;
    }
    let hold = proc(vh, "holdGamePad");
    let wait = proc(vh, "scriptWait");
    let log = proc(vh, "logLine");
    let sub_p = proc(vh, "eventSubscribe");
    let reg_p = proc(vh, "scriptRegister");
    if hold.is_null() || wait.is_null() || log.is_null() || sub_p.is_null() || reg_p.is_null() {
        return false;
    }
    if raw_filter::is_vodka() && proc(vh, "unloadHandlerRegister").is_null() {
        return false;
    }
    if REGISTERED.swap(true, Ordering::AcqRel) {
        return true;
    }
    let log_fn: FnLogLine = std::mem::transmute(log);
    let sub: FnEventSubscribe = std::mem::transmute(sub_p);
    let reg: FnScriptRegister = std::mem::transmute(reg_p);
    let id = sub(module, EVENT_NAME.as_ptr(), on_event, null_mut());
    if id <= 0 {
        REGISTERED.store(false, Ordering::Release);
        if !SUB_FAIL_LOGGED.swap(true, Ordering::Relaxed) {
            log_line(Some(log_fn), "gta6-map-pad-hold: eventSubscribe failed");
        }
        return false;
    }
    if raw_filter::is_vodka() {
        let unload = proc(vh, "unloadHandlerRegister");
        let register_unload: unsafe extern "C" fn(Hmodule, unsafe extern "C" fn()) = std::mem::transmute(unload);
        register_unload(module, on_unload);
    }
    reg(module, script_main);
    log_line(Some(log_fn), "gta6-map-pad-hold: registered, waiting for gta6map:panel");
    true
}

extern "system" fn init_thread(_arg: *mut c_void) -> u32 {
    unsafe {
        let name = wide("ViceHook.dll");
        let mut waited = 0u32;
        loop {
            let vh = GetModuleHandleW(name.as_ptr());
            if !vh.is_null() && try_register(vh) {
                return 0;
            }
            Sleep(100);
            waited += 100;
            // ViceHook 两分钟内没出现（没有装、或不是 ViceHook 环境）：放弃，不占资源
            if waited >= 120_000 {
                return 0;
            }
        }
    }
}

// 进程附加时（CRT 初始化阶段）就起线程等 ViceHook.dll；被 layer 提前加载时 ViceHook 不会调
// ViceHookOnLoad，只有这条路能注册上。
extern "system" fn on_process_attach() {
    unsafe {
        let mut own: Hmodule = null_mut();
        GetModuleHandleExW(
            0x0000_0006, // FROM_ADDRESS | UNCHANGED_REFCOUNT
            on_process_attach as *const () as *const u16,
            &mut own,
        );
        if !own.is_null() {
            OWN_MODULE.store(own, Ordering::Relaxed);
        }
        let h = CreateThread(null_mut(), 0, init_thread, null_mut(), 0, null_mut());
        if !h.is_null() {
            CloseHandle(h);
        }
    }
}

#[used]
#[link_section = ".CRT$XCU"]
static ON_PROCESS_ATTACH: extern "system" fn() = on_process_attach;

#[no_mangle]
pub extern "C" fn ViceHookOnLoad() {
    unsafe {
        let vh = GetModuleHandleW(wide("ViceHook.dll").as_ptr());
        if vh.is_null() {
            return;
        }
        let mut own: Hmodule = null_mut();
        GetModuleHandleExW(
            0x0000_0006,
            ViceHookOnLoad as *const () as *const u16,
            &mut own,
        );
        if !own.is_null() {
            OWN_MODULE.store(own, Ordering::Relaxed);
        }
        try_register(vh);
    }
}
