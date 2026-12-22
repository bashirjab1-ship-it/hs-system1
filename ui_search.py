# -*- coding: utf-8 -*-
"""شاشة البحث وعرض النتائج — جدول Excel"""

import re
import os
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.gridlayout import GridLayout
from kivy.uix.scrollview import ScrollView
from kivy.uix.popup import Popup
from kivy.uix.screenmanager import Screen
from kivy.uix.filechooser import FileChooserListView
from kivy.metrics import dp
from kivy.graphics import Color, RoundedRectangle, Line, Rectangle
from kivy.uix.label import Label
from kivy.core.window import Window
from kivy.clock import Clock
from kivy.utils import platform

from widgets import (
    make_classic_input, make_classic_button, add_classic_panel,
    add_title_strip,
)
from ui_table import ResultsTableContainer
from config import (
    APP_STATE, GRAIN_FEE_COL,
    COLOR_BG_APP, COLOR_BG_SURFACE, COLOR_BG_ELEVATED,
    COLOR_BORDER, COLOR_BORDER_SOFT,
    COLOR_GOLD, COLOR_GOLD_SOFT, COLOR_GOLD_DARK,
    COLOR_TEXT, COLOR_TEXT_DIM, COLOR_TEXT_MUTED, COLOR_SUCCESS,
    COLOR_PRIMARY, COLOR_PRIMARY_DARK, COLOR_WARNING,
    COLOR_DANGER, COLOR_MISSING, COLOR_INFO,
)
from utils import (
    FONT, ar, make_label, make_input, make_button,
    add_dark_bg, add_bordered_bg,
    add_hairline, make_section_title, show_popup_msg, _row_get,
)
from database import (
    get_catalog, search_by_circular, get_all_circulars,
    get_all_items, get_missing_codes, get_all_versions, advanced_search,
)
from archive import delete_item
from csv_io import export_to_csv, import_from_csv


def _light_card(widget, radius=dp(12), shadow=True):
    with widget.canvas.before:
        if shadow:
            Color(0.10, 0.10, 0.12, 0.05)
            widget._sh = RoundedRectangle(
                pos=(widget.x, widget.y - dp(2)),
                size=widget.size, radius=[radius])
        Color(*COLOR_BG_SURFACE)
        widget._bg = RoundedRectangle(pos=widget.pos, size=widget.size, radius=[radius])
        Color(*COLOR_BORDER_SOFT)
        widget._bd = Line(rounded_rectangle=(*widget.pos, *widget.size, radius), width=1.0)
    def _upd(inst, _v):
        if shadow:
            inst._sh.pos = (inst.x, inst.y - dp(2))
            inst._sh.size = inst.size
        inst._bg.pos = inst.pos
        inst._bg.size = inst.size
        inst._bd.rounded_rectangle = (*inst.pos, *inst.size, radius)
    widget.bind(pos=_upd, size=_upd)


def _sub_box(widget, radius=dp(10), border_color=None):
    bd_col = border_color if border_color is not None else COLOR_BORDER
    with widget.canvas.before:
        Color(*COLOR_BG_ELEVATED)
        widget._sbg = RoundedRectangle(pos=widget.pos, size=widget.size, radius=[radius])
        Color(*bd_col)
        widget._sbd = Line(rounded_rectangle=(*widget.pos, *widget.size, radius), width=1.1)
    def _upd(inst, _v):
        inst._sbg.pos = inst.pos
        inst._sbg.size = inst.size
        inst._sbd.rounded_rectangle = (*inst.pos, *inst.size, radius)
    widget.bind(pos=_upd, size=_upd)


def _add_control_border(widget, radius=dp(8), border_color=None):
    bd_col = border_color if border_color is not None else COLOR_BORDER
    with widget.canvas.after:
        Color(*bd_col)
        widget._cbd = Line(rounded_rectangle=(*widget.pos, *widget.size, radius), width=1.0)
    def _upd(inst, _v):
        inst._cbd.rounded_rectangle = (*inst.pos, *inst.size, radius)
    widget.bind(pos=_upd, size=_upd)


class SearchScreen(Screen):
    def __init__(self, **kw):
        super().__init__(**kw)
        self.sm = None
        self._circular_map = {}
        self._last_selected_text = None
        self._last_used_input = None
        self._first_enter = True
        self._width_ev = None

        root = BoxLayout(orientation='vertical',
                         padding=[dp(6), dp(4), dp(6), dp(4)],
                         spacing=dp(4))
        with root.canvas.before:
            Color(0.96, 0.95, 0.92, 1)
            root._bg = Rectangle(pos=root.pos, size=root.size)
        def _upd_root(inst, _v):
            inst._bg.pos = inst.pos
            inst._bg.size = inst.size
        root.bind(pos=_upd_root, size=_upd_root)

        # بطاقة البحث
        control_card = BoxLayout(orientation='vertical',
                                 size_hint_y=None, height=dp(120),
                                 padding=0, spacing=0)
        add_classic_panel(control_card,
                          color_outer=(0.85, 0.68, 0.30, 1),
                          color_inner=(0.95, 0.85, 0.55, 1),
                          bg_color=(0.99, 0.98, 0.95, 1))

        labels_row = BoxLayout(size_hint_y=None, height=dp(18),
                               padding=[dp(10), dp(4), dp(10), 0],
                               spacing=dp(8))
        lbl_name = make_label("وصف البند", halign='right', valign='middle',
                              color=(0.35, 0.28, 0.15, 1), font_size=dp(11), bold=True)
        lbl_name.bind(size=lambda s, v: setattr(s, 'text_size', v))
        lbl_name.size_hint_x = 0.62
        lbl_code = make_label("الرمز", halign='right', valign='middle',
                              color=(0.35, 0.28, 0.15, 1), font_size=dp(11), bold=True)
        lbl_code.bind(size=lambda s, v: setattr(s, 'text_size', v))
        lbl_code.size_hint_x = 0.38
        labels_row.add_widget(lbl_name)
        labels_row.add_widget(lbl_code)
        control_card.add_widget(labels_row)

        fields_row = BoxLayout(size_hint_y=None, height=dp(40),
                               padding=[dp(10), dp(0), dp(10), dp(2)],
                               spacing=dp(8))
        self.name_input = make_classic_input(
            hint="وصف البند...",
            border_color=(0.72, 0.58, 0.28, 1),
            font_size=dp(16),
            size_hint_x=0.62, height=dp(40))
        self.name_input.bind(on_text_validate=self.do_search)
        self.name_input.bind(focus=lambda inst, val:
                             setattr(self, '_last_used_input', 'name') if val else None)
        self.code_input = make_classic_input(
            hint="الرمز...",
            border_color=(0.20, 0.55, 0.85, 1),
            font_size=dp(16),
            size_hint_x=0.38, height=dp(40))
        self.code_input.bind(on_text_validate=self.do_search)
        self.code_input.bind(focus=lambda inst, val:
                             setattr(self, '_last_used_input', 'code') if val else None)
        fields_row.add_widget(self.name_input)
        fields_row.add_widget(self.code_input)
        control_card.add_widget(fields_row)

        separator = BoxLayout(size_hint_y=None, height=dp(6),
                              padding=[dp(10), 0, dp(10), 0])
        with separator.canvas.before:
            Color(0.72, 0.58, 0.28, 0.6)
            separator._line = Line(points=[], width=1.2)
        def _upd_sep(inst, _v):
            y = inst.center_y
            inst._line.points = [inst.x, y, inst.right, y]
        separator.bind(pos=_upd_sep, size=_upd_sep)
        control_card.add_widget(separator)

        btns_row = BoxLayout(size_hint_y=None, height=dp(44),
                             padding=[dp(10), dp(2), dp(10), dp(6)],
                             spacing=dp(8))
        btn_search = make_classic_button("🔍  ابحث", variant="primary",
                                         font_size=dp(13),
                                         size_hint_x=0.62, height=dp(36))
        btn_search.bind(on_press=self.do_search)
        btn_clear = make_classic_button("🧹  تفريغ", variant="warning",
                                        font_size=dp(13),
                                        size_hint_x=0.38, height=dp(36))
        btn_clear.bind(on_press=self._clear_search_fields)
        btns_row.add_widget(btn_search)
        btns_row.add_widget(btn_clear)
        control_card.add_widget(btns_row)

        # بطاقة الإجراءات — صفّان
        actions_card = BoxLayout(orientation='vertical',
                                 size_hint_y=None, height=dp(94),
                                 padding=[dp(10), dp(6), dp(10), dp(6)],
                                 spacing=dp(4))
        add_classic_panel(actions_card,
                          color_outer=(0.20, 0.55, 0.85, 1),
                          color_inner=(0.55, 0.75, 0.95, 1),
                          bg_color=(0.97, 0.98, 1.00, 1))

        actions_row = BoxLayout(size_hint_y=None, height=dp(40), spacing=dp(5))
        self.circular_spinner = make_classic_button(
            "📄  التعاميم ▼", variant="purple",
            font_size=dp(11),
            size_hint_x=0.25, height=dp(40))
        self.circular_spinner.bind(on_press=self._open_circular_popup)
        btn_select = make_classic_button(
            "☑  تحديد الكل", variant="teal",
            font_size=dp(11),
            size_hint_x=0.25, height=dp(40))
        btn_select.bind(on_press=self.select_all)
        btn_all = make_classic_button(
            "📋  الكل", variant="gold",
            font_size=dp(11),
            size_hint_x=0.25, height=dp(40))
        btn_all.bind(on_press=self.show_all)
        btn_deselect = make_classic_button(
            "✖  إلغاء", variant="danger",
            font_size=dp(11),
            size_hint_x=0.25, height=dp(40))
        btn_deselect.bind(on_press=self.deselect_all)
        actions_row.add_widget(self.circular_spinner)
        actions_row.add_widget(btn_select)
        actions_row.add_widget(btn_all)
        actions_row.add_widget(btn_deselect)
        actions_card.add_widget(actions_row)

        actions_row2 = BoxLayout(size_hint_y=None, height=dp(40), spacing=dp(5))
        btn_export = make_classic_button(
            "📤  تصدير CSV", variant="gold",
            font_size=dp(12),
            size_hint_x=0.5, height=dp(40))
        btn_export.bind(on_press=self.do_export_csv)
        btn_import = make_classic_button(
            "📥  استيراد CSV", variant="info",
            font_size=dp(12),
            size_hint_x=0.5, height=dp(40))
        btn_import.bind(on_press=self.do_import_csv)
        actions_row2.add_widget(btn_export)
        actions_row2.add_widget(btn_import)
        actions_card.add_widget(actions_row2)

        # شريط الحالة
        status_bar = BoxLayout(size_hint_y=None, height=dp(22), padding=[dp(10), 0])
        with status_bar.canvas.before:
            Color(0.72, 0.58, 0.28, 1)
            status_bar._bg = Rectangle(pos=status_bar.pos, size=status_bar.size)
            Color(0.50, 0.38, 0.18, 1)
            status_bar._line = Line(points=[], width=1.2)
        def _upd_status(inst, _v):
            inst._bg.pos = inst.pos
            inst._bg.size = inst.size
            inst._line.points = [inst.x, inst.y, inst.right, inst.y]
        status_bar.bind(pos=_upd_status, size=_upd_status)
        self.count_lbl = make_label("النتائج: 0   |   المحدد: 0",
                                     halign='right', valign='middle',
                                     color=(1, 1, 1, 1), font_size=dp(11), bold=True)
        self.count_lbl.bind(size=lambda s, v: setattr(s, 'text_size', v))
        status_bar.add_widget(self.count_lbl)

        results_frame = BoxLayout(orientation='vertical', size_hint_y=1, padding=dp(1))
        add_classic_panel(results_frame,
                          color_outer=(0.72, 0.58, 0.28, 1),
                          color_inner=(0.90, 0.82, 0.60, 1),
                          bg_color=(1, 1, 1, 1))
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
        self._show_welcome()

    def _show_welcome(self):
        self.results_table.table.data = []
        self.results_table.table._all_rows = []

    def _on_table_width_change(self, instance, width):
        if width > 100 and hasattr(instance, 'refresh_from_data'):
            if self._width_ev:
                self._width_ev.cancel()
            self._width_ev = Clock.schedule_once(
                lambda dt: instance.refresh_from_data(), 0.3)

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
            return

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
        content = BoxLayout(orientation='vertical', spacing=dp(8), padding=dp(10))
        add_dark_bg(content, COLOR_BG_SURFACE)
        search_input = make_input(hint="ابحث في التعاميم...", multiline=False,
                                  size_hint_y=None, height=dp(40))
        _add_control_border(search_input, radius=dp(7), border_color=COLOR_GOLD)
        content.add_widget(search_input)
        btn_null = make_button("— بدون تعميم —",
                               size_hint_y=None, height=dp(40),
                               background_color=COLOR_BG_ELEVATED,
                               color=COLOR_TEXT_DIM, font_size=dp(13))
        _add_control_border(btn_null, radius=dp(7), border_color=COLOR_BORDER)
        content.add_widget(btn_null)
        scroll = ScrollView(bar_width=dp(4))
        items_box = GridLayout(cols=1, spacing=dp(4), size_hint_y=None, padding=dp(4))
        items_box.bind(minimum_height=items_box.setter('height'))
        items_original = sorted(
            self._circular_map.values(),
            key=lambda x: (int(re.search(r'\d+', x).group())
                           if re.search(r'\d+', x) else 999999, x))
        def refresh_items(filter_text=""):
            items_box.clear_widgets()
            filter_lower = filter_text.lower().strip()
            matched = 0
            for original in items_original:
                if filter_lower and filter_lower not in original.lower():
                    continue
                matched += 1
                btn = make_button(original, size_hint_y=None, height=dp(40),
                                  background_color=COLOR_BG_ELEVATED,
                                  color=COLOR_TEXT, font_size=dp(13))
                _add_control_border(btn, radius=dp(7), border_color=COLOR_BORDER)
                def do_select(instance, text=original):
                    popup.dismiss()
                    self.circular_spinner.text = ar(text)
                    self._on_circular_chosen(text)
                btn.bind(on_press=do_select)
                items_box.add_widget(btn)
            if matched == 0:
                no_res = make_label("لا توجد تعاميم مطابقة",
                                    size_hint_y=None, height=dp(50),
                                    color=COLOR_TEXT_MUTED, font_size=dp(14),
                                    halign='center', valign='middle')
                no_res.bind(size=lambda s, v: setattr(s, 'text_size', v))
                items_box.add_widget(no_res)
        refresh_items()
        search_input.bind(text=lambda *a: refresh_items(search_input.text))
        scroll.add_widget(items_box)
        content.add_widget(scroll)
        btn_close = make_button("إغلاق", size_hint_y=None, height=dp(42),
                                background_color=COLOR_BG_ELEVATED,
                                color=COLOR_TEXT_DIM, font_size=dp(13))
        _add_control_border(btn_close, radius=dp(7), border_color=COLOR_BORDER)
        content.add_widget(btn_close)
        popup = Popup(title=ar("اختر رقم التعميم"),
                      title_font=FONT if FONT else "Roboto",
                      title_color=COLOR_GOLD_DARK, title_size=dp(15),
                      content=content, size_hint=(0.92, 0.85),
                      background_color=COLOR_BG_SURFACE,
                      separator_color=COLOR_GOLD)
        btn_null.bind(on_press=lambda x: (popup.dismiss(), self._reset_search_state()))
        btn_close.bind(on_press=popup.dismiss)
        popup.open()

    def _on_circular_chosen(self, text):
        if not text or not text.strip():
            return
        original_value = text.strip()
        if original_value not in self._circular_map.values():
            matched = None
            for v in self._circular_map.values():
                if v.strip() == original_value:
                    matched = v
                    break
            if matched:
                original_value = matched
            else:
                return
        self.results_table.table.data = []
        APP_STATE.selected_rows.clear()
        rows = search_by_circular(original_value)
        self.update_count(len(rows))
        if not rows:
            return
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
        if not rows:
            return
        self._render_rows(rows)

    def show_all(self, *a):
        self.results_table.table.data = []
        APP_STATE.selected_rows.clear()
        rows = get_all_items(10000)
        self.update_count(len(rows))
        if not rows:
            return
        self._render_rows(rows)

    def show_missing(self, *a):
        self.results_table.table.data = []
        APP_STATE.selected_rows.clear()
        codes = get_missing_codes()
        self.update_count(len(codes))
        if not codes:
            return

    def _edit_missing(self, hs_code):
        APP_STATE.selected_rows.clear()
        row = {"hs_code": hs_code, "version": 1, "item_name": "", "fee_category": ""}
        APP_STATE.selected_rows[hs_code] = row
        if self.sm:
            self.sm.current = "edit"

    def update_count(self, total):
        self.count_lbl.text = ar(
            f"النتائج: {total}   |   المحدد: {len(APP_STATE.selected_rows)}")

    def _on_table_row_toggle(self, row_widget, is_selected):
        hs_code = row_widget.hs_code
        if is_selected:
            APP_STATE.selected_rows[hs_code] = row_widget.row_data
        else:
            APP_STATE.selected_rows.pop(hs_code, None)
        for d in self.results_table.table.data:
            if d['hs_code'] == hs_code:
                d['selected'] = is_selected
                break
        self.update_count(len(self.results_table.table.data))

    def select_all(self, *a):
        APP_STATE.selected_rows.clear()
        for d in self.results_table.table.data:
            d['selected'] = True
            APP_STATE.selected_rows[d['hs_code']] = d['row']
        self.results_table.table.refresh_from_data()
        self.update_count(len(self.results_table.table.data))

    def deselect_all(self, *a):
        APP_STATE.selected_rows.clear()
        for d in self.results_table.table.data:
            d['selected'] = False
        self.results_table.table.refresh_from_data()
        self.update_count(len(self.results_table.table.data))

    def refresh_circular_list(self):
        def extract_number(circ):
            if not circ:
                return 999999
            s = str(circ).strip()
            match = re.search(r'\d+', s)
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
            if s.lower() in ("", "null", "none", "0"):
                continue
            if s in seen:
                continue
            seen.add(s)
            items.append(s)
        items.sort(key=lambda x: (extract_number(x), x))
        for original in items:
            arabized = ar(original)
            self._circular_map[arabized] = original
        self.circular_spinner.text = ar("التعاميم ▼")

    # ========== CSV: تصدير / استيراد ==========
    def _default_storage_path(self):
        if platform == "android":
            try:
                from android.storage import primary_external_storage_path
                return primary_external_storage_path()
            except Exception:
                return "/storage/emulated/0"
        return os.path.expanduser("~")

    def do_export_csv(self, *a):
        content = BoxLayout(orientation='vertical', spacing=dp(8), padding=dp(10))
        add_dark_bg(content, COLOR_BG_SURFACE)
        content.add_widget(make_label("اختر مجلد التصدير:",
                                       color=COLOR_TEXT, font_size=dp(14)))
        fc = FileChooserListView(path=self._default_storage_path(), dirselect=True)
        content.add_widget(fc)
        btns = BoxLayout(size_hint_y=None, height=dp(44), spacing=dp(8))
        btn_ok = make_button("تصدير هنا", background_color=COLOR_SUCCESS)
        btn_cancel = make_button("إلغاء", background_color=COLOR_BG_ELEVATED,
                                 color=COLOR_TEXT_DIM)
        btns.add_widget(btn_ok)
        btns.add_widget(btn_cancel)
        content.add_widget(btns)
        popup = Popup(title=ar("تصدير CSV"),
                      title_font=FONT if FONT else "Roboto",
                      title_color=COLOR_GOLD_DARK,
                      content=content, size_hint=(0.95, 0.90),
                      background_color=COLOR_BG_SURFACE,
                      separator_color=COLOR_GOLD)
        def _export(*a):
            folder = fc.path
            if not folder or not os.path.isdir(folder):
                show_popup_msg("خطأ", "❌ اختر مجلداً صالحاً")
                return
            path = os.path.join(folder, "hs_export.csv")
            ok, res = export_to_csv(path)
            popup.dismiss()
            if ok:
                show_popup_msg("نجاح", f"✅ تم تصدير {res} سجل إلى:\n{path}")
            else:
                show_popup_msg("خطأ", f"❌ فشل التصدير:\n{res}")
        btn_ok.bind(on_press=_export)
        btn_cancel.bind(on_press=popup.dismiss)
        popup.open()

    def do_import_csv(self, *a):
        content = BoxLayout(orientation='vertical', spacing=dp(8), padding=dp(10))
        add_dark_bg(content, COLOR_BG_SURFACE)
        content.add_widget(make_label("اختر ملف CSV للاستيراد:",
                                       color=COLOR_TEXT, font_size=dp(14)))
        fc = FileChooserListView(path=self._default_storage_path(), filters=["*.csv"])
        content.add_widget(fc)
        btns = BoxLayout(size_hint_y=None, height=dp(44), spacing=dp(8))
        btn_ok = make_button("استيراد", background_color=COLOR_WARNING)
        btn_cancel = make_button("إلغاء", background_color=COLOR_BG_ELEVATED,
                                 color=COLOR_TEXT_DIM)
        btns.add_widget(btn_ok)
        btns.add_widget(btn_cancel)
        content.add_widget(btns)
        popup = Popup(title=ar("استيراد CSV"),
                      title_font=FONT if FONT else "Roboto",
                      title_color=COLOR_GOLD_DARK,
                      content=content, size_hint=(0.95, 0.90),
                      background_color=COLOR_BG_SURFACE,
                      separator_color=COLOR_GOLD)
        def _confirm(*a):
            sel = fc.selection
            if not sel:
                show_popup_msg("تنبيه", "⚠️ اختر ملفاً أولاً")
                return
            file_path = sel[0]
            popup.dismiss()
            self._confirm_replace_import(file_path)
        btn_ok.bind(on_press=_confirm)
        btn_cancel.bind(on_press=popup.dismiss)
        popup.open()

    def _confirm_replace_import(self, file_path):
        content = BoxLayout(orientation='vertical', spacing=dp(12), padding=dp(18))
        add_dark_bg(content, COLOR_BG_SURFACE)
        lbl = make_label(
            "⚠️ استبدال كامل\n"
            "سيتم حذف كل البيانات الحالية\n"
            "ثم استيراد الملف المحدد.\n\n"
            "هل أنت متأكد؟",
            size_hint_y=None, height=dp(140),
            halign='center', valign='middle',
            color=COLOR_DANGER, font_size=dp(14))
        lbl.bind(size=lambda s, v: setattr(s, 'text_size', v))
        content.add_widget(lbl)
        btns = BoxLayout(size_hint_y=None, height=dp(52), spacing=dp(10))
        yes = make_button("نعم، استورد", background_color=COLOR_DANGER,
                          color=COLOR_BG_SURFACE, bold=True)
        no = make_button("إلغاء", background_color=COLOR_BG_ELEVATED,
                         color=COLOR_TEXT_DIM, bold=True)
        btns.add_widget(yes)
        btns.add_widget(no)
        content.add_widget(btns)
        popup = Popup(title=ar("تأكيد الاستبدال"),
                      title_font=FONT if FONT else "Roboto",
                      title_color=COLOR_GOLD_DARK,
                      content=content, size_hint=(0.85, 0.45),
                      background_color=COLOR_BG_SURFACE,
                      separator_color=COLOR_GOLD)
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

    # ========== باقي دوال التفاصيل والنسخ (كما هي) ==========
    def open_details(self, row):
        hs_code = row["hs_code"]
        cat = get_catalog(hs_code)
        item_name = cat["item_name"] if cat and cat["item_name"] else "—"
        fee_category = cat["fee_category"] if cat and cat["fee_category"] else "—"
        content = BoxLayout(orientation='vertical', spacing=dp(8), padding=dp(12))
        add_dark_bg(content, COLOR_BG_SURFACE)
        content.add_widget(make_section_title(f"📄  تفاصيل السجل  —  {hs_code}"))
        scroll = ScrollView(bar_width=dp(4))
        grid = GridLayout(cols=1, spacing=dp(8), size_hint_y=None, padding=dp(4))
        grid.bind(minimum_height=grid.setter('height'))
        grain_val = _row_get(row, GRAIN_FEE_COL) or _row_get(row, "grain_fee")
        labels_map = [
            ("📦 الصنف",                item_name),
            ("💰 فئة الرسم",            fee_category),
            ("📝 الفئة المعدلة",        row["modified_category"]),
            ("📊 المبيعات",             row["sales"]),
            ("⚙️ نوع الآلية",           row["tax_mechanism"]),
            ("📄 رقم التعميم وتاريخه",  row["circular_no"]),
            ("🗒️ ملاحظات",              row["notes"]),
            ("📅 تاريخ تعديل الإجراء",  row["apply_date"]),
            ("🚫 السلع المستثناة",      row["exempt_goods"]),
            ("🌾 رسوم مؤسسة الحبوب 1%", grain_val),
            ("🏷️ رقم النسخة",           row["version"]),
            ("🕐 تاريخ الإنشاء",        row["created_at"]),
        ]
        try:
            if "updated_at" in row.keys():
                labels_map.append(("🔄 آخر تحديث", row["updated_at"]))
        except Exception:
            pass
        def calc_height(txt):
            t = str(txt) if txt not in (None, '') else '—'
            ln = len(t)
            if ln <= 30:   return dp(50)
            elif ln <= 60: return dp(70)
            elif ln <= 100:return dp(90)
            elif ln <= 150:return dp(110)
            elif ln <= 250:return dp(130)
            else:          return dp(165)
        for label, value in labels_map:
            val_txt = str(value) if value not in (None, '') else '—'
            card_h = calc_height(val_txt)
            card = BoxLayout(orientation='horizontal',
                             size_hint_y=None, height=card_h,
                             spacing=dp(8), padding=dp(6))
            add_bordered_bg(card, COLOR_BG_ELEVATED, COLOR_BORDER_SOFT)
            key_box = BoxLayout(size_hint_x=0.32, padding=dp(4))
            with key_box.canvas.before:
                Color(*COLOR_GOLD_SOFT)
                key_box._bg = RoundedRectangle(pos=key_box.pos,
                                               size=key_box.size, radius=[dp(8)])
            def _upd_kb(inst, _v):
                inst._bg.pos = inst.pos
                inst._bg.size = inst.size
            key_box.bind(pos=_upd_kb, size=_upd_kb)
            key_lbl = make_label(label, halign='center', valign='middle',
                                 color=COLOR_GOLD_DARK, font_size=dp(13), bold=True)
            key_lbl.bind(size=lambda s, v: setattr(s, 'text_size', v))
            key_box.add_widget(key_lbl)
            if len(val_txt) > 400:
                val_scroll = ScrollView(bar_width=dp(3))
                val_lbl = make_label(val_txt, halign='right', valign='top',
                                     color=COLOR_TEXT, font_size=dp(13),
                                     size_hint_y=None)
                val_lbl.bind(width=lambda s, w: setattr(s, 'text_size', (w - dp(8), None)))
                val_lbl.bind(texture_size=lambda s, ts: setattr(s, 'height', ts[1]))
                val_scroll.add_widget(val_lbl)
                card.add_widget(key_box)
                card.add_widget(val_scroll)
            else:
                val_lbl = make_label(val_txt, halign='right', valign='top',
                                     color=COLOR_TEXT, font_size=dp(13))
                val_lbl.bind(size=lambda s, v: setattr(s, 'text_size', (v[0] - dp(8), v[1])))
                card.add_widget(key_box)
                card.add_widget(val_lbl)
            grid.add_widget(card)
        scroll.add_widget(grid)
        content.add_widget(scroll)
        btns = BoxLayout(size_hint_y=None, height=dp(54), spacing=dp(8), padding=[0, dp(4)])
        btn_edit = make_button("✏️ تعديل", background_color=COLOR_WARNING,
                               color=COLOR_BG_SURFACE, bold=True)
        btn_versions = make_button("📜 النسخ السابقة", background_color=COLOR_PRIMARY,
                                    color=COLOR_BG_SURFACE, bold=True)
        btn_del = make_button("🗑️ حذف", background_color=COLOR_DANGER,
                              color=COLOR_BG_SURFACE, bold=True)
        btn_close = make_button("✕ إغلاق", background_color=COLOR_BG_ELEVATED,
                                 color=COLOR_TEXT_DIM, bold=True)
        btns.add_widget(btn_edit)
        btns.add_widget(btn_versions)
        btns.add_widget(btn_del)
        btns.add_widget(btn_close)
        content.add_widget(btns)
        popup = Popup(title=ar("سجل النظام المنسق"),
                      title_font=FONT if FONT else "Roboto",
                      title_color=COLOR_GOLD_DARK, title_size=dp(16),
                      content=content, size_hint=(0.95, 0.92),
                      background_color=COLOR_BG_SURFACE,
                      separator_color=COLOR_GOLD)
        def do_edit(_):
            popup.dismiss()
            APP_STATE.selected_rows.clear()
            APP_STATE.selected_rows[hs_code] = row
            if self.sm:
                self.sm.current = "edit"
        btn_edit.bind(on_press=do_edit)
        btn_versions.bind(on_press=lambda x: (popup.dismiss(),
                                              self.show_versions(hs_code)))
        btn_del.bind(on_press=lambda x: (popup.dismiss(),
                                         self.confirm_delete(hs_code)))
        btn_close.bind(on_press=popup.dismiss)
        popup.open()

    def show_versions(self, hs_code):
        versions = get_all_versions(hs_code)
        cat = get_catalog(hs_code)
        item_name = cat["item_name"] if cat and cat["item_name"] else "—"
        fee_category = cat["fee_category"] if cat and cat["fee_category"] else "—"
        content = BoxLayout(orientation='vertical', spacing=dp(8), padding=dp(12))
        add_dark_bg(content, COLOR_BG_SURFACE)
        content.add_widget(make_section_title(
            f"📜  سجل النسخ ({len(versions)})  —  {hs_code}"))
        info_box = BoxLayout(size_hint_y=None, height=dp(54),
                             padding=dp(8), spacing=dp(4))
        add_bordered_bg(info_box, COLOR_BG_ELEVATED, COLOR_GOLD)
        info_lbl = make_label(f"📦 {item_name}\n💰 فئة الرسم: {fee_category}",
                              halign='right', valign='middle',
                              color=COLOR_GOLD_DARK, font_size=dp(12))
        info_lbl.bind(size=lambda s, v: setattr(s, 'text_size', v))
        info_box.add_widget(info_lbl)
        content.add_widget(info_box)
        scroll = ScrollView(bar_width=dp(4))
        grid = GridLayout(cols=1, spacing=dp(10), size_hint_y=None, padding=dp(4))
        grid.bind(minimum_height=grid.setter('height'))
        for v in versions:
            is_current = (v.get("_source") == "CURRENT")
            version_num = v["version"]
            change_type = v.get("change_type", "") if not is_current else ""
            card = BoxLayout(orientation='vertical', size_hint_y=None,
                             height=dp(230), padding=dp(12), spacing=dp(6))
            add_bordered_bg(card,
                            (0.94, 1.0, 0.94, 1) if is_current else COLOR_BG_ELEVATED,
                            COLOR_SUCCESS if is_current else COLOR_BORDER_SOFT)
            if is_current:
                status = "🟢 النسخة الحالية"
                color_status = COLOR_SUCCESS
            else:
                type_ar = {
                    "UPDATE": "تحديث", "FIX_BEFORE": "قبل تصحيح",
                    "DELETE": "حذف", "ARCHIVED": "مؤرشف",
                    "DUPLICATE_ARCHIVED": "مكرر مؤرشف", "RESTORE_REPLACE": "استرجاع",
                }.get(change_type, change_type)
                status = f"⚪ نسخة مؤرشفة ({type_ar})"
                color_status = COLOR_TEXT_MUTED
            top_line = make_label(f"{status}   |   🏷️ نسخة {version_num}",
                                  size_hint_y=None, height=dp(28),
                                  halign='right', valign='middle',
                                  color=color_status, font_size=dp(15), bold=True)
            top_line.bind(size=lambda s, val: setattr(s, 'text_size', val))
            card.add_widget(top_line)
            created = v.get("created_at") or '—'
            card.add_widget(self._mk_lbl(f"📅  إنشاء السجل: {created}",
                                          COLOR_INFO, dp(22)))
            card.add_widget(self._mk_lbl(
                f"🗓️  تاريخ تعديل الإجراء: {v.get('apply_date') or '—'}",
                COLOR_GOLD_DARK, dp(22)))
            details = (f"📝  الفئة المعدلة: {v.get('modified_category') or '—'}\n"
                       f"📊  المبيعات: {v.get('sales') or '—'}   |   "
                       f"📄  التعميم: {v.get('circular_no') or '—'}")
            body = make_label(details, size_hint_y=None, height=dp(56),
                              halign='right', valign='top',
                              color=COLOR_TEXT, font_size=dp(13))
            body.bind(size=lambda s, val: setattr(s, 'text_size', val))
            card.add_widget(body)
            card.add_widget(self._mk_lbl(
                f"🗒️  ملاحظات: {v.get('notes') or '—'}",
                COLOR_TEXT_DIM, dp(26)))
            grain_val = _row_get(v, GRAIN_FEE_COL) or _row_get(v, "grain_fee")
            card.add_widget(self._mk_lbl(
                f"🌾  رسوم الحبوب: {grain_val or '—'}",
                COLOR_SUCCESS, dp(26)))
            grid.add_widget(card)
        scroll.add_widget(grid)
        content.add_widget(scroll)
        btn_close = make_button("✕ إغلاق", size_hint_y=None, height=dp(48),
                                background_color=COLOR_BG_ELEVATED,
                                color=COLOR_TEXT_DIM, bold=True)
        content.add_widget(btn_close)
        popup = Popup(title=ar("سجل النسخ السابقة"),
                      title_font=FONT if FONT else "Roboto",
                      title_color=COLOR_GOLD_DARK, title_size=dp(16),
                      content=content, size_hint=(0.95, 0.92),
                      background_color=COLOR_BG_SURFACE,
                      separator_color=COLOR_GOLD)
        btn_close.bind(on_press=popup.dismiss)
        popup.open()

    def _mk_lbl(self, text, color, height):
        lbl = make_label(text, size_hint_y=None, height=height,
                         halign='right', valign='middle',
                         color=color, font_size=dp(12))
        lbl.bind(size=lambda s, v: setattr(s, 'text_size', v))
        return lbl

    def confirm_delete(self, hs_code):
        content = BoxLayout(orientation='vertical', spacing=dp(12), padding=dp(18))
        add_dark_bg(content, COLOR_BG_SURFACE)
        lbl = make_label(
            f"🗑️  حذف النسخة الحالية للرمز  {hs_code}  ؟\n"
            f"↩  سيتم استرجاع النسخة السابقة إن وُجدت\n"
            f"📌 الوصف والفئة الأساسية لن يتأثرا",
            size_hint_y=None, height=dp(90),
            halign='center', valign='middle',
            color=COLOR_TEXT, font_size=dp(13))
        lbl.bind(size=lambda s, v: setattr(s, 'text_size', v))
        content.add_widget(lbl)
        btns = BoxLayout(size_hint_y=None, height=dp(52), spacing=dp(10))
        yes = make_button("🗑️ نعم، احذف", background_color=COLOR_DANGER,
                          color=COLOR_BG_SURFACE, bold=True)
        no = make_button("↩ إلغاء", background_color=COLOR_BG_ELEVATED,
                         color=COLOR_TEXT_DIM, bold=True)
        btns.add_widget(yes)
        btns.add_widget(no)
        content.add_widget(btns)
        popup = Popup(title=ar("تأكيد الحذف"),
                      title_font=FONT if FONT else "Roboto",
                      title_color=COLOR_GOLD_DARK, title_size=dp(16),
                      content=content, size_hint=(0.85, 0.42),
                      background_color=COLOR_BG_SURFACE,
                      separator_color=COLOR_GOLD)
        def do_delete(*a):
            popup.dismiss()
            ok = delete_item(hs_code)
            if ok:
                show_popup_msg("نجاح", f"✅ تم حذف النسخة الحالية للرمز {hs_code}")
            else:
                show_popup_msg("خطأ", "❌ فشل الحذف")
            self.show_all()
        yes.bind(on_press=do_delete)
        no.bind(on_press=popup.dismiss)
        popup.open()