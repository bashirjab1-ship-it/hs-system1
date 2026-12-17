# -*- coding: utf-8 -*-
"""عمليات الحفظ والأرشفة والحذف والاسترجاع"""

from config import GRAIN_FEE_COL, EDITABLE_FIELDS
from database import get_conn
from utils import normalize_arabic


# ===================== الأرشفة =====================
def _archive_row(cursor, row, change_type):
    """ينسخ صفاً إلى hs_items_history"""
    def g(key, default=None):
        try:
            return row[key] if key in row.keys() else default
        except Exception:
            try:
                return row[key]
            except Exception:
                return default

    cursor.execute("""
        INSERT INTO hs_items_history
            (hs_code, version, modified_category, sales, tax_mechanism,
             circular_no, notes, apply_date, exempt_goods,
             "رسوم مؤسسة الحبوب 1%", created_at, change_type)
        VALUES (?,?,?,?,?,?,?,?,?,?,?,?)
    """, (
        g("hs_code"), g("version", 1),
        g("modified_category"), g("sales"), g("tax_mechanism"),
        g("circular_no"), g("notes"), g("apply_date"),
        g("exempt_goods"), g(GRAIN_FEE_COL),
        g("created_at"), change_type
    ))


# ===================== الحفظ الآمن =====================
def save_new_or_new_version(hs_code, data_dict):
    """حفظ كنسخة جديدة + تحديث الجدول الأساسي"""
    conn = get_conn()
    c = conn.cursor()
    try:
        c.execute("BEGIN")

        # ─── 1. الكتالوج ───
        c.execute("SELECT * FROM hs_catalog WHERE hs_code=?", (hs_code,))
        catalog = c.fetchone()
        new_name = (data_dict.get("item_name") or "").strip()
        new_fee = (data_dict.get("fee_category") or "").strip()

        if not catalog:
            if not new_name:
                c.execute("ROLLBACK")
                print("❌ يجب إدخال وصف الصنف لرمز جديد")
                return -1
            c.execute("""
                INSERT INTO hs_catalog (hs_code, item_name, fee_category, item_name_norm)
                VALUES (?, ?, ?, ?)
            """, (hs_code, new_name, new_fee, normalize_arabic(new_name)))
        else:
            old_name = catalog["item_name"] or ""
            old_fee = catalog["fee_category"] or ""
            final_name = new_name if new_name else old_name
            final_fee = new_fee if new_fee else old_fee
            if final_name != old_name or final_fee != old_fee:
                c.execute("""
                    UPDATE hs_catalog
                    SET item_name=?, fee_category=?, item_name_norm=?
                    WHERE hs_code=?
                """, (final_name, final_fee, normalize_arabic(final_name), hs_code))

        # ─── 2. hs_items ───
        c.execute("SELECT * FROM hs_items WHERE hs_code=?", (hs_code,))
        existing = c.fetchone()

        if existing:
            _archive_row(c, existing, 'UPDATE')
            new_ver = (existing["version"] or 1) + 1

            set_parts = []
            values = []
            for f in EDITABLE_FIELDS:
                col = f'"{f}"' if f == GRAIN_FEE_COL else f
                new_val = (data_dict.get(f) or "").strip()
                old_val = existing[f] if f in existing.keys() else ""
                final_val = new_val if new_val else (old_val or "")
                set_parts.append(f"{col}=?")
                values.append(final_val)
            set_parts.append("version=?")
            values.append(new_ver)
            set_parts.append("updated_at=CURRENT_TIMESTAMP")
            values.append(hs_code)

            c.execute(f"""
                UPDATE hs_items SET {", ".join(set_parts)}
                WHERE hs_code = ?
            """, values)
        else:
            values = [hs_code]
            for f in EDITABLE_FIELDS:
                values.append((data_dict.get(f) or "").strip())
            values.append(1)
            values.append(None)

            cols = ["hs_code"] + EDITABLE_FIELDS + ["version", "updated_at"]
            col_names = [f'"{x}"' if x == GRAIN_FEE_COL else x for x in cols]
            placeholders = ",".join(["?"] * len(cols))

            c.execute(f"""
                INSERT INTO hs_items ({", ".join(col_names)})
                VALUES ({placeholders})
            """, values)
            c.execute("UPDATE hs_items SET updated_at=CURRENT_TIMESTAMP WHERE hs_code=?", (hs_code,))
            new_ver = 1

        c.execute("COMMIT")
        return new_ver
    except Exception as e:
        c.execute("ROLLBACK")
        print("❌ save_new_or_new_version:", e)
        import traceback
        traceback.print_exc()
        return -1
    finally:
        conn.close()


def update_in_place(hs_code, data_dict):
        """
        ✏️ تصحيح مباشر حقيقي
        - يُحدّث الحقول المُعدَّلة فقط (بمقارنة فعلية)
        - باقي الحقول لا تُلمس
        - لا يُنشئ أرشيف
        """
        conn = get_conn()
        c = conn.cursor()
        try:
            c.execute("BEGIN")
    
            c.execute("SELECT * FROM hs_items WHERE hs_code=?", (hs_code,))
            row = c.fetchone()
            if not row:
                c.execute("ROLLBACK")
                print(f"⚠️ الرمز {hs_code} غير موجود")
                return False
    
            # ═══ 1. تحديث hs_items — فقط الحقول المتغيرة فعلاً ═══
            set_parts = []
            values = []
            changes = []  # ← لتسجيل التغييرات
    
            for f in EDITABLE_FIELDS:
                col = f'"{f}"' if f == GRAIN_FEE_COL else f
                new_val = (data_dict.get(f) or "").strip()
    
                if not new_val:
                    continue
    
                # ✅ قارن بالقيمة القديمة
                try:
                    old_val = row[f] if f in row.keys() else ""
                except Exception:
                    old_val = ""
                old_val = (old_val or "").strip()
    
                if new_val != old_val:
                    set_parts.append(f"{col}=?")
                    values.append(new_val)
                    changes.append((f, old_val, new_val))
    
            # ✅ فقط إذا كان هناك تغيير فعلي
            if set_parts:
                set_parts.append("updated_at=CURRENT_TIMESTAMP")
                values.append(hs_code)
    
                c.execute(f"""
                    UPDATE hs_items 
                    SET {", ".join(set_parts)}
                    WHERE hs_code = ?
                """, values)
    
                print(f"✅ تحديث {len(changes)} حقل:")
                for fname, old, new in changes:
                    print(f"   📝 {fname}: {repr(old)} → {repr(new)}")
    
            # ═══ 2. تحديث hs_catalog ═══
            new_name = (data_dict.get("item_name") or "").strip()
            new_fee = (data_dict.get("fee_category") or "").strip()
    
            if new_name or new_fee:
                c.execute("SELECT * FROM hs_catalog WHERE hs_code=?", (hs_code,))
                cat = c.fetchone()
    
                if cat:
                    old_name = cat["item_name"] or ""
                    old_fee = cat["fee_category"] or ""
    
                    # ✅ فقط إذا تغيّر
                    if (new_name and new_name != old_name) or \
                       (new_fee and new_fee != old_fee):
                        final_name = new_name if new_name else old_name
                        final_fee = new_fee if new_fee else old_fee
    
                        c.execute("""
                            UPDATE hs_catalog
                            SET item_name=?, fee_category=?, item_name_norm=?
                            WHERE hs_code=?
                        """, (final_name, final_fee,
                              normalize_arabic(final_name), hs_code))
                        print(f"✅ تحديث hs_catalog")
                else:
                    if new_name:
                        c.execute("""
                            INSERT INTO hs_catalog 
                                (hs_code, item_name, fee_category, item_name_norm)
                            VALUES (?, ?, ?, ?)
                        """, (hs_code, new_name, new_fee,
                              normalize_arabic(new_name)))
    
            # ═══ 3. تنظيف الأرشيف القديم ═══
            c.execute("""
                DELETE FROM hs_items_history 
                WHERE hs_code = ? AND change_type = 'FIX_BEFORE'
            """, (hs_code,))
            if c.rowcount > 0:
                print(f"✅ حذف {c.rowcount} سجل FIX_BEFORE قديم")
    
            c.execute("COMMIT")
            return True
    
        except Exception as e:
            c.execute("ROLLBACK")
            print("❌ update_in_place:", e)
            import traceback
            traceback.print_exc()
            return False
        finally:
            conn.close()


# ===================== الحذف والاسترجاع =====================
def delete_item(hs_code):
    conn = get_conn()
    c = conn.cursor()
    try:
        c.execute("BEGIN")

        c.execute("SELECT * FROM hs_items WHERE hs_code=?", (hs_code,))
        current = c.fetchone()
        if not current:
            c.execute("ROLLBACK")
            print(f"⚠️ لا توجد نسخة حالية للرمز {hs_code}")
            return False

        cur_ver = current["version"] or 1
        print(f"🗑️ delete_item({hs_code}): الحالية v{cur_ver}")

        c.execute("""
            SELECT * FROM hs_items_history
            WHERE hs_code = ?
              AND version < ?
              AND change_type != 'DELETE'
            ORDER BY version DESC, id DESC
            LIMIT 1
        """, (hs_code, cur_ver))
        prev = c.fetchone()

        if prev:
            prev_ver = prev["version"]
            print(f"✅ وجدت نسخة صالحة: v{prev_ver}")

            _archive_row(c, current, 'DELETE')
            c.execute("DELETE FROM hs_items WHERE hs_code=?", (hs_code,))
            c.execute("DELETE FROM hs_items_history WHERE id=?", (prev["id"],))

            values = [hs_code]
            for f in EDITABLE_FIELDS:
                values.append(prev[f] if f in prev.keys() else "")
            values += [prev_ver, prev["created_at"]]

            cols = ["hs_code"] + EDITABLE_FIELDS + ["version", "created_at"]
            col_names = [f'"{x}"' if x == GRAIN_FEE_COL else x for x in cols]
            placeholders = ",".join(["?"] * len(cols))

            c.execute(f"""
                INSERT INTO hs_items ({", ".join(col_names)}, updated_at)
                VALUES ({placeholders}, CURRENT_TIMESTAMP)
            """, values)
        else:
            _archive_row(c, current, 'DELETE')
            c.execute("DELETE FROM hs_items WHERE hs_code=?", (hs_code,))

        c.execute("COMMIT")
        return True
    except Exception as e:
        c.execute("ROLLBACK")
        print(f"❌ delete_item({hs_code}):", e)
        import traceback
        traceback.print_exc()
        return False
    finally:
        conn.close()


def restore_from_archive(hs_code):
    """استرجاع أحدث نسخة صالحة"""
    conn = get_conn()
    c = conn.cursor()
    try:
        c.execute("BEGIN")

        c.execute("SELECT * FROM hs_items WHERE hs_code=?", (hs_code,))
        current = c.fetchone()

        c.execute("""
            SELECT * FROM hs_items_history
            WHERE hs_code = ? AND change_type != 'DELETE'
            ORDER BY version DESC, id DESC
            LIMIT 1
        """, (hs_code,))
        archive = c.fetchone()

        if not archive:
            c.execute("ROLLBACK")
            return False

        if current:
            _archive_row(c, current, 'RESTORE_REPLACE')
            c.execute("DELETE FROM hs_items WHERE hs_code=?", (hs_code,))

        c.execute("DELETE FROM hs_items_history WHERE id=?", (archive["id"],))

        values = [hs_code]
        for f in EDITABLE_FIELDS:
            values.append(archive[f] if f in archive.keys() else "")
        values += [archive["version"], archive["created_at"]]

        cols = ["hs_code"] + EDITABLE_FIELDS + ["version", "created_at"]
        col_names = [f'"{x}"' if x == GRAIN_FEE_COL else x for x in cols]
        placeholders = ",".join(["?"] * len(cols))

        c.execute(f"""
            INSERT INTO hs_items ({", ".join(col_names)}, updated_at)
            VALUES ({placeholders}, CURRENT_TIMESTAMP)
        """, values)

        c.execute("COMMIT")
        return True
    except Exception as e:
        c.execute("ROLLBACK")
        print("❌ restore_from_archive:", e)
        return False
    finally:
        conn.close()


def restore_specific_version(hs_code, version):
    """استرجاع نسخة محددة بالرقم"""
    conn = get_conn()
    c = conn.cursor()
    try:
        c.execute("BEGIN")

        c.execute("SELECT * FROM hs_items WHERE hs_code=?", (hs_code,))
        current = c.fetchone()

        c.execute("""
            SELECT * FROM hs_items_history
            WHERE hs_code = ? AND version = ?
            LIMIT 1
        """, (hs_code, version))
        archive = c.fetchone()

        if not archive:
            c.execute("ROLLBACK")
            return False

        if current:
            _archive_row(c, current, 'RESTORE_REPLACE')
            c.execute("DELETE FROM hs_items WHERE hs_code=?", (hs_code,))

        c.execute("DELETE FROM hs_items_history WHERE id=?", (archive["id"],))

        values = [hs_code]
        for f in EDITABLE_FIELDS:
            values.append(archive[f] if f in archive.keys() else "")
        values += [archive["version"], archive["created_at"]]

        cols = ["hs_code"] + EDITABLE_FIELDS + ["version", "created_at"]
        col_names = [f'"{x}"' if x == GRAIN_FEE_COL else x for x in cols]
        placeholders = ",".join(["?"] * len(cols))

        c.execute(f"""
            INSERT INTO hs_items ({", ".join(col_names)}, updated_at)
            VALUES ({placeholders}, CURRENT_TIMESTAMP)
        """, values)

        c.execute("COMMIT")
        return True
    except Exception as e:
        c.execute("ROLLBACK")
        print("❌ restore_specific_version:", e)
        return False
    finally:
        conn.close()


# ===================== Bulk =====================
def bulk_save_versions(hs_codes, fields_dict):
    updated = 0
    for hs_code in hs_codes:
        result = save_new_or_new_version(hs_code, fields_dict)
        if result > 0:
            updated += 1
    return updated


def bulk_update_in_place(hs_codes, fields_dict):
    updated = 0
    for hs_code in hs_codes:
        if update_in_place(hs_code, fields_dict):
            updated += 1
    return updated
def rename_hs_code(old_code, new_code):
    """
    🔁 تغيير رمز النظام المنسق بأمان
    
    - يرفض إن كان الرمز الجديد موجوداً في أي جدول
    - يحدّث الجداول الثلاثة في معاملة واحدة
    - يسجّل العملية في جدول تدقيق
    """
    old_code = (old_code or "").strip()
    new_code = (new_code or "").strip()
    
    if old_code == new_code:
        return True, "لا تغيير"
    
    if not new_code:
        return False, "الرمز الجديد فارغ"
    
    if not old_code:
        return False, "الرمز القديم فارغ"
    
    # ✅ فحص التكرار قبل البدء
    from database import hs_code_exists
    exists, tbl = hs_code_exists(new_code)
    if exists:
        return False, f"الرمز «{new_code}» موجود مسبقاً في {tbl}"
    
    conn = get_conn()
    c = conn.cursor()
    try:
        c.execute("BEGIN")
        
        # 1️⃣ تأكد أن القديم موجود
        c.execute("SELECT 1 FROM hs_items WHERE hs_code=?", (old_code,))
        if not c.fetchone():
            c.execute("ROLLBACK")
            return False, f"الرمز «{old_code}» غير موجود"
        
        # 2️⃣ جدول التدقيق (يُنشأ مرة واحدة)
        c.execute("""
            CREATE TABLE IF NOT EXISTS hs_code_renames (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                old_code TEXT NOT NULL,
                new_code TEXT NOT NULL,
                renamed_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        """)
        c.execute(
            "INSERT INTO hs_code_renames (old_code, new_code) VALUES (?, ?)",
            (old_code, new_code)
        )
        
        # 3️⃣ التحديث في الجداول الثلاثة
        c.execute(
            "UPDATE hs_items SET hs_code=?, updated_at=CURRENT_TIMESTAMP "
            "WHERE hs_code=?",
            (new_code, old_code)
        )
        c.execute(
            "UPDATE hs_catalog SET hs_code=? WHERE hs_code=?",
            (new_code, old_code)
        )
        c.execute(
            "UPDATE hs_items_history SET hs_code=? WHERE hs_code=?",
            (new_code, old_code)
        )
        
        c.execute("COMMIT")
        print(f"✅ تغيير الرمز: {old_code} → {new_code}")
        return True, f"تم التغيير إلى {new_code}"
        
    except Exception as e:
        c.execute("ROLLBACK")
        print("❌ rename_hs_code:", e)
        import traceback; traceback.print_exc()
        return False, f"خطأ: {e}"
    finally:
        conn.close()    