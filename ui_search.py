# -*- coding: utf-8 -*-
"""شاشة البحث وعرض النتائج — جدول Excel"""

import os
import re
from pathlib import Path

from kivy.app import App
from kivy.clock import Clock
from kivy.core.text import LabelBase
from kivy.core.window import Window
from kivy.graphics import Color, Line, Rectangle, RoundedRectangle
from kivy.metrics import dp, sp
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.gridlayout import GridLayout
from kivy.uix.popup import Popup
from kivy.uix.screenmanager import Screen
from kivy.uix.scrollview import ScrollView
from kivy.utils import platform

from archive import delete_item
from config import (
    APP_STATE,
    COLOR_BG_ELEVATED,
    COLOR_BG_SURFACE,
    COLOR_BORDER,
    COLOR_BORDER_SOFT,
    COLOR_DANGER,
    COLOR_GOLD,
    COLOR_GOLD_DARK,
    COLOR_GOLD_SOFT,
    COLOR_INFO,
    COLOR_PRIMARY,
    COLOR_SUCCESS,
    COLOR_TEXT,
    COLOR_TEXT_DIM,
    COLOR_TEXT_MUTED,
    COLOR_WARNING,
    GRAIN_FEE_COL,
)
from csv_io import export_to_csv, import_from_csv
from database import (
    advanced_search,
    get_all_circulars,
    get_all_items,
    get_all_versions,
    get_catalog,
    get_missing_codes,
    search_by_circular,
)
from ui_table import ResultsTableContainer
from utils import (
    FONT,
    _row_get,
    add_bordered_bg,
    add_dark_bg,
    ar,
    make_button,
    make_input,
    make_label,
    make_section_title,
    show_popup_msg,
)
from widgets import add_classic_panel, make_classic_button, make_classic_input


# ═══════════════════════════════════════════════════════════
# تسجيل خطوط مجلد fonts (متوافق مع سطح المكتب و APK)
# ═══════════════════════════════════════════════════════════
FONTS_DIR = Path(__file__).resolve().parent / "fonts"

FONT_FILES = {
    "AmiriRegular": FONTS_DIR / "Amiri-Regular.ttf",
    "AmiriBold": FONTS_DIR / "Amiri-Bold.ttf",
    "CairoRegular": FONTS_DIR / "Cairo-Regular.ttf",
    "NotoSans": FONTS_DIR / "NotoSans-Regular.ttf",
}

_REGISTERED_FONTS = None


def register_project_fonts():
    global _REGISTERED_FONTS
    if _REGISTERED_FONTS is not None:
        return _REGISTERED_FONTS
    loaded = {}
    for name, path in FONT_FILES.items():
        if path.exists():
            try:
                LabelBase.register(name=name, fn_regular=str(path))
                loaded[name] = str(path)
            except Exception:
                pass
    _REGISTERED_FONTS = loaded
    return loaded


def pick_font(*candidates, fallback=None):
    loaded = register_project_fonts()
    for name in candidates:
        if name in loaded:
            return name
    return fallback or (FONT if FONT else "Roboto")


def sp_safe(val):
    return min(sp(val), dp(val * 1.15))


# ═══════════════════════════════════════════════════════════
# دوال مساعدة للرسم
# ═══════════════════════════════════════════════════════════
def _add_control_border(widget, radius=dp(8), border_color=None):
    bd_col = border_color if border_color is not None else COLOR_BORDER
    with widget.canvas.after:
        Color(*bd_col)
        widget._cbd = Line(rounded_rectangle=(*widget.pos, *widget.size, radius), width=1.0)

    def _upd(inst, _v):
        inst._cbd.rounded_rectangle = (*inst.pos, *inst.size, radius)

    widget.bind(pos=_upd, size=_upd)


# ═══════════════════════════════════════════════════════════
# الشاشة
# ═══════════════════════════════════════════════════════════
class SearchScreen(Screen):
    PALETTE = {
        "bg": (0.95, 0.93, 0.89, 1),
        "card_bg": (0.99, 0.98, 0.95, 1),
        "gold_border": (0.68, 0.53, 0.25, 1),
        "gold_soft": (0.86, 0.78, 0.58, 0.55),
        "navy": (0.14, 0.24, 0.36, 1),
        "ink": (0.24, 0.19, 0.12, 1),
        "accent_blue": (0.22, 0.45, 0.65, 1),
    }

    def __init__(self, **kw):
        super().__init__(**kw)
        self.sm = None
        self._circular_map = {}
        self._last_selected_text = None
        self._last_used_input = None
        self._first_enter = True
        self._width_ev = None

        title_font = self._title_font()
        ui_font = self._ui_font()

        top_pad = dp(8)
        bot_pad = dp(6)
        if hasattr(Window, "safe_area"):
            try:
                _l, t, _r, b = Window.safe_area
                top_pad = max(top_pad, t * 0.35 + dp(4))
                bot_pad = max(bot_pad, b * 0.35 + dp(4))
            except Exception:
                pass

        root = BoxLayout(
            orientation="vertical",
            padding=[dp(8), top_pad, dp(8), bot_pad],
            spacing=dp(6),
        )
        self._bind_rect_bg(root, self.PALETTE["bg"], radius=0)

        # بطاقة البحث
        control_card = BoxLayout(
            orientation="vertical",
            size_hint_y=None,
            height=dp(132),
            padding=0,
            spacing=0,
        )
        add_classic_panel(
            control_card,
            color_outer=self.PALETTE["gold_border"],
            color_inner=self.PALETTE["gold_soft"],
            bg_color=self.PALETTE["card_bg"],
        )

        labels_row = BoxLayout(
            size_hint_y=None,
            height=dp(20),
            padding=[dp(10), dp(4), dp(10), 0],
            spacing=dp(8),
        )
        lbl_name = self._make_right_label(
            "وصف البند", self.PALETTE["ink"], sp_safe(12), bold=True, font_name=title_font
        )
        lbl_name.size_hint_x = 0.62
        lbl_code = self._make_right_label(
            "الرمز", self.PALETTE["ink"], sp_safe(12), bold=True, font_name=title_font
        )
        lbl_code.size_hint_x = 0.38
        labels_row.add_widget(lbl_name)
        labels_row.add_widget(lbl_code)
        control_card.add_widget(labels_row)

        fields_row = BoxLayout(
            size_hint_y=None,
            height=dp(42),
            padding=[dp(10), dp(2), dp(10), dp(2)],
            spacing=dp(8),
        )
        self.name_input = make_classic_input(
            hint="وصف البند...",
            border_color=self.PALETTE["gold_border"],
            font_size=sp_safe(15),
            size_hint_x=0.62,
            height=dp(42),
        )
        self.name_input.bind(on_text_validate=self.do_search)
        self.name_input.bind(
            focus=lambda inst, val: setattr(self, "_last_used_input", "name") if val else None
        )

        self.code_input = make_classic_input(
            hint="الرمز...",
            border_color=self.PALETTE["accent_blue"],
            font_size=sp_safe(15),
            size_hint_x=0.38,
            height=dp(42),
        )
        self.code_input.bind(on_text_validate=self.do_search)
        self.code_input.bind(
            focus=lambda inst, val: setattr(self, "_last_used_input", "code") if val else None
        )
        for inp in (self.name_input, self.code_input):
            self._apply_font(inp, ui_font)

        fields_row.add_widget(self.name_input)
        fields_row.add_widget(self.code_input)
        control_card.add_widget(fields_row)

        separator = BoxLayout(size_hint_y=None, height=dp(6), padding=[dp(10), 0, dp(10), 0])
        with separator.canvas.before:
            Color(*self.PALETTE["gold_soft"])
            separator._line = Line(points=[], width=1.1)

        def _upd_sep(inst, _v):
            y = inst.center_y
            inst._line.points = [inst.x, y, inst.right, y]

        separator.bind(pos=_upd_sep, size=_upd_sep)
        control_card.add_widget(separator)

        btns_row = BoxLayout(
            size_hint_y=None,
            height=dp(44),
            padding=[dp(10), dp(2), dp(10), dp(6)],
            spacing=dp(8),
        )
        btn_search = make_classic_button(
            "🔍  ابحث", variant="primary", font_size=sp_safe(13), size_hint_x=0.62, height=dp(36)
        )
        btn_search.bind(on_press=self.do_search)

        btn_clear = make_classic_button(
            "🧹  تفريغ", variant="warning", font_size=sp_safe(13), size_hint_x=0.38, height=dp(36)
        )
        btn_clear.bind(on_press=self._clear_search_fields)

        btns_row.add_widget(btn_search)
        btns_row.add_widget(btn_clear)
        control_card.add_widget(btns_row)

        # بطاقة الإجراءات
        actions_card = BoxLayout(
            orientation="vertical",
            size_hint_y=None,
            height=dp(100),
            padding=[dp(10), dp(6), dp(10), dp(6)],
            spacing=dp(5),
        )
        add_classic_panel(
            actions_card,
            color_outer=self.PALETTE["accent_blue"],
            color_inner=self.PALETTE["gold_soft"],
            bg_color=(0.98, 0.99, 1.0, 1),
        )

        actions_row = BoxLayout(size_hint_y=None, height=dp(40), spacing=dp(5))
        self.circular_spinner = make_classic_button(
            "📄  التعاميم ▼", variant="purple", font_size=sp_safe(11), size_hint_x=0.25, height=dp(40)
        )
        self.circular_spinner.bind(on_press=self._open_circular_popup)

        btn_select = make_classic_button(
            "☑  تحديد الكل", variant="teal", font_size=sp_safe(11), size_hint_x=0.25, height=dp(40)
        )
        btn_select.bind(on_press=self.select_all)

        btn_all = make_classic_button(
            "📋  الكل", variant="gold", font_size=sp_safe(11), size_hint_x=0.25, height=dp(40)
        )
        btn_all.bind(on_press=self.show_all)

        btn_deselect = make_classic_button(
            "✖  إلغاء", variant="danger", font_size=sp_safe(11), size_hint_x=0.25, height=dp(40)
        )
        btn_deselect.bind(on_press=self.deselect_all)

        for b in (self.circular_spinner, btn_select, btn_all, btn_deselect):
            b.shorten = True
            b.shorten_from = "right"
            actions_row.add_widget(b)
        actions_card.add_widget(actions_row)

        actions_row2 = BoxLayout(size_hint_y=None, height=dp(38), spacing=dp(5))
        btn_export = make_classic_button(
            "📤  تصدير CSV", variant="gold", font_size=sp_safe(12), size_hint_x=0.5, height=dp(38)
        )
        btn_export.bind(on_press=self.do_export_csv)

        btn_import = make_classic_button(
            "📥  استيراد CSV", variant="info", font_size=sp_safe(12), size_hint_x=0.5, height=dp(38)
        )
        btn_import.bind(on_press=self.do_import_csv)

        actions_row2.add_widget(btn_export)
        actions_row2.add_widget(btn_import)
        actions_card.add_widget(actions_row2)

        for btn in (
            btn_search,
            btn_clear,
            self.circular_spinner,
            btn_select,
            btn_all,
            btn_deselect,
            btn_export,
            btn_import,
        ):
            self._apply_font(btn, ui_font)

        # شريط الحالة
        status_bar = BoxLayout(size_hint_y=None, height=dp(26), padding=[dp(12), dp(2)])
        self._bind_rect_bg(status_bar, self.PALETTE["navy"], radius=dp(6))
        self.count_lbl = self._make_right_label(
            "النتائج: 0   |   المحدد: 0",
            (0.98, 0.96, 0.91, 1),
            sp_safe(12),
            bold=True,
            font_name=title_font,
        )
        status_bar.add_widget(self.count_lbl)

        # إطار النتائج
        results_frame = BoxLayout(orientation="vertical", size_hint_y=1, padding=dp(2))
        add_classic_panel(
            results_frame,
            color_outer=self.PALETTE["gold_border"],
            color_inner=self.PALETTE["gold_soft"],
            bg_color=(1, 1, 1, 1),
        )
        self.results_table = ResultsTableContainer(
            on_row_click=self.open_details,
            on_check_toggle=self._on_table_row_toggle,
            size_hint_y=1,
        )
        self.results_table.table.bind(width=self._on_table_width_change)
        results_frame.add_widget(self.results_table)
        self.results = self.results_table.table

        root.add_widget(control_card)
        root.add_widget(actions_card)
        root.add_widget(status_bar)
        root.add_widget(results_frame)
        self.add_widget(root)

        Clock.schedule_once(lambda _dt: self._show_welcome(), 0)

    # ---------- أدوات الخطوط والرسم ----------
    def _title_font(self):
        return pick_font("AmiriBold", "AmiriRegular", "CairoRegular")

    def _ui_font(self):
        return pick_font("CairoRegular", "AmiriRegular")

    def _apply_font(self, widget, font_name):
        if widget is None or not font_name:
            return
        try:
            widget.font_name = font_name
        except Exception:
            pass

    def _bind_rect_bg(self, widget, rgba, radius=0):
        with widget.canvas.before:
            Color(*rgba)
            if radius:
                widget._bg = RoundedRectangle(pos=widget.pos, size=widget.size, radius=[radius] * 4)
            else:
                widget._bg = Rectangle(pos=widget.pos, size=widget.size)

        def _upd(inst, _v):
            inst._bg.pos = inst.pos
            inst._bg.size = inst.size

        widget.bind(pos=_upd, size=_upd)

    def _make_right_label(self, text, color, font_size, bold=False, font_name=None):
        lbl = make_label(text, halign="right", valign="middle", color=color, font_size=font_size, bold=bold)
        if font_name:
            self._apply_font(lbl, font_name)
        lbl.bind(size=lambda s, v: setattr(s, "text_size", v))
        return lbl

    def exit_app(self, *a):
        content = BoxLayout(orientation="vertical", spacing=dp(12), padding=dp(16))
        add_dark_bg(content, COLOR_BG_SURFACE)
        lbl = make_label(
            "هل تريد الخروج من البرنامج؟",
            size_hint_y=None,
            height=dp(68),
            halign="center",
            valign="middle",
            color=self.PALETTE["ink"],
            font_size=sp_safe(15),
            bold=True,
        )
        self._apply_font(lbl, self._title_font())
        lbl.bind(size=lambda s, v: setattr(s, "text_size", v))
        content.add_widget(lbl)

        btns = BoxLayout(size_hint_y=None, height=dp(46), spacing=dp(10))
        btn_yes = make_button("خروج", background_color=COLOR_DANGER, color=(1, 1, 1, 1), bold=True)
        btn_no = make_button("إلغاء", background_color=self.PALETTE["navy"], color=(1, 1, 1, 1), bold=True)
        for b in (btn_yes, btn_no):
            self._apply_font(b, self._ui_font())
        btns.add_widget(btn_yes)
        btns.add_widget(btn_no)
        content.add_widget(btns)

        popup = Popup(
            title=ar("تأكيد الخروج"),
            title_font=self._title_font(),
            title_color=COLOR_GOLD_DARK,
            title_size=sp_safe(15),
            content=content,
            size_hint=(0.86, 0.34),
            background_color=COLOR_BG_SURFACE,
            separator_color=COLOR_GOLD,
        )

        def _do_exit(*_args):
            popup.dismiss()
            app = App.get_running_app()
            if app:
                app.stop()

        btn_yes.bind(on_press=_do_exit)
        btn_no.bind(on_press=popup.dismiss)
        popup.open()

    # ---------- بقية الدوال ----------
    def _show_welcome(self):
        self.results_table.table.data = []
        self.results_table.table._all_rows = []

    def _on_table_width_change(self, instance, width):
        if width > 100 and hasattr(instance, "refresh_from_data"):
            if self._width_ev:
                self._width_ev.cancel()
            self._width_ev = Clock.schedule_once(lambda dt: instance.refresh_from_data(), 0.3)

    def _row_to_dict(self, row, idx):
        hs_code = _row_get(row, "hs_code", "") or ""
        item_name = _row_get(row, "item_name", "") or ""
        version = _row_get(row, "version", 0) or 0
        _val = _row_get(row, "is_modified", 0)
        try:
            is_modified = int(_val) if _val is not None else 0
        except (ValueError, TypeError):
            is_modified = 0
        if not is_modified or version == 0:
            version_tag = "—"
        elif version == 1:
            version_tag = "v1"
        else:
            version_tag = f"v{version}"
        circular = _row_get(row, "circular_no", "") or "—"
        no_name = not item_name.strip()
        selected = hs_code in APP_STATE.selected_rows
        return {
            "row": row,
            "hs_code": hs_code,
            "item_name": item_name,
            "version_text": version_tag,
            "circular_text": circular,
            "is_modified": bool(is_modified),
            "no_name": no_name,
            "selected": selected,
            "on_row_click": self.open_details,
            "on_check_toggle": self._on_table_row_toggle,
        }

    def _render_rows(self, rows):
        data = [self._row_to_dict(r, i) for i, r in enumerate(rows)]
        self.results_table.table._all_rows = list(rows)
        self.results_table.table.data = data

    def on_pre_enter(self):
        count = len(self.results_table.table.data)
        self.update_count(count)
        self.refresh_circular_list()
        if self._first_enter:
            self._first_enter = False

    def goto_edit_tab(self, *a):
        if self.sm:
            self.sm.current = "edit"

    def goto_add_new(self, *a):
        APP_STATE.selected_rows.clear()
        if self.sm:
            self.sm.current = "edit"

    def restore_search_focus(self):
        pass

    def _open_circular_popup(self, *a):
        ui_font = self._ui_font()
        title_font = self._title_font()

        content = BoxLayout(orientation="vertical", spacing=dp(8), padding=dp(10))
        add_dark_bg(content, COLOR_BG_SURFACE)
        search_input = make_input(hint="ابحث في التعاميم...", multiline=False, size_hint_y=None, height=dp(40))
        self._apply_font(search_input, ui_font)
        _add_control_border(search_input, radius=dp(7), border_color=COLOR_GOLD)
        content.add_widget(search_input)

        btn_null = make_button(
            "— بدون تعميم —", size_hint_y=None, height=dp(40),
            background_color=COLOR_BG_ELEVATED, color=COLOR_TEXT_DIM, font_size=sp_safe(13)
        )
        self._apply_font(btn_null, ui_font)
        _add_control_border(btn_null, radius=dp(7), border_color=COLOR_BORDER)
        content.add_widget(btn_null)

        scroll = ScrollView(bar_width=dp(4))
        items_box = GridLayout(cols=1, spacing=dp(4), size_hint_y=None, padding=dp(4))
        items_box.bind(minimum_height=items_box.setter("height"))
        items_original = sorted(
            self._circular_map.values(),
            key=lambda x: (int(re.search(r"\d+", x).group()) if re.search(r"\d+", x) else 999999, x),
        )

        def refresh_items(filter_text=""):
            items_box.clear_widgets()
            filter_lower = filter_text.lower().strip()
            matched = 0
            for original in items_original:
                if filter_lower and filter_lower not in original.lower():
                    continue
                matched += 1
                btn = make_button(
                    original, size_hint_y=None, height=dp(40),
                    background_color=COLOR_BG_ELEVATED, color=COLOR_TEXT, font_size=sp_safe(13)
                )
                self._apply_font(btn, ui_font)
                _add_control_border(btn, radius=dp(7), border_color=COLOR_BORDER)

                def do_select(instance, text=original):
                    popup.dismiss()
                    self.circular_spinner.text = ar(text)
                    self._on_circular_chosen(text)

                btn.bind(on_press=do_select)
                items_box.add_widget(btn)
            if matched == 0:
                no_res = make_label(
                    "لا توجد تعاميم مطابقة", size_hint_y=None, height=dp(50),
                    color=COLOR_TEXT_MUTED, font_size=sp_safe(14), halign="center", valign="middle"
                )
                self._apply_font(no_res, title_font)
                no_res.bind(size=lambda s, v: setattr(s, "text_size", v))
                items_box.add_widget(no_res)

        refresh_items()
        search_input.bind(text=lambda *a: refresh_items(search_input.text))
        scroll.add_widget(items_box)
        content.add_widget(scroll)

        btn_close = make_button(
            "إغلاق", size_hint_y=None, height=dp(42),
            background_color=COLOR_BG_ELEVATED, color=COLOR_TEXT_DIM, font_size=sp_safe(13)
        )
        self._apply_font(btn_close, ui_font)
        _add_control_border(btn_close, radius=dp(7), border_color=COLOR_BORDER)
        content.add_widget(btn_close)

        popup = Popup(
            title=ar("اختر رقم التعميم"), title_font=title_font, title_color=COLOR_GOLD_DARK,
            title_size=sp_safe(15), content=content, size_hint=(0.92, 0.85),
            background_color=COLOR_BG_SURFACE, separator_color=COLOR_GOLD
        )
        btn_null.bind(on_press=lambda x: (popup.dismiss(), self._reset_search_state()))
        btn_close.bind(on_press=popup.dismiss)
        popup.open()

    def _on_circular_chosen(self, text):
        if not text or not text.strip():
            return
        original_value = text.strip()
        if original_value not in self._circular_map.values():
            matched = next((v for v in self._circular_map.values() if v.strip() == original_value), None)
            if matched:
                original_value = matched
            else:
                return
        self.results_table.table.data = []
        APP_STATE.selected_rows.clear()
        rows = search_by_circular(original_value)
        self.update_count(len(rows))
        if rows:
            self._render_rows(rows)

    def _reset_search_state(self):
        self.code_input.text = ""
        self.name_input.text = ""
        self.results_table.table.data = []
        APP_STATE.selected_rows.clear()
        self.update_count(0)
        self.circular_spinner.text = ar("التعاميم ▼")
        self._last_selected_text = None
        try:
            self.code_input.focus = True
        except Exception:
            pass
        self._show_welcome()

    def _clear_search_fields(self, *a):
        self.code_input.text = ""
        self.name_input.text = ""
        self.results_table.table.data = []
        APP_STATE.selected_rows.clear()
        self.update_count(0)
        try:
            self.name_input.focus = True
        except Exception:
            pass
        self._show_welcome()

    def do_search(self, *a):
        self.results_table.table.data = []
        APP_STATE.selected_rows.clear()
        code_q = self.code_input.text.strip()
        name_q = self.name_input.text.strip()
        if not code_q and not name_q:
            show_popup_msg("تنبيه", "أدخل جزءاً من الرمز أو كلمة من الوصف")
            return
        rows = advanced_search(code_query=code_q, name_query=name_q)
        self.update_count(len(rows))
        if rows:
            self._render_rows(rows)

    def show_all(self, *a):
        self.results_table.table.data = []
        APP_STATE.selected_rows.clear()
        rows = get_all_items(10000)
        self.update_count(len(rows))
        if rows:
            self._render_rows(rows)

    def show_missing(self, *a):
        self.results_table.table.data = []
        APP_STATE.selected_rows.clear()
        codes = get_missing_codes()
        self.update_count(len(codes))

    def _edit_missing(self, hs_code):
        APP_STATE.selected_rows.clear()
        row = {"hs_code": hs_code, "version": 1, "item_name": "", "fee_category": ""}
        APP_STATE.selected_rows[hs_code] = row
        if self.sm:
            self.sm.current = "edit"

    def update_count(self, total):
        self.count_lbl.text = ar(f"النتائج: {total}   |   المحدد: {len(APP_STATE.selected_rows)}")

    def _on_table_row_toggle(self, row_widget, is_selected):
        hs_code = row_widget.hs_code
        if is_selected:
            APP_STATE.selected_rows[hs_code] = row_widget.row_data
        else:
            APP_STATE.selected_rows.pop(hs_code, None)
        for d in self.results_table.table.data:
            if d["hs_code"] == hs_code:
                d["selected"] = is_selected
                break
        self.update_count(len(self.results_table.table.data))

    def select_all(self, *a):
        APP_STATE.selected_rows.clear()
        for d in self.results_table.table.data:
            d["selected"] = True
            APP_STATE.selected_rows[d["hs_code"]] = d["row"]
        self.results_table.table.refresh_from_data()
        self.update_count(len(self.results_table.table.data))

    def deselect_all(self, *a):
        APP_STATE.selected_rows.clear()
        for d in self.results_table.table.data:
            d["selected"] = False
        self.results_table.table.refresh_from_data()
        self.update_count(len(self.results_table.table.data))

    def refresh_circular_list(self):
        def extract_number(circ):
            if not circ:
                return 999999
            match = re.search(r"\d+", str(circ).strip())
            return int(match.group()) if match else 999999

        try:
            raw = get_all_circulars()
        except Exception:
            raw = []
        self._circular_map = {}
        seen = set()
        items = []
        for original in raw:
            if not original:
                continue
            s = str(original).strip()
            if s.lower() in ("", "null", "none", "0") or s in seen:
                continue
            seen.add(s)
            items.append(s)
        items.sort(key=lambda x: (extract_number(x), x))
        for original in items:
            self._circular_map[ar(original)] = original
        self.circular_spinner.text = ar("التعاميم ▼")

    def _default_storage_path(self):
        if platform == "android":
            try:
                from android.storage import primary_external_storage_path
                return os.path.join(primary_external_storage_path(), "Download")
            except Exception:
                return "/storage/emulated/0/Download"
        return os.path.expanduser("~")

    def do_export_csv(self, *a):
        folder = self._default_storage_path()
        os.makedirs(folder, exist_ok=True)
        path = os.path.join(folder, "hs_export.csv")
        ok, res = export_to_csv(path)
        show_popup_msg("نجاح" if ok else "خطأ", f"✅ تم تصدير {res} سجل إلى:\n{path}" if ok else f"❌ فشل التصدير:\n{res}")

    def do_import_csv(self, *a):
        folder = self._default_storage_path()
        path = os.path.join(folder, "hs_export.csv")
        if not os.path.exists(path):
            show_popup_msg("تنبيه", f"⚠️ لم يُعثر على الملف:\n{path}\nضع ملف CSV هناك أولاً.")
            return
        self._confirm_replace_import(path)

    def _confirm_replace_import(self, file_path):
        ui_font = self._ui_font()
        title_font = self._title_font()

        content = BoxLayout(orientation="vertical", spacing=dp(12), padding=dp(18))
        add_dark_bg(content, COLOR_BG_SURFACE)
        lbl = make_label(
            "⚠️ استبدال كامل\nسيتم حذف كل البيانات الحالية ثم استيراد الملف المحدد.\n\nهل أنت متأكد؟",
            size_hint_y=None, height=dp(140), halign="center", valign="middle",
            color=COLOR_DANGER, font_size=sp_safe(14)
        )
        self._apply_font(lbl, ui_font)
        lbl.bind(size=lambda s, v: setattr(s, "text_size", v))
        content.add_widget(lbl)

        btns = BoxLayout(size_hint_y=None, height=dp(52), spacing=dp(10))
        yes = make_button("نعم، استورد", background_color=COLOR_DANGER, color=COLOR_BG_SURFACE, bold=True)
        no = make_button("إلغاء", background_color=COLOR_BG_ELEVATED, color=COLOR_TEXT_DIM, bold=True)
        for b in (yes, no):
            self._apply_font(b, ui_font)
        btns.add_widget(yes)
        btns.add_widget(no)
        content.add_widget(btns)

        popup = Popup(
            title=ar("تأكيد الاستبدال"), title_font=title_font, title_color=COLOR_GOLD_DARK,
            content=content, size_hint=(0.85, 0.45), background_color=COLOR_BG_SURFACE, separator_color=COLOR_GOLD
        )

        def _do_import(*a):
            popup.dismiss()
            ok, res = import_from_csv(file_path, replace=True)
            if ok:
                show_popup_msg("نجاح", f"✅ تم استيراد {res} سجل")
                APP_STATE.selected_rows.clear()
                self.show_all()
            else:
                show_popup_msg("خطأ", f"❌ فشل الاستيراد:\n{res}")

        yes.bind(on_press=_do_import)
        no.bind(on_press=popup.dismiss)
        popup.open()

    def open_details(self, row):
        ui_font = self._ui_font()
        title_font = self._title_font()

        hs_code = row["hs_code"]
        cat = get_catalog(hs_code)
        item_name = cat["item_name"] if cat and cat["item_name"] else "—"
        fee_category = cat["fee_category"] if cat and cat["fee_category"] else "—"

        content = BoxLayout(orientation="vertical", spacing=dp(8), padding=dp(12))
        add_dark_bg(content, COLOR_BG_SURFACE)
        sec = make_section_title(f"📄  تفاصيل السجل  —  {hs_code}")
        self._apply_font(sec, title_font)
        content.add_widget(sec)

        scroll = ScrollView(bar_width=dp(4))
        grid = GridLayout(cols=1, spacing=dp(8), size_hint_y=None, padding=dp(4))
        grid.bind(minimum_height=grid.setter("height"))

        grain_val = _row_get(row, GRAIN_FEE_COL) or _row_get(row, "grain_fee")
        labels_map = [
            ("📦 الصنف", item_name), ("💰 فئة الرسم", fee_category), ("📝 الفئة المعدلة", row["modified_category"]),
            ("📊 المبيعات", row["sales"]), ("⚙️ نوع الآلية", row["tax_mechanism"]), ("📄 رقم التعميم وتاريخه", row["circular_no"]),
            ("🗒️ ملاحظات", row["notes"]), ("📅 تاريخ تعديل الإجراء", row["apply_date"]), ("🚫 السلع المستثناة", row["exempt_goods"]),
            ("🌾 رسوم مؤسسة الحبوب 1%", grain_val), ("🏷️ رقم النسخة", row["version"]), ("🕐 تاريخ الإنشاء", row["created_at"]),
        ]
        try:
            if "updated_at" in row.keys():
                labels_map.append(("🔄 آخر تحديث", row["updated_at"]))
        except Exception:
            pass

        def calc_height(txt):
            ln = len(str(txt) if txt not in (None, "") else "—")
            if ln <= 30:
                return dp(50)
            if ln <= 60:
                return dp(70)
            if ln <= 100:
                return dp(90)
            if ln <= 150:
                return dp(110)
            if ln <= 250:
                return dp(130)
            return dp(165)

        for label, value in labels_map:
            val_txt = str(value) if value not in (None, "") else "—"
            card = BoxLayout(orientation="horizontal", size_hint_y=None, height=calc_height(val_txt), spacing=dp(8), padding=dp(6))
            add_bordered_bg(card, COLOR_BG_ELEVATED, COLOR_BORDER_SOFT)

            key_box = BoxLayout(size_hint_x=0.32, padding=dp(4))
            with key_box.canvas.before:
                Color(*COLOR_GOLD_SOFT)
                key_box._bg = RoundedRectangle(pos=key_box.pos, size=key_box.size, radius=[dp(8)])
            key_box.bind(
                pos=lambda inst, _v: setattr(inst._bg, "pos", inst.pos),
                size=lambda inst, _v: setattr(inst._bg, "size", inst.size),
            )
            key_lbl = make_label(label, halign="center", valign="middle", color=COLOR_GOLD_DARK, font_size=sp_safe(13), bold=True)
            self._apply_font(key_lbl, title_font)
            key_lbl.bind(size=lambda s, v: setattr(s, "text_size", v))
            key_box.add_widget(key_lbl)

            if len(val_txt) > 400:
                val_scroll = ScrollView(bar_width=dp(3))
                val_lbl = make_label(val_txt, halign="right", valign="top", color=COLOR_TEXT, font_size=sp_safe(13), size_hint_y=None)
                self._apply_font(val_lbl, ui_font)
                val_lbl.bind(width=lambda s, w: setattr(s, "text_size", (w - dp(8), None)))
                val_lbl.bind(texture_size=lambda s, ts: setattr(s, "height", ts[1]))
                val_scroll.add_widget(val_lbl)
                card.add_widget(key_box)
                card.add_widget(val_scroll)
            else:
                val_lbl = make_label(val_txt, halign="right", valign="top", color=COLOR_TEXT, font_size=sp_safe(13))
                self._apply_font(val_lbl, ui_font)
                val_lbl.bind(size=lambda s, v: setattr(s, "text_size", (v[0] - dp(8), v[1])))
                card.add_widget(key_box)
                card.add_widget(val_lbl)
            grid.add_widget(card)

        scroll.add_widget(grid)
        content.add_widget(scroll)

        btns = BoxLayout(size_hint_y=None, height=dp(52), spacing=dp(8), padding=[0, dp(4)])
        btn_edit = make_button("✏️ تعديل", background_color=COLOR_WARNING, color=COLOR_BG_SURFACE, bold=True)
        btn_versions = make_button("📜 النسخ", background_color=COLOR_PRIMARY, color=COLOR_BG_SURFACE, bold=True)
        btn_del = make_button("🗑️ حذف", background_color=COLOR_DANGER, color=COLOR_BG_SURFACE, bold=True)
        btn_back = make_button("↩ رجوع", background_color=self.PALETTE["navy"], color=(1, 1, 1, 1), bold=True)
        for b in (btn_edit, btn_versions, btn_del, btn_back):
            self._apply_font(b, ui_font)
            b.shorten = True
            btns.add_widget(b)
        content.add_widget(btns)

        popup = Popup(
            title=ar("سجل النظام المنسق"), title_font=title_font, title_color=COLOR_GOLD_DARK,
            title_size=sp_safe(16), content=content, size_hint=(0.95, 0.92),
            background_color=COLOR_BG_SURFACE, separator_color=COLOR_GOLD
        )

        def do_edit(_):
            popup.dismiss()
            APP_STATE.selected_rows.clear()
            APP_STATE.selected_rows[hs_code] = row
            if self.sm:
                self.sm.current = "edit"

        btn_edit.bind(on_press=do_edit)
        btn_versions.bind(on_press=lambda x: (popup.dismiss(), self.show_versions(hs_code)))
        btn_del.bind(on_press=lambda x: (popup.dismiss(), self.confirm_delete(hs_code)))
        btn_back.bind(on_press=lambda x: popup.dismiss())
        popup.open()

    def show_versions(self, hs_code):
        ui_font = self._ui_font()
        title_font = self._title_font()

        versions = get_all_versions(hs_code)
        cat = get_catalog(hs_code)
        item_name = cat["item_name"] if cat and cat["item_name"] else "—"
        fee_category = cat["fee_category"] if cat and cat["fee_category"] else "—"

        content = BoxLayout(orientation="vertical", spacing=dp(8), padding=dp(12))
        add_dark_bg(content, COLOR_BG_SURFACE)
        sec = make_section_title(f"📜  سجل النسخ ({len(versions)})  —  {hs_code}")
        self._apply_font(sec, title_font)
        content.add_widget(sec)

        info_box = BoxLayout(size_hint_y=None, height=dp(56), padding=dp(8))
        add_bordered_bg(info_box, COLOR_BG_ELEVATED, COLOR_GOLD)
        info_lbl = make_label(f"📦 {item_name}\n💰 فئة الرسم: {fee_category}", halign="right", valign="middle", color=COLOR_GOLD_DARK, font_size=sp_safe(12))
        self._apply_font(info_lbl, ui_font)
        info_lbl.bind(size=lambda s, v: setattr(s, "text_size", v))
        info_box.add_widget(info_lbl)
        content.add_widget(info_box)

        scroll = ScrollView(bar_width=dp(4))
        grid = GridLayout(cols=1, spacing=dp(10), size_hint_y=None, padding=dp(4))
        grid.bind(minimum_height=grid.setter("height"))

        for v in versions:
            is_current = v.get("_source") == "CURRENT"
            version_num = v["version"]
            change_type = v.get("change_type", "") if not is_current else ""

            card = BoxLayout(orientation="vertical", size_hint_y=None, height=dp(225), padding=dp(12), spacing=dp(5))
            add_bordered_bg(card, (0.94, 1.0, 0.94, 1) if is_current else COLOR_BG_ELEVATED, COLOR_SUCCESS if is_current else COLOR_BORDER_SOFT)

            status = "🟢 النسخة الحالية" if is_current else f"⚪ نسخة مؤرشفة ({change_type or 'سابق'})"
            top_line = self._mk_lbl(f"{status}   |   🏷️ نسخة {version_num}", COLOR_SUCCESS if is_current else COLOR_TEXT_MUTED, dp(26), title_font)
            card.add_widget(top_line)
            card.add_widget(self._mk_lbl(f"📅  إنشاء السجل: {v.get('created_at') or '—'}", COLOR_INFO, dp(22), ui_font))
            card.add_widget(self._mk_lbl(f"🗓️  تاريخ تعديل الإجراء: {v.get('apply_date') or '—'}", COLOR_GOLD_DARK, dp(22), ui_font))

            details = (
                f"📝  الفئة المعدلة: {v.get('modified_category') or '—'}\n"
                f"📊  المبيعات: {v.get('sales') or '—'}   |   📄  التعميم: {v.get('circular_no') or '—'}"
            )
            body = make_label(details, size_hint_y=None, height=dp(56), halign="right", valign="top", color=COLOR_TEXT, font_size=sp_safe(12))
            self._apply_font(body, ui_font)
            body.bind(size=lambda s, val: setattr(s, "text_size", val))
            card.add_widget(body)

            card.add_widget(self._mk_lbl(f"🗒️  ملاحظات: {v.get('notes') or '—'}", COLOR_TEXT_DIM, dp(26), ui_font))
            grain_val = _row_get(v, GRAIN_FEE_COL) or _row_get(v, "grain_fee")
            card.add_widget(self._mk_lbl(f"🌾  رسوم الحبوب: {grain_val or '—'}", COLOR_SUCCESS, dp(24), ui_font))
            grid.add_widget(card)

        scroll.add_widget(grid)
        content.add_widget(scroll)

        btn_close = make_button("✕ إغلاق", size_hint_y=None, height=dp(48), background_color=COLOR_BG_ELEVATED, color=COLOR_TEXT_DIM, bold=True)
        self._apply_font(btn_close, ui_font)
        btn_close.bind(on_press=lambda *_: popup.dismiss())
        content.add_widget(btn_close)

        popup = Popup(
            title=ar("سجل النسخ السابقة"), title_font=title_font, title_color=COLOR_GOLD_DARK,
            title_size=sp_safe(16), content=content, size_hint=(0.95, 0.92),
            background_color=COLOR_BG_SURFACE, separator_color=COLOR_GOLD
        )
        popup.open()

    def _mk_lbl(self, text, color, height, font_name=None):
        lbl = make_label(text, size_hint_y=None, height=height, halign="right", valign="middle", color=color, font_size=sp_safe(12))
        self._apply_font(lbl, font_name)
        lbl.bind(size=lambda s, v: setattr(s, "text_size", v))
        return lbl

    def confirm_delete(self, hs_code):
        ui_font = self._ui_font()
        title_font = self._title_font()

        content = BoxLayout(orientation="vertical", spacing=dp(12), padding=dp(18))
        add_dark_bg(content, COLOR_BG_SURFACE)
        lbl = make_label(
            f"🗑️  حذف النسخة الحالية للرمز  {hs_code}  ؟\n↩  سيتم استرجاع النسخة السابقة إن وُجدت\n📌 الوصف والفئة الأساسية لن يتأثرا",
            size_hint_y=None, height=dp(96), halign="center", valign="middle", color=COLOR_TEXT, font_size=sp_safe(13)
        )
        self._apply_font(lbl, ui_font)
        lbl.bind(size=lambda s, v: setattr(s, "text_size", v))
        content.add_widget(lbl)

        btns = BoxLayout(size_hint_y=None, height=dp(52), spacing=dp(10))
        yes = make_button("🗑️ نعم، احذف", background_color=COLOR_DANGER, color=COLOR_BG_SURFACE, bold=True)
        no = make_button("↩ إلغاء", background_color=COLOR_BG_ELEVATED, color=COLOR_TEXT_DIM, bold=True)
        for b in (yes, no):
            self._apply_font(b, ui_font)
        btns.add_widget(yes)
        btns.add_widget(no)
        content.add_widget(btns)

        popup = Popup(
            title=ar("تأكيد الحذف"), title_font=title_font, title_color=COLOR_GOLD_DARK,
            title_size=sp_safe(16), content=content, size_hint=(0.85, 0.42),
            background_color=COLOR_BG_SURFACE, separator_color=COLOR_GOLD
        )

        def do_delete(*a):
            popup.dismiss()
            ok = delete_item(hs_code)
            show_popup_msg("نجاح" if ok else "خطأ", f"✅ تم حذف النسخة الحالية للرمز {hs_code}" if ok else "❌ فشل الحذف")
            self.show_all()

        yes.bind(on_press=do_delete)
        no.bind(on_press=popup.dismiss)
        popup.open()