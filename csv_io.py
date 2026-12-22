# -*- coding: utf-8 -*-
"""استيراد وتصدير قاعدة البيانات بصيغة CSV"""

import csv
import os
import sqlite3

from config import (
    DB_NAME, GRAIN_FEE_COL, EDITABLE_FIELDS,
)
from database import get_conn
from utils import normalize_arabic


# ═══════════════════════════════════════════════════════
# أعمدة CSV
# ═══════════════════════════════════════════════════════
CSV_COLUMNS = [
    "hs_code",
    "item_name",
    "fee_category",
    "modified_category",
    "sales",
    "tax_mechanism",
    "circular_no",
    "notes",
    "apply_date",
    "exempt_goods",
    GRAIN_FEE_COL,
    "version",
    "is_modified",
    "created_at",
    "updated_at",
]


# ═══════════════════════════════════════════════════════
# التصدير
# ═══════════════════════════════════════════════════════
def export_to_csv(file_path):
    """
    يصدّر كل السجلات (hs_catalog LEFT JOIN hs_items) إلى CSV.
    - يستخدم utf-8-sig ليفتح بشكل صحيح في Excel.
    - يرجع (True, عدد الصفوف) أو (False, رسالة خطأ).
    """
    try:
        conn = get_conn()
        c = conn.cursor()

        sql = f"""
            SELECT
                cat.hs_code                          AS hs_code,
                COALESCE(cat.item_name, '')          AS item_name,
                COALESCE(cat.fee_category, '')       AS fee_category,
                COALESCE(it.modified_category, '')   AS modified_category,
                COALESCE(it.sales, '')               AS sales,
                COALESCE(it.tax_mechanism, '')       AS tax_mechanism,
                COALESCE(it.circular_no, '')         AS circular_no,
                COALESCE(it.notes, '')               AS notes,
                COALESCE(it.apply_date, '')          AS apply_date,
                COALESCE(it.exempt_goods, '')        AS exempt_goods,
                COALESCE(it."{GRAIN_FEE_COL}", '')   AS grain_fee,
                COALESCE(it.version, 0)              AS version,
                CASE
                    WHEN it.hs_code IS NULL THEN 0
                    ELSE 1
                END                                  AS is_modified,
                COALESCE(cat.created_at, '')         AS created_at,
                COALESCE(it.updated_at, '')          AS updated_at
            FROM hs_catalog cat
            LEFT JOIN hs_items it ON it.hs_code = cat.hs_code
            ORDER BY cat.hs_code
        """
        c.execute(sql)
        rows = c.fetchall()
        conn.close()

        with open(file_path, "w", newline="", encoding="utf-8-sig") as f:
            writer = csv.writer(f)
            writer.writerow(CSV_COLUMNS)
            for row in rows:
                writer.writerow([
                    row["hs_code"],
                    row["item_name"],
                    row["fee_category"],
                    row["modified_category"],
                    row["sales"],
                    row["tax_mechanism"],
                    row["circular_no"],
                    row["notes"],
                    row["apply_date"],
                    row["exempt_goods"],
                    row["grain_fee"],
                    row["version"],
                    row["is_modified"],
                    row["created_at"],
                    row["updated_at"],
                ])

        return True, len(rows)
    except Exception as e:
        import traceback
        traceback.print_exc()
        return False, str(e)


# ═══════════════════════════════════════════════════════
# الاستيراد (استبدال كامل)
# ═══════════════════════════════════════════════════════
def import_from_csv(file_path, replace=True):
    """
    يستورد كل السجلات من CSV.
    - replace=True: يحذف كل البيانات الحالية أولاً (استبدال كامل).
    - replace=False: يحدّث الموجود ويضيف الجديد (لا يحذف).
    يرجع (True, عدد الصفوف المستوردة) أو (False, رسالة خطأ).
    """
    try:
        if not os.path.exists(file_path):
            return False, "الملف غير موجود"

        # ✅ اقرأ الملف أولاً للتحقق من صحة الأعمدة
        with open(file_path, "r", encoding="utf-8-sig") as f:
            reader = csv.DictReader(f)
            if not reader.fieldnames or "hs_code" not in reader.fieldnames:
                return False, "الملف لا يحتوي على العمود hs_code"
            rows = list(reader)

        if not rows:
            return False, "الملف فارغ"

        conn = sqlite3.connect(DB_NAME)
        conn.row_factory = sqlite3.Row
        c = conn.cursor()

        try:
            c.execute("BEGIN")

            if replace:
                c.execute("DELETE FROM hs_items_history")
                c.execute("DELETE FROM hs_items")
                c.execute("DELETE FROM hs_catalog")

            imported = 0
            skipped = 0

            for r in rows:
                hs_code = (r.get("hs_code") or "").strip()
                if not hs_code:
                    skipped += 1
                    continue

                item_name = (r.get("item_name") or "").strip()
                fee_category = (r.get("fee_category") or "").strip()
                version = _to_int(r.get("version"), 0)
                is_modified = _to_int(r.get("is_modified"), 0)
                created_at = (r.get("created_at") or "").strip() or None
                updated_at = (r.get("updated_at") or "").strip() or None

                # 1) hs_catalog
                if item_name or fee_category:
                    c.execute("""
                        INSERT INTO hs_catalog
                            (hs_code, item_name, fee_category, item_name_norm, created_at)
                        VALUES (?, ?, ?, ?, COALESCE(?, CURRENT_TIMESTAMP))
                        ON CONFLICT(hs_code) DO UPDATE SET
                            item_name       = excluded.item_name,
                            fee_category    = excluded.fee_category,
                            item_name_norm  = excluded.item_name_norm
                    """, (
                        hs_code, item_name, fee_category,
                        normalize_arabic(item_name), created_at,
                    ))

                # 2) hs_items (فقط إذا is_modified=1 أو version>0)
                if is_modified or version > 0:
                    values = [hs_code]
                    for f in EDITABLE_FIELDS:
                        values.append((r.get(f) or "").strip())
                    values.append(version if version > 0 else 1)
                    values.append(created_at)
                    values.append(updated_at)

                    cols = ["hs_code"] + EDITABLE_FIELDS + ["version", "created_at", "updated_at"]
                    col_names = [f'"{x}"' if x == GRAIN_FEE_COL else x for x in cols]
                    placeholders = ",".join(["?"] * len(cols))

                    c.execute(f"""
                        INSERT INTO hs_items ({", ".join(col_names)})
                        VALUES ({placeholders})
                        ON CONFLICT(hs_code) DO UPDATE SET
                            modified_category = excluded.modified_category,
                            sales             = excluded.sales,
                            tax_mechanism     = excluded.tax_mechanism,
                            circular_no       = excluded.circular_no,
                            notes             = excluded.notes,
                            apply_date        = excluded.apply_date,
                            exempt_goods      = excluded.exempt_goods,
                            "{GRAIN_FEE_COL}" = excluded."{GRAIN_FEE_COL}",
                            version           = excluded.version,
                            updated_at        = excluded.updated_at
                    """, values)

                imported += 1

            c.execute("COMMIT")
            conn.close()
            print(f"✅ استيراد: {imported} صف، تخطي: {skipped}")
            return True, imported

        except Exception as e:
            c.execute("ROLLBACK")
            conn.close()
            import traceback
            traceback.print_exc()
            return False, str(e)

    except Exception as e:
        import traceback
        traceback.print_exc()
        return False, str(e)


def _to_int(val, default=0):
    try:
        return int(float(val))
    except (ValueError, TypeError):
        return default