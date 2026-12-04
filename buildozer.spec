[app]
title = Чистый город
package.name = chistyigorod
package.domain = uz.chistyigorod
source.dir = .
source.include_exts = py,jpg
version = 1.0
requirements = python3,sqlite3,openssl
orientation = portrait
fullscreen = 0
p4a.bootstrap = webview
p4a.port = 8000
android.permissions = INTERNET
android.archs = arm64-v8a, armeabi-v7a
android.accept_sdk_license = True

[buildozer]
log_level = 2
warn_on_root = 0
