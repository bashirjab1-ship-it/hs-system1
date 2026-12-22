# -*- coding: utf-8 -*-
"""الإعدادات والثوابت العامة للنظام"""

import os
from kivy.utils import platform

# ===================== المسارات الآمنة =====================
if platform == "android":
    try:
        from android.storage import app_storage_path
        BASE_DIR = app_storage_path()
    except Exception:
        BASE_DIR = os.path.expanduser("~")
else:
    BASE_DIR = os.path.join(os.path.expanduser("~"), "hs_system")

DB_DIR = os.path.join(BASE_DIR, "hs_system")
os.makedirs(DB_DIR, exist_ok=True)
DB_NAME = os.path.join(DB_DIR, "hs_database.db")

# ===================== الخطوط (مضمّنة في APK) =====================
FONT_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "fonts")
ARABIC_FONT_REGULAR = os.path.join(FONT_DIR, "Amiri-Regular.ttf")
ARABIC_FONT_BOLD = os.path.join(FONT_DIR, "Amiri-Bold.ttf")

if not os.path.exists(ARABIC_FONT_REGULAR):
    ARABIC_FONT_REGULAR = ARABIC_FONT_BOLD

FONT = None

# ===================== قاعدة البيانات =====================
GRAIN_FEE_COL = "رسوم مؤسسة الحبوب 1%"

EDITABLE_FIELDS = [
    "modified_category", "sales", "tax_mechanism", "circular_no",
    "notes", "apply_date", "exempt_goods", GRAIN_FEE_COL,
]

CATALOG_FIELDS = ["item_name", "fee_category"]

# ===================== لوحة الألوان =====================
COLOR_BG_APP = (0.96, 0.95, 0.92, 1)
COLOR_BG_SURFACE = (1.00, 1.00, 1.00, 1)
COLOR_BG_ELEVATED = (0.98, 0.97, 0.95, 1)
COLOR_BG_PANEL = (0.97, 0.96, 0.93, 1)
COLOR_BG_POPUP = (1.00, 1.00, 1.00, 1)

COLOR_BORDER = (0.78, 0.68, 0.45, 1)
COLOR_BORDER_SOFT = (0.88, 0.86, 0.82, 1)

COLOR_GOLD = (0.72, 0.58, 0.28, 1)
COLOR_GOLD_SOFT = (0.86, 0.74, 0.48, 1)
COLOR_GOLD_DARK = (0.50, 0.38, 0.18, 1)

COLOR_TEXT = (0.15, 0.14, 0.12, 1)
COLOR_TEXT_DIM = (0.38, 0.36, 0.32, 1)
COLOR_TEXT_MUTED = (0.58, 0.56, 0.52, 1)

COLOR_PRIMARY = (0.65, 0.50, 0.22, 1)
COLOR_PRIMARY_DARK = (0.42, 0.32, 0.14, 1)

COLOR_SUCCESS = (0.20, 0.62, 0.42, 1)
COLOR_DANGER = (0.85, 0.30, 0.30, 1)
COLOR_WARNING = (0.95, 0.62, 0.20, 1)
COLOR_INFO = (0.20, 0.50, 0.80, 1)

COLOR_ROW = (1.00, 1.00, 1.00, 1)
COLOR_ROW_ALT = (0.97, 0.95, 0.91, 1)

COLOR_READONLY = (0.94, 0.93, 0.90, 1)
COLOR_READONLY_TXT = (0.30, 0.28, 0.25, 1)

COLOR_TAB_ACTIVE = (0.72, 0.58, 0.28, 1)
COLOR_TAB_INACTIVE = (0.88, 0.86, 0.82, 1)

COLOR_MISSING = (0.95, 0.75, 0.72, 1)
COLOR_HIGHLIGHT = (0.90, 0.82, 0.60, 1)

COLOR_LABEL_BG = COLOR_BG_ELEVATED
COLOR_GREEN = COLOR_SUCCESS
COLOR_RED = COLOR_DANGER
COLOR_ORANGE = COLOR_WARNING
COLOR_BLUE = COLOR_INFO
COLOR_BLUE_DARK = COLOR_PRIMARY_DARK


# ===================== الحالة المشتركة =====================
class AppState:
    selected_rows = {}


APP_STATE = AppState()