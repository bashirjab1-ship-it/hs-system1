# -*- coding: utf-8 -*-
"""دوال مساعدة للتعريب وبناء الواجهة"""

import os
import re
import arabic_reshaper
from bidi.algorithm import get_display

from kivy.core.text import LabelBase
from kivy.uix.label import Label
from kivy.uix.textinput import TextInput
from kivy.uix.button import Button
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.widget import Widget
from kivy.uix.popup import Popup
from kivy.metrics import dp
from kivy.graphics import Color, Rectangle, Line, RoundedRectangle

from config import (
    ARABIC_FONT_REGULAR, ARABIC_FONT_BOLD,
    COLOR_TEXT, COLOR_BG_PANEL, COLOR_BORDER, COLOR_BORDER_SOFT,
    COLOR_BG_SURFACE, COLOR_GOLD, COLOR_BG_POPUP, COLOR_TEXT_DIM,
    COLOR_BG_ELEVATED,
)

# ===================== تحميل الخط =====================
FONT = None
if os.path.exists(ARABIC_FONT_REGULAR):
    LabelBase.register(
        name='ArabicFont',
        fn_regular=ARABIC_FONT_REGULAR,
        fn_bold=ARABIC_FONT_BOLD if os.path.exists(ARABIC_FONT_BOLD) else ARABIC_FONT_REGULAR
    )
    FONT = "ArabicFont"
    print(f"✅ تم تحميل الخط: {ARABIC_FONT_REGULAR}")
else:
    print("⚠️ لم يتم العثور على الخط العربي")


def ar(text):
    """تعريب النص العربي"""
    if text is None:
        return ""
    text = str(text)
    try:
        return get_display(arabic_reshaper.reshape(text))
    except Exception:
        return text


# ===================== دوال بناء الواجهة =====================
def make_label(text, **kwargs):
    kwargs.setdefault('color', COLOR_TEXT)
    lbl = Label(text=ar(text), **kwargs)
    if FONT:
        lbl.font_name = FONT
    return lbl


def make_input(hint="", **kwargs):
    kwargs.setdefault('background_color', (1, 1, 1, 1))
    kwargs.setdefault('foreground_color', (0, 0, 0, 1))
    kwargs.setdefault('hint_text_color', (0.5, 0.5, 0.5, 1))
    kwargs.setdefault('font_size', dp(14))
    kwargs.setdefault('cursor_color', (0.2, 0.5, 0.9, 1))
    kwargs.setdefault('padding', [dp(8), dp(8), dp(8), dp(8)])
    ti = TextInput(hint_text=ar(hint), **kwargs)
    if FONT:
        ti.font_name = FONT
    return ti


def make_button(text, **kwargs):
    kwargs.setdefault('color', (1, 1, 1, 1))
    kwargs.setdefault('font_size', dp(14))
    kwargs.setdefault('background_normal', '')
    kwargs.setdefault('background_down', '')
    btn = Button(text=ar(text), **kwargs)
    if FONT:
        btn.font_name = FONT
    return btn


# ===================== الخلفيات والإطارات =====================
def add_dark_bg(widget, color=COLOR_BG_PANEL):
    with widget.canvas.before:
        Color(*color)
        bg = Rectangle(pos=widget.pos, size=widget.size)
    def upd(inst, val):
        bg.pos = inst.pos
        bg.size = inst.size
    widget.bind(pos=upd, size=upd)


def add_bordered_bg(widget, bg_color=COLOR_BG_PANEL, border_color=COLOR_BORDER):
    with widget.canvas.before:
        Color(*bg_color)
        bg = Rectangle(pos=widget.pos, size=widget.size)
        Color(*border_color)
        ln = Line(rectangle=(widget.x, widget.y, widget.width, widget.height), width=1.2)
    def upd(inst, val):
        bg.pos = inst.pos
        bg.size = inst.size
        ln.rectangle = (inst.x, inst.y, inst.width, inst.height)
    widget.bind(pos=upd, size=upd)


def add_classic_frame(widget, bg_color=COLOR_BG_SURFACE,
                      outer_color=COLOR_BORDER,
                      inner_color=COLOR_BORDER_SOFT):
    with widget.canvas.before:
        Color(*bg_color)
        bg = Rectangle(pos=widget.pos, size=widget.size)
        Color(*outer_color)
        outer = Line(rectangle=(widget.x, widget.y,
                                widget.width, widget.height), width=1.4)
        Color(*inner_color)
        inner = Line(rectangle=(widget.x + dp(3), widget.y + dp(3),
                                widget.width - dp(6), widget.height - dp(6)),
                     width=0.8)
    def upd(inst, val):
        bg.pos = inst.pos
        bg.size = inst.size
        outer.rectangle = (inst.x, inst.y, inst.width, inst.height)
        inner.rectangle = (inst.x + dp(3), inst.y + dp(3),
                           inst.width - dp(6), inst.height - dp(6))
    widget.bind(pos=upd, size=upd)


def add_hairline(widget, color=COLOR_BORDER_SOFT, thickness=1, position="top"):
    with widget.canvas.after:
        Color(*color)
        line = Rectangle(pos=widget.pos, size=(widget.width, dp(thickness)))
    def upd(inst, val):
        y = inst.top - dp(thickness) if position == "top" else inst.y
        line.pos = (inst.x, y)
        line.size = (inst.width, dp(thickness))
    widget.bind(pos=upd, size=upd)


def add_rounded_bg(widget, bg_color=COLOR_BG_PANEL,
                   border_color=None, radius=dp(8), border_width=1.2):
    """خلفية مدوّرة الحواف مع حدود اختيارية"""
    with widget.canvas.before:
        Color(*bg_color)
        rect = RoundedRectangle(pos=widget.pos, size=widget.size,
                                radius=[radius])
    def upd(inst, val):
        rect.pos = inst.pos
        rect.size = inst.size
    widget.bind(pos=upd, size=upd)

    if border_color:
        with widget.canvas.after:
            Color(*border_color)
            border = Line(rounded_rectangle=(
                widget.x, widget.y, widget.width, widget.height, radius
            ), width=border_width)
        def upd_border(inst, val):
            border.rounded_rectangle = (
                inst.x, inst.y, inst.width, inst.height, radius
            )
        widget.bind(pos=upd_border, size=upd_border)


# ===================== عناصر جاهزة =====================
def make_section_title(text):
    box = BoxLayout(size_hint_y=None, height=dp(36), padding=[dp(6), dp(2)])
    add_dark_bg(box, (0.16, 0.19, 0.27, 1))
    lbl = make_label(text, halign='center', valign='middle',
                     color=COLOR_GOLD, font_size=dp(15), bold=True)
    lbl.bind(size=lambda s, v: setattr(s, 'text_size', v))
    box.add_widget(lbl)
    return box


def show_popup_msg(title, msg, size=(0.85, 0.28)):
    content = BoxLayout(orientation='vertical', padding=dp(18), spacing=dp(12))
    add_dark_bg(content, COLOR_BG_POPUP)
    lbl = make_label(msg, color=COLOR_TEXT, font_size=dp(15),
                     halign='center', valign='middle')
    lbl.bind(size=lambda s, v: setattr(s, 'text_size', v))
    content.add_widget(lbl)
    popup = Popup(title=ar(title),
                  title_font=FONT if FONT else "Roboto",
                  title_color=COLOR_GOLD, title_size=dp(16),
                  content=content, size_hint=size,
                  background_color=COLOR_BG_POPUP,
                  background='', separator_color=COLOR_GOLD)
    popup.open()
    return popup


def _row_get(row, key, default=None):
    """قراءة آمنة من sqlite3.Row أو dict"""
    try:
        if hasattr(row, 'keys') and key in row.keys():
            return row[key]
        if isinstance(row, dict):
            return row.get(key, default)
    except Exception:
        pass
    return default


# ===================== تطبيع عربي للبحث =====================

# خريطة الأرقام العربية إلى لاتينية
_ARABIC_DIGITS = str.maketrans("٠١٢٣٤٥٦٧٨٩", "0123456789")

# خريطة الحروف للتطبيع
_AR_NORMALIZE_MAP = str.maketrans({
    'أ': 'ا', 'إ': 'ا', 'آ': 'ا', 'ٱ': 'ا',
    'ى': 'ي', 'ئ': 'ي',
    'ة': 'ه',
    'ؤ': 'و',
    'ک': 'ك',
    'ی': 'ي',
})

# الأنماط المطلوب حذفها
_DIACRITICS_RE = re.compile(r'[\u064B-\u065F\u0670\u06D6-\u06ED]')
_BRACKETS_RE   = re.compile(r'[\(\)\[\]\{\}<>«»"\u201C\u201D\u2018\u2019]')
_PUNCT_RE      = re.compile(r'[،؛:.,!?؟ـ\-_/\\|*+#@$%^&~`+=]')
_SPACES_RE     = re.compile(r'\s+')


def normalize_arabic(text):
    """
    تطبيع النص العربي للبحث:
    - توحيد الأرقام العربية
    - توحيد الهمزات (أ/إ/آ → ا)
    - توحيد الياء (ى → ي)
    - توحيد التاء المربوطة (ة → ه)
    - إزالة التشكيل والأقواس والرموز
    - توحيد المسافات
    """
    if not text:
        return ""

    text = str(text)
    text = text.translate(_ARABIC_DIGITS)
    text = text.translate(_AR_NORMALIZE_MAP)
    text = _DIACRITICS_RE.sub('', text)
    text = _BRACKETS_RE.sub(' ', text)
    text = _PUNCT_RE.sub(' ', text)
    text = _SPACES_RE.sub(' ', text).strip()

    return text