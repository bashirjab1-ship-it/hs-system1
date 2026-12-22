# -*- coding: utf-8 -*-
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from kivy.app import App
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.screenmanager import ScreenManager, Screen
from kivy.uix.textinput import TextInput
from kivy.metrics import dp
from kivy.core.window import Window
from kivy.clock import Clock
from kivy.utils import platform

from config import COLOR_BG_APP
from database import init_db
from widgets import AppBar, TabBar
from ui_search import SearchScreen
from ui_edit import EditScreen


class FocusKeeper:
    def __init__(self):
        self._per_screen = {}
        self._first_visit = set()

    def remember(self, screen, textinput):
        if screen and textinput:
            self._per_screen[screen.name] = textinput

    def restore(self, screen):
        if screen.name not in self._first_visit:
            self._first_visit.add(screen.name)
            return
        ti = self._per_screen.get(screen.name)
        if ti is None or not ti.parent:
            return
        def _do(dt):
            try:
                ti.focus = True
            except Exception as e:
                print("FocusKeeper.restore:", e)
        Clock.schedule_once(_do, 0.2)

    def clear(self, screen_name):
        self._per_screen.pop(screen_name, None)


class HSApp(App):
    def on_start(self):
        """طلب الصلاحيات عند بدء التطبيق (Android)"""
        if platform == "android":
            try:
                from android.permissions import request_permissions, Permission
                request_permissions([
                    Permission.READ_EXTERNAL_STORAGE,
                    Permission.WRITE_EXTERNAL_STORAGE,
                    Permission.MANAGE_EXTERNAL_STORAGE,
                ])
            except Exception as e:
                print("⚠️ request_permissions:", e)

    def build(self):
        Window.clearcolor = COLOR_BG_APP
        Window.softinput_mode = "below_target"
        init_db()

        self.focus_keeper = FocusKeeper()

        root = BoxLayout(orientation='vertical')
        sm = ScreenManager()

        search_screen = SearchScreen(name="search")
        edit_screen = EditScreen(name="edit")
        search_screen.sm = sm
        edit_screen.sm = sm
        sm.add_widget(search_screen)
        sm.add_widget(edit_screen)

        appbar = AppBar(title="نظام الرموز المنسقة",
                        subtitle="إدارة الرسوم الجمركية والرموز")
        appbar.btn_add_new.bind(on_press=search_screen.goto_add_new)
        tabs = TabBar(sm)

        def _bind_all_inputs(*args):
            for screen in sm.screens:
                for w in screen.walk():
                    if isinstance(w, TextInput) and not getattr(w, '_focus_bound', False):
                        w._focus_bound = True
                        w.bind(focus=lambda inst, val, s=screen:
                               self._on_input_focus(s, inst, val))

        Clock.schedule_once(_bind_all_inputs, 0.3)

        def on_screen_change(inst, value):
            _bind_all_inputs()
            tabs.update_highlight(value)
            if value == "edit":
                edit_screen.refresh_from_state()
            elif value == "search":
                try:
                    count = len(search_screen.results.data)
                except Exception:
                    count = 0
                search_screen.update_count(count)
            new_screen = sm.get_screen(value)
            self.focus_keeper.restore(new_screen)

        sm.bind(current=on_screen_change)

        root.add_widget(appbar)
        root.add_widget(sm)
        root.add_widget(tabs)
        return root

    def _on_input_focus(self, screen, instance, value):
        if value:
            self.focus_keeper.remember(screen, instance)

    def on_pause(self):
        if self.root:
            for w in self.root.walk():
                if isinstance(w, TextInput) and w.focus:
                    cur = w
                    while cur and not isinstance(cur, Screen):
                        cur = cur.parent
                    if cur:
                        self.focus_keeper.remember(cur, w)
                    break
        return True

    def on_resume(self):
        try:
            sm = None
            for child in self.root.children:
                if isinstance(child, ScreenManager):
                    sm = child
                    break
            if sm:
                cur = sm.get_screen(sm.current)
                self.focus_keeper.restore(cur)
        except Exception as e:
            print("on_resume:", e)
        return True


if __name__ == "__main__":
    HSApp().run()
