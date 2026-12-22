[app]
title = نظام الرموز المنسقة
package.name = hssystem
package.domain = org.example
source.dir = .
source.include_exts = py,png,jpg,kv,atlas,ttf,csv
version = 0.1



orientation = portrait
android.permissions = READ_EXTERNAL_STORAGE,WRITE_EXTERNAL_STORAGE,READ_MEDIA_IMAGES
android.api = 33
android.minapi = 24
android.ndk_api = 24
android.accept_sdk_license = True
android.use_aapt2 = True
android.archs = arm64-v8a
android.build_tools_version = 34.0.0
android.skip_update = False
p4a.branch = v2026.05.09
requirements = python3,kivy==2.3.0,arabic-reshaper,python-bidi==0.4.2,plyer,pyjnius==1.9.0
[buildozer]
log_level = 2
