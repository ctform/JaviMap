# VODKA mouse input

## What I observed

I could move JaviMap's cursor, but moving the mouse also rotated the camera. VODKA's F6 cursor mode stopped camera movement in my test. I want JaviMap to retain its own cursor without activating VODKA's cursor mode. I also need BBC for my intimacy mods, so I kept it in my setup. I have not established BBC as the cause of this input issue.

I tested the previous PR revision in Story Mode. Repeatedly opening and closing JaviMap worked. Mouse movement, clicks, wheel scrolling and camera stability all appeared correct. I tested mouse and keyboard only. Controller input and non-VODKA hosts remain untested.

I also pressed F6 with JaviMap open and saw two cursors. This revision checks VODKA's F6 toggle state on opening the panel and sends F6 only if the state is active. I have not yet tested this new behavior in game.

## How I approached it

- I first investigated cursor visibility and mouse state. A visible cursor and partially working clicks did not establish that JaviMap owned the movement input.
- I tried suppressing look input and holding the camera position. The camera-hold approach produced visible flicker and background movement in my test. I removed that approach.
- I checked VODKA's F6 behavior. It demonstrated that input isolation was possible, but using its cursor mode would introduce a second cursor owner. I initially left F6 alone. Testing later showed that enabling it while JaviMap was open produced two cursors.
- I investigated raw-input registration. Windows allows only one target window per raw-input device class within a process. Registering another mouse target in the game process can replace the existing registration.
- I adapted [LightEastDS's dedicated raw-input approach](https://github.com/FiveNine/truekeys/pull/81). I use a separate reader process so JaviMap's mouse registration does not replace VODKA's registration in the game process. I credit LightEastDS for the suggestion and ownership analysis.

## Implementation and compatibility

On a process named `vodka.exe`, I intercept the main executable's imported `GetRawInputData`, `GetRawInputBuffer` and `GetAsyncKeyState` where present. While the panel is open and the reader has confirmed registration, I clear mouse reports and suppress mouse-button state through those imports. Keyboard reports pass through. I do not set camera transforms. On opening the panel I check the VODKA toggle byte and send an F6 press and release only when it is active. I leave it unchanged when it is already off and leave its state unchanged on closing the panel.

The state check scans the executable for the F6 toggle instruction sequence and validates that both accesses reference the same writable byte. I skip the toggle if the signature is absent or ambiguous. This depends on the VODKA build and needs verification after updates. I do not prevent a later manual F6 press while the panel is open. Other host processes retain the existing JaviMap mouse path.

The reader receives raw input in its own process and forwards relative movement and buttons over a local pipe. It ignores input while the game is not foreground. No network service is involved in this input path.

I preserve the import pointer I find and use a conditional exchange when installing the hook. This lets an existing hook remain in the call chain and avoids overwriting a concurrent change. I keep the plugin module loaded while its hook addresses may be referenced. On a ViceHook reload I clear the panel state and stop the reader. A full game restart is the reliable way to replace the pinned module with a new build.

This is a best-effort compatibility path. A mod using another module's imports, dynamically resolved functions, a different input API, or a later replacement of the same imports may bypass the filter. While the panel is open, other consumers of these main-executable imports can also see filtered mouse input. I have not verified every mod combination. I did not change BBC files or VODKA settings.

## Build and install

From `src/padhold`, run `cargo test --release --locked` and `cargo build --release --locked`. I use the included Cargo configuration for the static CRT. Keep both build artifacts from the same build.

With the game closed, copy `target/release/gta6_map_pad_hold.dll` to the mod directory as `gta6-map-pad-hold.asi` and copy `target/release/javimap-raw-reader.exe` beside it. I leave the existing Lua and data files in place. The optional `build.ps1 -ModsDir <path>` performs these copies after building.

## Verify and recover

1. In offline Story Mode, open JaviMap with PageUp. Move the cursor, click entries and scroll. Check that the camera stays still and no second cursor appears.
2. Close the panel and check normal camera movement, clicks and controller input. Repeat after Alt+Tab and with BBC and other usual mods enabled.
3. Check the ViceHook log for `JaviMap raw reader: registration confirmed`, the installed import count and the blocked motion counters. A missing reader or failed registration leaves the raw filter inactive.
4. If input remains broken, record the VODKA and ViceHook versions, installed import count, reader status, relevant log lines and other input mods. Close the game and restore the previous ASI and its matching files. Remove the new reader only if no other installation uses it.

I recommend testing with VODKA's cursor both on and off before opening JaviMap, then checking another ViceHook host before merging. The unit tests cover mouse-packet clearing and preservation of keyboard and short packets. They do not replace in-game compatibility testing.
