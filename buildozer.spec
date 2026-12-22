[app]
title = نظام الرموز المنسقة
package.name = hssystem
package.domain = org.example
source.dir = .
source.include_exts = py,png,jpg,kv,atlas,ttf
version = 0.1

requirements = python3==3.10.12,hostpython3==3.10.12,kivy==2.3.0,openpyxl,arabic-reshaper,python-bidi,plyer

orientation = portrait
android.permissions = READ_EXTERNAL_STORAGE,WRITE_EXTERNAL_STORAGE,READ_MEDIA_IMAGES
android.api = 33
android.minapi = 24
android.ndk = 25b
android.ndk_api = 24
android.accept_sdk_license = True
android.use_aapt2 = True
android.archs = arm64-v8a
android.build_tools_version = 34.0.0
android.skip_update = False

p4a.branch = master
android.permissions = READ_EXTERNAL_STORAGE,WRITE_EXTERNAL_STORAGE,READ_MEDIA_IMAGES,MANAGE_EXTERNAL_STORAGE
[buildozer]
log_level = 2
