[app]
title = 沙盒殖民地
package.name = sandboxgame
package.domain = org.sandboxgame
source.dir = .
source.include_exts = py,png,jpg,otf,ttf,ttc,wav,ogg,json,txt
source.exclude_dirs = tools,dist,build,.git,.github,__pycache__,.idea,bin,.buildozer
source.exclude_patterns = *.md,build.py,requirements*.txt,*.spec,*.zip
version = 0.22.0
# 注意：安卓上用 pygame（python-for-android 自带的 SDL2 版配方）。如果云端构建报 pygame 相关错误，
# 把下一行的 pygame 换成 pygame-ce 再试（见 ANDROID.md 的"常见问题"）。
requirements = python3,pygame
orientation = landscape
fullscreen = 1
android.permissions = INTERNET,ACCESS_NETWORK_STATE,ACCESS_WIFI_STATE
android.api = 33
android.minapi = 24
android.archs = arm64-v8a
android.accept_sdk_license = True
android.allow_backup = True
icon.filename = %(source.dir)s/assets/icon.png

[buildozer]
log_level = 2
warn_on_root = 1
