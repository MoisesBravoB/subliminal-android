"""Puente nativo Android vía pyjnius para Accesibilidad, permisos y overlay."""

import random
from typing import Any

from kivy.utils import platform

_ACTIVE_RUNNABLES: set = set()
LAST_OVERLAY_ERROR: str = ""


def is_android() -> bool:
    return platform == "android"


def _get_activity():
    from jnius import autoclass

    PythonActivity = autoclass("org.kivy.android.PythonActivity")
    return PythonActivity.mActivity


def get_android_files_dir() -> str | None:
    if not is_android():
        return None
    try:
        act = _get_activity()
        return str(act.getFilesDir().getAbsolutePath())
    except Exception:
        return None


def is_accessibility_service_enabled() -> bool:
    if not is_android():
        return True
    try:
        from jnius import autoclass, cast

        # 1. Consultar al AccessibilityManager del sistema (funciona entre procesos :subliminal_bg)
        try:
            Context = autoclass("android.content.Context")
            AccessibilityServiceInfo = autoclass("android.accessibilityservice.AccessibilityServiceInfo")
            act = _get_activity()
            am = cast(
                "android.view.accessibility.AccessibilityManager",
                act.getSystemService(Context.ACCESSIBILITY_SERVICE),
            )
            enabled_list = am.getEnabledAccessibilityServiceList(AccessibilityServiceInfo.FEEDBACK_ALL_MASK)
            if enabled_list is not None:
                for i in range(enabled_list.size()):
                    info = enabled_list.get(i)
                    if info is not None and "SubliminalAccessibilityService" in str(info.getId()):
                        return True
        except Exception:
            pass

        # 2. Fallback: Settings.Secure
        SettingsSecure = autoclass("android.provider.Settings$Secure")
        act = _get_activity()
        enabled = SettingsSecure.getString(
            act.getContentResolver(),
            SettingsSecure.ENABLED_ACCESSIBILITY_SERVICES,
        )
        if not enabled:
            return False
        return "SubliminalAccessibilityService" in str(enabled)
    except Exception:
        return False


def request_accessibility_permission() -> None:
    if not is_android():
        return
    try:
        from jnius import autoclass

        Settings = autoclass("android.provider.Settings")
        Intent = autoclass("android.content.Intent")
        act = _get_activity()
        intent = Intent(Settings.ACTION_ACCESSIBILITY_SETTINGS)
        intent.addFlags(Intent.FLAG_ACTIVITY_NEW_TASK)
        act.startActivity(intent)
    except Exception:
        pass


def has_overlay_permission() -> bool:
    if not is_android():
        return True
    try:
        from jnius import autoclass

        BuildVersion = autoclass("android.os.Build$VERSION")
        if BuildVersion.SDK_INT < 23:
            return True
        Settings = autoclass("android.provider.Settings")
        return bool(Settings.canDrawOverlays(_get_activity()))
    except Exception:
        return False


def request_overlay_permission() -> None:
    if not is_android():
        return
    try:
        from jnius import autoclass

        Settings = autoclass("android.provider.Settings")
        Intent = autoclass("android.content.Intent")
        Uri = autoclass("android.net.Uri")

        act = _get_activity()
        uri = Uri.parse("package:" + act.getPackageName())
        intent = Intent(Settings.ACTION_MANAGE_OVERLAY_PERMISSION, uri)
        act.startActivity(intent)
    except Exception:
        pass


def request_notification_permission() -> None:
    if not is_android():
        return
    try:
        from android.permissions import Permission, request_permissions
        from jnius import autoclass

        BuildVersion = autoclass("android.os.Build$VERSION")
        if BuildVersion.SDK_INT >= 33:
            request_permissions([Permission.POST_NOTIFICATIONS])
    except Exception:
        pass


def is_ignoring_battery_optimizations() -> bool:
    if not is_android():
        return True
    try:
        from jnius import autoclass, cast

        BuildVersion = autoclass("android.os.Build$VERSION")
        if BuildVersion.SDK_INT < 23:
            return True
        Context = autoclass("android.content.Context")
        act = _get_activity()
        pm = cast("android.os.PowerManager", act.getSystemService(Context.POWER_SERVICE))
        return bool(pm.isIgnoringBatteryOptimizations(act.getPackageName()))
    except Exception:
        return False


def has_notification_permission() -> bool:
    if not is_android():
        return True
    try:
        from jnius import autoclass, cast

        Context = autoclass("android.content.Context")
        BuildVersion = autoclass("android.os.Build$VERSION")
        act = _get_activity()
        if BuildVersion.SDK_INT >= 24:
            nm = cast("android.app.NotificationManager", act.getSystemService(Context.NOTIFICATION_SERVICE))
            return bool(nm.areNotificationsEnabled())
        return True
    except Exception:
        return True


def open_app_details_settings() -> None:
    if not is_android():
        return
    try:
        from jnius import autoclass

        Settings = autoclass("android.provider.Settings")
        Intent = autoclass("android.content.Intent")
        Uri = autoclass("android.net.Uri")

        act = _get_activity()
        uri = Uri.parse("package:" + act.getPackageName())
        intent = Intent(Settings.ACTION_APPLICATION_DETAILS_SETTINGS, uri)
        act.startActivity(intent)
    except Exception:
        pass


def request_ignore_battery_optimizations() -> None:
    if not is_android():
        return
    try:
        from jnius import autoclass

        Settings = autoclass("android.provider.Settings")
        Intent = autoclass("android.content.Intent")
        Uri = autoclass("android.net.Uri")

        act = _get_activity()
        uri = Uri.parse("package:" + act.getPackageName())
        intent = Intent(Settings.ACTION_REQUEST_IGNORE_BATTERY_OPTIMIZATIONS, uri)
        act.startActivity(intent)
    except Exception:
        pass


def trigger_native_test_flash() -> bool:
    """Dispara un destello de prueba inmediato al proceso aislado :subliminal_bg vía Broadcast."""
    if not is_android() or not is_accessibility_service_enabled():
        return False
    try:
        from jnius import autoclass

        Intent = autoclass("android.content.Intent")
        act = _get_activity()
        intent = Intent("org.subliminal.subliminalflash.ACTION_TEST_FLASH")
        intent.setPackage(act.getPackageName())
        act.sendBroadcast(intent)
        return True
    except Exception:
        return False


def _hex_to_argb_int(hex_color: str, alpha_0_255: int = 255) -> int:
    c = hex_color.lstrip("#")
    if len(c) != 6:
        r, g, b = 255, 255, 255
    else:
        r, g, b = int(c[0:2], 16), int(c[2:4], 16), int(c[4:6], 16)
    val = ((alpha_0_255 & 0xFF) << 24) | ((r & 0xFF) << 16) | ((g & 0xFF) << 8) | (b & 0xFF)
    if val >= 0x80000000:
        val -= 0x100000000
    return val


def show_android_overlay(text: str, cfg: dict[str, Any]) -> bool:
    """Fallback de prueba vía SYSTEM_ALERT_WINDOW cuando Accesibilidad aún no está activa."""
    global LAST_OVERLAY_ERROR
    if not is_android() or not text or not has_overlay_permission():
        return False
    try:
        from jnius import PythonJavaClass, autoclass, cast, java_method

        Context = autoclass("android.content.Context")
        WindowManagerLayoutParams = autoclass("android.view.WindowManager$LayoutParams")
        PixelFormat = autoclass("android.graphics.PixelFormat")
        Gravity = autoclass("android.view.Gravity")
        TextView = autoclass("android.widget.TextView")
        Typeface = autoclass("android.graphics.Typeface")
        GradientDrawable = autoclass("android.graphics.drawable.GradientDrawable")
        TypedValue = autoclass("android.util.TypedValue")
        BuildVersion = autoclass("android.os.Build$VERSION")
        Handler = autoclass("android.os.Handler")
        Looper = autoclass("android.os.Looper")
        JString = autoclass("java.lang.String")

        ctx = _get_activity()
        wm = cast("android.view.WindowManager", ctx.getSystemService(Context.WINDOW_SERVICE))
        handler = Handler(Looper.getMainLooper())

        duration_ms = max(5, int(cfg.get("duration_ms", 35)))
        font_size = int(cfg.get("font_size", 24))
        opacity = max(0.05, min(1.0, float(cfg.get("opacity", 0.85))))
        text_color = cfg.get("text_color", "#FFFFFF")
        bg_style = cfg.get("bg_style", "pill")
        position = cfg.get("position", "center")
        font_style = cfg.get("font_style", "Moderna (Sans)")

        class RemoveRunnable(PythonJavaClass):
            __javainterfaces__ = ["java/lang/Runnable"]

            def __init__(self, manager, view):
                super().__init__()
                self._wm = manager
                self._view = view

            @java_method("()V")
            def run(self):
                try:
                    self._wm.removeViewImmediate(self._view)
                except Exception:
                    pass
                finally:
                    _ACTIVE_RUNNABLES.discard(self)

        class ShowRunnable(PythonJavaClass):
            __javainterfaces__ = ["java/lang/Runnable"]

            @java_method("()V")
            def run(self):
                try:
                    tv = TextView(ctx)
                    tv.setText(cast("java.lang.CharSequence", JString(text)))
                    tv.setTextSize(TypedValue.COMPLEX_UNIT_SP, float(font_size))
                    tv.setTextColor(_hex_to_argb_int(text_color, 255))
                    tv.setGravity(Gravity.CENTER)
                    tv.setAlpha(float(opacity))

                    if font_style == "Monoespaciada":
                        tv.setTypeface(Typeface.MONOSPACE, Typeface.BOLD)
                    elif font_style == "Editorial (Serif)":
                        tv.setTypeface(Typeface.SERIF, Typeface.BOLD)
                    elif font_style == "Limpia (Sans)":
                        tv.setTypeface(Typeface.SANS_SERIF, Typeface.BOLD)
                    elif font_style == "Sistema Negrita (SO)":
                        tv.setTypeface(Typeface.DEFAULT_BOLD)
                    else:
                        tv.setTypeface(Typeface.DEFAULT)

                    if bg_style == "pill":
                        bg = GradientDrawable()
                        bg.setColor(_hex_to_argb_int("#18181B", 230))
                        bg.setCornerRadius(36.0)
                        tv.setBackground(bg)
                        tv.setPadding(44, 24, 44, 24)
                    else:
                        tv.setPadding(24, 14, 24, 14)

                    overlay_type = (
                        WindowManagerLayoutParams.TYPE_APPLICATION_OVERLAY
                        if BuildVersion.SDK_INT >= 26
                        else WindowManagerLayoutParams.TYPE_PHONE
                    )
                    flags = (
                        WindowManagerLayoutParams.FLAG_NOT_FOCUSABLE
                        | WindowManagerLayoutParams.FLAG_NOT_TOUCHABLE
                        | WindowManagerLayoutParams.FLAG_LAYOUT_IN_SCREEN
                    )
                    params = WindowManagerLayoutParams(
                        WindowManagerLayoutParams.WRAP_CONTENT,
                        WindowManagerLayoutParams.WRAP_CONTENT,
                        overlay_type,
                        flags,
                        PixelFormat.TRANSLUCENT,
                    )
                    if position == "top":
                        params.gravity = Gravity.TOP | Gravity.CENTER_HORIZONTAL
                        params.y = 180
                    elif position == "bottom":
                        params.gravity = Gravity.BOTTOM | Gravity.CENTER_HORIZONTAL
                        params.y = 220
                    elif position == "random":
                        params.gravity = Gravity.CENTER
                        params.x = random.randint(-120, 120)
                        params.y = random.randint(-360, 360)
                    else:
                        params.gravity = Gravity.CENTER

                    wm.addView(tv, params)
                    remover = RemoveRunnable(wm, tv)
                    _ACTIVE_RUNNABLES.add(remover)
                    handler.postDelayed(remover, duration_ms)
                except Exception as exc:
                    LAST_OVERLAY_ERROR = str(exc)
                finally:
                    _ACTIVE_RUNNABLES.discard(self)

        shower = ShowRunnable()
        _ACTIVE_RUNNABLES.add(shower)
        handler.post(shower)
        return True
    except Exception as exc:
        LAST_OVERLAY_ERROR = str(exc)
        return False
