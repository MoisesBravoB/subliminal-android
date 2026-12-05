"""Hook de python-for-android para inyectar el AccessibilityService y su XML en el APK."""

from pathlib import Path
import shutil

SERVICE_XML = """
    <service
        android:name="org.subliminal.subliminalflash.SubliminalAccessibilityService"
        android:exported="true"
        android:label="Subliminal Flash"
        android:permission="android.permission.BIND_ACCESSIBILITY_SERVICE"
        android:foregroundServiceType="specialUse">
        <intent-filter>
            <action android:name="android.accessibilityservice.AccessibilityService" />
        </intent-filter>
        <meta-data
            android:name="android.accessibilityservice"
            android:resource="@xml/subliminal_accessibility_config" />
        <property
            android:name="android.app.PROPERTY_SPECIAL_USE_FGS_SUBTYPE"
            android:value="Floating subliminal overlay" />
    </service>
"""


def before_apk_build(toolchain) -> None:
    dist_dir = Path.cwd()
    project_root = Path(__file__).resolve().parent

    # 1. Asegurar que el XML de configuración de accesibilidad esté en res/xml/
    src_xml = project_root / "android_extra" / "res" / "xml" / "subliminal_accessibility_config.xml"
    if src_xml.exists():
        dst_xml = dist_dir / "src" / "main" / "res" / "xml" / "subliminal_accessibility_config.xml"
        dst_xml.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(src_xml, dst_xml)
        print(f"[p4a_hook] Copiado {dst_xml}")

    # 2. Inyectar la declaración del <service> dentro de AndroidManifest.tmpl.xml
    tmpl = dist_dir / "templates" / "AndroidManifest.tmpl.xml"
    if tmpl.exists():
        text = tmpl.read_text(encoding="utf-8")
        if "SubliminalAccessibilityService" not in text:
            if "</application>" in text:
                text = text.replace("</application>", SERVICE_XML + "\n    </application>", 1)
                tmpl.write_text(text, encoding="utf-8")
                print("[p4a_hook] SubliminalAccessibilityService inyectado en AndroidManifest.tmpl.xml")
