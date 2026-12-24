# CrabRaveOS 🦀

<p align="center">
  <img src="assets/preview.gif" alt="Dancing Crab Rave Sprite" width="180" />
</p>

A native **iOS 15+ rootless jailbreak tweak** (`SpringBoard` overlay + native **Control Center toggle** + CLI) that injects a DVD-corner-bouncing pixel **Crab Rave** crab and an 8-bit chiptune *Crab Rave* loop directly on top of iOS—above your Home Screen, Lock Screen, and every app.

Built and tested on **iPhone 7 (iOS 15.7.5, Dopamine + ElleKit + CCSupport)**.

---

## Features

- **System-Wide Native Overlay (`SpringBoard`):** Transparent, 100% touch pass-through `UIWindow` rendered above the Home Screen, Lock Screen, and open apps (never blocks taps, swipes, or typing).
- **DVD Corner-Bounce Physics + Backflip:** Smoothly bounces off all four screen edges and triggers a 360° celebratory spin whenever it hits a corner.
- **8-Bit *Crab Rave* Chiptune Loop:** Custom synthesized 4-channel NES-style *Crab Rave* drop (`125 BPM`, D minor) played natively via `AVAudioPlayer` with `AVAudioSessionCategoryOptionMixWithOthers`.
- **Native iOS Control Center Switch (`CrabRaveCC.bundle`):** Native `CCUIToggleModule` tile with a custom crab template icon (glows orange-red when ON, dark gray when OFF) via **CCSupport**.
- **Zero-Resource Idle & Ultra-Minimal Active Mode:**
  - **When OFF:** Invalidates `CADisplayLink`, tears down the `UIWindow` and sprite bitmaps, stops `AVAudioPlayer`, and deactivates `AVAudioSession` (**0% CPU, 0 timers, 0 extra RAM**, persists across resprings).
  - **When ON:** 30 FPS `CADisplayLink`, zero offscreen drop-shadow render passes, direct `CALayer.position` updates inside disabled `CATransaction`s.
- **On-Device CLI (`crab`):** Control everything over SSH or a mobile terminal with `crab on`, `crab off`, `crab toggle`, `crab mute`, or `crab corner`.

---

## Installation (Sileo / Zebra / dpkg)

### Prerequisites
- Rootless jailbreak on **iOS 15.0+** (e.g., **Dopamine** or **palera1n rootless**)
- **ElleKit** (or Substrate)
- **CCSupport** (`com.opa334.ccsupport`)

### Option 1: Install the `.deb` directly in Sileo
1. Download [`com.panizzutti.crabraveos_1.0.0_iphoneos-arm64.deb`](packages/com.panizzutti.crabraveos_1.0.0_iphoneos-arm64.deb) on your iPhone.
2. Share → **Open in Sileo** → **Get / Install** → **Restart SpringBoard**.
3. Open **Settings → Control Center**, scroll to **More Controls**, and tap **(+)** next to **Crab Rave**.

### Option 2: Install over SSH
```sh
scp packages/com.panizzutti.crabraveos_1.0.0_iphoneos-arm64.deb mobile@<iphone-ip>:/tmp/
ssh mobile@<iphone-ip> "sudo dpkg -i /tmp/com.panizzutti.crabraveos_1.0.0_iphoneos-arm64.deb && /var/jb/usr/bin/sbreload"
```

---

## Usage

- **Control Center:** Swipe open Control Center and tap the **Crab Rave** crab icon to toggle the overlay and 8-bit music ON/OFF cleanly.
- **CLI (`/var/jb/usr/bin/crab`):**
  ```sh
  crab on       # Enable crab overlay + 8-bit Crab Rave music
  crab off      # Disable & free all resources (0% idle CPU/RAM)
  crab toggle   # Toggle ON/OFF (stays synced with Control Center tile)
  crab mute     # Mute/unmute music while keeping the crab dancing
  crab corner   # Aim the crab straight at the nearest screen corner for a 360° flip
  ```

---

## Building from Source (macOS)

Requires macOS Command Line Tools (`clang`), `python3`, and `ffmpeg` (only if regenerating the audio/sprites):

```sh
make build               # Downloads iPhoneOS15.6.sdk (if absent) and compiles arm64 binaries
make deb                 # Packages packages/com.panizzutti.crabraveos_1.0.0_iphoneos-arm64.deb
make deploy IPHONE_IP=192.168.1.100
```

---

## Project Layout

```text
crab-rave-ios/
├── src/
│   ├── CrabRaveOS.m              # SpringBoard overlay tweak (Objective-C, ARC)
│   └── CrabRaveOS.plist          # ElleKit bundle filter (com.apple.springboard)
├── cc/
│   ├── CrabRaveCCModule.m        # Native CCUIToggleModule Control Center switch
│   └── Info.plist                # Control Center bundle manifest
├── bin/
│   └── crab                      # On-device Darwin-notification CLI controller
├── assets/
│   ├── crabrave.mp3              # Synthesized 8-bit Crab Rave loop (125 BPM)
│   ├── crab_0.png .. crab_5.png  # 6-frame transparent dancing crab sprites
│   ├── preview.gif               # Animated preview for README
│   └── cc/                       # Control Center & Settings template icons
├── debian/                       # dpkg control, postinst, postrm scripts
├── scripts/
│   ├── gen_crabrave_assets.py    # Procedural 8-bit audio & pixel crab generator
│   ├── gen_cc_icons.py           # Control Center template crab icon generator
│   └── build-deb.py              # Rootless iphoneos-arm64 .deb packager
├── packages/
│   └── com.panizzutti.crabraveos_1.0.0_iphoneos-arm64.deb
├── Makefile
└── LICENSE
```

---

## License

[MIT](LICENSE) — Giorgio Panizzutti
