# -*- coding: utf-8 -*-
"""التطبيق الرئيسي وربط الشاشات"""

from kivy.app import App
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.screenmanager import ScreenManager
from kivy.core.window import Window

from config import COLOR_BG_APP
from database import init_db
from widgets import AppBar, TabBar
from ui_search import SearchScreen
from ui_edit import EditScreen


class HSApp(App):
    def build(self):
        Window.clearcolor = COLOR_BG_APP
        Window.softinput_mode = "below_target"
        init_db()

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

        def on_screen_change(inst, value):
            tabs.update_highlight(value)
            if value == "edit":
                edit_screen.refresh_from_state()
            elif value == "search":
                search_screen.update_count(len(search_screen.results.children))
        sm.bind(current=on_screen_change)

        root.add_widget(appbar)
        root.add_widget(sm)
        root.add_widget(tabs)

        return root