use std::{
    ffi::c_void,
    ptr::null_mut,
    sync::{
        atomic::{AtomicU8, Ordering},
        OnceLock,
    },
};

type H = *mut c_void;

#[link(name = "user32")]
extern "system" {
    fn GetForegroundWindow() -> H;
    fn GetWindowThreadProcessId(window: H, pid: *mut u32) -> u32;
    fn MapVirtualKeyW(code: u32, map_type: u32) -> u32;
    fn PostMessageW(window: H, message: u32, wparam: usize, lparam: isize) -> i32;
}
#[link(name = "kernel32")]
extern "system" {
    fn GetCurrentProcessId() -> u32;
    fn GetModuleHandleW(name: *const u16) -> H;
}

static STATE: OnceLock<Option<usize>> = OnceLock::new();

// I match the F6 toggle and require both RIP-relative accesses to address the same byte.
fn state_offset(code: &[u8], address: usize) -> Option<usize> {
    if code.len() < 39
        || code[..9] != [0x48, 0x83, 0xff, 0x75, 0xb8, 0, 0, 0, 0]
        || code[9..11] != [0x0f, 0x85]
        || code[15..17] != [0x8a, 0x05]
        || code[21..30] != [0x89, 0xc1, 0x80, 0xf1, 0x01, 0xf0, 0x0f, 0xb0, 0x0d]
        || code[34..39] != [0x75, 0xf1, 0x84, 0xc0, 0x0f]
    {
        return None;
    }
    let load = i32::from_le_bytes(code[17..21].try_into().ok()?) as isize;
    let swap = i32::from_le_bytes(code[30..34].try_into().ok()?) as isize;
    let a = address.checked_add(21)?.checked_add_signed(load)?;
    let b = address.checked_add(34)?.checked_add_signed(swap)?;
    (a == b).then_some(a)
}

unsafe fn find_state() -> Option<usize> {
    let base = GetModuleHandleW(null_mut()) as *const u8;
    if base.is_null() || std::ptr::read_unaligned(base as *const u16) != 0x5a4d {
        return None;
    }
    let nt = std::ptr::read_unaligned(base.add(0x3c) as *const u32) as usize;
    if nt > 0x100000 || std::ptr::read_unaligned(base.add(nt) as *const u32) != 0x4550 {
        return None;
    }
    let optional = nt + 24;
    if std::ptr::read_unaligned(base.add(optional) as *const u16) != 0x20b {
        return None;
    }
    let image_size = std::ptr::read_unaligned(base.add(optional + 56) as *const u32) as usize;
    let count = std::ptr::read_unaligned(base.add(nt + 6) as *const u16) as usize;
    let opt_size = std::ptr::read_unaligned(base.add(nt + 20) as *const u16) as usize;
    let sections = optional.checked_add(opt_size)?;
    if count > 96 || sections.checked_add(count * 40)? > image_size {
        return None;
    }
    let mut ranges = Vec::new();
    for i in 0..count {
        let section = base.add(sections + i * 40);
        let len = std::ptr::read_unaligned(section.add(8) as *const u32) as usize;
        let start = std::ptr::read_unaligned(section.add(12) as *const u32) as usize;
        let flags = std::ptr::read_unaligned(section.add(36) as *const u32);
        if len > 0 && start.checked_add(len)? <= image_size {
            ranges.push((base.add(start) as usize, len, flags));
        }
    }
    let mut found = None;
    for &(start, len, flags) in &ranges {
        if flags & 0x60000000 != 0x60000000 || len < 39 {
            continue;
        }
        let bytes = std::slice::from_raw_parts(start as *const u8, len);
        for i in 0..=len - 39 {
            if bytes[i] != 0x48 || bytes[i + 1] != 0x83 {
                continue;
            }
            if let Some(target) = state_offset(&bytes[i..i + 39], start + i) {
                if !ranges
                    .iter()
                    .any(|&(s, n, f)| f & 0x80000000 != 0 && target >= s && target < s + n)
                {
                    continue;
                }
                if found.is_some() && found != Some(target) {
                    return None;
                }
                found = Some(target);
            }
        }
    }
    found
}

pub unsafe fn release_cursor() -> bool {
    let Some(state) = *STATE.get_or_init(|| find_state()) else {
        return false;
    };
    // I only send F6 when VODKA's toggle byte says its cursor is active.
    match (*(state as *const AtomicU8)).load(Ordering::Acquire) {
        0 => return true,
        1 => {}
        _ => return false,
    }
    let window = GetForegroundWindow();
    let mut pid = 0;
    let thread = GetWindowThreadProcessId(window, &mut pid);
    if window == null_mut() || thread == 0 || pid != GetCurrentProcessId() {
        return false;
    }
    let scan = MapVirtualKeyW(0x75, 0) as isize;
    if scan == 0 {
        return false;
    }
    let down = 1 | (scan << 16);
    let up = down | (1isize << 30) | (1isize << 31);
    let pressed = PostMessageW(window, 0x100, 0x75, down) != 0;
    let released = PostMessageW(window, 0x101, 0x75, up) != 0;
    pressed && released
}

#[cfg(test)]
mod tests {
    use super::*;
    fn sample() -> [u8; 39] {
        let mut code = [0u8; 39];
        code[..9].copy_from_slice(&[0x48, 0x83, 0xff, 0x75, 0xb8, 0, 0, 0, 0]);
        code[9..11].copy_from_slice(&[0x0f, 0x85]);
        code[15..17].copy_from_slice(&[0x8a, 0x05]);
        code[17..21].copy_from_slice(&79i32.to_le_bytes());
        code[21..30].copy_from_slice(&[0x89, 0xc1, 0x80, 0xf1, 0x01, 0xf0, 0x0f, 0xb0, 0x0d]);
        code[30..34].copy_from_slice(&66i32.to_le_bytes());
        code[34..39].copy_from_slice(&[0x75, 0xf1, 0x84, 0xc0, 0x0f]);
        code
    }
    #[test]
    fn resolves_only_matching_toggle_targets() {
        let mut code = sample();
        assert_eq!(state_offset(&code, 1000), Some(1100));
        code[30] ^= 1;
        assert_eq!(state_offset(&code, 1000), None);
    }
    #[test]
    fn rejects_other_keys_and_short_code() {
        let mut code = sample();
        code[3] = 0x74;
        assert_eq!(state_offset(&code, 1000), None);
        assert_eq!(state_offset(&code[..20], 1000), None);
    }
}
