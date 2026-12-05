package org.subliminal.subliminalflash;

import android.accessibilityservice.AccessibilityService;
import android.app.Notification;
import android.app.NotificationChannel;
import android.app.NotificationManager;
import android.app.PendingIntent;
import android.content.BroadcastReceiver;
import android.content.Context;
import android.content.Intent;
import android.content.IntentFilter;
import android.graphics.Color;
import android.graphics.PixelFormat;
import android.graphics.Typeface;
import android.graphics.drawable.GradientDrawable;
import android.os.Build;
import android.os.Handler;
import android.os.Looper;
import android.os.PowerManager;
import android.util.Log;
import android.util.TypedValue;
import android.view.Gravity;
import android.view.WindowManager;
import android.view.accessibility.AccessibilityEvent;
import android.widget.TextView;

import org.json.JSONArray;
import org.json.JSONObject;

import java.io.ByteArrayOutputStream;
import java.io.File;
import java.io.FileInputStream;
import java.nio.charset.StandardCharsets;
import java.util.ArrayList;
import java.util.Calendar;
import java.util.List;
import java.util.Random;

/**
 * Servicio de Accesibilidad nativo (como SmartIsland) para que Android / Xiaomi MIUI
 * mantenga activos los destellos subliminales 24/7 incluso al cerrar la app desde Recientes.
 */
public class SubliminalAccessibilityService extends AccessibilityService {
    private static final String TAG = "SubliminalA11y";
    private static final String CHANNEL_ID = "subliminal_flash_bg";
    private static final int NOTIF_ID = 1042;
    private static final String CUSTOM_CATEGORY = "Mis mensajes";
    public static final String ACTION_TEST_FLASH = "org.subliminal.subliminalflash.ACTION_TEST_FLASH";

    private static volatile SubliminalAccessibilityService sInstance = null;

    private Handler mainHandler;
    private WindowManager windowManager;
    private PowerManager powerManager;
    private final Random random = new Random();
    private int seqIndex = 0;
    private boolean running = false;
    private TextView currentView = null;
    private boolean receiverRegistered = false;

    private final BroadcastReceiver testFlashReceiver = new BroadcastReceiver() {
        @Override
        public void onReceive(Context context, Intent intent) {
            if (intent != null && ACTION_TEST_FLASH.equals(intent.getAction())) {
                if (mainHandler != null) {
                    mainHandler.post(new Runnable() {
                        @Override
                        public void run() {
                            flashOnceNow(true);
                        }
                    });
                }
            }
        }
    };

    private final Runnable tickRunnable = new Runnable() {
        @Override
        public void run() {
            if (!running) return;
            long nextDelayMs = executeCycle();
            if (running && mainHandler != null) {
                mainHandler.postDelayed(this, nextDelayMs);
            }
        }
    };

    public static boolean isRunning() {
        return sInstance != null && sInstance.running;
    }

    public static boolean triggerTestFlash() {
        final SubliminalAccessibilityService svc = sInstance;
        if (svc == null || svc.mainHandler == null) {
            return false;
        }
        svc.mainHandler.post(new Runnable() {
            @Override
            public void run() {
                svc.flashOnceNow(true);
            }
        });
        return true;
    }

    @Override
    protected void onServiceConnected() {
        super.onServiceConnected();
        sInstance = this;
        mainHandler = new Handler(Looper.getMainLooper());
        windowManager = (WindowManager) getSystemService(Context.WINDOW_SERVICE);
        powerManager = (PowerManager) getSystemService(Context.POWER_SERVICE);
        running = true;

        // Corre silenciosamente como AccessibilityService (sin notificación en la barra, igual que SmartIsland)
        registerTestReceiver();

        mainHandler.removeCallbacks(tickRunnable);
        mainHandler.postDelayed(tickRunnable, 1500);
        Log.i(TAG, "SubliminalAccessibilityService conectado en proceso aislado :subliminal_bg");
    }

    private void registerTestReceiver() {
        if (receiverRegistered) return;
        try {
            IntentFilter filter = new IntentFilter(ACTION_TEST_FLASH);
            if (Build.VERSION.SDK_INT >= 33) {
                registerReceiver(testFlashReceiver, filter, Context.RECEIVER_NOT_EXPORTED);
            } else {
                registerReceiver(testFlashReceiver, filter);
            }
            receiverRegistered = true;
        } catch (Throwable t) {
            Log.w(TAG, "No se pudo registrar receptor de prueba: " + t.getMessage());
        }
    }

    @Override
    public int onStartCommand(Intent intent, int flags, int startId) {
        return START_STICKY;
    }

    @Override
    public void onTaskRemoved(Intent rootIntent) {
        // Ignorar cierre de la actividad UI: este servicio corre en su propio proceso (:subliminal_bg)
        Log.i(TAG, "UI cerrada por el usuario; el servicio subliminal sigue activo.");
    }

    @Override
    public void onAccessibilityEvent(AccessibilityEvent event) {
        // No inspeccionamos contenido de ventanas; el servicio solo mantiene el overlay activo.
    }

    @Override
    public void onInterrupt() {
        // Requerido por AccessibilityService
    }

    @Override
    public void onDestroy() {
        running = false;
        if (receiverRegistered) {
            try {
                unregisterReceiver(testFlashReceiver);
            } catch (Throwable ignored) {
            }
            receiverRegistered = false;
        }
        if (mainHandler != null) {
            mainHandler.removeCallbacksAndMessages(null);
        }
        removeCurrentView();
        sInstance = null;
        super.onDestroy();
    }

    private void startForegroundSafely() {
        try {
            NotificationManager nm = (NotificationManager) getSystemService(Context.NOTIFICATION_SERVICE);
            if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.O && nm != null) {
                NotificationChannel ch = new NotificationChannel(
                        CHANNEL_ID,
                        "Subliminal Flash en segundo plano",
                        NotificationManager.IMPORTANCE_MIN
                );
                ch.setDescription("Mantiene activos los destellos subliminales en segundo plano");
                ch.setShowBadge(false);
                nm.createNotificationChannel(ch);
            }

            Intent launchIntent = getPackageManager().getLaunchIntentForPackage(getPackageName());
            PendingIntent pi = null;
            if (launchIntent != null) {
                int piFlags = PendingIntent.FLAG_UPDATE_CURRENT;
                if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.M) {
                    piFlags |= PendingIntent.FLAG_IMMUTABLE;
                }
                pi = PendingIntent.getActivity(this, 0, launchIntent, piFlags);
            }

            Notification.Builder builder = (Build.VERSION.SDK_INT >= Build.VERSION_CODES.O)
                    ? new Notification.Builder(this, CHANNEL_ID)
                    : new Notification.Builder(this);

            builder.setContentTitle("Subliminal Flash")
                    .setContentText("Activo en segundo plano")
                    .setSmallIcon(getApplicationInfo().icon)
                    .setOngoing(true);
            if (pi != null) {
                builder.setContentIntent(pi);
            }

            Notification notif = builder.build();
            if (Build.VERSION.SDK_INT >= 34) {
                // ServiceInfo.FOREGROUND_SERVICE_TYPE_SPECIAL_USE = 0x40000000
                startForeground(NOTIF_ID, notif, 0x40000000);
            } else {
                startForeground(NOTIF_ID, notif);
            }
        } catch (Throwable t) {
            Log.w(TAG, "No se pudo promover a foreground (sigue activo como AccessibilityService): " + t.getMessage());
        }
    }

    private long executeCycle() {
        JSONObject cfg = readJsonFile("subliminal_config.json");
        if (cfg == null) {
            return 2500;
        }
        if (!cfg.optBoolean("enabled", true)) {
            return 2000;
        }
        if (powerManager != null && Build.VERSION.SDK_INT >= Build.VERSION_CODES.KITKAT_WATCH) {
            if (!powerManager.isInteractive()) {
                return 3000;
            }
        }

        flashOnceNow(false);

        double minS = Math.max(0.5, cfg.optDouble("interval_min_s", 5.0));
        double maxS = Math.max(minS, cfg.optDouble("interval_max_s", 12.0));
        double delayS = minS + random.nextDouble() * (maxS - minS);
        return Math.max(500L, Math.round(delayS * 1000.0));
    }

    private void flashOnceNow(boolean forceTest) {
        JSONObject cfg = readJsonFile("subliminal_config.json");
        if (cfg == null) {
            if (forceTest) {
                showOverlayView("Subliminal Flash activo", 35, 24, 0.85f, "#FFFFFF", "pill", "center", "Moderna (Sans)");
            }
            return;
        }

        JSONObject activeSession = findActiveSession(cfg);
        List<String> pool = new ArrayList<>();
        int durationMs = Math.max(5, cfg.optInt("duration_ms", 35));

        if (activeSession != null) {
            String cat = activeSession.optString("category", CUSTOM_CATEGORY);
            if (CUSTOM_CATEGORY.equals(cat)) {
                pool = readStringArray(cfg.optJSONArray("messages"));
            } else {
                pool = readCategoryMessages(cat);
            }
            if (!activeSession.isNull("duration_ms")) {
                int sessMs = activeSession.optInt("duration_ms", durationMs);
                if (sessMs >= 5) {
                    durationMs = sessMs;
                }
            }
        } else if (!cfg.optBoolean("sessions_only", false) || forceTest) {
            pool = readStringArray(cfg.optJSONArray("messages"));
        }

        if (pool.isEmpty()) {
            if (forceTest) {
                pool.add("Subliminal Flash activo");
            } else {
                return;
            }
        }

        String msg;
        String orderMode = cfg.optString("order_mode", "random");
        if ("sequential".equals(orderMode)) {
            msg = pool.get(seqIndex % pool.size());
            seqIndex = (seqIndex + 1) % pool.size();
        } else {
            msg = pool.get(random.nextInt(pool.size()));
        }

        int fontSize = Math.max(14, Math.min(64, cfg.optInt("font_size", 24)));
        float opacity = (float) Math.max(0.05, Math.min(1.0, cfg.optDouble("opacity", 0.85)));
        String textColor = cfg.optString("text_color", "#FFFFFF");
        String bgStyle = cfg.optString("bg_style", "pill");
        String position = cfg.optString("position", "center");
        String fontStyle = cfg.optString("font_style", "Moderna (Sans)");

        showOverlayView(msg, durationMs, fontSize, opacity, textColor, bgStyle, position, fontStyle);
    }

    private void showOverlayView(
            String text,
            int durationMs,
            int fontSizeSp,
            float opacity,
            String textColorHex,
            String bgStyle,
            String position,
            String fontStyle
    ) {
        if (windowManager == null) return;
        removeCurrentView();

        try {
            final TextView tv = new TextView(this);
            tv.setText(text);
            tv.setTextSize(TypedValue.COMPLEX_UNIT_SP, fontSizeSp);
            tv.setTextColor(parseHexColor(textColorHex, Color.WHITE));
            tv.setGravity(Gravity.CENTER);
            tv.setAlpha(opacity);

            if ("Monoespaciada".equals(fontStyle)) {
                tv.setTypeface(Typeface.MONOSPACE, Typeface.BOLD);
            } else if ("Editorial (Serif)".equals(fontStyle)) {
                tv.setTypeface(Typeface.SERIF, Typeface.BOLD);
            } else if ("Limpia (Sans)".equals(fontStyle)) {
                tv.setTypeface(Typeface.SANS_SERIF, Typeface.BOLD);
            } else if ("Sistema Negrita (SO)".equals(fontStyle)) {
                tv.setTypeface(Typeface.DEFAULT_BOLD);
            } else {
                // Fuente del sistema (SO) exacta configurada en el teléfono
                tv.setTypeface(Typeface.DEFAULT);
            }

            if ("pill".equals(bgStyle)) {
                GradientDrawable bg = new GradientDrawable();
                bg.setColor(Color.argb(230, 24, 24, 27));
                bg.setCornerRadius(36f);
                tv.setBackground(bg);
                tv.setPadding(44, 24, 44, 24);
            } else {
                tv.setPadding(24, 14, 24, 14);
            }

            int overlayType = (Build.VERSION.SDK_INT >= Build.VERSION_CODES.LOLLIPOP_MR1)
                    ? WindowManager.LayoutParams.TYPE_ACCESSIBILITY_OVERLAY
                    : WindowManager.LayoutParams.TYPE_SYSTEM_OVERLAY;

            int flags = WindowManager.LayoutParams.FLAG_NOT_FOCUSABLE
                    | WindowManager.LayoutParams.FLAG_NOT_TOUCHABLE
                    | WindowManager.LayoutParams.FLAG_LAYOUT_IN_SCREEN;

            WindowManager.LayoutParams params = new WindowManager.LayoutParams(
                    WindowManager.LayoutParams.WRAP_CONTENT,
                    WindowManager.LayoutParams.WRAP_CONTENT,
                    overlayType,
                    flags,
                    PixelFormat.TRANSLUCENT
            );

            if ("top".equals(position)) {
                params.gravity = Gravity.TOP | Gravity.CENTER_HORIZONTAL;
                params.y = 180;
            } else if ("bottom".equals(position)) {
                params.gravity = Gravity.BOTTOM | Gravity.CENTER_HORIZONTAL;
                params.y = 220;
            } else if ("random".equals(position)) {
                params.gravity = Gravity.CENTER;
                params.x = random.nextInt(241) - 120;
                params.y = random.nextInt(721) - 360;
            } else {
                params.gravity = Gravity.CENTER;
            }

            windowManager.addView(tv, params);
            currentView = tv;

            mainHandler.postDelayed(new Runnable() {
                @Override
                public void run() {
                    if (currentView == tv) {
                        removeCurrentView();
                    } else {
                        try {
                            windowManager.removeViewImmediate(tv);
                        } catch (Throwable ignored) {
                        }
                    }
                }
            }, durationMs);
        } catch (Throwable t) {
            Log.e(TAG, "Error mostrando overlay: " + t.getMessage());
        }
    }

    private void removeCurrentView() {
        if (currentView != null && windowManager != null) {
            try {
                windowManager.removeViewImmediate(currentView);
            } catch (Throwable ignored) {
                try {
                    windowManager.removeView(currentView);
                } catch (Throwable ignored2) {
                }
            }
            currentView = null;
        }
    }

    private JSONObject findActiveSession(JSONObject cfg) {
        JSONArray sessions = cfg.optJSONArray("sessions");
        if (sessions == null || sessions.length() == 0) {
            return null;
        }
        Calendar cal = Calendar.getInstance();
        // Convertir Calendar (1=Dom..7=Sáb) a formato Python (0=Lun..6=Dom)
        int calDow = cal.get(Calendar.DAY_OF_WEEK);
        int pyWeekday = (calDow == Calendar.SUNDAY) ? 6 : (calDow - 2);
        int prevDay = (pyWeekday + 6) % 7;
        int curMin = cal.get(Calendar.HOUR_OF_DAY) * 60 + cal.get(Calendar.MINUTE);

        for (int i = 0; i < sessions.length(); i++) {
            JSONObject s = sessions.optJSONObject(i);
            if (s == null || !s.optBoolean("enabled", true)) continue;

            int startM = parseHHMM(s.optString("start_time", "09:00"), 540);
            int endM = parseHHMM(s.optString("end_time", "12:00"), 720);
            JSONArray days = s.optJSONArray("days");

            if (startM <= endM) {
                if (containsInt(days, pyWeekday) && curMin >= startM && curMin < endM) {
                    return s;
                }
            } else {
                if ((containsInt(days, pyWeekday) && curMin >= startM)
                        || (containsInt(days, prevDay) && curMin < endM)) {
                    return s;
                }
            }
        }
        return null;
    }

    private int parseHHMM(String s, int fallback) {
        try {
            String[] p = s.trim().split(":");
            if (p.length == 2) {
                int h = Integer.parseInt(p[0]);
                int m = Integer.parseInt(p[1]);
                if (h >= 0 && h <= 23 && m >= 0 && m <= 59) {
                    return h * 60 + m;
                }
            }
        } catch (Throwable ignored) {
        }
        return fallback;
    }

    private boolean containsInt(JSONArray arr, int target) {
        if (arr == null) return true;
        for (int i = 0; i < arr.length(); i++) {
            if (arr.optInt(i, -1) == target) return true;
        }
        return false;
    }

    private List<String> readCategoryMessages(String category) {
        JSONObject catJson = readJsonFile("subliminal_catalog.json");
        if (catJson != null) {
            return readStringArray(catJson.optJSONArray(category));
        }
        return new ArrayList<>();
    }

    private List<String> readStringArray(JSONArray arr) {
        List<String> out = new ArrayList<>();
        if (arr == null) return out;
        for (int i = 0; i < arr.length(); i++) {
            String v = arr.optString(i, "").trim();
            if (!v.isEmpty()) out.add(v);
        }
        return out;
    }

    private int parseHexColor(String hex, int fallback) {
        try {
            return Color.parseColor(hex);
        } catch (Throwable t) {
            return fallback;
        }
    }

    private JSONObject readJsonFile(String filename) {
        File file = new File(getFilesDir(), filename);
        if (!file.exists()) return null;
        try (FileInputStream fis = new FileInputStream(file)) {
            ByteArrayOutputStream bos = new ByteArrayOutputStream();
            byte[] buf = new byte[4096];
            int n;
            while ((n = fis.read(buf)) > 0) {
                bos.write(buf, 0, n);
            }
            String content = new String(bos.toByteArray(), StandardCharsets.UTF_8);
            return new JSONObject(content);
        } catch (Throwable t) {
            return null;
        }
    }
}
