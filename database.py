# -*- coding: utf-8 -*-
"""إنشاء قاعدة البيانات والاستعلامات الأساسية"""

import sqlite3
from config import DB_NAME, GRAIN_FEE_COL


def get_conn():
    conn = sqlite3.connect(DB_NAME)
    conn.row_factory = sqlite3.Row
    return conn


# ===================== تعبير SQL للتمييز =====================
# ✅ تعبير جاهز يُستخدم في كل الاستعلامات:
#    - is_modified = 0 : الرمز غير معدّل (لا يوجد صف، أو الصف فارغ)
#    - is_modified = 1 : الرمز معدّل فعلاً (يحتوي بيانات)
IS_MODIFIED_EXPR = """
    CASE 
        WHEN it.hs_code IS NULL THEN 0
        WHEN (COALESCE(it.modified_category, '') = ''
              AND COALESCE(it.sales, '') = ''
              AND COALESCE(it.tax_mechanism, '') = ''
              AND COALESCE(it.circular_no, '') = ''
              AND COALESCE(it.notes, '') = ''
              AND COALESCE(it.apply_date, '') = ''
              AND COALESCE(it.exempt_goods, '') = ''
              AND COALESCE(it."رسوم مؤسسة الحبوب 1%", '') = '')
            THEN 0
        ELSE 1
    END
"""


# ===================== إنشاء الجداول =====================
def init_db():
    conn = sqlite3.connect(DB_NAME)
    c = conn.cursor()

    # ─── جدول الكتالوج ───
    c.execute("""
        CREATE TABLE IF NOT EXISTS hs_catalog (
            hs_code TEXT PRIMARY KEY,
            item_name TEXT NOT NULL,
            fee_category TEXT,
            created_at TEXT DEFAULT CURRENT_TIMESTAMP
        )
    """)

    try:
        c.execute("ALTER TABLE hs_catalog ADD COLUMN item_name_norm TEXT")
        c.execute("CREATE INDEX IF NOT EXISTS idx_item_norm ON hs_catalog(item_name_norm)")
        print("✅ تمت إضافة عمود item_name_norm")
    except sqlite3.OperationalError:
        pass

    # ─── جدول السجلات ───
    c.execute("""
        CREATE TABLE IF NOT EXISTS hs_items (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            hs_code TEXT NOT NULL UNIQUE,
            modified_category TEXT,
            sales TEXT,
            tax_mechanism TEXT,
            circular_no TEXT,
            notes TEXT,
            apply_date TEXT,
            exempt_goods TEXT,
            "رسوم مؤسسة الحبوب 1%" TEXT DEFAULT NULL,
            version INTEGER DEFAULT 1,
            created_at TEXT DEFAULT CURRENT_TIMESTAMP,
            updated_at TEXT
        )
    """)
    c.execute("CREATE INDEX IF NOT EXISTS idx_hs_code ON hs_items(hs_code)")

    # ─── جدول الأرشيف ───
    c.execute("""
        CREATE TABLE IF NOT EXISTS hs_items_history (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            hs_code TEXT NOT NULL,
            version INTEGER NOT NULL,
            modified_category TEXT,
            sales TEXT,
            tax_mechanism TEXT,
            circular_no TEXT,
            notes TEXT,
            apply_date TEXT,
            exempt_goods TEXT,
            "رسوم مؤسسة الحبوب 1%" TEXT,
            created_at TEXT,
            changed_at TEXT DEFAULT CURRENT_TIMESTAMP,
            change_type TEXT DEFAULT 'ARCHIVED'
        )
    """)
    c.execute("CREATE INDEX IF NOT EXISTS idx_hist_code ON hs_items_history(hs_code)")
    c.execute("CREATE INDEX IF NOT EXISTS idx_hist_code_ver ON hs_items_history(hs_code, version)")

    # ✅ تعبئة العمود المطبّع للبيانات القديمة
    try:
        from utils import normalize_arabic
        rows = c.execute("""
            SELECT hs_code, item_name FROM hs_catalog
            WHERE item_name_norm IS NULL AND item_name IS NOT NULL
        """).fetchall()

        if rows:
            for code, name in rows:
                norm = normalize_arabic(name)
                c.execute("UPDATE hs_catalog SET item_name_norm=? WHERE hs_code=?",
                          (norm, code))
            print(f"✅ طبّعنا {len(rows)} وصف")
        else:
            print("✅ لا توجد أوصاف بحاجة إلى تطبيع")
    except Exception as e:
        print(f"⚠️ تعبئة item_name_norm: {e}")

    conn.commit()
    conn.close()
    print("✅ تم التحقق من الجداول")


# ===================== كتالوج الرموز =====================
def get_catalog(hs_code):
    conn = get_conn()
    c = conn.cursor()
    c.execute("SELECT * FROM hs_catalog WHERE hs_code=?", (hs_code,))
    row = c.fetchone()
    conn.close()
    return row


def get_item_name(hs_code, default="—"):
    conn = get_conn()
    c = conn.cursor()
    c.execute("SELECT item_name FROM hs_catalog WHERE hs_code=?", (hs_code,))
    row = c.fetchone()
    conn.close()
    return row["item_name"] if row and row["item_name"] else default


def get_fee_category(hs_code, default="—"):
    conn = get_conn()
    c = conn.cursor()
    c.execute("SELECT fee_category FROM hs_catalog WHERE hs_code=?", (hs_code,))
    row = c.fetchone()
    conn.close()
    return row["fee_category"] if row and row["fee_category"] else default


# ===================== البحث =====================
def search_items(query, by="code"):
    """بحث بسيط — يبدأ من hs_catalog"""
    from utils import normalize_arabic

    conn = get_conn()
    c = conn.cursor()

    if by == "code":
        sql = f"""
            SELECT
                cat.hs_code               AS hs_code,
                cat.item_name             AS item_name,
                cat.fee_category          AS fee_category,
                cat.created_at            AS cat_created_at,
                it.modified_category      AS modified_category,
                it.sales                  AS sales,
                it.tax_mechanism          AS tax_mechanism,
                it.circular_no            AS circular_no,
                it.notes                  AS notes,
                it.apply_date             AS apply_date,
                it.exempt_goods           AS exempt_goods,
                it."رسوم مؤسسة الحبوب 1%" AS grain_fee,
                it.version                AS version,
                it.created_at             AS created_at,
                it.updated_at             AS updated_at,
                {IS_MODIFIED_EXPR} AS is_modified
            FROM hs_catalog cat
            LEFT JOIN hs_items it ON it.hs_code = cat.hs_code
            WHERE cat.hs_code LIKE ?
            ORDER BY cat.hs_code
            LIMIT 500
        """
        c.execute(sql, ('%' + query + '%',))
    else:
        normalized = normalize_arabic(query)
        sql = f"""
            SELECT
                cat.hs_code               AS hs_code,
                cat.item_name             AS item_name,
                cat.fee_category          AS fee_category,
                cat.created_at            AS cat_created_at,
                it.modified_category      AS modified_category,
                it.sales                  AS sales,
                it.tax_mechanism          AS tax_mechanism,
                it.circular_no            AS circular_no,
                it.notes                  AS notes,
                it.apply_date             AS apply_date,
                it.exempt_goods           AS exempt_goods,
                it."رسوم مؤسسة الحبوب 1%" AS grain_fee,
                it.version                AS version,
                it.created_at             AS created_at,
                it.updated_at             AS updated_at,
                {IS_MODIFIED_EXPR} AS is_modified
            FROM hs_catalog cat
            LEFT JOIN hs_items it ON it.hs_code = cat.hs_code
            WHERE cat.item_name_norm LIKE ?
            ORDER BY cat.hs_code
            LIMIT 500
        """
        c.execute(sql, ('%' + normalized + '%',))

    rows = c.fetchall()
    conn.close()
    return rows


def search_by_circular(circular_value):
        """
        ✅ بحث مرن — يبحث في hs_items و hs_items_history
        """
        conn = get_conn()
        c = conn.cursor()
    
        # ═══ 1. البحث المطابق تماماً في hs_items ═══
        c.execute(f"""
            SELECT
                cat.hs_code               AS hs_code,
                cat.item_name             AS item_name,
                cat.fee_category          AS fee_category,
                cat.created_at            AS cat_created_at,
                it.modified_category      AS modified_category,
                it.sales                  AS sales,
                it.tax_mechanism          AS tax_mechanism,
                it.circular_no            AS circular_no,
                it.notes                  AS notes,
                it.apply_date             AS apply_date,
                it.exempt_goods           AS exempt_goods,
                it."رسوم مؤسسة الحبوب 1%" AS grain_fee,
                it.version                AS version,
                it.created_at             AS created_at,
                it.updated_at             AS updated_at,
                {IS_MODIFIED_EXPR} AS is_modified
            FROM hs_catalog cat
            LEFT JOIN hs_items it ON it.hs_code = cat.hs_code
            WHERE TRIM(it.circular_no) = TRIM(?)
            ORDER BY cat.hs_code
            LIMIT 500
        """, (circular_value,))
        rows = c.fetchall()
    
        # ═══ 2. إذا لم نجد، ابحث بـ LIKE في hs_items ═══
        if not rows:
            c.execute(f"""
                SELECT
                    cat.hs_code               AS hs_code,
                    cat.item_name             AS item_name,
                    cat.fee_category          AS fee_category,
                    cat.created_at            AS cat_created_at,
                    it.modified_category      AS modified_category,
                    it.sales                  AS sales,
                    it.tax_mechanism          AS tax_mechanism,
                    it.circular_no            AS circular_no,
                    it.notes                  AS notes,
                    it.apply_date             AS apply_date,
                    it.exempt_goods           AS exempt_goods,
                    it."رسوم مؤسسة الحبوب 1%" AS grain_fee,
                    it.version                AS version,
                    it.created_at             AS created_at,
                    it.updated_at             AS updated_at,
                    {IS_MODIFIED_EXPR} AS is_modified
                FROM hs_catalog cat
                LEFT JOIN hs_items it ON it.hs_code = cat.hs_code
                WHERE it.circular_no LIKE ?
                ORDER BY cat.hs_code
                LIMIT 500
            """, (f"%{circular_value}%",))
            rows = c.fetchall()
    
        # ═══ 3. إذا لم نجد، ابحث في hs_items_history (الأرشيف) ═══
        if not rows:
            # ابحث في الأرشيف عن الرموز
            c.execute("""
                SELECT DISTINCT hs_code FROM hs_items_history
                WHERE TRIM(circular_no) = TRIM(?) OR circular_no LIKE ?
            """, (circular_value, f"%{circular_value}%"))
            archived_codes = [r[0] for r in c.fetchall()]
    
            if archived_codes:
                # اجلب بيانات كل رمز من hs_catalog + hs_items الحالي
                placeholders = ",".join("?" * len(archived_codes))
                c.execute(f"""
                    SELECT
                        cat.hs_code               AS hs_code,
                        cat.item_name             AS item_name,
                        cat.fee_category          AS fee_category,
                        cat.created_at            AS cat_created_at,
                        it.modified_category      AS modified_category,
                        it.sales                  AS sales,
                        it.tax_mechanism          AS tax_mechanism,
                        it.circular_no            AS circular_no,
                        it.notes                  AS notes,
                        it.apply_date             AS apply_date,
                        it.exempt_goods           AS exempt_goods,
                        it."رسوم مؤسسة الحبوب 1%" AS grain_fee,
                        it.version                AS version,
                        it.created_at             AS created_at,
                        it.updated_at             AS updated_at,
                        {IS_MODIFIED_EXPR} AS is_modified
                    FROM hs_catalog cat
                    LEFT JOIN hs_items it ON it.hs_code = cat.hs_code
                    WHERE cat.hs_code IN ({placeholders})
                    ORDER BY cat.hs_code
                    LIMIT 500
                """, archived_codes)
                rows = c.fetchall()
    
        # ═══ 4. إذا لم نجد، ابحث في الأرشيف مباشرة ═══
        if not rows:
            c.execute(f"""
                SELECT
                    h.hs_code                 AS hs_code,
                    COALESCE(cat.item_name, '') AS item_name,
                    COALESCE(cat.fee_category, '') AS fee_category,
                    NULL AS cat_created_at,
                    h.modified_category,
                    h.sales,
                    h.tax_mechanism,
                    h.circular_no,
                    h.notes,
                    h.apply_date,
                    h.exempt_goods,
                    h."رسوم مؤسسة الحبوب 1%" AS grain_fee,
                    h.version,
                    h.created_at,
                    NULL AS updated_at,
                    1 AS is_modified
                FROM hs_items_history h
                LEFT JOIN hs_catalog cat ON cat.hs_code = h.hs_code
                WHERE TRIM(h.circular_no) = TRIM(?) OR h.circular_no LIKE ?
                ORDER BY h.hs_code
                LIMIT 500
            """, (circular_value, f"%{circular_value}%"))
            rows = c.fetchall()
    
        conn.close()
        return rows


def get_all_circulars():
    """
    ✅ جلب كل أرقام التعاميم — بدون أي تصفية
    من hs_items و hs_items_history
    """
    conn = get_conn()
    c = conn.cursor()
    
    c.execute("""
        SELECT DISTINCT circular_no 
        FROM (
            SELECT circular_no FROM hs_items
            WHERE circular_no IS NOT NULL 
              AND TRIM(circular_no) != ''
              AND TRIM(circular_no) != '0'
            
            UNION
            
            SELECT circular_no FROM hs_items_history
            WHERE circular_no IS NOT NULL 
              AND TRIM(circular_no) != ''
              AND TRIM(circular_no) != '0'
        )
        ORDER BY circular_no
    """)
    
    rows = [r[0] for r in c.fetchall() if r[0] and str(r[0]).strip()]
    conn.close()
    return rows


def get_all_items(limit=10000):
    """عرض كل الرموز من hs_catalog"""
    conn = get_conn()
    c = conn.cursor()
    c.execute(f"""
        SELECT
            cat.hs_code               AS hs_code,
            cat.item_name             AS item_name,
            cat.fee_category          AS fee_category,
            cat.created_at            AS cat_created_at,
            it.modified_category      AS modified_category,
            it.sales                  AS sales,
            it.tax_mechanism          AS tax_mechanism,
            it.circular_no            AS circular_no,
            it.notes                  AS notes,
            it.apply_date             AS apply_date,
            it.exempt_goods           AS exempt_goods,
            it."رسوم مؤسسة الحبوب 1%" AS grain_fee,
            it.version                AS version,
            it.created_at             AS created_at,
            it.updated_at             AS updated_at,
            {IS_MODIFIED_EXPR} AS is_modified
        FROM hs_catalog cat
        LEFT JOIN hs_items it ON it.hs_code = cat.hs_code
        ORDER BY cat.hs_code
        LIMIT ?
    """, (limit,))
    rows = c.fetchall()
    conn.close()
    return rows


def get_missing_codes():
    conn = get_conn()
    c = conn.cursor()
    c.execute("""
        SELECT cat.hs_code
        FROM hs_catalog cat
        WHERE cat.item_name IS NULL OR TRIM(cat.item_name) = ''
        ORDER BY cat.hs_code
    """)
    rows = [r["hs_code"] for r in c.fetchall()]
    conn.close()
    return rows


def get_next_version(hs_code):
    conn = get_conn()
    c = conn.cursor()
    c.execute("SELECT version FROM hs_items WHERE hs_code=?", (hs_code,))
    row = c.fetchone()
    conn.close()
    return 1 if not row else (row[0] or 1) + 1


def get_all_versions(hs_code):
    """الحالية + كل الأرشيف"""
    conn = get_conn()
    c = conn.cursor()

    c.execute("SELECT * FROM hs_items WHERE hs_code=?", (hs_code,))
    current = c.fetchone()

    c.execute("""
        SELECT * FROM hs_items_history
        WHERE hs_code = ?
        ORDER BY version DESC, id DESC
    """, (hs_code,))
    history = c.fetchall()

    c.execute("SELECT * FROM hs_catalog WHERE hs_code=?", (hs_code,))
    cat = c.fetchone()

    conn.close()

    result = []
    if current:
        d = {k: current[k] for k in current.keys()}
        d["_source"] = "CURRENT"
        if cat:
            d["item_name"] = cat["item_name"]
            d["fee_category"] = cat["fee_category"]
        result.append(d)

    for h in history:
        d = {k: h[k] for k in h.keys()}
        d["_source"] = "HISTORY"
        if cat:
            d["item_name"] = cat["item_name"]
            d["fee_category"] = cat["fee_category"]
        result.append(d)

    return result


# ===================== البحث الذكي =====================
def smart_search(query, limit=5000):
    """بحث ذكي موحّد مع تطبيع عربي — يبدأ من hs_catalog"""
    from utils import normalize_arabic

    query = (query or "").strip()
    if not query:
        return []

    normalized = normalize_arabic(query)
    words = [w for w in normalized.split() if w]
    if not words:
        return []

    conn = get_conn()
    c = conn.cursor()

    conditions = []
    params = []

    for word in words:
        conditions.append("(cat.hs_code LIKE ? OR cat.item_name_norm LIKE ?)")
        params.append(f"%{word}%")
        params.append(f"%{word}%")

    where_clause = " AND ".join(conditions)

    sql = f"""
        SELECT
            cat.hs_code               AS hs_code,
            cat.item_name             AS item_name,
            cat.fee_category          AS fee_category,
            cat.created_at            AS cat_created_at,
            it.modified_category      AS modified_category,
            it.sales                  AS sales,
            it.tax_mechanism          AS tax_mechanism,
            it.circular_no            AS circular_no,
            it.notes                  AS notes,
            it.apply_date             AS apply_date,
            it.exempt_goods           AS exempt_goods,
            it."رسوم مؤسسة الحبوب 1%" AS grain_fee,
            it.version                AS version,
            it.created_at             AS created_at,
            it.updated_at             AS updated_at,
            {IS_MODIFIED_EXPR} AS is_modified
        FROM hs_catalog cat
        LEFT JOIN hs_items it ON it.hs_code = cat.hs_code
        WHERE {where_clause}
        ORDER BY
            CASE
                WHEN cat.hs_code = ? THEN 0
                WHEN cat.hs_code LIKE ? THEN 1
                ELSE 2
            END,
            cat.hs_code
        LIMIT ?
    """

    params.extend([query, f"{query}%", limit])

    try:
        c.execute(sql, params)
        rows = c.fetchall()
    except Exception as e:
        print("❌ smart_search:", e)
        rows = []
    finally:
        conn.close()

    return rows


# ===================== البحث المتقدم (حقلان) =====================
def advanced_search(code_query="", name_query="", limit=5000):
    """
    بحث متقدم بحقلين — يبدأ من hs_catalog ليظهر كل الرموز
    (المعدّلة وغير المعدّلة)
    """
    from utils import normalize_arabic

    code_query = (code_query or "").strip()
    name_query = (name_query or "").strip()

    if not code_query and not name_query:
        return []

    conn = get_conn()
    c = conn.cursor()

    conditions = []
    params = []

    # ─── شرط الرمز ───
    if code_query:
        code_clean = code_query.replace(" ", "")
        conditions.append("cat.hs_code LIKE ?")
        params.append(f"%{code_clean}%")

    # ─── شرط الوصف ───
    if name_query:
        normalized = normalize_arabic(name_query)
        words = [w for w in normalized.split() if w.strip()]
        for word in words:
            conditions.append("cat.item_name_norm LIKE ?")
            params.append(f"%{word}%")

    where_clause = " AND ".join(conditions) if conditions else "1=1"

    sql = f"""
        SELECT
            cat.hs_code               AS hs_code,
            cat.item_name             AS item_name,
            cat.fee_category          AS fee_category,
            cat.created_at            AS cat_created_at,
            it.modified_category      AS modified_category,
            it.sales                  AS sales,
            it.tax_mechanism          AS tax_mechanism,
            it.circular_no            AS circular_no,
            it.notes                  AS notes,
            it.apply_date             AS apply_date,
            it.exempt_goods           AS exempt_goods,
            it."رسوم مؤسسة الحبوب 1%" AS grain_fee,
            it.version                AS version,
            it.created_at             AS created_at,
            it.updated_at             AS updated_at,
            {IS_MODIFIED_EXPR} AS is_modified
        FROM hs_catalog cat
        LEFT JOIN hs_items it ON it.hs_code = cat.hs_code
        WHERE {where_clause}
        ORDER BY
            CASE
                WHEN cat.hs_code = ? THEN 0
                WHEN cat.hs_code LIKE ? THEN 1
                ELSE 2
            END,
            cat.hs_code
        LIMIT ?
    """

    first_code = code_query.replace(" ", "") if code_query else "__NONE__"
    params.extend([first_code, f"{first_code}%", limit])

    try:
        c.execute(sql, params)
        rows = c.fetchall()
    except Exception as e:
        print("❌ advanced_search:", e)
        rows = []
    finally:
        conn.close()

    return rows
# ===================== فحص وجود الرمز =====================
def hs_code_exists(hs_code, exclude_history=False):
    """
    ✅ يفحص إن كان الرمز موجوداً في أي من الجداول الثلاثة
    
    Args:
        hs_code: الرمز المطلوب فحصه
        exclude_history: إن كان True، يتجاهل الأرشيف
                         (نستخدمه عند مقارنة الرمز بنفسه)
    
    Returns:
        (bool, str): (موجود؟, اسم الجدول الذي وُجد فيه)
    """
    if not hs_code or not hs_code.strip():
        return (False, "")
    
    hs_code = hs_code.strip()
    conn = get_conn()
    c = conn.cursor()
    
    tables = ["hs_items", "hs_catalog"]
    if not exclude_history:
        tables.append("hs_items_history")
    
    try:
        for tbl in tables:
            c.execute(f"SELECT 1 FROM {tbl} WHERE hs_code=? LIMIT 1", (hs_code,))
            if c.fetchone():
                return (True, tbl)
        return (False, "")
    except Exception as e:
        print(f"⚠️ hs_code_exists: {e}")
        return (False, "")
    finally:
        conn.close()    