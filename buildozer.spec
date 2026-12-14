[app]
title = KraitPy
package.name = kraitpy
package.domain = org.files2play
source.dir = .
source.include_exts = py,png,jpg,kv,atlas,json
version = 1.0.0

# DONO hostpython3 aur python3 ko 3.11.9 lock karna zaroori hai:
requirements = hostpython3==3.11.9,python3==3.11.9,kivy==2.3.0,sqlite3

orientation = portrait
fullscreen = 0

# Android SDK / NDK / Build-Tools strict lock:
android.permissions = INTERNET,WRITE_EXTERNAL_STORAGE,READ_EXTERNAL_STORAGE,MANAGE_EXTERNAL_STORAGE
android.api = 34
android.minapi = 24
android.ndk = 25b
android.ndk_api = 24
android.build_tools = 34.0.0
android.accept_sdk_license = True
android.archs = arm64-v8a
android.allow_backup = True
