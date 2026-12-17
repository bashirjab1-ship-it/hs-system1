# -*- coding: utf-8 -*-
"""جدول عرض النتائج — ارتفاع ثابت للصفوف مع احتواء تلقائي للنصوص الطويلة"""

from kivy.uix.recycleview import RecycleView
from kivy.uix.recycleview.views import RecycleDataViewBehavior
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.label import Label
from kivy.uix.checkbox import CheckBox
from kivy.uix.scrollview import ScrollView
from kivy.metrics import dp
from kivy.graphics import Color, Rectangle, Line, RoundedRectangle
from kivy.properties import (
    StringProperty, NumericProperty, BooleanProperty,
)
from kivy.lang import Builder

from config import (
    COLOR_BG_SURFACE, COLOR_BG_ELEVATED, COLOR_BORDER, COLOR_BORDER_SOFT,
    COLOR_GOLD, COLOR_GOLD_SOFT, COLOR_GOLD_DARK,
    COLOR_TEXT, COLOR_TEXT_DIM, COLOR_TEXT_MUTED,
    COLOR_SUCCESS, COLOR_DANGER, COLOR_INFO, COLOR_WARNING,
    COLOR_PRIMARY, COLOR_ROW, COLOR_ROW_ALT, GRAIN_FEE_COL,
)
from utils import make_label, ar, FONT


# ═══════════════════════════════════════════════════════════
# ★ الثوابت — ارتفاع ثابت للصفوف
# ═══════════════════════════════════════════════════════════
ROW_HEIGHT = dp(80)          # ارتفاع ثابت لكل صف

COL_WEIGHTS = {
    'check': 0.08,
    'code':  0.22,
    'name':  0.40,
    'ver':   0.12,
    'circ':  0.18,
}


# ═══════════════════════════════════════════════════════════
# رأس الجدول
# ═══════════════════════════════════════════════════════════
class TableHeader(BoxLayout):
    def __init__(self, on_sort=None, **kw):
        super().__init__(**kw)
        self.orientation = 'horizontal'
        self.size_hint_y = None
        self.height = dp(38)
        self.spacing = 0
        self.padding = [dp(2), dp(2), dp(2), dp(2)]
        self._on_sort = on_sort
        self._sort_key = None
        self._sort_asc = True

        with self.canvas.before:
            Color(*COLOR_GOLD_SOFT)
            self._bg = RoundedRectangle(pos=self.pos, size=self.size, radius=[dp(8)])
            Color(*COLOR_GOLD_DARK)
            self._bd = Line(rounded_rectangle=(*self.pos, *self.size, dp(8)), width=1.2)
        self.bind(pos=self._upd, size=self._upd)

        self.columns = [
            ("_check",     "☑",         COL_WEIGHTS['check'], False),
            ("hs_code",    "الرمز",     COL_WEIGHTS['code'],  True),
            ("item_name",  "الصنف",     COL_WEIGHTS['name'],  True),
            ("version",    "النسخة",    COL_WEIGHTS['ver'],   True),
            ("circular_no","التعميم",   COL_WEIGHTS['circ'],  True),
        ]

        for key, title, weight, sortable in self.columns:
            lbl = make_label(
                title,
                halign='center', valign='middle',
                color=COLOR_GOLD_DARK, font_size=dp(12), bold=True,
                size_hint_x=weight,
            )
            lbl.bind(size=lambda s, v: setattr(s, 'text_size', v))
            lbl._col_key = key
            lbl._sortable = sortable
            lbl._base_text = title
            if sortable:
                lbl.bind(on_touch_down=self._on_header_touch)
            self.add_widget(lbl)

    def _upd(self, inst, _v):
        self._bg.pos = self.pos
        self._bg.size = self.size
        self._bd.rounded_rectangle = (*self.pos, *self.size, dp(8))

    def _on_header_touch(self, lbl, touch):
        if not lbl.collide_point(*touch.pos):
            return False
        if not self._on_sort:
            return False
        if self._sort_key == lbl._col_key:
            self._sort_asc = not self._sort_asc
        else:
            self._sort_key = lbl._col_key
            self._sort_asc = True
        self._update_sort_arrows()
        self._on_sort(self._sort_key, self._sort_asc)
        return True

    def _update_sort_arrows(self):
        for child in self.children:
            key = getattr(child, '_col_key', None)
            base = getattr(child, '_base_text', '')
            if not getattr(child, '_sortable', False):
                child.text = ar(base) if base else base
                continue
            if key == self._sort_key:
                arrow = '▲' if self._sort_asc else '▼'
                child.text = ar(f"{base} {arrow}")
            else:
                child.text = ar(base) if base else base


# ═══════════════════════════════════════════════════════════
# خلية نصية قابلة للتمرير (للنصوص الطويلة)
# ═══════════════════════════════════════════════════════════
class ScrollableCell(ScrollView):
    def __init__(self, halign='right', color=COLOR_TEXT, bold=False, **kw):
        super().__init__(**kw)
        self.do_scroll_x = False
        self.do_scroll_y = True
        self.bar_width = dp(2)           # شريط تمرير رفيع جداً
        self.bar_color = (0.6, 0.6, 0.6, 0.4)
        self.bar_inactive_color = (0.6, 0.6, 0.6, 0.1)

        self.lbl = Label(
            text="",
            halign=halign, valign='top',
            color=color,
            bold=bold,
            font_size=dp(13),
            size_hint_y=None,
            shorten=False,
        )
        if FONT:
            self.lbl.font_name = FONT

        # اجعل النص يلتف ويزداد طوله تلقائياً
        self.lbl.bind(
            width=lambda s, w: setattr(s, 'text_size', (w, None)))
        self.lbl.bind(
            texture_size=lambda s, ts: setattr(s, 'height', ts[1]))

        self.add_widget(self.lbl)

    @property
    def text(self):
        return self.lbl.text

    @text.setter
    def text(self, value):
        self.lbl.text = value or ""

    def set_color(self, color):
        self.lbl.color = color


# ═══════════════════════════════════════════════════════════
# صف الجدول — ارتفاع ثابت + خلايا قابلة للتمرير
# ═══════════════════════════════════════════════════════════
class TableRow(RecycleDataViewBehavior, BoxLayout):
    index = NumericProperty(0)
    selected = BooleanProperty(False)
    row_data = None
    hs_code = StringProperty("")
    item_name = StringProperty("")
    version_text = StringProperty("")
    circular_text = StringProperty("")
    is_modified = BooleanProperty(False)
    no_name = BooleanProperty(False)
    is_even = BooleanProperty(False)
    on_row_click = None
    on_check_toggle = None

    def __init__(self, **kw):
        super().__init__(**kw)
        self.orientation = 'horizontal'
        self.size_hint_y = None
        self.height = ROW_HEIGHT
        self.spacing = 0
        self.padding = [dp(2), dp(4), dp(2), dp(4)]

        with self.canvas.before:
            Color(*COLOR_ROW)
            self._bg = Rectangle(pos=self.pos, size=self.size)
            Color(*COLOR_BORDER)
            self._line = Line(points=[], width=1.0)

        self.bind(pos=self._upd_bg, size=self._upd_bg)

        # CheckBox
        self.check_btn = CheckBox(
            size_hint_x=COL_WEIGHTS['check'],
            color=COLOR_GOLD_DARK,
            active=False,
        )
        self.check_btn.row_ref = self
        self.check_btn.bind(active=self._on_check_change)
        self.add_widget(self.check_btn)

        # ★ خلية الرمز (نص عادي — لا يحتاج تمرير)
        self.code_lbl = self._make_plain_cell(
            COL_WEIGHTS['code'], bold=True, color=COLOR_GOLD_DARK, halign='center')
        self.add_widget(self.code_lbl)

        # ★ خلية الصنف: قابلة للتمرير (للنصوص الطويلة)
        self.name_box = BoxLayout(size_hint_x=COL_WEIGHTS['name'])
        self.name_cell = ScrollableCell(
            halign='right', color=COLOR_TEXT, bold=False,
            size_hint=(1, 1))
        self.name_box.add_widget(self.name_cell)
        self.add_widget(self.name_box)

        # ★ خلية النسخة (نص عادي)
        self.version_lbl = self._make_plain_cell(
            COL_WEIGHTS['ver'], bold=False, color=COLOR_TEXT_MUTED, halign='center')
        self.add_widget(self.version_lbl)

        # ★ خلية التعميم: قابلة للتمرير
        self.circ_box = BoxLayout(size_hint_x=COL_WEIGHTS['circ'])
        self.circ_cell = ScrollableCell(
            halign='right', color=COLOR_TEXT_DIM, bold=False,
            size_hint=(1, 1))
        self.circ_box.add_widget(self.circ_cell)
        self.add_widget(self.circ_box)

        # ربط النقر على الخلايا (باستثناء خلايا التمرير لتجنب التعارض)
        for w in (self.code_lbl, self.version_lbl):
            w.bind(on_touch_down=self._on_cell_touch)

    def _make_plain_cell(self, weight, bold=False, color=COLOR_TEXT, halign='center'):
        lbl = Label(
            text="",
            halign=halign, valign='middle',
            color=color, font_size=dp(13),
            bold=bold,
            size_hint_x=weight,
            shorten=False,
        )
        if FONT:
            lbl.font_name = FONT
        lbl.bind(size=lambda s, v: setattr(s, 'text_size', (v[0] - dp(8), None)))
        return lbl

    def _upd_bg(self, *a):
        self._bg.pos = self.pos
        self._bg.size = self.size
        self._line.points = [
            self.x + dp(2), self.y,
            self.x + self.width - dp(2), self.y,
        ]

    def _paint_bg(self):
        if self.selected:
            bg_color = (0.85, 0.93, 1.0, 1)
        elif self.no_name:
            bg_color = (1.0, 0.94, 0.94, 1)
        elif self.is_modified:
            bg_color = (0.92, 0.96, 1.0, 1) if self.is_even else (0.96, 0.98, 1.0, 1)
        else:
            bg_color = COLOR_ROW if self.is_even else COLOR_ROW_ALT

        self.canvas.before.clear()
        with self.canvas.before:
            Color(*bg_color)
            self._bg = Rectangle(pos=self.pos, size=self.size)
            Color(*COLOR_BORDER)
            self._line = Line(
                points=[
                    self.x + dp(2), self.y,
                    self.x + self.width - dp(2), self.y,
                ],
                width=1.0,
            )

    def _on_check_change(self, checkbox, is_active):
        self.selected = is_active
        if self.on_check_toggle:
            self.on_check_toggle(self, is_active)

    def _on_cell_touch(self, lbl, touch):
        if not lbl.collide_point(*touch.pos):
            return False
        if self.on_row_click and self.row_data is not None:
            self.on_row_click(self.row_data)
            return True
        return False

    def refresh_view_attrs(self, rv, index, data):
        self.index = index
        self.row_data = data.get('row')
        self.hs_code = data.get('hs_code', '')
        self.item_name = data.get('item_name', '')
        self.version_text = data.get('version_text', '')
        self.circular_text = data.get('circular_text', '')
        self.is_modified = data.get('is_modified', False)
        self.no_name = data.get('no_name', False)
        self.is_even = (index % 2 == 0)
        self.on_row_click = data.get('on_row_click')
        self.on_check_toggle = data.get('on_check_toggle')

        self.code_lbl.text = self.hs_code
        
        if self.no_name:
            self.name_cell.text = ar("بدون وصف")
            self.name_cell.set_color(COLOR_DANGER)
        else:
            self.name_cell.text = ar(self.item_name)
            self.name_cell.set_color(COLOR_TEXT)
            
        self.version_lbl.text = self.version_text
        self.circ_cell.text = ar(self.circular_text)

        # ★ ارتفاع ثابت دائماً
        self.height = ROW_HEIGHT

        is_sel = bool(data.get('selected', False))
        self.check_btn.active = is_sel
        self.selected = is_sel

        self._paint_bg()
        self._upd_bg()
        return super().refresh_view_attrs(rv, index, data)


# ═══════════════════════════════════════════════════════════
# KV
# ═══════════════════════════════════════════════════════════
KV_RESULT_TABLE = '''
<ResultTable>:
    viewclass: 'TableRow'
    scroll_type: ['bars', 'content']
    bar_width: dp(4)
    RecycleBoxLayout:
        orientation: 'vertical'
        default_size_hint: 1, None
        default_size: None, dp(80)
        size_hint_y: None
        height: self.minimum_height
        spacing: 0
'''

Builder.load_string(KV_RESULT_TABLE)


# ═══════════════════════════════════════════════════════════
# ResultTable
# ═══════════════════════════════════════════════════════════
class ResultTable(RecycleView):
    def __init__(self, on_row_click=None, on_check_toggle=None, **kw):
        super().__init__(**kw)
        self.on_row_click_cb = on_row_click
        self.on_check_toggle_cb = on_check_toggle
        self._all_rows = []
        self._sort_key = None
        self._sort_asc = True
        self._adapter = None

    def set_rows(self, rows, adapter):
        self._all_rows = list(rows)
        self._adapter = adapter
        self._rebuild_view()

    def _rebuild_view(self):
        if self._adapter is None:
            return
        rows = self._all_rows
        if self._sort_key:
            def sort_val(r):
                v = r.get(self._sort_key) if hasattr(r, 'get') else None
                return str(v).lower() if v is not None else ""
            rows = sorted(rows, key=sort_val, reverse=not self._sort_asc)

        data = []
        for r in rows:
            d = self._adapter(r)
            d['on_row_click'] = self.on_row_click_cb
            d['on_check_toggle'] = self.on_check_toggle_cb
            d['height'] = ROW_HEIGHT
            data.append(d)

        self.data = data

    def apply_sort(self, key, ascending):
        self._sort_key = key
        self._sort_asc = ascending
        self._rebuild_view()

    def clear_rows(self):
        self._all_rows = []
        self.data = []

    def get_selected_rows(self):
        return [d['row'] for d in self.data if d.get('selected')]

    def set_all_selected(self, selected):
        for d in self.data:
            d['selected'] = selected
        self.refresh_from_data()

    def clear_selection(self):
        self.set_all_selected(False)


# ═══════════════════════════════════════════════════════════
# ResultsTableContainer
# ═══════════════════════════════════════════════════════════
class ResultsTableContainer(BoxLayout):
    def __init__(self, on_row_click=None, on_check_toggle=None, **kw):
        super().__init__(**kw)
        self.orientation = 'vertical'
        self.spacing = 0
        self.padding = 0

        self.table = ResultTable(
            on_row_click=on_row_click,
            on_check_toggle=on_check_toggle,
            size_hint_y=1,
        )

        self.header = TableHeader(on_sort=self._on_sort)

        self.add_widget(self.header)
        self.add_widget(self.table)

    def _on_sort(self, key, ascending):
        t = self.table
        if not t._all_rows:
            return
        try:
            if key == 'hs_code':
                t._all_rows.sort(
                    key=lambda r: str(r.get('hs_code') if hasattr(r, 'get') else r['hs_code']).lower(),
                    reverse=not ascending)
            elif key == 'item_name':
                t._all_rows.sort(
                    key=lambda r: str((r.get('item_name') if hasattr(r, 'get') else '') or '').lower(),
                    reverse=not ascending)
            elif key == 'version':
                t._all_rows.sort(
                    key=lambda r: (r.get('version') if hasattr(r, 'get') else 0) or 0,
                    reverse=not ascending)
            elif key == 'circular_no':
                t._all_rows.sort(
                    key=lambda r: str((r.get('circular_no') if hasattr(r, 'get') else '') or '').lower(),
                    reverse=not ascending)
            t._sort_key = key
            t._sort_asc = ascending
            t._rebuild_view()
        except Exception as e:
            print("sort error:", e)


# ✅ تسجيل TableRow
from kivy.factory import Factory
Factory.register('TableRow', cls=TableRow)