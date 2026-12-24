SDK_DIR ?= $(CURDIR)/sdks/iPhoneOS15.6.sdk
SDK_URL ?= https://github.com/theos/sdks/releases/latest/download/iPhoneOS15.6.sdk.tar.xz
CLANG ?= /Library/Developer/CommandLineTools/usr/bin/clang
BUILD_DIR := build
PKG_NAME := com.panizzutti.crabraveos_1.0.0_iphoneos-arm64.deb
IPHONE_IP ?= 192.168.1.100

.PHONY: all sdk assets build deb deploy clean

all: build deb

sdk:
	@if [ ! -d "$(SDK_DIR)" ]; then \
		mkdir -p "$(dir $(SDK_DIR))"; \
		echo "Downloading iPhoneOS15.6.sdk..."; \
		curl -fSL "$(SDK_URL)" | tar -xJ -C "$(dir $(SDK_DIR))"; \
	fi

assets:
	python3 scripts/gen_crabrave_assets.py
	python3 scripts/gen_cc_icons.py

build: sdk
	@mkdir -p "$(BUILD_DIR)/CrabRaveCC.bundle"
	$(CLANG) -arch arm64 -target arm64-apple-ios15.0 -isysroot "$(SDK_DIR)" \
		-fobjc-arc -dynamiclib -O2 \
		-install_name /var/jb/Library/MobileSubstrate/DynamicLibraries/CrabRaveOS.dylib \
		-framework Foundation -framework UIKit -framework AVFoundation -framework QuartzCore -framework CoreGraphics \
		-o "$(BUILD_DIR)/CrabRaveOS.dylib" src/CrabRaveOS.m
	$(CLANG) -arch arm64 -target arm64-apple-ios15.0 -isysroot "$(SDK_DIR)" \
		-F"$(SDK_DIR)/System/Library/PrivateFrameworks" \
		-fobjc-arc -bundle -O2 \
		-framework Foundation -framework UIKit -framework ControlCenterUIKit \
		-o "$(BUILD_DIR)/CrabRaveCC.bundle/CrabRaveCC" cc/CrabRaveCCModule.m
	cp cc/Info.plist assets/cc/*.png "$(BUILD_DIR)/CrabRaveCC.bundle/"
	@if command -v ldid >/dev/null 2>&1; then \
		ldid -S "$(BUILD_DIR)/CrabRaveOS.dylib"; \
		ldid -S "$(BUILD_DIR)/CrabRaveCC.bundle/CrabRaveCC"; \
	else \
		echo "[Note] ldid not found on host; binaries will be signed on-device or during deb packaging."; \
	fi

deb:
	python3 scripts/build-deb.py

deploy:
	scp "packages/$(PKG_NAME)" "mobile@$(IPHONE_IP):/tmp/$(PKG_NAME)"
	ssh -tt "mobile@$(IPHONE_IP)" "/var/jb/usr/bin/sudo /var/jb/usr/bin/dpkg -i /tmp/$(PKG_NAME) && /var/jb/usr/bin/sbreload"

clean:
	rm -rf "$(BUILD_DIR)"
