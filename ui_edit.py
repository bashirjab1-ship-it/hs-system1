# -*- coding: utf-8 -*-
"""شاشة الإدخال / التعديل / التصحيح"""

from kivy.uix.boxlayout import BoxLayout
from kivy.uix.gridlayout import GridLayout
from kivy.uix.scrollview import ScrollView
from kivy.uix.screenmanager import Screen
from kivy.metrics import dp
from kivy.clock import Clock

from config import (
    APP_STATE, GRAIN_FEE_COL, EDITABLE_FIELDS,
    COLOR_BG_APP, COLOR_BG_PANEL, COLOR_BORDER,
    COLOR_GOLD, COLOR_READONLY, COLOR_READONLY_TXT,
    COLOR_GREEN, COLOR_ORANGE, COLOR_TEXT_DIM,
)
from utils import (
    ar, make_label, make_input, make_button,
    add_dark_bg, add_bordered_bg, show_popup_msg,
)
from database import (
    get_catalog, get_next_version, get_item_name,
    hs_code_exists,                       # ✅ جديد
)
from archive import (
    save_new_or_new_version, update_in_place,
    bulk_save_versions, bulk_update_in_place,
    rename_hs_code,                       # ✅ جديد
)


class EditScreen(Screen):
    READONLY_IN_EDIT = ("hs_code",)

    FIELDS_DEF = [
        ("hs_code",              "🔖 رمز النظام",                 False),
        ("item_name",            "📦 الصنف",                      False),
        ("fee_category",         "💰 فئة الرسم",                  False),
        ("modified_category",    "📝 الفئة المعدلة",              False),
        ("sales",                "📊 المبيعات",                   False),
        ("tax_mechanism",        "⚙️ نوع الآلية",                 False),
        ("circular_no",          "📄 رقم التعميم",                False),
        ("apply_date",           "📅 تاريخ تعديل الإجراء الحالي",  False),
        ("notes",                "🗒️ ملاحظات",                    False),
        ("exempt_goods",         "🚫 السلع المستثناة",            False),
        (GRAIN_FEE_COL,          "🌾 رسوم مؤسسة الحبوب 1%",       False),
    ]

    def __init__(self, **kw):
        super().__init__(**kw)
        self.sm = None
        self.fields = {}
        self.mode = "idle"
        self._last_focused_field = None

        root = BoxLayout(orientation='vertical', padding=dp(3), spacing=dp(4))
        add_dark_bg(root, COLOR_BG_APP)

        # ─── شريط العنوان ───
        title_bar = BoxLayout(size_hint_y=None, height=dp(32))
        add_bordered_bg(title_bar, (0.16, 0.19, 0.27, 1), COLOR_BORDER)
        self.mode_lbl = make_label("🆕  إضافة رمز جديد",
                                   halign='center', valign='middle',
                                   color=COLOR_GOLD, font_size=dp(15), bold=True)
        self.mode_lbl.bind(size=lambda s, v: setattr(s, 'text_size', v))
        title_bar.add_widget(self.mode_lbl)
        root.add_widget(title_bar)

        top_scroll = ScrollView(size_hint_y=1)
        top_scroll.bar_width = dp(4)

        top_content = BoxLayout(orientation='vertical', spacing=dp(2),
                                size_hint_y=None, padding=0)
        top_content.bind(minimum_height=top_content.setter('height'))

        N_ROWS = (len(self.FIELDS_DEF) + 2) // 3
        ROW_H = dp(52)
        ROW_SPACING = dp(2)
        GRID_H = N_ROWS * ROW_H + (N_ROWS - 1) * ROW_SPACING

        form_panel = BoxLayout(orientation='vertical',
                               size_hint_y=None, height=GRID_H + dp(6),
                               padding=dp(2), spacing=0)
        add_bordered_bg(form_panel, COLOR_BG_PANEL, COLOR_BORDER)

        form = GridLayout(cols=3, spacing=ROW_SPACING,
                          size_hint_y=None, height=GRID_H)
        form.bind(minimum_height=form.setter('height'))

        for key, label, ro in self.FIELDS_DEF:
            col = BoxLayout(orientation='vertical', spacing=0,
                            size_hint_y=None, height=ROW_H)
            lbl = make_label(label, size_hint_y=None, height=dp(18),
                             halign='center', valign='middle',
                             color=COLOR_GOLD, font_size=dp(11), bold=True)
            lbl.bind(size=lambda s, v: setattr(s, 'text_size', v))
            col.add_widget(lbl)

            ti = make_input("", multiline=False,
                            size_hint_y=None, height=dp(34), readonly=ro)
            ti.padding = [dp(4), dp(4), dp(4), dp(4)]
            if ro:
                ti.background_color = COLOR_READONLY
                ti.foreground_color = COLOR_READONLY_TXT
            self.fields[key] = ti
            ti.bind(focus=self._on_field_focus)
            ti.field_key = key
            col.add_widget(ti)

            # ✅ ربط حدث الكتابة لفحص فوري (بدون أي عنصر إضافي)
            if key == "hs_code":
                ti.bind(text=self._on_hs_code_changed)

            form.add_widget(col)

        form_panel.add_widget(form)
        top_content.add_widget(form_panel)

        self.version_lbl = make_label("",
                                      size_hint_y=None, height=dp(22),
                                      halign='center', valign='middle',
                                      color=(0.6, 0.9, 1, 1), font_size=dp(12), bold=True)
        self.version_lbl.bind(size=lambda s, v: setattr(s, 'text_size', v))
        top_content.add_widget(self.version_lbl)

        btns = BoxLayout(size_hint_y=None, height=dp(44), spacing=dp(4),
                         padding=[dp(2), dp(2), dp(2), dp(2)])
        btn_save = make_button("💾 حفظ كنسخة جديدة", size_hint_x=0.34,
                               background_color=COLOR_GREEN)
        btn_fix = make_button("✏️ تصحيح مباشر", size_hint_x=0.28,
                              background_color=COLOR_ORANGE)
        btn_clear = make_button("🧹 تفريغ", size_hint_x=0.18,
                                background_color=(0.40, 0.42, 0.55, 1))
        btn_cancel = make_button("↩ رجوع للبحث", size_hint_x=0.20,
                                 background_color=(0.42, 0.42, 0.48, 1))
        btns.add_widget(btn_save)
        btns.add_widget(btn_fix)
        btns.add_widget(btn_clear)
        btns.add_widget(btn_cancel)
        top_content.add_widget(btns)

        top_scroll.add_widget(top_content)
        root.add_widget(top_scroll)

        self.selected_box = BoxLayout(orientation='vertical',
                                      size_hint_y=None, height=0,
                                      spacing=dp(2), padding=dp(6))
        add_bordered_bg(self.selected_box, (0.13, 0.16, 0.22, 1), COLOR_BORDER)

        self.selected_scroll = ScrollView(size_hint_y=None, height=0,
                                          bar_width=dp(4))
        self.selected_scroll.add_widget(self.selected_box)
        root.add_widget(self.selected_scroll)

        btn_save.bind(on_press=self.do_save)
        btn_fix.bind(on_press=self.do_fix)
        btn_clear.bind(on_press=self.do_clear)
        btn_cancel.bind(on_press=self.goto_search)

        self.add_widget(root)

    # ═══════════════════════════════════════════════════════
    # التركيز والفحص الفوري
    # ═══════════════════════════════════════════════════════
    def _on_field_focus(self, instance, value):
        if value:
            self._last_focused_field = instance.field_key

    def _get_original_hs_code(self):
        """الرمز الأصلي للسجل المحدد حالياً"""
        if APP_STATE.selected_rows:
            return next(iter(APP_STATE.selected_rows.keys()), None)
        return None

    def _on_hs_code_changed(self, instance, value):
        """
        ✅ فحص بصري فقط — لا نصوص إضافية، لا تغيير في التخطيط
        🟢 أخضر: الرمز متاح
        🔴 أحمر: الرمز مستخدم مسبقاً
        ⚪ أبيض: لا تغيير أو وضع إضافة
        """
        new_code = (value or "").strip()
        old_code = self._get_original_hs_code()

        # لم يتغير شيء أو وضع إضافة
        if not new_code or not old_code or new_code == old_code:
            instance.background_color = (1, 1, 1, 1)
            return

        # فحص التكرار (نتجاهل الأرشيف التاريخي)
        exists, _tbl = hs_code_exists(new_code, exclude_history=True)

        if exists:
            instance.background_color = (1, 0.75, 0.75, 1)   # 🔴
        else:
            instance.background_color = (0.85, 1, 0.85, 1)   # 🟢

    # ═══════════════════════════════════════════════════════
    # التنقل
    # ═══════════════════════════════════════════════════════
    def goto_search(self, *a):
        for key, ti in self.fields.items():
            if ti.focus:
                self._last_focused_field = key
                break

        if self.sm:
            self.sm.current = "search"
            try:
                search_screen = self.sm.get_screen("search")
                if hasattr(search_screen, 'refresh_after_edit'):
                    search_screen.refresh_after_edit()
            except Exception as e:
                print(f"⚠️ خطأ في إعادة البحث: {e}")

    def on_pre_enter(self):
        self.refresh_from_state()
        Clock.schedule_once(self._restore_focus, 0.15)

    def _restore_focus(self, dt):
        if not self._last_focused_field:
            return
        ti = self.fields.get(self._last_focused_field)
        if ti is None:
            return
        ti.focus = False
        Clock.schedule_once(lambda *_: setattr(ti, 'focus', True), 0.05)

    def _set_readonly_style(self, key, ro):
        ti = self.fields[key]
        ti.readonly = ro
        if ro:
            ti.background_color = COLOR_READONLY
            ti.foreground_color = COLOR_READONLY_TXT
        else:
            ti.background_color = (1, 1, 1, 1)
            ti.foreground_color = (0, 0, 0, 1)

    # ═══════════════════════════════════════════════════════
    # تحديث الحالة
    # ═══════════════════════════════════════════════════════
    def refresh_from_state(self):
        sel = APP_STATE.selected_rows
        self.selected_box.clear_widgets()

        if not sel:
            self.mode = "idle"
            self.mode_lbl.text = ar("🆕  وضع الإضافة  —  املأ الحقول ثم اضغط حفظ")
            self.selected_box.height = 0
            self.selected_scroll.height = 0
            self.version_lbl.text = ar("")
            self.clear_fields()
            for k in self.READONLY_IN_EDIT:
                self._set_readonly_style(k, False)
            return

        if len(sel) == 1:
            self.mode = "single"
            hs_code, row = next(iter(sel.items()))

            cat = get_catalog(hs_code)
            if cat:
                self.mode_lbl.text = ar(f"✏️  تعديل السجل:  {hs_code}")
            else:
                self.mode_lbl.text = ar(f"⚠️  رمز بلا وصف:  {hs_code}")

            self._build_selected_header(sel)
            self.fill_fields(row)

            # ✅ hs_code قابل للتعديل في السجل المفرد
            self._set_readonly_style("hs_code", False)
            self._set_readonly_style("item_name", False)
            self._set_readonly_style("fee_category", False)

            nxt = get_next_version(hs_code)
            self.version_lbl.text = ar(f"🏷️  سيُحفظ كـ نسخة رقم {nxt}")
            return

        # وضع التعدد
        self.mode = "multi"
        self.mode_lbl.text = ar(f"✏️  تعديل جماعي لـ {len(sel)} سجل")
        self._build_selected_header(sel)
        self.clear_fields()
        for k in self.READONLY_IN_EDIT:
            self._set_readonly_style(k, True)   # 🔒 مقفل في التعدد
        self.version_lbl.text = ar("🏷️  سيُحفظ كنسخة جديدة لكل سجل")

    def _build_selected_header(self, sel):
        self.selected_box.clear_widgets()
        title = make_label(f"📋  السجلات المحددة  ({len(sel)})",
                           size_hint_y=None, height=dp(26),
                           halign='right', valign='middle',
                           color=COLOR_GOLD, font_size=dp(13), bold=True)
        title.bind(size=lambda s, v: setattr(s, 'text_size', v))
        self.selected_box.add_widget(title)

        max_show = min(len(sel), 3)
        for i, (code, row) in enumerate(sel.items()):
            if i >= max_show:
                extra = make_label(f"   ... و {len(sel) - max_show} سجل آخر",
                                   size_hint_y=None, height=dp(22),
                                   halign='right', valign='middle',
                                   color=COLOR_TEXT_DIM, font_size=dp(12))
                extra.bind(size=lambda s, v: setattr(s, 'text_size', v))
                self.selected_box.add_widget(extra)
                break
            name = get_item_name(code)
            ver = row.get("version", 1) if hasattr(row, 'get') else 1
            line = make_label(
                f"🔖 {code}   ▸   {name}   ▸   🏷️ نسخة {ver}",
                size_hint_y=None, height=dp(24),
                halign='right', valign='middle',
                color=(0.85, 0.9, 1, 1), font_size=dp(12))
            line.bind(size=lambda s, v: setattr(s, 'text_size', v))
            self.selected_box.add_widget(line)

        total_h = dp(26) + dp(24) * min(len(sel), max_show + 1) + dp(12)
        self.selected_box.height = total_h
        self.selected_scroll.height = min(total_h + dp(6), dp(150))

    def fill_fields(self, row):
        hs_code = row.get("hs_code") if hasattr(row, 'get') else row["hs_code"]
        cat = get_catalog(hs_code)

        for key, _, _ in self.FIELDS_DEF:
            if key == "item_name":
                value = cat["item_name"] if cat and cat["item_name"] else ""
            elif key == "fee_category":
                value = cat["fee_category"] if cat and cat["fee_category"] else ""
            else:
                try:
                    value = row[key] if key in row.keys() else None
                except Exception:
                    value = None
            self.fields[key].text = str(value) if value is not None else ""

    def clear_fields(self):
        for ti in self.fields.values():
            ti.text = ""

    def _values_dict(self):
        return {f: self.fields[f].text.strip() for f in self.fields.keys()}

    def _non_empty_fields(self):
        result = {}
        for k in EDITABLE_FIELDS:
            if k in self.fields:
                val = self.fields[k].text.strip()
                if val:
                    result[k] = val
        return result

    # ═══════════════════════════════════════════════════════
    # 💾 الحفظ
    # ═══════════════════════════════════════════════════════
    def do_save(self, *a):
        if self.mode == "idle":
            hs = self.fields["hs_code"].text.strip()
            if not hs:
                show_popup_msg("تنبيه", "⚠️ أدخل رمز النظام المنسق")
                return

            # ✅ فحص التكرار قبل الإضافة
            exists, tbl = hs_code_exists(hs)
            if exists:
                show_popup_msg("خطأ",
                    f"❌ الرمز «{hs}» موجود مسبقاً في {tbl}\n"
                    f"استخدم التصحيح المباشر لتعديله.")
                return

            name = self.fields["item_name"].text.strip()
            if not name:
                show_popup_msg("تنبيه", "⚠️ أدخل وصف الصنف")
                return
            new_ver = save_new_or_new_version(hs, self._values_dict())
            if new_ver < 0:
                show_popup_msg("خطأ", "❌ فشل الحفظ")
                return
            if new_ver > 1:
                show_popup_msg("نجاح", f"✅ تم إنشاء نسخة {new_ver} للرمز {hs}")
            else:
                show_popup_msg("نجاح", f"✅ تمت إضافة الرمز {hs} (نسخة 1)")
            self.do_clear()

        elif self.mode == "single":
            old_code = next(iter(APP_STATE.selected_rows.keys()))
            new_code = self.fields["hs_code"].text.strip()

            if not new_code:
                show_popup_msg("تنبيه", "⚠️ لا يمكن ترك رمز النظام فارغاً")
                return

            # 🔁 إن غيّر الرمز → أعد التسمية أولاً
            if new_code != old_code:
                ok, msg = rename_hs_code(old_code, new_code)
                if not ok:
                    show_popup_msg("خطأ", f"❌ {msg}")
                    return
                old_code = new_code

            new_ver = save_new_or_new_version(old_code, self._values_dict())
            if new_ver < 0:
                show_popup_msg("خطأ", "❌ فشل الحفظ")
                return
            show_popup_msg("نجاح", f"✅ تم حفظ نسخة {new_ver} للرمز {old_code}")
            APP_STATE.selected_rows.clear()
            self.goto_search()

        elif self.mode == "multi":
            codes = list(APP_STATE.selected_rows.keys())
            fields_dict = self._non_empty_fields()
            if not fields_dict:
                show_popup_msg("تنبيه", "⚠️ املأ حقلاً واحداً على الأقل")
                return
            n = bulk_save_versions(codes, fields_dict)
            if n < 0:
                show_popup_msg("خطأ", "❌ فشل الحفظ الجماعي")
                return
            show_popup_msg("نجاح", f"✅ تم إنشاء نسخة جديدة لـ {n} سجل")
            APP_STATE.selected_rows.clear()
            self.goto_search()

    # ═══════════════════════════════════════════════════════
    # ✏️ التصحيح المباشر
    # ═══════════════════════════════════════════════════════
    def do_fix(self, *a):
        if self.mode == "idle":
            show_popup_msg("تنبيه", "⚠️ التصحيح المباشر متاح للسجلات المحفوظة فقط")
            return

        if self.mode == "single":
            old_code = next(iter(APP_STATE.selected_rows.keys()))
            new_code = self.fields["hs_code"].text.strip()

            if not new_code:
                show_popup_msg("تنبيه", "⚠️ لا يمكن ترك رمز النظام فارغاً")
                return

            cat = get_catalog(old_code)

            if not cat:
                new_ver = save_new_or_new_version(old_code, self._values_dict())
                if new_ver > 0:
                    show_popup_msg("نجاح", f"✅ تم إضافة الرمز {old_code} بـ v{new_ver}")
                    APP_STATE.selected_rows.clear()
                    self.goto_search()
                else:
                    show_popup_msg("خطأ", "❌ فشل الحفظ")
                return

            # 🔁 إن غيّر الرمز → أعد التسمية أولاً
            if new_code != old_code:
                ok, msg = rename_hs_code(old_code, new_code)
                if not ok:
                    show_popup_msg("خطأ", f"❌ {msg}")
                    return
                old_code = new_code

            if update_in_place(old_code, self._values_dict()):
                self._reload_updated_row(old_code)
                show_popup_msg("نجاح", f"✅ تم التصحيح المباشر للرمز {old_code}")
                APP_STATE.selected_rows.clear()
                self.goto_search()
            else:
                show_popup_msg("خطأ", "❌ فشل التصحيح")

        elif self.mode == "multi":
            codes = list(APP_STATE.selected_rows.keys())
            fields_dict = self._non_empty_fields()
            if not fields_dict:
                show_popup_msg("تنبيه", "⚠️ املأ حقلاً واحداً على الأقل")
                return
            n = bulk_update_in_place(codes, fields_dict)
            if n < 0:
                show_popup_msg("خطأ", "❌ فشل التصحيح الجماعي")
                return
            for code in codes:
                self._reload_updated_row(code)
            show_popup_msg("نجاح", f"✅ تم تصحيح {n} سجل")
            APP_STATE.selected_rows.clear()
            self.goto_search()

    def _reload_updated_row(self, hs_code):
        """إعادة تحميل البيانات المُحدَّثة بعد التصحيح"""
        try:
            from database import get_conn
            conn = get_conn()
            c = conn.cursor()
            c.execute("SELECT * FROM hs_items WHERE hs_code=?", (hs_code,))
            current = c.fetchone()
            c.execute("SELECT item_name, fee_category FROM hs_catalog WHERE hs_code=?",
                      (hs_code,))
            cat = c.fetchone()
            conn.close()

            if current:
                row = {k: current[k] for k in current.keys()}
                if cat:
                    row["item_name"] = cat["item_name"]
                    row["fee_category"] = cat["fee_category"]
                APP_STATE.selected_rows[hs_code] = row
                print(f"✅ تم إعادة تحميل {hs_code}")
        except Exception as e:
            print(f"⚠️ خطأ في _reload_updated_row: {e}")

    def do_clear(self, *a):
        self.clear_fields()
        if self.mode == "idle":
            for k in self.READONLY_IN_EDIT:
                self._set_readonly_style(k, False)