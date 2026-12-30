# -*- coding: utf-8 -*-
"""الودجات المخصصة: AppBar, TabBar, ArabicSpinnerOption — نسخة فاتحة"""

from kivy.uix.boxlayout import BoxLayout
from kivy.uix.button import Button
from kivy.uix.spinner import SpinnerOption
from kivy.metrics import dp
from kivy.graphics import Color, Rectangle, RoundedRectangle, Line

from config import (
    COLOR_BG_SURFACE, COLOR_GOLD, COLOR_GOLD_DARK,
    COLOR_BORDER, COLOR_BORDER_SOFT, COLOR_TEXT,
    COLOR_TEXT_DIM, COLOR_TEXT_MUTED, COLOR_TAB_INACTIVE,
    COLOR_BG_ELEVATED, COLOR_PRIMARY, COLOR_PRIMARY_DARK,
)
from utils import FONT, ar, make_label, make_button, make_input


# ===================== أدوات رسم مساعدة =====================
def _draw_rounded_bg(widget, color, radius=dp(12), border=None, border_w=1.0):
    """يرسم خلفية مستديرة + إطار اختياري على widget."""
    with widget.canvas.before:
        Color(*color)
        widget._bg = RoundedRectangle(pos=widget.pos, size=widget.size,
                                      radius=[radius])
        if border:
            Color(*border)
            widget._bd = Line(
                rounded_rectangle=(*widget.pos, *widget.size, radius),
                width=border_w)

    def _upd(inst, _v):
        inst._bg.pos = inst.pos
        inst._bg.size = inst.size
        if border:
            inst._bd.rounded_rectangle = (*inst.pos, *inst.size, radius)

    widget.bind(pos=_upd, size=_upd)


def _add_soft_shadow(widget, color=(0, 0, 0, 0.08), offset=(0, -2), radius=dp(12)):
    """ظل ناعم أسفل الودجة."""
    with widget.canvas.before:
        Color(*color)
        widget._sh = RoundedRectangle(
            pos=(widget.x + offset[0], widget.y + offset[1]),
            size=widget.size, radius=[radius])

    def _upd(inst, _v):
        inst._sh.pos = (inst.x + offset[0], inst.y + offset[1])
        inst._sh.size = inst.size

    widget.bind(pos=_upd, size=_upd)


# ===================== AppBar =====================
class AppBar(BoxLayout):
    def __init__(self, title="نظام الرموز المنسقة",
                 subtitle="إدارة الرسوم الجمركية والرموز",
                 on_add_new=None, **kw):
        super().__init__(size_hint_y=None, height=dp(74),
                         orientation='horizontal',
                         padding=[dp(14), dp(10)], spacing=dp(10), **kw)

        # خلفية بيضاء + ظل ناعم + خط ذهبي سفلي واضح
        with self.canvas.before:
            Color(*COLOR_BG_SURFACE)
            self._bg = Rectangle(pos=self.pos, size=self.size)
            Color(0.85, 0.80, 0.68, 0.35)
            self._shadow = Rectangle(
                pos=(self.x, self.y - dp(3)),
                size=(self.width, dp(3)))
            Color(*COLOR_GOLD)
            self._bottom_line = Line(
                points=[self.x, self.y, self.right, self.y],
                width=1.0)
        self.bind(pos=self._upd, size=self._upd)

        # زر الإضافة — ذهبي أساسي مع إطار داكن واضح
        self.btn_add_new = make_button(
            "+ رمز منسق جديد",
            size_hint_x=None, width=dp(165),
            background_color=COLOR_PRIMARY,
            font_size=dp(13), bold=True, color=COLOR_BG_SURFACE)
        with self.btn_add_new.canvas.after:
            Color(*COLOR_PRIMARY_DARK)
            self.btn_add_new._bd = Line(
                rounded_rectangle=(
                    *self.btn_add_new.pos,
                    *self.btn_add_new.size,
                    dp(8)),
                width=1.0)
        self.btn_add_new.bind(
            pos=lambda inst, _v: setattr(
                inst._bd, "rounded_rectangle",
                (*inst.pos, *inst.size, dp(8))),
            size=lambda inst, _v: setattr(
                inst._bd, "rounded_rectangle",
                (*inst.pos, *inst.size, dp(8))))

        col = BoxLayout(orientation='vertical', spacing=dp(2),
                        size_hint_x=1, padding=[0, dp(2)])

        t = make_label(title, halign='right', valign='middle',
                       color=COLOR_TEXT, font_size=dp(17), bold=True)
        t.bind(size=lambda s, v: setattr(s, 'text_size', v))

        st = make_label(subtitle, halign='right', valign='middle',
                        color=COLOR_TEXT_DIM, font_size=dp(11))
        st.bind(size=lambda s, v: setattr(s, 'text_size', v))

        col.add_widget(t)
        col.add_widget(st)

        self.add_widget(self.btn_add_new)
        self.add_widget(col)

        if on_add_new is not None:
            self.btn_add_new.bind(on_press=on_add_new)

    def _upd(self, *a):
        self._bg.pos = self.pos
        self._bg.size = self.size
        self._shadow.pos = (self.x, self.y - dp(3))
        self._shadow.size = (self.width, dp(3))
        self._bottom_line.points = [self.x, self.y, self.right, self.y]


# ===================== ArabicSpinnerOption =====================
class ArabicSpinnerOption(SpinnerOption):
    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        if FONT:
            self.font_name = FONT
        self.halign = 'right'
        self.valign = 'middle'
        self.background_normal = ''
        self.background_down = ''
        self.background_color = COLOR_BG_ELEVATED
        self.color = COLOR_TEXT
        with self.canvas.after:
            Color(*COLOR_BORDER_SOFT)
            self._opt_bd = Line(
                points=[self.x, self.y, self.right, self.y],
                width=0.8)
        self.bind(size=self._on_size, pos=self._on_size)
        self._on_size()

    def _on_size(self, *a):
        self.text_size = (self.width - dp(12), self.height)
        self._opt_bd.points = [self.x, self.y, self.right, self.y]


# ===================== TabBar =====================
class TabBar(BoxLayout):
    def __init__(self, sm, on_exit=None, replace_search_with_exit=False, **kw):
        super().__init__(size_hint_y=None, height=dp(58),
                         spacing=dp(8), padding=[dp(10), dp(8)], **kw)
        self.sm = sm
        self.on_exit = on_exit
        self.replace_search_with_exit = replace_search_with_exit

        with self.canvas.before:
            Color(*COLOR_BG_ELEVATED)
            self._bg = Rectangle(pos=self.pos, size=self.size)
            Color(0.85, 0.80, 0.68, 0.35)
            self._shadow = Rectangle(
                pos=(self.x, self.top),
                size=(self.width, dp(3)))
            Color(*COLOR_BORDER_SOFT)
            self._top_line = Line(
                points=[self.x, self.top, self.right, self.top],
                width=1.0)
        self.bind(pos=self._upd, size=self._upd)

        if self.replace_search_with_exit:
            self.btn_search = self._make_tab("خروج", active=False, is_exit=True)
            self.btn_search.bind(on_press=self._handle_exit)
        else:
            self.btn_search = self._make_tab("البحث", active=True)
            self.btn_search.bind(on_press=lambda x: self.switch("search"))

        self.btn_edit = self._make_tab("الإدخال / التعديل", active=False)
        self.btn_edit.bind(on_press=lambda x: self.switch("edit"))

        self.add_widget(self.btn_search)
        self.add_widget(self.btn_edit)

    def _make_tab(self, text, active=False, is_exit=False):
        radius = dp(18)
        if is_exit:
            bg_color = (0.72, 0.22, 0.22, 1)
            bd_color = (0.45, 0.12, 0.12, 1)
            txt_color = (1, 1, 1, 1)
        else:
            bg_color = COLOR_GOLD if active else COLOR_BG_SURFACE
            bd_color = COLOR_PRIMARY_DARK if active else COLOR_BORDER
            txt_color = COLOR_BG_SURFACE if active else COLOR_TEXT

        btn = Button(
            text=ar(text),
            background_normal='', background_down='',
            background_color=(0, 0, 0, 0),
            color=txt_color,
            font_size=dp(14), bold=(active or is_exit),
        )
        if FONT:
            btn.font_name = FONT

        with btn.canvas.before:
            btn._bg_col = Color(*bg_color)
            btn._bg = RoundedRectangle(pos=btn.pos, size=btn.size,
                                       radius=[radius])
            btn._bd_col = Color(*bd_color)
            btn._bd = Line(
                rounded_rectangle=(*btn.pos, *btn.size, radius),
                width=1.1)

        def _upd(inst, _v):
            inst._bg.pos = inst.pos
            inst._bg.size = inst.size
            inst._bd.rounded_rectangle = (*inst.pos, *inst.size, inst._radius)

        btn.bind(pos=_upd, size=_upd)
        btn._radius = radius
        return btn

    def _style_tab(self, btn, active):
        if active:
            btn._bg_col.rgba = COLOR_GOLD
            btn._bd_col.rgba = COLOR_PRIMARY_DARK
            btn.color = COLOR_BG_SURFACE
            btn.bold = True
        else:
            btn._bg_col.rgba = COLOR_BG_SURFACE
            btn._bd_col.rgba = COLOR_BORDER
            btn.color = COLOR_TEXT
            btn.bold = False

    def _handle_exit(self, *_args):
        if callable(self.on_exit):
            self.on_exit()

    def switch(self, name):
        if self.sm:
            self.sm.current = name
        self.update_highlight(name)

    def update_highlight(self, name):
        if not self.replace_search_with_exit:
            self._style_tab(self.btn_search, active=(name == "search"))
        self._style_tab(self.btn_edit, active=(name == "edit"))

    def _upd(self, *a):
        self._bg.pos = self.pos
        self._bg.size = self.size
        self._shadow.pos = (self.x, self.top)
        self._shadow.size = (self.width, dp(3))
        self._top_line.points = [self.x, self.top, self.right, self.top]

# ═══════════════════════════════════════════════════════════
# 🎨 مكونات كلاسيكية (حدود مزدوجة + ألوان زاهية)
# ═══════════════════════════════════════════════════════════
from kivy.graphics import Color, Rectangle, Line, RoundedRectangle
from kivy.metrics import dp


def add_classic_border(widget, radius=dp(6),
                       color_outer=(0.72, 0.58, 0.28, 1),   # ذهبي
                       color_inner=(0.90, 0.82, 0.60, 1),   # ذهبي فاتح
                       bg_color=(1, 1, 1, 1)):
    """
    إطار كلاسيكي مزدوج — يشبه إطارات دفاتر المحاسبة
    خط خارجي سميك + خط داخلي رفيع
    """
    with widget.canvas.before:
        Color(*bg_color)
        widget._bg = RoundedRectangle(
            pos=widget.pos, size=widget.size, radius=[radius])
        Color(*color_outer)
        widget._outer = Line(
            rounded_rectangle=(*widget.pos, *widget.size, radius),
            width=1.6)
        Color(*color_inner)
        widget._inner = Line(
            rounded_rectangle=(
                widget.x + dp(2), widget.y + dp(2),
                widget.width - dp(4), widget.height - dp(4),
                radius - dp(1)
            ), width=0.8)

    def _upd(inst, _v):
        inst._bg.pos = inst.pos
        inst._bg.size = inst.size
        inst._outer.rounded_rectangle = (*inst.pos, *inst.size, radius)
        inst._inner.rounded_rectangle = (
            inst.x + dp(2), inst.y + dp(2),
            inst.width - dp(4), inst.height - dp(4),
            radius - dp(1)
        )
    widget.bind(pos=_upd, size=_upd)


def add_classic_shadow(widget, offset=dp(2), color=(0, 0, 0, 0.15)):
    """ظل خفيف تحت العنصر (نمط الأزرار المطبوعة)"""
    with widget.canvas.before:
        Color(*color)
        widget._shadow = RoundedRectangle(
            pos=(widget.x + offset, widget.y - offset),
            size=widget.size, radius=[dp(6)])

    def _upd(inst, _v):
        inst._shadow.pos = (inst.x + offset, inst.y - offset)
        inst._shadow.size = inst.size
    widget.bind(pos=_upd, size=_upd)


def make_classic_input(hint="", border_color=(0.72, 0.58, 0.28, 1), **kwargs):
    """
    حقل إدخال بإطار كلاسيكي مزدوج
    ✅ حدود ذهبية + خلفية بيضاء + خط عربي
    """
    kwargs.setdefault('background_color', (1, 1, 1, 0))  # شفاف ليظهر الإطار
    kwargs.setdefault('foreground_color', (0.1, 0.1, 0.1, 1))
    kwargs.setdefault('hint_text_color', (0.55, 0.55, 0.55, 1))
    kwargs.setdefault('font_size', dp(14))
    kwargs.setdefault('padding', [dp(10), dp(8), dp(10), dp(8)])
    kwargs.setdefault('multiline', False)
    kwargs.setdefault('cursor_color', (0.20, 0.50, 0.80, 1))

    ti = make_input(hint, **kwargs)

    # ✅ إطار كلاسيكي مزدوج
    add_classic_border(
        ti,
        radius=dp(5),
        color_outer=border_color,
        color_inner=(border_color[0] + 0.15, border_color[1] + 0.15, border_color[2] + 0.15, 1),
        bg_color=(1, 1, 1, 1),
    )

    return ti


def make_classic_button(text, variant="primary", **kwargs):
    """
    زر كلاسيكي بإطار مزدوج وظل خفيف
    variants: primary (أخضر زاهي)، info (أزرق)، warning (برتقالي)،
              danger (أحمر)، gold (ذهبي)، purple (بنفسجي)
    """
    variants = {
        "primary":  {"bg": (0.20, 0.65, 0.35, 1), "border": (0.10, 0.40, 0.18, 1)},
        "info":     {"bg": (0.20, 0.55, 0.85, 1), "border": (0.10, 0.30, 0.55, 1)},
        "warning":  {"bg": (0.95, 0.62, 0.20, 1), "border": (0.60, 0.38, 0.10, 1)},
        "danger":   {"bg": (0.88, 0.30, 0.30, 1), "border": (0.55, 0.15, 0.15, 1)},
        "gold":     {"bg": (0.85, 0.68, 0.30, 1), "border": (0.55, 0.40, 0.15, 1)},
        "purple":   {"bg": (0.55, 0.35, 0.75, 1), "border": (0.32, 0.18, 0.48, 1)},
        "teal":     {"bg": (0.15, 0.65, 0.65, 1), "border": (0.08, 0.40, 0.40, 1)},
    }
    v = variants.get(variant, variants["primary"])

    kwargs.setdefault('background_normal', '')
    kwargs.setdefault('background_down', '')
    kwargs.setdefault('background_color', v["bg"])
    kwargs.setdefault('color', (1, 1, 1, 1))
    kwargs.setdefault('font_size', dp(13))
    kwargs.setdefault('bold', True)

    btn = make_button(text, **kwargs)

    # ✅ ظل خفيف
    add_classic_shadow(btn, offset=dp(2), color=(0, 0, 0, 0.18))

    # ✅ إطار مزدوج
    with btn.canvas.after:
        Color(*v["border"])
        btn._bd_outer = Line(
            rounded_rectangle=(*btn.pos, *btn.size, dp(5)), width=1.4)
        # خط داخلي فاتح
        Color(v["bg"][0] * 1.3, v["bg"][1] * 1.3, v["bg"][2] * 1.3, 1)
        btn._bd_inner = Line(
            rounded_rectangle=(
                btn.x + dp(2), btn.y + dp(2),
                btn.width - dp(4), btn.height - dp(4),
                dp(4)
            ), width=0.7)

    def _upd_btn(inst, _v):
        inst._bd_outer.rounded_rectangle = (*inst.pos, *inst.size, dp(5))
        inst._bd_inner.rounded_rectangle = (
            inst.x + dp(2), inst.y + dp(2),
            inst.width - dp(4), inst.height - dp(4),
            dp(4)
        )
    btn.bind(pos=_upd_btn, size=_upd_btn)

    return btn


def add_classic_panel(widget, radius=dp(8),
                      color_outer=(0.85, 0.68, 0.30, 1),    # ذهبي
                      color_inner=(0.95, 0.85, 0.55, 1),    # ذهبي فاتح
                      bg_color=(0.98, 0.97, 0.94, 1)):      # عاجي فاتح
    """
    لوحة كلاسيكية بإطار مزدوج — للبطاقات
    """
    with widget.canvas.before:
        Color(*bg_color)
        widget._bg = RoundedRectangle(
            pos=widget.pos, size=widget.size, radius=[radius])
        Color(*color_outer)
        widget._outer = Line(
            rounded_rectangle=(*widget.pos, *widget.size, radius),
            width=2.0)
        Color(*color_inner)
        widget._inner = Line(
            rounded_rectangle=(
                widget.x + dp(3), widget.y + dp(3),
                widget.width - dp(6), widget.height - dp(6),
                radius - dp(2)
            ), width=0.9)

    def _upd(inst, _v):
        inst._bg.pos = inst.pos
        inst._bg.size = inst.size
        inst._outer.rounded_rectangle = (*inst.pos, *inst.size, radius)
        inst._inner.rounded_rectangle = (
            inst.x + dp(3), inst.y + dp(3),
            inst.width - dp(6), inst.height - dp(6),
            radius - dp(2)
        )
    widget.bind(pos=_upd, size=_upd)


def add_title_strip(widget, text="", bg_color=(0.72, 0.58, 0.28, 1)):
    """
    شريط عنوان كلاسيكي (مثل بطاقات العناوين في الكتب)
    """
    with widget.canvas.before:
        Color(*bg_color)
        widget._bg = Rectangle(pos=widget.pos, size=widget.size)
        # خط سفلي ذهبي داكن
        Color(0.5, 0.4, 0.15, 1)
        widget._line = Line(points=[], width=1.5)

    def _upd(inst, _v):
        inst._bg.pos = inst.pos
        inst._bg.size = inst.size
        inst._line.points = [inst.x, inst.y, inst.right, inst.y]
    widget.bind(pos=_upd, size=_upd)        