#!/usr/bin/env python3
"""
Builds a standard rootless iOS Debian package (.deb) for Sileo / Zebra / dpkg
from build/ (or pre-signed binaries) + assets/ + debian/.
"""
import io
import os
import subprocess
import tarfile
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BUILD = os.path.join(ROOT, "build")
ASSETS = os.path.join(ROOT, "assets")
DEBIAN = os.path.join(ROOT, "debian")
OUT_DIR = os.path.join(ROOT, "packages")
os.makedirs(OUT_DIR, exist_ok=True)

DEB_PATH = os.path.join(OUT_DIR, "com.panizzutti.crabraveos_1.0.0_iphoneos-arm64.deb")

def make_tar_gz(entries):
    buf = io.BytesIO()
    now = int(time.time())
    with tarfile.open(fileobj=buf, mode="w:gz", format=tarfile.GNU_FORMAT) as tf:
        seen_dirs = set()
        for arcname, src_path, mode in entries:
            parts = arcname.strip("/").split("/")
            # Add parent directories
            cur = "."
            for p in parts[:-1]:
                cur = f"{cur}/{p}"
                if cur not in seen_dirs:
                    seen_dirs.add(cur)
                    di = tarfile.TarInfo(name=cur + "/")
                    di.type = tarfile.DIRTYPE
                    di.mode = 0o755
                    di.uid = 0
                    di.gid = 0
                    di.uname = "root"
                    di.gname = "wheel"
                    di.mtime = now
                    tf.addfile(di)
            with open(src_path, "rb") as f:
                data = f.read()
            ti = tarfile.TarInfo(name="./" + arcname.lstrip("/"))
            ti.size = len(data)
            ti.mode = mode
            ti.uid = 0
            ti.gid = 0
            ti.uname = "root"
            ti.gname = "wheel"
            ti.mtime = now
            tf.addfile(ti, io.BytesIO(data))
    return buf.getvalue()

control_tar = make_tar_gz([
    ("control", os.path.join(DEBIAN, "control"), 0o644),
    ("postinst", os.path.join(DEBIAN, "postinst"), 0o755),
    ("postrm", os.path.join(DEBIAN, "postrm"), 0o755),
])

data_entries = [
    ("var/jb/Library/MobileSubstrate/DynamicLibraries/CrabRaveOS.dylib", os.path.join(BUILD, "CrabRaveOS.dylib"), 0o755),
    ("var/jb/Library/MobileSubstrate/DynamicLibraries/CrabRaveOS.plist", os.path.join(ROOT, "src", "CrabRaveOS.plist"), 0o644),
    ("var/jb/Library/ControlCenter/Bundles/CrabRaveCC.bundle/CrabRaveCC", os.path.join(BUILD, "CrabRaveCC.bundle", "CrabRaveCC"), 0o755),
    ("var/jb/Library/ControlCenter/Bundles/CrabRaveCC.bundle/Info.plist", os.path.join(ROOT, "cc", "Info.plist"), 0o644),
    ("var/jb/Library/ControlCenter/Bundles/CrabRaveCC.bundle/Icon@2x.png", os.path.join(ASSETS, "cc", "Icon@2x.png"), 0o644),
    ("var/jb/Library/ControlCenter/Bundles/CrabRaveCC.bundle/Icon@3x.png", os.path.join(ASSETS, "cc", "Icon@3x.png"), 0o644),
    ("var/jb/Library/ControlCenter/Bundles/CrabRaveCC.bundle/SettingsIcon@2x.png", os.path.join(ASSETS, "cc", "SettingsIcon@2x.png"), 0o644),
    ("var/jb/Library/ControlCenter/Bundles/CrabRaveCC.bundle/SettingsIcon@3x.png", os.path.join(ASSETS, "cc", "SettingsIcon@3x.png"), 0o644),
    ("var/jb/Library/CrabRaveOS/crabrave.mp3", os.path.join(ASSETS, "crabrave.mp3"), 0o644),
    ("var/jb/usr/bin/crab", os.path.join(ROOT, "bin", "crab"), 0o755),
]
for i in range(6):
    data_entries.append((
        f"var/jb/Library/CrabRaveOS/crab_{i}.png",
        os.path.join(ASSETS, f"crab_{i}.png"),
        0o644,
    ))

data_tar = make_tar_gz(data_entries)

# Pack into a standard Unix 'ar' Debian archive
def ar_member(name, payload):
    hdr = (
        f"{name:<16}"
        f"{int(time.time()):<12}"
        f"{0:<6}"
        f"{0:<6}"
        f"{'100644':<8}"
        f"{len(payload):<10}"
        "`\n"
    ).encode("ascii")
    assert len(hdr) == 60
    pad = b"\n" if (len(payload) % 2 == 1) else b""
    return hdr + payload + pad

deb_bytes = (
    b"!<arch>\n"
    + ar_member("debian-binary", b"2.0\n")
    + ar_member("control.tar.gz", control_tar)
    + ar_member("data.tar.gz", data_tar)
)

with open(DEB_PATH, "wb") as f:
    f.write(deb_bytes)

print("Built rootless .deb:", DEB_PATH, os.path.getsize(DEB_PATH), "bytes")
