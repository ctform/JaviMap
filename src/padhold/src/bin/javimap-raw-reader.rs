#![windows_subsystem = "windows"]
use std::{
    ffi::c_void,
    io::{self, Write},
    ptr::null_mut,
    thread,
    time::Duration,
};
type H = *mut c_void;
#[repr(C)]
struct Msg {
    hwnd: H,
    message: u32,
    wparam: usize,
    lparam: isize,
    time: u32,
    x: i32,
    y: i32,
    private: u32,
}
#[repr(C)]
struct Device {
    page: u16,
    usage: u16,
    flags: u32,
    hwnd: H,
}
#[repr(C)]
struct Rect {
    left: i32,
    top: i32,
    right: i32,
    bottom: i32,
}
#[link(name = "user32")]
extern "system" {
    fn CreateWindowExW(
        a: u32,
        b: *const u16,
        c: *const u16,
        d: u32,
        x: i32,
        y: i32,
        w: i32,
        h: i32,
        p: H,
        m: H,
        i: H,
        v: H,
    ) -> H;
    fn RegisterRawInputDevices(d: *const Device, n: u32, size: u32) -> i32;
    fn PeekMessageW(m: *mut Msg, h: H, a: u32, b: u32, flags: u32) -> i32;
    fn DefWindowProcW(h: H, m: u32, w: usize, l: isize) -> isize;
    fn GetRawInputData(h: usize, cmd: u32, data: *mut u8, size: *mut u32, header: u32) -> u32;
    fn GetForegroundWindow() -> H;
    fn GetWindowThreadProcessId(h: H, pid: *mut u32) -> u32;
    fn GetClientRect(h: H, r: *mut Rect) -> i32;
}
#[link(name = "kernel32")]
extern "system" {
    fn OpenProcess(access: u32, inherit: i32, pid: u32) -> H;
    fn WaitForSingleObject(h: H, ms: u32) -> u32;
}
fn main() -> io::Result<()> {
    let pid: u32 = std::env::args()
        .nth(1)
        .and_then(|s| s.parse().ok())
        .ok_or(io::ErrorKind::InvalidInput)?;
    unsafe {
        let parent = OpenProcess(0x00100000, 0, pid);
        if parent.is_null() {
            return Err(io::ErrorKind::PermissionDenied.into());
        }
        let cls: Vec<u16> = "Static".encode_utf16().chain(Some(0)).collect();
        let hwnd = CreateWindowExW(
            0,
            cls.as_ptr(),
            cls.as_ptr(),
            0x80000000,
            0,
            0,
            16,
            16,
            null_mut(),
            null_mut(),
            null_mut(),
            null_mut(),
        );
        if hwnd.is_null() {
            return Err(io::Error::last_os_error());
        }
        let device = Device {
            page: 1,
            usage: 2,
            flags: 0x100,
            hwnd,
        };
        if RegisterRawInputDevices(&device, 1, std::mem::size_of::<Device>() as u32) == 0 {
            return Err(io::Error::last_os_error());
        }
        let stdout = io::stdout();
        let mut out = stdout.lock();
        let mut ready = [0u8; 24];
        ready[..4].copy_from_slice(&i32::MIN.to_le_bytes());
        out.write_all(&ready)?;
        out.flush()?;
        loop {
            if WaitForSingleObject(parent, 0) != 258 {
                break;
            }
            let mut msg: Msg = std::mem::zeroed();
            while PeekMessageW(&mut msg, hwnd, 0, 0, 1) != 0 {
                if msg.message == 0xff {
                    let fg = GetForegroundWindow();
                    let mut fgpid = 0;
                    GetWindowThreadProcessId(fg, &mut fgpid);
                    if fgpid == pid {
                        let mut rc = Rect {
                            left: 0,
                            top: 0,
                            right: 0,
                            bottom: 0,
                        };
                        GetClientRect(fg, &mut rc);
                        let mut buf = [0u8; 64];
                        let mut size = 64u32;
                        let n = GetRawInputData(
                            msg.lparam as usize,
                            0x10000003,
                            buf.as_mut_ptr(),
                            &mut size,
                            24,
                        );
                        if n >= 48 && n <= 64 && buf[0..4] == [0, 0, 0, 0] {
                            let flags = u16::from_le_bytes(buf[28..30].try_into().unwrap());
                            let wheel = if flags & 0x400 != 0 {
                                i16::from_le_bytes(buf[30..32].try_into().unwrap()) as i32
                            } else {
                                0
                            };
                            let dx = i32::from_le_bytes(buf[36..40].try_into().unwrap());
                            let dy = i32::from_le_bytes(buf[40..44].try_into().unwrap());
                            let values = [
                                dx,
                                dy,
                                flags as i32,
                                wheel,
                                rc.right - rc.left,
                                rc.bottom - rc.top,
                            ];
                            let mut packet = [0u8; 24];
                            for (i, v) in values.iter().enumerate() {
                                packet[i * 4..i * 4 + 4].copy_from_slice(&v.to_le_bytes());
                            }
                            if out.write_all(&packet).and_then(|_| out.flush()).is_err() {
                                return Ok(());
                            }
                        }
                    }
                }
                DefWindowProcW(msg.hwnd, msg.message, msg.wparam, msg.lparam);
            }
            thread::sleep(Duration::from_millis(2));
        }
    }
    Ok(())
}
