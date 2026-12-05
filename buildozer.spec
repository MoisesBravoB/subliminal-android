[app]
title = Subliminal Flash
package.name = subliminalflash
package.domain = org.subliminal
source.dir = .
source.include_exts = py,png,jpg,kv,atlas,json
source.exclude_dirs = .venv,venv,.git,.github,bin,.buildozer,__pycache__,service,android_extra
version = 1.3.0

requirements = python3,kivy==2.3.1,pyjnius,charset-normalizer==3.3.2

icon.filename = %(source.dir)s/assets/icon.png
orientation = portrait
fullscreen = 0

# Servicio de Accesibilidad nativo en Java (como SmartIsland) para persistir al cerrar la app
android.add_src = android_extra/java
android.add_resources = android_extra/res
p4a.hook = p4a_hook.py

# Permisos Android (mismos permisos clave de SmartIsland para segundo plano persistente)
android.permissions = SYSTEM_ALERT_WINDOW,FOREGROUND_SERVICE,FOREGROUND_SERVICE_SPECIAL_USE,POST_NOTIFICATIONS,WAKE_LOCK,REQUEST_IGNORE_BATTERY_OPTIMIZATIONS,RECEIVE_BOOT_COMPLETED,BIND_ACCESSIBILITY_SERVICE
android.api = 34
android.minapi = 24
android.ndk = 25b
android.archs = arm64-v8a
android.accept_sdk_license = True
android.allow_backup = True

[buildozer]
log_level = 2
warn_on_root = 1
