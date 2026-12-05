import colorsys
from pathlib import Path
import random
import uuid

from kivy.animation import Animation
from kivy.app import App
from kivy.clock import Clock
from kivy.core.window import Window
from kivy.graphics import Color, Ellipse, Line, RoundedRectangle
from kivy.metrics import dp, sp
from kivy.properties import BooleanProperty, NumericProperty
from kivy.uix.behaviors import ButtonBehavior
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.floatlayout import FloatLayout
from kivy.uix.gridlayout import GridLayout
from kivy.uix.image import Image
from kivy.uix.label import Label
from kivy.uix.modalview import ModalView
from kivy.uix.scrollview import ScrollView
from kivy.uix.slider import Slider
from kivy.uix.spinner import Spinner
from kivy.uix.textinput import TextInput
from kivy.uix.widget import Widget
from kivy.utils import get_color_from_hex

from android_bridge import (
    get_android_files_dir,
    has_notification_permission,
    has_overlay_permission,
    is_accessibility_service_enabled,
    is_android,
    is_ignoring_battery_optimizations,
    open_app_details_settings,
    request_accessibility_permission,
    request_ignore_battery_optimizations,
    request_notification_permission,
    request_overlay_permission,
    show_android_overlay,
    trigger_native_test_flash,
)
from catalog import CUSTOM_CATEGORY_KEY, get_category_messages, get_category_names
from config_store import (
    MAX_DURATION_MS,
    MIN_DURATION_MS,
    PRESET_COLORS,
    RECOMMENDED_FONT_STYLES,
    export_catalog_json,
    get_active_session,
    load_config,
    save_config,
)

# Nintendo NES Minimalist Gray + Modern Apple/SmartIsland Palette
C_BG_MAIN = get_color_from_hex("#E4E3DF")
C_BG_HEADER = get_color_from_hex("#232326")
C_BG_CARD = get_color_from_hex("#F4F3EF")
C_BG_INPUT = get_color_from_hex("#FFFFFF")
C_BG_TRACK = get_color_from_hex("#D6D4CD")
C_BORDER = get_color_from_hex("#C9C7BF")
C_NAV_BG = get_color_from_hex("#F4F3EF")

C_TEXT = get_color_from_hex("#1D1D1F")
C_MUTED = get_color_from_hex("#6E6E73")
C_ON_DARK = get_color_from_hex("#F5F5F7")
C_MUTED_DARK = get_color_from_hex("#A1A1A6")

C_NES_RED = get_color_from_hex("#D62828")
C_BTN_DARK = get_color_from_hex("#323236")
C_BTN_LIGHT = get_color_from_hex("#E0DED8")
C_GREEN = get_color_from_hex("#16A34A")
C_GREEN_SOFT = get_color_from_hex("#DCFCE7")
C_RED_SOFT = get_color_from_hex("#FEE2E2")
C_AMBER = get_color_from_hex("#D97706")
C_AMBER_SOFT = get_color_from_hex("#FEF3C7")
C_DANGER = get_color_from_hex("#B91C1C")
C_PREVIEW_BG = get_color_from_hex("#2E3035")

ICON_DIR = Path(__file__).resolve().parent / "assets" / "icons"

POSITION_MAP = {
    "Centro": "center",
    "Aleatoria": "random",
    "Superior": "top",
    "Inferior": "bottom",
}
REV_POSITION_MAP = {v: k for k, v in POSITION_MAP.items()}
DAY_SHORT = ["L", "M", "X", "J", "V", "S", "D"]
MS_PRESETS = [5, 15, 35, 80, 200]


def icon_path(name: str) -> str:
    return str(ICON_DIR / f"{name}.png")


class StyledBox(BoxLayout):
    """BoxLayout con fondo redondeado y borde opcional."""

    def __init__(self, bg_color=C_BG_CARD, border_color=None, radius=10, border_width=1.0, **kwargs):
        super().__init__(**kwargs)
        self._bg_color = bg_color
        self._border_color = border_color
        self._radius = dp(radius)
        self._border_width = border_width
        with self.canvas.before:
            self._bg_instr = Color(*self._bg_color)
            self._rect = RoundedRectangle(pos=self.pos, size=self.size, radius=[self._radius])
            if self._border_color is not None:
                self._bd_instr = Color(*self._border_color)
                self._line = Line(
                    rounded_rectangle=(self.x, self.y, self.width, self.height, self._radius),
                    width=self._border_width,
                )
            else:
                self._bd_instr = None
                self._line = None
        self.bind(pos=self._sync_bg, size=self._sync_bg)

    def set_bg_color(self, rgba):
        self._bg_color = rgba
        self._bg_instr.rgba = rgba

    def set_border_color(self, rgba):
        if self._bd_instr is not None:
            self._border_color = rgba
            self._bd_instr.rgba = rgba

    def _sync_bg(self, *_):
        self._rect.pos = self.pos
        self._rect.size = self.size
        if self._line is not None:
            self._line.rounded_rectangle = (self.x, self.y, self.width, self.height, self._radius)


class IconButton(ButtonBehavior, StyledBox):
    """Botón táctil moderno con ícono PNG nítido + texto opcional."""

    def __init__(
        self,
        text: str = "",
        icon: str | None = None,
        bg_color=C_NES_RED,
        fg_color=C_ON_DARK,
        border_color=None,
        font_size=12,
        icon_size=16,
        radius=9,
        padding=(12, 8),
        **kwargs,
    ):
        super().__init__(
            orientation="horizontal",
            bg_color=bg_color,
            border_color=border_color,
            radius=radius,
            padding=[dp(padding[0]), dp(padding[1])],
            spacing=dp(6) if (icon and text) else 0,
            **kwargs,
        )
        self._base_bg = bg_color
        self._fg = fg_color
        self.img = None
        self.lbl = None

        # Spacer izquierdo para centrar ícono + texto juntos
        self.add_widget(BoxLayout(size_hint_x=1))

        if icon:
            self.img = Image(
                source=icon_path(icon),
                color=fg_color,
                size_hint=(None, None),
                size=(dp(icon_size), dp(icon_size)),
                pos_hint={"center_y": 0.5},
                allow_stretch=True,
                keep_ratio=True,
            )
            self.add_widget(self.img)

        if text:
            self.lbl = Label(
                text=text,
                color=fg_color,
                font_size=sp(font_size),
                bold=True,
                size_hint_x=None,
                halign="center",
                valign="middle",
            )
            self.lbl.bind(texture_size=lambda inst, ts: setattr(inst, "width", ts[0] + dp(2)))
            self.add_widget(self.lbl)

        self.add_widget(BoxLayout(size_hint_x=1))
        self.bind(state=self._on_press_state)

    def set_appearance(self, bg_color=None, fg_color=None, text=None, icon=None):
        if bg_color is not None:
            self._base_bg = bg_color
            self.set_bg_color(bg_color)
        if fg_color is not None:
            self._fg = fg_color
            if self.img is not None:
                self.img.color = fg_color
            if self.lbl is not None:
                self.lbl.color = fg_color
        if text is not None and self.lbl is not None:
            self.lbl.text = text
        if icon is not None and self.img is not None:
            self.img.source = icon_path(icon)

    def _on_press_state(self, *_):
        r, g, b, a = self._base_bg
        if self.state == "down":
            self.set_bg_color((max(0, r * 0.84), max(0, g * 0.84), max(0, b * 0.84), a))
        else:
            self.set_bg_color((r, g, b, a))


class StatusDot(Widget):
    """Punto LED vectorial limpio (sin caracteres Unicode rotos)."""

    def __init__(self, color=C_GREEN, size_dp: float = 8, **kwargs):
        super().__init__(size_hint=(None, None), size=(dp(size_dp), dp(size_dp)), **kwargs)
        with self.canvas:
            self._c = Color(*color)
            self._el = Ellipse(pos=self.pos, size=self.size)
        self.bind(pos=self._sync, size=self._sync)

    def set_color(self, rgba) -> None:
        self._c.rgba = rgba

    def _sync(self, *_):
        self._el.pos = self.pos
        self._el.size = self.size


class PillSwitch(ButtonBehavior, Widget):
    """Interruptor deslizante estilo Material 3 / Apple (como la referencia adjunta)."""

    active = BooleanProperty(True)
    _t = NumericProperty(1.0)  # 0.0 = OFF (izquierda), 1.0 = ON (derecha)

    def __init__(self, active: bool = True, **kwargs):
        super().__init__(size_hint=(None, None), size=(dp(54), dp(30)), **kwargs)
        self.active = active
        self._t = 1.0 if active else 0.0
        with self.canvas:
            self._track_col = Color(*C_BG_CARD)
            self._track_rect = RoundedRectangle(pos=self.pos, size=self.size, radius=[dp(15)])
            self._knob_col = Color(*C_NES_RED)
            self._knob_el = Ellipse(pos=self.pos, size=(dp(22), dp(22)))
        self.bind(pos=self._redraw, size=self._redraw, _t=self._redraw, active=self._on_active)
        self._redraw()

    def set_state(self, is_active: bool, animate: bool = True) -> None:
        self.active = bool(is_active)
        target = 1.0 if self.active else 0.0
        if animate:
            Animation.cancel_all(self, "_t")
            Animation(_t=target, duration=0.14, t="out_quad").start(self)
        else:
            self._t = target
        self._redraw()

    def _on_active(self, *_):
        self._redraw()

    def _redraw(self, *_):
        pad = dp(4)
        h = self.height
        w = self.width
        knob_d = max(dp(12), h - pad * 2)
        travel = max(0, w - knob_d - pad * 2)

        self._track_rect.pos = self.pos
        self._track_rect.size = self.size
        self._track_rect.radius = [h / 2.0]

        if self.active:
            self._track_col.rgba = C_BG_CARD
            self._knob_col.rgba = C_NES_RED
        else:
            self._track_col.rgba = get_color_from_hex("#4A4A50")
            self._knob_col.rgba = get_color_from_hex("#C8C6BE")

        kx = self.x + pad + travel * self._t
        ky = self.y + (h - knob_d) / 2.0
        self._knob_el.pos = (kx, ky)
        self._knob_el.size = (knob_d, knob_d)


class ColorPickerModal(ModalView):
    """Selector de color móvil completo con paleta extendida, sliders HSB y código Hex."""

    EXTENDED_PALETTE = [
        "#FFFFFF", "#E4E3DF", "#9CA3AF", "#1D1D1F", "#000000", "#D62828",
        "#EF4444", "#F97316", "#FACC15", "#84CC16", "#22C55E", "#10B981",
        "#06B6D4", "#38BDF8", "#3B82F6", "#6366F1", "#A855F7", "#EC4899",
    ]

    def __init__(self, initial_hex: str, on_apply, **kwargs):
        super().__init__(
            size_hint=(0.92, None),
            height=dp(470),
            background="",
            background_color=(0, 0, 0, 0),
            overlay_color=(0, 0, 0, 0.58),
            **kwargs,
        )
        self._on_apply = on_apply
        self._updating = False
        self._cur_hex = initial_hex if (initial_hex.startswith("#") and len(initial_hex) == 7) else "#FFFFFF"

        card = StyledBox(
            orientation="vertical",
            bg_color=C_BG_CARD,
            border_color=C_BORDER,
            radius=14,
            padding=[dp(16), dp(14)],
            spacing=dp(10),
        )

        # Header
        hdr = BoxLayout(size_hint_y=None, height=dp(26), spacing=dp(8))
        hdr.add_widget(StyledBox(bg_color=C_NES_RED, radius=2, size_hint=(None, None), size=(dp(3), dp(16)), pos_hint={"center_y": 0.5}))
        t = Label(text="SELECTOR DE COLOR", color=C_TEXT, font_size=sp(13), bold=True, halign="left", valign="middle")
        t.bind(size=t.setter("text_size"))
        hdr.add_widget(t)
        card.add_widget(hdr)

        # Preview + Hex input
        prev_row = BoxLayout(spacing=dp(10), size_hint_y=None, height=dp(44))
        self.swatch = StyledBox(bg_color=get_color_from_hex(self._cur_hex), border_color=C_BORDER, radius=10, size_hint_x=0.55)
        self.hex_in = TextInput(
            text=self._cur_hex.upper(),
            multiline=False,
            background_color=C_BG_INPUT,
            foreground_color=C_TEXT,
            font_size=sp(13),
            size_hint_x=0.45,
        )
        self.hex_in.bind(text=self._on_hex_typed)
        prev_row.add_widget(self.swatch)
        prev_row.add_widget(self.hex_in)
        card.add_widget(prev_row)

        # Extended 18-color grid
        grid = GridLayout(cols=6, spacing=dp(6), size_hint_y=None, height=dp(104))
        for hc in self.EXTENDED_PALETTE:
            b = IconButton(bg_color=get_color_from_hex(hc), border_color=C_BORDER, radius=14, padding=(2, 2))
            b.bind(on_release=lambda _, c=hc: self._set_from_hex(c))
            grid.add_widget(b)
        card.add_widget(grid)

        # H / S / V Sliders
        r, g, b_val, _ = get_color_from_hex(self._cur_hex)
        h, s, v = colorsys.rgb_to_hsv(r, g, b_val)

        self.h_lbl = Label(text=f"Matiz (Hue): {int(h * 360)}°", color=C_MUTED, font_size=sp(11), size_hint_y=None, height=dp(16), halign="left")
        self.h_lbl.bind(size=self.h_lbl.setter("text_size"))
        self.h_slider = Slider(min=0, max=360, value=h * 360, size_hint_y=None, height=dp(28))
        self.h_slider.bind(value=self._on_hsv_changed)

        self.s_lbl = Label(text=f"Saturación: {int(s * 100)}%", color=C_MUTED, font_size=sp(11), size_hint_y=None, height=dp(16), halign="left")
        self.s_lbl.bind(size=self.s_lbl.setter("text_size"))
        self.s_slider = Slider(min=0, max=100, value=s * 100, size_hint_y=None, height=dp(28))
        self.s_slider.bind(value=self._on_hsv_changed)

        self.v_lbl = Label(text=f"Brillo: {int(v * 100)}%", color=C_MUTED, font_size=sp(11), size_hint_y=None, height=dp(16), halign="left")
        self.v_lbl.bind(size=self.v_lbl.setter("text_size"))
        self.v_slider = Slider(min=0, max=100, value=v * 100, size_hint_y=None, height=dp(28))
        self.v_slider.bind(value=self._on_hsv_changed)

        for w in (self.h_lbl, self.h_slider, self.s_lbl, self.s_slider, self.v_lbl, self.v_slider):
            card.add_widget(w)

        # Actions
        btns = BoxLayout(spacing=dp(8), size_hint_y=None, height=dp(40))
        b_cancel = IconButton(text="Cancelar", bg_color=C_BTN_LIGHT, fg_color=C_TEXT, font_size=12, radius=8)
        b_cancel.bind(on_release=lambda *_: self.dismiss())
        b_ok = IconButton(text="Aplicar color", icon="check", bg_color=C_NES_RED, fg_color=C_ON_DARK, font_size=12, icon_size=14, radius=8)
        b_ok.bind(on_release=lambda *_: self._apply())
        btns.add_widget(b_cancel)
        btns.add_widget(b_ok)
        card.add_widget(btns)

        self.add_widget(card)

    def _set_from_hex(self, hex_code: str) -> None:
        self._updating = True
        try:
            self._cur_hex = hex_code.upper()
            r, g, b_val, _ = get_color_from_hex(self._cur_hex)
            h, s, v = colorsys.rgb_to_hsv(r, g, b_val)
            self.h_slider.value = h * 360
            self.s_slider.value = s * 100
            self.v_slider.value = v * 100
            self.h_lbl.text = f"Matiz (Hue): {int(h * 360)}°"
            self.s_lbl.text = f"Saturación: {int(s * 100)}%"
            self.v_lbl.text = f"Brillo: {int(v * 100)}%"
            self.hex_in.text = self._cur_hex
            self.swatch.set_bg_color(get_color_from_hex(self._cur_hex))
        finally:
            self._updating = False

    def _on_hsv_changed(self, *_) -> None:
        if self._updating:
            return
        self._updating = True
        try:
            h = self.h_slider.value / 360.0
            s = self.s_slider.value / 100.0
            v = self.v_slider.value / 100.0
            r, g, b_val = colorsys.hsv_to_rgb(h, s, v)
            self._cur_hex = "#{:02X}{:02X}{:02X}".format(int(round(r * 255)), int(round(g * 255)), int(round(b_val * 255)))
            self.h_lbl.text = f"Matiz (Hue): {int(self.h_slider.value)}°"
            self.s_lbl.text = f"Saturación: {int(self.s_slider.value)}%"
            self.v_lbl.text = f"Brillo: {int(self.v_slider.value)}%"
            self.hex_in.text = self._cur_hex
            self.swatch.set_bg_color((r, g, b_val, 1.0))
        finally:
            self._updating = False

    def _on_hex_typed(self, _, val: str) -> None:
        if self._updating:
            return
        txt = val.strip()
        if not txt.startswith("#"):
            txt = "#" + txt
        if len(txt) == 7:
            try:
                int(txt[1:], 16)
                self._set_from_hex(txt)
            except ValueError:
                pass

    def _apply(self) -> None:
        if self._on_apply:
            self._on_apply(self._cur_hex)
        self.dismiss()


class BottomTabItem(ButtonBehavior, BoxLayout):
    """Pestaña de barra inferior móvil con ícono, texto y línea indicadora NES."""

    def __init__(self, label: str, icon_name: str, **kwargs):
        super().__init__(orientation="vertical", padding=[dp(4), dp(6), dp(4), dp(6)], spacing=dp(3), **kwargs)
        self.indicator = StyledBox(bg_color=(0, 0, 0, 0), radius=2, size_hint=(0.45, None), height=dp(3), pos_hint={"center_x": 0.5})
        self.icon_img = Image(
            source=icon_path(icon_name),
            color=C_MUTED,
            size_hint=(None, None),
            size=(dp(21), dp(21)),
            pos_hint={"center_x": 0.5},
            allow_stretch=True,
            keep_ratio=True,
        )
        self.text_lbl = Label(
            text=label,
            color=C_MUTED,
            font_size=sp(10),
            bold=True,
            size_hint_y=None,
            height=dp(15),
        )
        self.add_widget(self.indicator)
        self.add_widget(self.icon_img)
        self.add_widget(self.text_lbl)

    def set_active(self, active: bool, alert: bool = False):
        if active:
            self.indicator.set_bg_color(C_NES_RED)
            self.icon_img.color = C_NES_RED
            self.text_lbl.color = C_TEXT
        else:
            self.indicator.set_bg_color(C_AMBER if alert else (0, 0, 0, 0))
            self.icon_img.color = C_AMBER if alert else C_MUTED
            self.text_lbl.color = C_AMBER if alert else C_MUTED


def make_section_card(title: str, icon_name: str | None = None) -> StyledBox:
    card = StyledBox(
        orientation="vertical",
        bg_color=C_BG_CARD,
        border_color=C_BORDER,
        radius=12,
        padding=[dp(14), dp(12), dp(14), dp(12)],
        spacing=dp(9),
        size_hint_y=None,
    )
    card.bind(minimum_height=card.setter("height"))

    hdr = BoxLayout(orientation="horizontal", size_hint_y=None, height=dp(20), spacing=dp(7))
    bar = StyledBox(bg_color=C_NES_RED, radius=2, size_hint=(None, None), size=(dp(3), dp(14)), pos_hint={"center_y": 0.5})
    hdr.add_widget(bar)
    if icon_name:
        hdr.add_widget(
            Image(
                source=icon_path(icon_name),
                color=C_MUTED,
                size_hint=(None, None),
                size=(dp(14), dp(14)),
                pos_hint={"center_y": 0.5},
            )
        )
    lbl = Label(
        text=title,
        color=C_MUTED,
        font_size=sp(11),
        bold=True,
        halign="left",
        valign="middle",
    )
    lbl.bind(size=lbl.setter("text_size"))
    hdr.add_widget(lbl)
    card.add_widget(hdr)
    return card


class SubliminalAndroidApp(App):
    title = "Subliminal Flash"

    def build(self):
        if not is_android():
            Window.size = (430, 820)
        Window.clearcolor = C_BG_MAIN

        self._data_dir = get_android_files_dir() or self.user_data_dir
        export_catalog_json(self._data_dir)
        self.cfg = load_config(self._data_dir)
        save_config(self.cfg, self._data_dir)

        self._seq_index = 0
        self._selected_catalog = get_category_names()[0]
        self._msg_subtab = 0  # 0 = Mis mensajes, 1 = Catálogo
        self._desktop_flash_ev = None
        self._desktop_hide_ev = None
        self._active_tab = 0

        self.root_float = FloatLayout()
        main_col = BoxLayout(orientation="vertical")
        self.root_float.add_widget(main_col)

        # 1. Top Console Header
        self._build_header(main_col)

        # 2. Main Tab Content Area
        self.tab_container = BoxLayout(orientation="vertical")
        main_col.add_widget(self.tab_container)

        self.tabs = [
            self._build_config_tab(),
            self._build_messages_tab(),
            self._build_sessions_tab(),
            self._build_permissions_tab(),
        ]

        # 3. Bottom Icon Navigation Dock (4 tabs)
        self._build_bottom_nav(main_col)
        self._select_tab(0)

        # 4. In-app flash preview overlay (desktop / fallback)
        self.flash_holder = StyledBox(
            bg_color=(0.09, 0.09, 0.11, 0.92),
            radius=18,
            padding=[dp(22), dp(12)],
            size_hint=(None, None),
            size=(dp(290), dp(66)),
            pos_hint={"center_x": 0.5, "center_y": 0.5},
        )
        self.flash_holder.opacity = 0
        self.flash_label = Label(
            text="",
            color=C_ON_DARK,
            font_size=sp(22),
            bold=True,
            halign="center",
            valign="middle",
        )
        self.flash_label.bind(size=self.flash_label.setter("text_size"))
        self.flash_holder.add_widget(self.flash_label)
        self.root_float.add_widget(self.flash_holder)

        self._refresh_all()
        if is_android():
            Clock.schedule_interval(lambda dt: self._refresh_permissions_ui(), 2.0)
        else:
            self._schedule_desktop_flash()

        Clock.schedule_interval(lambda dt: self._update_status_badge(), 8.0)
        return self.root_float

    # =========================================================================
    # HEADER & BOTTOM NAVIGATION DOCK
    # =========================================================================
    def _build_header(self, parent: BoxLayout) -> None:
        hdr_wrap = BoxLayout(orientation="vertical", size_hint_y=None, height=dp(80))
        bar = StyledBox(
            orientation="horizontal",
            bg_color=C_BG_HEADER,
            radius=0,
            padding=[dp(14), dp(12), dp(14), dp(10)],
            spacing=dp(8),
            size_hint_y=None,
            height=dp(77),
        )
        left = BoxLayout(orientation="vertical", spacing=dp(3))
        title_lbl = Label(
            text="Subliminal Flash",
            color=C_ON_DARK,
            font_size=sp(17),
            bold=True,
            halign="left",
            valign="bottom",
        )
        title_lbl.bind(size=title_lbl.setter("text_size"))

        status_row = BoxLayout(orientation="horizontal", spacing=dp(6), size_hint_y=None, height=dp(18))
        self.status_dot = StatusDot(color=C_GREEN, size_dp=8, pos_hint={"center_y": 0.5})
        self.status_lbl = Label(
            text="ACTIVO",
            color=C_GREEN,
            font_size=sp(10.5),
            bold=True,
            halign="left",
            valign="middle",
        )
        self.status_lbl.bind(size=self.status_lbl.setter("text_size"))
        status_row.add_widget(self.status_dot)
        status_row.add_widget(self.status_lbl)

        left.add_widget(title_lbl)
        left.add_widget(status_row)

        controls = BoxLayout(orientation="horizontal", spacing=dp(10), size_hint_x=None, width=dp(146))

        btn_test = IconButton(
            text="Probar",
            icon="flash",
            bg_color=C_BTN_DARK,
            fg_color=C_ON_DARK,
            border_color=get_color_from_hex("#48484D"),
            font_size=11,
            icon_size=12,
            radius=8,
            size_hint=(None, None),
            size=(dp(78), dp(30)),
            pos_hint={"center_y": 0.5},
            padding=(6, 4),
        )
        btn_test.bind(on_release=lambda *_: self.test_flash())

        self.power_switch = PillSwitch(active=bool(self.cfg.get("enabled", True)), pos_hint={"center_y": 0.5})
        self.power_switch.bind(on_release=lambda *_: self.toggle_enabled())

        controls.add_widget(btn_test)
        controls.add_widget(self.power_switch)

        bar.add_widget(left)
        bar.add_widget(controls)

        red_stripe = StyledBox(bg_color=C_NES_RED, radius=0, size_hint_y=None, height=dp(3))
        hdr_wrap.add_widget(bar)
        hdr_wrap.add_widget(red_stripe)
        parent.add_widget(hdr_wrap)

    def _build_bottom_nav(self, parent: BoxLayout) -> None:
        sep = StyledBox(bg_color=C_BORDER, radius=0, size_hint_y=None, height=dp(1))
        parent.add_widget(sep)

        dock = StyledBox(
            orientation="horizontal",
            bg_color=C_NAV_BG,
            radius=0,
            padding=[dp(6), dp(2), dp(6), dp(4)],
            size_hint_y=None,
            height=dp(62),
        )
        self.nav_items: list[BottomTabItem] = []
        tabs_meta = [
            ("Ajustes", "tab_config"),
            ("Mensajes", "tab_messages"),
            ("Sesiones", "tab_sessions"),
            ("Permisos", "tab_perms"),
        ]
        for idx, (lbl, ic) in enumerate(tabs_meta):
            item = BottomTabItem(lbl, ic)
            item.bind(on_release=lambda _, i=idx: self._select_tab(i))
            dock.add_widget(item)
            self.nav_items.append(item)
        parent.add_widget(dock)

    def _select_tab(self, index: int) -> None:
        self._active_tab = index
        self.tab_container.clear_widgets()
        self.tab_container.add_widget(self.tabs[index])
        if index == 3:
            self._refresh_permissions_ui()
        self._sync_nav_styles()

    def _sync_nav_styles(self) -> None:
        needs_a11y = is_android() and not is_accessibility_service_enabled()
        for i, item in enumerate(self.nav_items):
            item.set_active(i == self._active_tab, alert=(i == 3 and needs_a11y))

    # =========================================================================
    # TAB 1: AJUSTES (VISTA PREVIA, MS, APARIENCIA Y FUENTE DEL SO)
    # =========================================================================
    def _build_config_tab(self) -> ScrollView:
        sv = ScrollView(do_scroll_x=False)
        col = BoxLayout(
            orientation="vertical",
            padding=[dp(12), dp(10), dp(12), dp(16)],
            spacing=dp(10),
            size_hint_y=None,
        )
        col.bind(minimum_height=col.setter("height"))

        # Quick alert if Accessibility is not yet active on Android
        self.quick_perm_card = StyledBox(
            orientation="horizontal",
            bg_color=C_RED_SOFT,
            border_color=C_NES_RED,
            radius=10,
            padding=[dp(12), dp(8)],
            spacing=dp(8),
            size_hint_y=None,
            height=dp(0),
        )
        self.quick_perm_card.opacity = 0
        qlbl = Label(
            text="Activa Accesibilidad para seguir en 2do plano",
            color=C_DANGER,
            font_size=sp(11),
            bold=True,
            halign="left",
            valign="middle",
        )
        qlbl.bind(size=qlbl.setter("text_size"))
        qbtn = IconButton(
            text="Permisos",
            icon="tab_perms",
            bg_color=C_NES_RED,
            fg_color=C_ON_DARK,
            font_size=11,
            icon_size=13,
            radius=7,
            size_hint=(None, None),
            size=(dp(104), dp(34)),
            padding=(8, 4),
        )
        qbtn.bind(on_release=lambda *_: self._select_tab(3))
        self.quick_perm_card.add_widget(qlbl)
        self.quick_perm_card.add_widget(qbtn)
        col.add_widget(self.quick_perm_card)

        # Card 1: Vista previa en vivo
        prev_card = make_section_card("VISTA PREVIA EN VIVO", "overlay")
        self.preview_box = StyledBox(
            bg_color=C_PREVIEW_BG,
            border_color=C_BORDER,
            radius=10,
            padding=dp(12),
            size_hint_y=None,
            height=dp(88),
        )
        self.preview_pill = StyledBox(
            bg_color=(0.09, 0.09, 0.11, 0.92),
            radius=16,
            padding=[dp(16), dp(8)],
        )
        self.preview_lbl = Label(
            text="Estoy enfocado y en calma",
            color=C_ON_DARK,
            font_size=sp(18),
            bold=True,
            halign="center",
            valign="middle",
        )
        self.preview_lbl.bind(size=self.preview_lbl.setter("text_size"))
        self.preview_pill.add_widget(self.preview_lbl)
        self.preview_box.add_widget(self.preview_pill)
        prev_card.add_widget(self.preview_box)
        col.add_widget(prev_card)

        # Card 2: Temporización
        time_card = make_section_card("TEMPORIZACIÓN (DESDE 5 MS)", "flash")
        dur_row = BoxLayout(size_hint_y=None, height=dp(24))
        self.dur_val_lbl = Label(text="Duración: 35 ms", color=C_TEXT, font_size=sp(13), bold=True, halign="left", valign="middle")
        self.dur_val_lbl.bind(size=self.dur_val_lbl.setter("text_size"))
        self.dur_hint_lbl = Label(text="Subliminal", color=C_GREEN, font_size=sp(11), bold=True, halign="right", valign="middle")
        self.dur_hint_lbl.bind(size=self.dur_hint_lbl.setter("text_size"))
        dur_row.add_widget(self.dur_val_lbl)
        dur_row.add_widget(self.dur_hint_lbl)
        time_card.add_widget(dur_row)

        self.dur_slider = Slider(min=MIN_DURATION_MS, max=500, value=self.cfg["duration_ms"], step=1, size_hint_y=None, height=dp(32))
        self.dur_slider.bind(value=self._on_dur_slider)
        time_card.add_widget(self.dur_slider)

        presets_row = BoxLayout(spacing=dp(6), size_hint_y=None, height=dp(34))
        self._preset_btns = {}
        for ms in MS_PRESETS:
            b = IconButton(text=f"{ms} ms", bg_color=C_BTN_LIGHT, fg_color=C_TEXT, font_size=11, radius=7, padding=(4, 4))
            b.bind(on_release=lambda _, v=ms: self._set_duration_ms(v))
            presets_row.add_widget(b)
            self._preset_btns[ms] = b
        time_card.add_widget(presets_row)

        int_row = BoxLayout(spacing=dp(8), size_hint_y=None, height=dp(38))
        int_row.add_widget(Label(text="Intervalo (seg):", color=C_MUTED, font_size=sp(12), size_hint_x=None, width=dp(96)))
        self.min_s_input = TextInput(
            text=str(self.cfg["interval_min_s"]),
            multiline=False,
            input_filter="float",
            background_color=C_BG_INPUT,
            foreground_color=C_TEXT,
            font_size=sp(13),
        )
        self.min_s_input.bind(on_text_validate=lambda *_: self._save_intervals(), focus=lambda inst, val: None if val else self._save_intervals())
        self.max_s_input = TextInput(
            text=str(self.cfg["interval_max_s"]),
            multiline=False,
            input_filter="float",
            background_color=C_BG_INPUT,
            foreground_color=C_TEXT,
            font_size=sp(13),
        )
        self.max_s_input.bind(on_text_validate=lambda *_: self._save_intervals(), focus=lambda inst, val: None if val else self._save_intervals())
        int_row.add_widget(self.min_s_input)
        int_row.add_widget(Label(text="a", color=C_MUTED, font_size=sp(12), size_hint_x=None, width=dp(16)))
        int_row.add_widget(self.max_s_input)
        time_card.add_widget(int_row)
        col.add_widget(time_card)

        # Card 3: Apariencia y Fuente del SO
        app_card = make_section_card("TIPOGRAFÍA Y APARIENCIA", "tab_config")

        row_fp = BoxLayout(spacing=dp(8), size_hint_y=None, height=dp(40))
        self.font_spinner = Spinner(
            text=self.cfg["font_style"],
            values=RECOMMENDED_FONT_STYLES,
            background_normal="",
            background_color=C_BTN_LIGHT,
            color=C_TEXT,
            font_size=sp(12),
            bold=True,
        )
        self.font_spinner.bind(text=lambda _, v: self._update_cfg("font_style", v))

        self.pos_spinner = Spinner(
            text=REV_POSITION_MAP.get(self.cfg["position"], "Centro"),
            values=list(POSITION_MAP.keys()),
            background_normal="",
            background_color=C_BTN_LIGHT,
            color=C_TEXT,
            font_size=sp(12),
            bold=True,
            size_hint_x=0.58,
        )
        self.pos_spinner.bind(text=lambda _, v: self._update_cfg("position", POSITION_MAP.get(v, "center")))
        row_fp.add_widget(self.font_spinner)
        row_fp.add_widget(self.pos_spinner)
        app_card.add_widget(row_fp)

        self.size_lbl = Label(text=f"Tamaño: {self.cfg['font_size']} sp", color=C_MUTED, font_size=sp(11), size_hint_y=None, height=dp(18), halign="left")
        self.size_lbl.bind(size=self.size_lbl.setter("text_size"))
        app_card.add_widget(self.size_lbl)
        self.size_slider = Slider(min=14, max=48, value=self.cfg["font_size"], step=1, size_hint_y=None, height=dp(30))
        self.size_slider.bind(value=self._on_size_slider)
        app_card.add_widget(self.size_slider)

        self.op_lbl = Label(text=f"Opacidad: {int(self.cfg['opacity'] * 100)}%", color=C_MUTED, font_size=sp(11), size_hint_y=None, height=dp(18), halign="left")
        self.op_lbl.bind(size=self.op_lbl.setter("text_size"))
        app_card.add_widget(self.op_lbl)
        self.op_slider = Slider(min=10, max=100, value=int(self.cfg["opacity"] * 100), step=5, size_hint_y=None, height=dp(30))
        self.op_slider.bind(value=self._on_op_slider)
        app_card.add_widget(self.op_slider)

        color_row = BoxLayout(spacing=dp(7), size_hint_y=None, height=dp(34))
        self._color_btns = {}
        for hex_c, _ in PRESET_COLORS:
            b = IconButton(
                text="",
                bg_color=get_color_from_hex(hex_c),
                border_color=C_BORDER,
                radius=15,
                padding=(4, 4),
            )
            b.bind(on_release=lambda _, c=hex_c: self._update_cfg("text_color", c))
            color_row.add_widget(b)
            self._color_btns[hex_c] = b
        app_card.add_widget(color_row)

        picker_row = BoxLayout(spacing=dp(8), size_hint_y=None, height=dp(36))
        self.cur_color_dot = StyledBox(
            bg_color=get_color_from_hex(self.cfg.get("text_color", "#FFFFFF")),
            border_color=C_BORDER,
            radius=8,
            size_hint=(None, None),
            size=(dp(36), dp(36)),
        )
        self.btn_color_picker = IconButton(
            text=f"Más colores ({self.cfg.get('text_color', '#FFFFFF').upper()})",
            icon="palette",
            bg_color=C_BTN_LIGHT,
            fg_color=C_TEXT,
            font_size=12,
            icon_size=15,
            radius=8,
        )
        self.btn_color_picker.bind(on_release=lambda *_: self._open_color_picker())
        picker_row.add_widget(self.cur_color_dot)
        picker_row.add_widget(self.btn_color_picker)
        app_card.add_widget(picker_row)

        bg_row = BoxLayout(spacing=dp(8), size_hint_y=None, height=dp(38))
        self.btn_bg_trans = IconButton(text="Sin fondo", bg_color=C_BTN_LIGHT, fg_color=C_TEXT, font_size=12, radius=8)
        self.btn_bg_trans.bind(on_release=lambda *_: self._update_cfg("bg_style", "transparent"))
        self.btn_bg_pill = IconButton(text="Cápsula oscura", bg_color=C_BG_HEADER, fg_color=C_ON_DARK, font_size=12, radius=8)
        self.btn_bg_pill.bind(on_release=lambda *_: self._update_cfg("bg_style", "pill"))
        bg_row.add_widget(self.btn_bg_trans)
        bg_row.add_widget(self.btn_bg_pill)
        app_card.add_widget(bg_row)
        col.add_widget(app_card)

        sv.add_widget(col)
        return sv

    # =========================================================================
    # TAB 2: MENSAJES (SUB-PESTAÑAS: MIS MENSAJES | CATÁLOGO)
    # =========================================================================
    def _build_messages_tab(self) -> BoxLayout:
        root = BoxLayout(orientation="vertical")

        # Sub-nav segmented pill
        sub_wrap = BoxLayout(padding=[dp(12), dp(10), dp(12), dp(4)], size_hint_y=None, height=dp(54))
        track = StyledBox(bg_color=C_BG_TRACK, border_color=C_BORDER, radius=9, padding=dp(4), spacing=dp(4))
        self.btn_sub_mine = IconButton(text="Mis mensajes", icon="tab_messages", bg_color=C_BG_INPUT, fg_color=C_TEXT, font_size=12, icon_size=14, radius=7, padding=(6, 4))
        self.btn_sub_mine.bind(on_release=lambda *_: self._select_msg_subtab(0))
        self.btn_sub_cat = IconButton(text="Catálogo (8)", icon="sparkles", bg_color=C_BG_TRACK, fg_color=C_MUTED, font_size=12, icon_size=14, radius=7, padding=(6, 4))
        self.btn_sub_cat.bind(on_release=lambda *_: self._select_msg_subtab(1))
        track.add_widget(self.btn_sub_mine)
        track.add_widget(self.btn_sub_cat)
        sub_wrap.add_widget(track)
        root.add_widget(sub_wrap)

        self.msg_sub_holder = BoxLayout(orientation="vertical")
        root.add_widget(self.msg_sub_holder)

        # --- View A: Mis mensajes ---
        sv_mine = ScrollView(do_scroll_x=False)
        col_mine = BoxLayout(orientation="vertical", padding=[dp(12), dp(6), dp(12), dp(16)], spacing=dp(10), size_hint_y=None)
        col_mine.bind(minimum_height=col_mine.setter("height"))

        add_card = make_section_card("AGREGAR MENSAJE", "plus")
        add_row = BoxLayout(spacing=dp(8), size_hint_y=None, height=dp(40))
        self.new_msg_input = TextInput(
            hint_text="Escribe tu afirmación o mensaje...",
            multiline=False,
            background_color=C_BG_INPUT,
            foreground_color=C_TEXT,
            font_size=sp(13),
        )
        self.new_msg_input.bind(on_text_validate=lambda *_: self.add_message())
        add_btn = IconButton(
            text="Agregar",
            icon="plus",
            bg_color=C_NES_RED,
            fg_color=C_ON_DARK,
            font_size=12,
            icon_size=14,
            radius=8,
            size_hint_x=None,
            width=dp(106),
            padding=(8, 6),
        )
        add_btn.bind(on_release=lambda *_: self.add_message())
        add_row.add_widget(self.new_msg_input)
        add_row.add_widget(add_btn)
        add_card.add_widget(add_row)

        order_row = BoxLayout(spacing=dp(8), size_hint_y=None, height=dp(36))
        self.btn_ord_rand = IconButton(text="Orden aleatorio", bg_color=C_BG_HEADER, fg_color=C_ON_DARK, font_size=11, radius=8)
        self.btn_ord_rand.bind(on_release=lambda *_: self._update_cfg("order_mode", "random"))
        self.btn_ord_seq = IconButton(text="Orden secuencial", bg_color=C_BTN_LIGHT, fg_color=C_TEXT, font_size=11, radius=8)
        self.btn_ord_seq.bind(on_release=lambda *_: self._update_cfg("order_mode", "sequential"))
        order_row.add_widget(self.btn_ord_rand)
        order_row.add_widget(self.btn_ord_seq)
        add_card.add_widget(order_row)
        col_mine.add_widget(add_card)

        list_card = make_section_card("LISTA ACTIVA", "tab_messages")
        self.msg_list_col = BoxLayout(orientation="vertical", spacing=dp(6), size_hint_y=None)
        self.msg_list_col.bind(minimum_height=self.msg_list_col.setter("height"))
        list_card.add_widget(self.msg_list_col)
        col_mine.add_widget(list_card)
        sv_mine.add_widget(col_mine)

        # --- View B: Catálogo ---
        sv_cat = ScrollView(do_scroll_x=False)
        col_cat = BoxLayout(orientation="vertical", padding=[dp(12), dp(6), dp(12), dp(16)], spacing=dp(10), size_hint_y=None)
        col_cat.bind(minimum_height=col_cat.setter("height"))

        cat_card = make_section_card("CATEGORÍAS DISPONIBLES", "sparkles")
        cat_grid = GridLayout(cols=2, spacing=dp(7), size_hint_y=None)
        cat_grid.bind(minimum_height=cat_grid.setter("height"))
        self.cat_buttons = {}
        for name in get_category_names():
            b = IconButton(
                text=name,
                bg_color=C_BTN_LIGHT,
                fg_color=C_TEXT,
                font_size=11,
                radius=8,
                size_hint_y=None,
                height=dp(40),
                padding=(6, 4),
            )
            b.bind(on_release=lambda _, n=name: self._select_catalog(n))
            cat_grid.add_widget(b)
            self.cat_buttons[name] = b
        cat_card.add_widget(cat_grid)
        col_cat.add_widget(cat_card)

        prev_card = make_section_card("MENSAJES DE LA CATEGORÍA", "tab_messages")
        self.cat_preview_col = BoxLayout(orientation="vertical", spacing=dp(4), size_hint_y=None)
        self.cat_preview_col.bind(minimum_height=self.cat_preview_col.setter("height"))
        prev_card.add_widget(self.cat_preview_col)

        acts = BoxLayout(spacing=dp(6), size_hint_y=None, height=dp(40))
        b_add = IconButton(text="Agregar", icon="plus", bg_color=C_NES_RED, fg_color=C_ON_DARK, font_size=11, icon_size=13, radius=8, padding=(6, 4))
        b_add.bind(on_release=lambda *_: self._add_catalog_all())
        b_rep = IconButton(text="Reemplazar", bg_color=C_BTN_DARK, fg_color=C_ON_DARK, font_size=11, radius=8, padding=(6, 4))
        b_rep.bind(on_release=lambda *_: self._replace_with_catalog())
        b_ses = IconButton(text="Sesión", icon="tab_sessions", bg_color=C_BTN_LIGHT, fg_color=C_TEXT, font_size=11, icon_size=13, radius=8, padding=(6, 4))
        b_ses.bind(on_release=lambda *_: self._send_catalog_to_session())
        acts.add_widget(b_add)
        acts.add_widget(b_rep)
        acts.add_widget(b_ses)
        prev_card.add_widget(acts)
        col_cat.add_widget(prev_card)
        sv_cat.add_widget(col_cat)

        self._msg_views = [sv_mine, sv_cat]
        self._select_msg_subtab(0)
        return root

    def _select_msg_subtab(self, idx: int) -> None:
        self._msg_subtab = idx
        self.msg_sub_holder.clear_widgets()
        self.msg_sub_holder.add_widget(self._msg_views[idx])
        if idx == 0:
            self.btn_sub_mine.set_appearance(bg_color=C_BG_INPUT, fg_color=C_TEXT)
            self.btn_sub_cat.set_appearance(bg_color=C_BG_TRACK, fg_color=C_MUTED)
        else:
            self.btn_sub_cat.set_appearance(bg_color=C_BG_INPUT, fg_color=C_TEXT)
            self.btn_sub_mine.set_appearance(bg_color=C_BG_TRACK, fg_color=C_MUTED)

    # =========================================================================
    # TAB 3: SESIONES PROGRAMADAS
    # =========================================================================
    def _build_sessions_tab(self) -> ScrollView:
        sv = ScrollView(do_scroll_x=False)
        col = BoxLayout(orientation="vertical", padding=[dp(12), dp(10), dp(12), dp(16)], spacing=dp(10), size_hint_y=None)
        col.bind(minimum_height=col.setter("height"))

        list_card = make_section_card("SESIONES PROGRAMADAS", "tab_sessions")
        self.btn_sess_only = IconButton(
            text="Modo: Destellos siempre activos",
            icon="tab_sessions",
            bg_color=C_BTN_LIGHT,
            fg_color=C_TEXT,
            font_size=11,
            icon_size=14,
            radius=8,
            size_hint_y=None,
            height=dp(38),
        )
        self.btn_sess_only.bind(on_release=lambda *_: self._toggle_sessions_only())
        list_card.add_widget(self.btn_sess_only)

        self.sessions_col = BoxLayout(orientation="vertical", spacing=dp(6), size_hint_y=None)
        self.sessions_col.bind(minimum_height=self.sessions_col.setter("height"))
        list_card.add_widget(self.sessions_col)
        col.add_widget(list_card)

        form = make_section_card("CREAR NUEVA SESIÓN", "plus")
        self.sess_name_in = TextInput(
            text="Sesión de enfoque",
            hint_text="Nombre de la sesión",
            multiline=False,
            size_hint_y=None,
            height=dp(40),
            background_color=C_BG_INPUT,
            foreground_color=C_TEXT,
            font_size=sp(13),
        )
        form.add_widget(self.sess_name_in)

        self.sess_cat_spinner = Spinner(
            text=get_category_names()[0],
            values=get_category_names() + [CUSTOM_CATEGORY_KEY],
            background_normal="",
            background_color=C_BTN_LIGHT,
            color=C_TEXT,
            font_size=sp(12),
            bold=True,
            size_hint_y=None,
            height=dp(40),
        )
        form.add_widget(self.sess_cat_spinner)

        hours_row = BoxLayout(spacing=dp(6), size_hint_y=None, height=dp(40))
        self.sess_start_in = TextInput(text="09:00", hint_text="Inicio", multiline=False, background_color=C_BG_INPUT, foreground_color=C_TEXT)
        self.sess_end_in = TextInput(text="12:00", hint_text="Fin", multiline=False, background_color=C_BG_INPUT, foreground_color=C_TEXT)
        self.sess_ms_in = TextInput(text="", hint_text="ms (opc)", multiline=False, input_filter="int", background_color=C_BG_INPUT, foreground_color=C_TEXT)
        hours_row.add_widget(self.sess_start_in)
        hours_row.add_widget(self.sess_end_in)
        hours_row.add_widget(self.sess_ms_in)
        form.add_widget(hours_row)

        days_row = BoxLayout(spacing=dp(4), size_hint_y=None, height=dp(36))
        self._sess_days_state = [True] * 7
        self._day_btns = []
        for idx, d in enumerate(DAY_SHORT):
            b = IconButton(text=d, bg_color=C_BG_HEADER, fg_color=C_ON_DARK, font_size=11, radius=7, padding=(2, 2))
            b.bind(on_release=lambda _, i=idx: self._toggle_day_btn(i))
            days_row.add_widget(b)
            self._day_btns.append(b)
        form.add_widget(days_row)

        save_btn = IconButton(
            text="Guardar sesión",
            icon="check",
            bg_color=C_NES_RED,
            fg_color=C_ON_DARK,
            font_size=13,
            icon_size=15,
            radius=9,
            size_hint_y=None,
            height=dp(42),
        )
        save_btn.bind(on_release=lambda *_: self.add_session())
        form.add_widget(save_btn)
        col.add_widget(form)

        sv.add_widget(col)
        return sv

    # =========================================================================
    # TAB 4: PERMISOS (ESTILO SMARTISLAND)
    # =========================================================================
    def _build_permissions_tab(self) -> ScrollView:
        sv = ScrollView(do_scroll_x=False)
        col = BoxLayout(orientation="vertical", padding=[dp(12), dp(10), dp(12), dp(16)], spacing=dp(10), size_hint_y=None)
        col.bind(minimum_height=col.setter("height"))

        # Summary Card
        sum_card = make_section_card("ESTADO DE PERMISOS", "tab_perms")
        self.perm_summary_lbl = Label(
            text="Verificando permisos del sistema...",
            color=C_TEXT,
            font_size=sp(13),
            bold=True,
            size_hint_y=None,
            height=dp(22),
            halign="left",
            valign="middle",
        )
        self.perm_summary_lbl.bind(size=self.perm_summary_lbl.setter("text_size"))
        sum_card.add_widget(self.perm_summary_lbl)

        prog_track = StyledBox(bg_color=C_BG_TRACK, radius=5, size_hint_y=None, height=dp(10))
        self.perm_prog_fill = StyledBox(bg_color=C_NES_RED, radius=5, size_hint=(0.1, 1))
        self.perm_prog_spacer = BoxLayout(size_hint=(0.9, 1))
        prog_track.add_widget(self.perm_prog_fill)
        prog_track.add_widget(self.perm_prog_spacer)
        sum_card.add_widget(prog_track)
        col.add_widget(sum_card)

        # 3 Individual Permission Cards (SmartIsland layout, sin notificación en barra)
        self._perm_widgets = {}
        perm_specs = [
            (
                "a11y",
                "accessibility",
                "Servicio de Accesibilidad (Obligatorio)",
                "Permite mostrar los destellos sobre todas las apps y mantenerlos activos 24/7 aunque cierres la app de Recientes.",
                request_accessibility_permission,
            ),
            (
                "battery",
                "battery",
                "Batería sin restricciones",
                "Evita que el sistema Android cierre o pause el servicio en segundo plano para ahorrar batería.",
                request_ignore_battery_optimizations,
            ),
            (
                "overlay",
                "overlay",
                "Mostrar sobre otras apps (Opcional)",
                "Respaldo adicional para pruebas instantáneas de superposición en pantalla.",
                request_overlay_permission,
            ),
        ]

        for key, ic, title, desc, action in perm_specs:
            pcard = StyledBox(
                orientation="vertical",
                bg_color=C_BG_CARD,
                border_color=C_BORDER,
                radius=12,
                padding=[dp(14), dp(12)],
                spacing=dp(8),
                size_hint_y=None,
            )
            pcard.bind(minimum_height=pcard.setter("height"))

            top = BoxLayout(orientation="horizontal", spacing=dp(10), size_hint_y=None, height=dp(40))
            icon_badge = StyledBox(bg_color=C_BG_HEADER, radius=10, size_hint=(None, None), size=(dp(38), dp(38)), padding=dp(9))
            icon_img = Image(source=icon_path(ic), color=C_ON_DARK, allow_stretch=True, keep_ratio=True)
            icon_badge.add_widget(icon_img)

            title_box = BoxLayout(orientation="vertical")
            t_lbl = Label(text=title, color=C_TEXT, font_size=sp(12.5), bold=True, halign="left", valign="middle")
            t_lbl.bind(size=t_lbl.setter("text_size"))
            status_lbl = Label(text="PENDIENTE", color=C_NES_RED, font_size=sp(10), bold=True, halign="left", valign="middle")
            status_lbl.bind(size=status_lbl.setter("text_size"))
            title_box.add_widget(t_lbl)
            title_box.add_widget(status_lbl)

            top.add_widget(icon_badge)
            top.add_widget(title_box)
            pcard.add_widget(top)

            d_lbl = Label(text=desc, color=C_MUTED, font_size=sp(11), size_hint_y=None, height=dp(36), halign="left", valign="top")
            d_lbl.bind(size=d_lbl.setter("text_size"))
            pcard.add_widget(d_lbl)

            act_btn = IconButton(
                text="Activar permiso",
                icon="check",
                bg_color=C_NES_RED,
                fg_color=C_ON_DARK,
                font_size=12,
                icon_size=14,
                radius=8,
                size_hint_y=None,
                height=dp(38),
            )
            act_btn.bind(on_release=lambda _, fn=action: fn())
            pcard.add_widget(act_btn)

            self._perm_widgets[key] = (icon_badge, status_lbl, act_btn)
            col.add_widget(pcard)

        # Extra universal Android Autostart / Background tip card
        auto_card = make_section_card("SEGUNDO PLANO AVANZADO", "tab_config")
        a_lbl = Label(
            text="En algunos dispositivos Android, si notas que el sistema detiene la app al cerrarla, abre la información de la app y activa 'Inicio automático' o 'Permitir actividad en segundo plano'.",
            color=C_MUTED,
            font_size=sp(11),
            size_hint_y=None,
            height=dp(48),
            halign="left",
            valign="top",
        )
        a_lbl.bind(size=a_lbl.setter("text_size"))
        auto_card.add_widget(a_lbl)

        a_btn = IconButton(
            text="Abrir ajustes de la app",
            icon="tab_config",
            bg_color=C_BTN_DARK,
            fg_color=C_ON_DARK,
            font_size=12,
            icon_size=14,
            radius=8,
            size_hint_y=None,
            height=dp(38),
        )
        a_btn.bind(on_release=lambda *_: open_app_details_settings())
        auto_card.add_widget(a_btn)
        col.add_widget(auto_card)

        sv.add_widget(col)
        return sv

    # =========================================================================
    # STATE & HANDLERS
    # =========================================================================
    def _save(self) -> None:
        self.cfg = save_config(self.cfg, self._data_dir)
        self._update_status_badge()
        self._update_preview()
        if not is_android():
            self._schedule_desktop_flash()

    def _update_cfg(self, key: str, value) -> None:
        self.cfg[key] = value
        self._save()
        self._sync_toggle_buttons()

    def _set_duration_ms(self, ms: int) -> None:
        ms = max(MIN_DURATION_MS, min(MAX_DURATION_MS, int(ms)))
        self.dur_slider.value = min(500, ms)
        self.cfg["duration_ms"] = ms
        self._update_duration_labels(ms)
        self._save()
        self._sync_toggle_buttons()

    def _on_dur_slider(self, _, val: float) -> None:
        ms = max(MIN_DURATION_MS, int(round(val)))
        self.cfg["duration_ms"] = ms
        self._update_duration_labels(ms)
        self._save()
        self._sync_toggle_buttons()

    def _update_duration_labels(self, ms: int) -> None:
        self.dur_val_lbl.text = f"Duración: {ms} ms"
        if ms <= 20:
            self.dur_hint_lbl.text = "Subliminal puro"
            self.dur_hint_lbl.color = C_NES_RED
        elif ms <= 50:
            self.dur_hint_lbl.text = "Subliminal"
            self.dur_hint_lbl.color = C_GREEN
        elif ms <= 150:
            self.dur_hint_lbl.text = "Rápido"
            self.dur_hint_lbl.color = C_AMBER
        else:
            self.dur_hint_lbl.text = "Visible"
            self.dur_hint_lbl.color = C_MUTED

    def _save_intervals(self) -> None:
        try:
            self.cfg["interval_min_s"] = float(self.min_s_input.text)
        except ValueError:
            pass
        try:
            self.cfg["interval_max_s"] = float(self.max_s_input.text)
        except ValueError:
            pass
        self._save()
        self.min_s_input.text = str(self.cfg["interval_min_s"])
        self.max_s_input.text = str(self.cfg["interval_max_s"])

    def _on_size_slider(self, _, val: float) -> None:
        sz = int(round(val))
        self.size_lbl.text = f"Tamaño: {sz} sp"
        self.cfg["font_size"] = sz
        self._save()

    def _on_op_slider(self, _, val: float) -> None:
        pct = int(round(val))
        self.op_lbl.text = f"Opacidad: {pct}%"
        self.cfg["opacity"] = round(pct / 100.0, 2)
        self._save()

    def _sync_toggle_buttons(self) -> None:
        # Presets highlight
        cur_ms = int(self.cfg.get("duration_ms", 35))
        for ms, btn in self._preset_btns.items():
            if ms == cur_ms:
                btn.set_appearance(bg_color=C_BG_HEADER, fg_color=C_ON_DARK)
            else:
                btn.set_appearance(bg_color=C_BTN_LIGHT, fg_color=C_TEXT)

        # Color ring highlight + picker indicator
        cur_color = self.cfg.get("text_color", "#FFFFFF")
        for hex_c, btn in self._color_btns.items():
            btn.set_border_color(C_NES_RED if hex_c.lower() == cur_color.lower() else C_BORDER)
        self.cur_color_dot.set_bg_color(get_color_from_hex(cur_color))
        self.btn_color_picker.set_appearance(text=f"Más colores ({cur_color.upper()})")

        if self.cfg.get("bg_style") == "pill":
            self.btn_bg_pill.set_appearance(bg_color=C_BG_HEADER, fg_color=C_ON_DARK)
            self.btn_bg_trans.set_appearance(bg_color=C_BTN_LIGHT, fg_color=C_TEXT)
        else:
            self.btn_bg_trans.set_appearance(bg_color=C_BG_HEADER, fg_color=C_ON_DARK)
            self.btn_bg_pill.set_appearance(bg_color=C_BTN_LIGHT, fg_color=C_TEXT)

        if self.cfg.get("order_mode") == "random":
            self.btn_ord_rand.set_appearance(bg_color=C_BG_HEADER, fg_color=C_ON_DARK)
            self.btn_ord_seq.set_appearance(bg_color=C_BTN_LIGHT, fg_color=C_TEXT)
        else:
            self.btn_ord_seq.set_appearance(bg_color=C_BG_HEADER, fg_color=C_ON_DARK)
            self.btn_ord_rand.set_appearance(bg_color=C_BTN_LIGHT, fg_color=C_TEXT)

        if self.cfg.get("sessions_only"):
            self.btn_sess_only.set_appearance(bg_color=C_BG_HEADER, fg_color=C_ON_DARK, text="Modo: Solo durante sesiones programadas")
        else:
            self.btn_sess_only.set_appearance(bg_color=C_BTN_LIGHT, fg_color=C_TEXT, text="Modo: Destellos siempre activos")

    def _update_preview(self) -> None:
        msgs = self.cfg.get("messages", [])
        sample = msgs[0] if msgs else "Estoy enfocado y en calma"
        self.preview_lbl.text = sample
        self.preview_lbl.color = get_color_from_hex(self.cfg.get("text_color", "#FFFFFF"))
        self.preview_lbl.font_size = sp(min(26, max(13, int(self.cfg.get("font_size", 24) * 0.85))))
        self.preview_lbl.bold = self.cfg.get("font_style") != "Fuente del sistema (SO)"
        self.preview_pill.opacity = float(self.cfg.get("opacity", 0.85))
        if self.cfg.get("bg_style") == "pill":
            self.preview_pill.set_bg_color((0.09, 0.09, 0.11, 0.92))
        else:
            self.preview_pill.set_bg_color((0, 0, 0, 0))

    def _open_color_picker(self) -> None:
        modal = ColorPickerModal(
            initial_hex=self.cfg.get("text_color", "#FFFFFF"),
            on_apply=lambda hex_c: self._update_cfg("text_color", hex_c),
        )
        modal.open()

    def _update_status_badge(self) -> None:
        enabled = bool(self.cfg.get("enabled", True))
        self.power_switch.set_state(enabled, animate=True)
        a11y_ok = (not is_android()) or is_accessibility_service_enabled()
        if enabled and a11y_ok:
            self.status_lbl.text = "ACTIVO"
            self.status_lbl.color = C_GREEN
            self.status_dot.set_color(C_GREEN)
        else:
            self.status_lbl.text = "INACTIVO"
            self.status_lbl.color = C_MUTED_DARK
            self.status_dot.set_color(C_AMBER if enabled else C_MUTED_DARK)

    def _refresh_permissions_ui(self) -> None:
        states = {
            "a11y": is_accessibility_service_enabled(),
            "battery": is_ignoring_battery_optimizations(),
            "overlay": has_overlay_permission(),
        }
        total = len(states)
        granted = sum(1 for v in states.values() if v)
        ratio = granted / float(total)

        self.perm_summary_lbl.text = f"{granted} de {total} permisos activos" + ("  -  Listo" if states["a11y"] else "  -  Falta Accesibilidad")
        fill_w = max(0.05, ratio) if granted > 0 else 0.0
        self.perm_prog_fill.size_hint_x = fill_w
        self.perm_prog_spacer.size_hint_x = max(0.0, 1.0 - fill_w)
        self.perm_prog_fill.set_bg_color(C_GREEN if states["a11y"] else C_NES_RED)

        for key, ok in states.items():
            badge, slbl, btn = self._perm_widgets[key]
            if ok:
                badge.set_bg_color(C_GREEN)
                slbl.text = "ACTIVO"
                slbl.color = C_GREEN
                btn.set_appearance(bg_color=C_BTN_LIGHT, fg_color=C_TEXT, text="Configurado (abrir ajustes)")
            else:
                badge.set_bg_color(C_NES_RED if key == "a11y" else C_BG_HEADER)
                slbl.text = "PENDIENTE"
                slbl.color = C_NES_RED if key == "a11y" else C_AMBER
                btn.set_appearance(
                    bg_color=C_NES_RED if key == "a11y" else C_BTN_DARK,
                    fg_color=C_ON_DARK,
                    text="Activar ahora",
                )

        if is_android() and not states["a11y"]:
            self.quick_perm_card.height = dp(54)
            self.quick_perm_card.opacity = 1
        else:
            self.quick_perm_card.height = dp(0)
            self.quick_perm_card.opacity = 0

        self._update_status_badge()
        self._sync_nav_styles()

    def _refresh_all(self) -> None:
        self._update_duration_labels(self.cfg["duration_ms"])
        self._sync_toggle_buttons()
        self._refresh_messages_ui()
        self._select_catalog(self._selected_catalog)
        self._refresh_sessions_ui()
        self._update_preview()
        self._refresh_permissions_ui()

    # --- Messages ---
    def _refresh_messages_ui(self) -> None:
        self.msg_list_col.clear_widgets()
        for idx, msg in enumerate(self.cfg.get("messages", [])):
            row = StyledBox(
                bg_color=C_BG_INPUT,
                border_color=C_BORDER,
                radius=8,
                padding=[dp(10), dp(6)],
                spacing=dp(6),
                size_hint_y=None,
                height=dp(42),
            )
            lbl = Label(text=msg, color=C_TEXT, font_size=sp(12), halign="left", valign="middle")
            lbl.bind(size=lbl.setter("text_size"))
            del_btn = IconButton(
                icon="trash",
                bg_color=C_BTN_LIGHT,
                fg_color=C_DANGER,
                icon_size=14,
                radius=7,
                size_hint=(None, None),
                size=(dp(32), dp(30)),
                padding=(4, 4),
            )
            del_btn.bind(on_release=lambda _, i=idx: self.delete_message(i))
            row.add_widget(lbl)
            row.add_widget(del_btn)
            self.msg_list_col.add_widget(row)

    def add_message(self) -> None:
        text = self.new_msg_input.text.strip()
        if not text:
            return
        self.cfg.setdefault("messages", []).append(text)
        self.new_msg_input.text = ""
        self._save()
        self._refresh_messages_ui()

    def delete_message(self, idx: int) -> None:
        msgs = self.cfg.get("messages", [])
        if 0 <= idx < len(msgs):
            del msgs[idx]
            self._save()
            self._refresh_messages_ui()

    # --- Catalog ---
    def _select_catalog(self, name: str) -> None:
        self._selected_catalog = name
        for n, b in self.cat_buttons.items():
            if n == name:
                b.set_appearance(bg_color=C_BG_HEADER, fg_color=C_ON_DARK)
            else:
                b.set_appearance(bg_color=C_BTN_LIGHT, fg_color=C_TEXT)
        self.cat_preview_col.clear_widgets()
        for msg in get_category_messages(name):
            lbl = Label(
                text=f"• {msg}",
                color=C_TEXT,
                font_size=sp(12),
                size_hint_y=None,
                height=dp(24),
                halign="left",
                valign="middle",
            )
            lbl.bind(size=lbl.setter("text_size"))
            self.cat_preview_col.add_widget(lbl)

    def _add_catalog_all(self) -> None:
        existing = set(self.cfg.get("messages", []))
        for m in get_category_messages(self._selected_catalog):
            if m not in existing:
                self.cfg["messages"].append(m)
                existing.add(m)
        self._save()
        self._refresh_messages_ui()
        self._select_msg_subtab(0)

    def _replace_with_catalog(self) -> None:
        self.cfg["messages"] = get_category_messages(self._selected_catalog)
        self._save()
        self._refresh_messages_ui()
        self._select_msg_subtab(0)

    def _send_catalog_to_session(self) -> None:
        self.sess_cat_spinner.text = self._selected_catalog
        self.sess_name_in.text = f"Sesión: {self._selected_catalog.split()[0]}"
        self._select_tab(2)

    # --- Sessions ---
    def _toggle_day_btn(self, idx: int) -> None:
        self._sess_days_state[idx] = not self._sess_days_state[idx]
        if self._sess_days_state[idx]:
            self._day_btns[idx].set_appearance(bg_color=C_BG_HEADER, fg_color=C_ON_DARK)
        else:
            self._day_btns[idx].set_appearance(bg_color=C_BTN_LIGHT, fg_color=C_MUTED)

    def _toggle_sessions_only(self) -> None:
        self.cfg["sessions_only"] = not self.cfg.get("sessions_only", False)
        self._save()
        self._sync_toggle_buttons()

    def _refresh_sessions_ui(self) -> None:
        self.sessions_col.clear_widgets()
        if not self.cfg.get("sessions"):
            lbl = Label(text="Sin sesiones programadas aún.", color=C_MUTED, font_size=sp(12), size_hint_y=None, height=dp(26))
            self.sessions_col.add_widget(lbl)
            return
        for s in self.cfg["sessions"]:
            row = StyledBox(
                bg_color=C_BG_INPUT,
                border_color=C_BORDER,
                radius=8,
                padding=[dp(10), dp(6)],
                spacing=dp(6),
                size_hint_y=None,
                height=dp(56),
            )
            days_txt = "".join(DAY_SHORT[d] for d in s.get("days", []))
            ms_txt = f"{s['duration_ms']}ms" if s.get("duration_ms") else "global"
            info = Label(
                text=f"[b]{s['name']}[/b] ({s['start_time']}-{s['end_time']})\n{s['category']} • {days_txt} • {ms_txt}",
                markup=True,
                color=C_TEXT if s.get("enabled", True) else C_MUTED,
                font_size=sp(11),
                halign="left",
                valign="middle",
            )
            info.bind(size=info.setter("text_size"))
            tog = IconButton(
                text="ON" if s.get("enabled", True) else "OFF",
                bg_color=C_GREEN if s.get("enabled", True) else C_BTN_LIGHT,
                fg_color=C_ON_DARK if s.get("enabled", True) else C_MUTED,
                font_size=10,
                radius=7,
                size_hint=(None, None),
                size=(dp(46), dp(32)),
                padding=(4, 4),
            )
            tog.bind(on_release=lambda _, sid=s["id"]: self.toggle_session(sid))
            rm = IconButton(
                icon="trash",
                bg_color=C_BTN_LIGHT,
                fg_color=C_DANGER,
                icon_size=14,
                radius=7,
                size_hint=(None, None),
                size=(dp(34), dp(32)),
                padding=(4, 4),
            )
            rm.bind(on_release=lambda _, sid=s["id"]: self.delete_session(sid))
            row.add_widget(info)
            row.add_widget(tog)
            row.add_widget(rm)
            self.sessions_col.add_widget(row)

    def add_session(self) -> None:
        days = [i for i, active in enumerate(self._sess_days_state) if active]
        if not days:
            return
        dur_ms = None
        raw_ms = self.sess_ms_in.text.strip()
        if raw_ms.isdigit():
            dur_ms = max(MIN_DURATION_MS, min(MAX_DURATION_MS, int(raw_ms)))
        self.cfg.setdefault("sessions", []).append(
            {
                "id": uuid.uuid4().hex[:8],
                "name": self.sess_name_in.text.strip() or "Sesión",
                "category": self.sess_cat_spinner.text,
                "start_time": self.sess_start_in.text.strip() or "09:00",
                "end_time": self.sess_end_in.text.strip() or "12:00",
                "days": days,
                "duration_ms": dur_ms,
                "enabled": True,
            }
        )
        self._save()
        self._refresh_sessions_ui()

    def toggle_session(self, sid: str) -> None:
        for s in self.cfg.get("sessions", []):
            if s["id"] == sid:
                s["enabled"] = not s.get("enabled", True)
                break
        self._save()
        self._refresh_sessions_ui()

    def delete_session(self, sid: str) -> None:
        self.cfg["sessions"] = [s for s in self.cfg.get("sessions", []) if s["id"] != sid]
        self._save()
        self._refresh_sessions_ui()

    # =========================================================================
    # FLASHING & CONTROLS
    # =========================================================================
    def toggle_enabled(self) -> None:
        self.cfg["enabled"] = not self.cfg.get("enabled", True)
        self._save()

    def _get_effective_pool_and_cfg(self):
        sess = get_active_session(self.cfg)
        if sess:
            cat = sess.get("category", CUSTOM_CATEGORY_KEY)
            pool = self.cfg.get("messages", []) if cat == CUSTOM_CATEGORY_KEY else get_category_messages(cat)
            eff = dict(self.cfg)
            if sess.get("duration_ms") is not None:
                eff["duration_ms"] = sess["duration_ms"]
            return pool, eff
        if self.cfg.get("sessions_only"):
            return [], self.cfg
        return self.cfg.get("messages", []), self.cfg

    def _pick_msg(self, pool):
        if not pool:
            return None
        if self.cfg.get("order_mode") == "sequential":
            m = pool[self._seq_index % len(pool)]
            self._seq_index = (self._seq_index + 1) % len(pool)
            return m
        return random.choice(pool)

    def test_flash(self) -> None:
        pool, eff = self._get_effective_pool_and_cfg()
        msg = self._pick_msg(pool) or self._pick_msg(self.cfg.get("messages", [])) or "Mensaje de prueba"
        if is_android():
            if trigger_native_test_flash():
                return
            if has_overlay_permission():
                show_android_overlay(msg, eff)
                return
        self._show_inapp_flash(msg, eff)

    def _show_inapp_flash(self, text: str, cfg: dict) -> None:
        if self._desktop_hide_ev is not None:
            self._desktop_hide_ev.cancel()
        self.flash_label.text = text
        self.flash_label.color = get_color_from_hex(cfg.get("text_color", "#FFFFFF"))
        self.flash_label.font_size = sp(cfg.get("font_size", 24))
        self.flash_label.bold = cfg.get("font_style") != "Fuente del sistema (SO)"
        if cfg.get("bg_style") == "pill":
            self.flash_holder.set_bg_color((0.09, 0.09, 0.11, 0.92))
        else:
            self.flash_holder.set_bg_color((0, 0, 0, 0))

        pos = cfg.get("position", "center")
        if pos == "top":
            self.flash_holder.pos_hint = {"center_x": 0.5, "top": 0.86}
        elif pos == "bottom":
            self.flash_holder.pos_hint = {"center_x": 0.5, "y": 0.14}
        elif pos == "random":
            self.flash_holder.pos_hint = {"center_x": random.uniform(0.35, 0.65), "center_y": random.uniform(0.2, 0.8)}
        else:
            self.flash_holder.pos_hint = {"center_x": 0.5, "center_y": 0.5}

        self.flash_holder.opacity = float(cfg.get("opacity", 0.85))
        dur_s = max(0.005, int(cfg.get("duration_ms", 35)) / 1000.0)
        self._desktop_hide_ev = Clock.schedule_once(lambda *_: setattr(self.flash_holder, "opacity", 0), dur_s)

    def _schedule_desktop_flash(self) -> None:
        if self._desktop_flash_ev is not None:
            self._desktop_flash_ev.cancel()
            self._desktop_flash_ev = None
        if not self.cfg.get("enabled", True):
            return
        delay = random.uniform(float(self.cfg["interval_min_s"]), float(self.cfg["interval_max_s"]))
        self._desktop_flash_ev = Clock.schedule_once(self._run_desktop_flash, max(0.5, delay))

    def _run_desktop_flash(self, *_) -> None:
        pool, eff = self._get_effective_pool_and_cfg()
        msg = self._pick_msg(pool)
        if msg:
            self._show_inapp_flash(msg, eff)
        self._schedule_desktop_flash()


if __name__ == "__main__":
    SubliminalAndroidApp().run()
