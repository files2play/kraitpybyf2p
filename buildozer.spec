[app]
title = KraitPy
package.name = kraitpy
package.domain = org.files2play
source.dir = .
source.include_exts = py,png,jpg,kv,atlas,json,db
version = 1.0
requirements = python3==3.11.9,kivy==2.3.0,sqlite3
orientation = portrait
fullscreen = 0

# Permissions (API 34 compatible)
android.permissions = INTERNET,WRITE_EXTERNAL_STORAGE,READ_EXTERNAL_STORAGE,MANAGE_EXTERNAL_STORAGE

# Stable SDK & NDK Versions
android.api = 34
android.minapi = 24
android.ndk = 25b
android.ndk_api = 24
android.build_tools = 34.0.0
android.accept_sdk_license = True
android.archs = arm64-v8a

# Keep app state & user files safe on update
android.allow_backup = True

[buildozer]
log_level = 2
warn_on_root = 0
