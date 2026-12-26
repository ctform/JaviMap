use std::{
    ffi::c_void,
    ptr,
    sync::atomic::{AtomicBool, AtomicU64, AtomicUsize, Ordering},
};
type H = *mut c_void;
type Data = unsafe extern "system" fn(H, u32, *mut c_void, *mut u32, u32) -> u32;
type Buffer = unsafe extern "system" fn(*mut c_void, *mut u32, u32) -> u32;
type Key = unsafe extern "system" fn(i32) -> i16;
pub(crate) static READER_READY: AtomicBool = AtomicBool::new(false);
static DATA: AtomicUsize = AtomicUsize::new(0);
static BUFFER: AtomicUsize = AtomicUsize::new(0);
static KEY: AtomicUsize = AtomicUsize::new(0);
static REPORTS: AtomicU64 = AtomicU64::new(0);
static MOTION: AtomicU64 = AtomicU64::new(0);
#[link(name = "kernel32")]
extern "system" {
    fn GetModuleHandleW(name: *const u16) -> H;
    fn GetModuleFileNameW(module: H, path: *mut u16, size: u32) -> u32;
    fn GetModuleHandleExW(flags: u32, name: *const u16, module: *mut H) -> i32;
    fn VirtualProtect(address: H, size: usize, protection: u32, old: *mut u32) -> i32;
}
// I use the x64 RAWINPUTHEADER layout, followed by RAWMOUSE.
unsafe fn scrub(p: *mut u8, size: usize) {
    if size < 48 || ptr::read_unaligned(p as *const u32) != 0 {
        return;
    }
    let motion = ptr::read_unaligned(p.add(36) as *const i32) != 0
        || ptr::read_unaligned(p.add(40) as *const i32) != 0;
    REPORTS.fetch_add(1, Ordering::Relaxed);
    if motion {
        MOTION.fetch_add(1, Ordering::Relaxed);
    }
    ptr::write_bytes(p.add(28), 0, 16);
}
unsafe extern "system" fn data_hook(
    h: H,
    cmd: u32,
    data: *mut c_void,
    size: *mut u32,
    header: u32,
) -> u32 {
    let next: Data = std::mem::transmute(DATA.load(Ordering::Acquire));
    let result = next(h, cmd, data, size, header);
    if blocking()
        && cmd == 0x10000003
        && header == 24
        && !data.is_null()
        && result != u32::MAX
        && result >= 48
    {
        scrub(data as *mut u8, result as usize);
    }
    result
}
unsafe extern "system" fn buffer_hook(data: *mut c_void, size: *mut u32, header: u32) -> u32 {
    let capacity = if size.is_null() { 0 } else { *size as usize };
    let next: Buffer = std::mem::transmute(BUFFER.load(Ordering::Acquire));
    let result = next(data, size, header);
    if blocking() && header == 24 && !data.is_null() && result != u32::MAX {
        let mut offset = 0usize;
        for _ in 0..result {
            if offset.checked_add(24).map_or(true, |n| n > capacity) {
                break;
            }
            let p = (data as *mut u8).add(offset);
            let len = ptr::read_unaligned(p.add(4) as *const u32) as usize;
            if len < 24 || offset.checked_add(len).map_or(true, |n| n > capacity) {
                break;
            }
            scrub(p, len);
            offset = (offset + len + 7) & !7;
        }
    }
    result
}
unsafe extern "system" fn key_hook(key: i32) -> i16 {
    let next: Key = std::mem::transmute(KEY.load(Ordering::Acquire));
    if blocking() && matches!(key, 1 | 2 | 4 | 5 | 6) {
        0
    } else {
        next(key)
    }
}
unsafe fn u16at(p: *const u8, n: usize) -> u16 {
    ptr::read_unaligned(p.add(n) as *const u16)
}
unsafe fn u32at(p: *const u8, n: usize) -> u32 {
    ptr::read_unaligned(p.add(n) as *const u32)
}
unsafe fn c_name<'a>(base: *const u8, rva: usize, limit: usize) -> Option<&'a [u8]> {
    if rva >= limit {
        return None;
    }
    let p = base.add(rva);
    let max = (limit - rva).min(256);
    let len = (0..max).find(|&i| *p.add(i) == 0)?;
    Some(std::slice::from_raw_parts(p, len))
}
fn blocking() -> bool {
    READER_READY.load(Ordering::Acquire) && crate::OPEN.load(Ordering::Acquire)
}

pub fn is_vodka() -> bool {
    static HOST: std::sync::OnceLock<bool> = std::sync::OnceLock::new();
    *HOST.get_or_init(|| unsafe {
        let mut path = vec![0u16; 32768];
        let n = GetModuleFileNameW(ptr::null_mut(), path.as_mut_ptr(), path.len() as u32) as usize;
        if n == 0 || n >= path.len() {
            return false;
        }
        let name = String::from_utf16_lossy(&path[..n]);
        name.rsplit(['\\', '/'])
            .next()
            .is_some_and(|s| s.eq_ignore_ascii_case("vodka.exe"))
    })
}
pub unsafe fn install() -> usize {
    // I keep my hook addresses valid if another plugin retains them.
    let mut module = ptr::null_mut();
    if GetModuleHandleExW(5, data_hook as *const () as *const u16, &mut module) == 0 {
        return 0;
    }
    let base = GetModuleHandleW(ptr::null()) as *mut u8;
    if base.is_null() || u16at(base, 0) != 0x5a4d {
        return 0;
    }
    let nt = u32at(base, 0x3c) as usize;
    if nt > 0x100000 || u32at(base, nt) != 0x4550 {
        return 0;
    }
    let opt = nt + 24;
    if u16at(base, opt) != 0x20b {
        return 0;
    }
    let limit = u32at(base, opt + 56) as usize;
    let imports = u32at(base, opt + 120) as usize;
    if imports == 0 || imports + 20 > limit {
        return 0;
    }
    let mut count = 0;
    for index in 0..1024usize {
        let desc = imports + index * 20;
        if desc + 20 > limit {
            break;
        }
        let original = u32at(base, desc) as usize;
        let name = u32at(base, desc + 12) as usize;
        let first = u32at(base, desc + 16) as usize;
        if name == 0 {
            break;
        }
        if original == 0 || first == 0 {
            continue;
        }
        let Some(dll) = c_name(base, name, limit) else {
            continue;
        };
        if !dll.eq_ignore_ascii_case(b"user32.dll") {
            continue;
        }
        for n in 0..8192usize {
            let o = original + n * 8;
            let f = first + n * 8;
            if o + 8 > limit || f + 8 > limit {
                break;
            }
            let thunk = ptr::read_unaligned(base.add(o) as *const u64);
            if thunk == 0 {
                break;
            }
            if thunk >> 63 != 0 {
                continue;
            }
            let Some(name) = c_name(base, thunk as usize + 2, limit) else {
                continue;
            };
            let (slot, hook) = match name {
                b"GetRawInputData" => (&DATA, data_hook as *const () as usize),
                b"GetRawInputBuffer" => (&BUFFER, buffer_hook as *const () as usize),
                b"GetAsyncKeyState" => (&KEY, key_hook as *const () as usize),
                _ => continue,
            };
            let at = base.add(f) as *mut usize;
            if slot.load(Ordering::Acquire) != 0 {
                if ptr::read(at) == hook {
                    count += 1;
                }
                continue;
            }
            let previous = ptr::read(at);
            if previous == 0 || previous == hook {
                continue;
            }
            let mut old = 0;
            if VirtualProtect(at as H, 8, 0x04, &mut old) == 0 {
                continue;
            }
            // I preserve an existing hook and only replace the exact pointer I observed.
            slot.store(previous, Ordering::Release);
            let exchange = &*(at as *const AtomicUsize);
            let installed = exchange
                .compare_exchange(previous, hook, Ordering::AcqRel, Ordering::Acquire)
                .is_ok();
            if !installed {
                slot.store(0, Ordering::Release);
            }
            let mut ignored = 0;
            VirtualProtect(at as H, 8, old, &mut ignored);
            if installed {
                count += 1;
            }
        }
    }
    count
}
pub fn take_counts() -> (u64, u64) {
    (
        REPORTS.swap(0, Ordering::Relaxed),
        MOTION.swap(0, Ordering::Relaxed),
    )
}

#[cfg(test)]
mod tests {
    use super::*;
    #[test]
    fn clears_mouse_motion_and_buttons_without_changing_header() {
        let mut packet = [0u8; 48];
        packet[4..8].copy_from_slice(&48u32.to_le_bytes());
        packet[28..44].fill(7);
        unsafe { scrub(packet.as_mut_ptr(), packet.len()) };
        assert_eq!(&packet[4..8], &48u32.to_le_bytes());
        assert!(packet[28..44].iter().all(|&b| b == 0));
    }
    #[test]
    fn leaves_keyboard_and_short_packets_untouched() {
        let mut keyboard = [9u8; 48];
        keyboard[0..4].copy_from_slice(&1u32.to_le_bytes());
        let original = keyboard;
        unsafe { scrub(keyboard.as_mut_ptr(), keyboard.len()) };
        assert_eq!(keyboard, original);
        let mut short = [0u8; 24];
        unsafe { scrub(short.as_mut_ptr(), short.len()) };
        assert_eq!(short, [0u8; 24]);
    }
}
