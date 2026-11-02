# Section 1: Imports and configuration
import os, glob, sys, psycopg2
from psycopg2.extras import execute_values
import pyarrow
import pyarrow.parquet as pq
from dotenv import load_dotenv

load_dotenv()

DATA_DIR = os.getenv("SNAPSHOT_DIR", "uatlive-snapshot")
APPLY = "--apply" in sys.argv

# Check for custom DB override via CLI (e.g., --db <dbname>), otherwise read from .env
DB = os.getenv("DB_NAME", os.getenv("PGDATABASE", os.getenv("POSTGRES_DB", "uatlive-snapshot")))
for idx, arg in enumerate(sys.argv):
    if arg == "--db" and idx + 1 < len(sys.argv):
        DB = sys.argv[idx + 1]

# Section 2: PostgreSQL connection & transaction setup
conn = psycopg2.connect(
    host=os.getenv("DB_HOST", os.getenv("PGHOST", "localhost")),
    port=int(os.getenv("DB_PORT", os.getenv("PGPORT", "5432"))),
    database=DB,
    user=os.getenv("DB_USER", os.getenv("PGUSER", os.getenv("POSTGRES_USER", "postgres"))),
    password=os.getenv("DB_PASSWORD", os.getenv("PGPASSWORD", os.getenv("POSTGRES_PASSWORD", "postgres123")))
)
conn.autocommit = False
cur = conn.cursor()

try:
    # Section 3: Schema inspection & topological dependency sort
    cur.execute("SELECT table_name FROM information_schema.tables WHERE table_schema='public';")
    tables = {r[0] for r in cur.fetchall()}
    cur.execute("""
        SELECT tc.table_name, ccu.table_name FROM information_schema.table_constraints tc
        JOIN information_schema.constraint_column_usage ccu ON ccu.constraint_name = tc.constraint_name
        WHERE tc.constraint_type = 'FOREIGN KEY' AND tc.table_schema = 'public';
    """)
    deps = {t: set() for t in tables}
    for child, parent in cur.fetchall():
        if child in tables and parent in tables and child != parent:
            deps[child].add(parent)

    order, visited = [], set()
    while len(visited) < len(tables):
        ready = sorted([t for t in tables if t not in visited and deps[t].issubset(visited)])
        if not ready: raise RuntimeError(f"Cyclic dependency detected: {tables - visited}")
        visited.update(ready); order.extend(ready)

    # Section 4: Column mapping (exclude generated columns)
    cur.execute("SELECT table_name, column_name FROM information_schema.columns WHERE table_schema='public' AND is_generated != 'ALWAYS';")
    col_map = {}
    for t, c in cur.fetchall(): col_map.setdefault(t, set()).add(c)

    # Section 5: Truncate existing tables to enable clean data reload
    print(f"Mode: {'APPLY (Live Migration)' if APPLY else 'DRY-RUN (Validation Only)'} | Database: {DB}\n" + "-"*65)
    truncate_list = ', '.join(f'"{t}"' for t in reversed(order))
    cur.execute(f"TRUNCATE TABLE {truncate_list} CASCADE;")

    # Section 6: Parquet discovery, validation & batch migration
    total_src, total_ins = 0, 0
    for t in order:
        pfiles = glob.glob(os.path.join(DATA_DIR, f"public.{t}", "**", "*.parquet"), recursive=True)
        if not pfiles: continue
        tbl = pq.read_table(pfiles[0]) if len(pfiles) == 1 else pyarrow.concat_tables([pq.read_table(f) for f in pfiles])
        src_rows = tbl.num_rows
        total_src += src_rows

        valid_cols = [c for c in tbl.column_names if c in col_map.get(t, set())]
        if src_rows == 0:
            print(f"{t:<35} | Source: {src_rows:>5} | Inserted: {0:>5} | EMPTY"); continue

        pylist = tbl.to_pylist()
        if 'parent_message_id' in valid_cols and 'id' in valid_cols:
            pylist.sort(key=lambda r: (r.get('parent_message_id') is not None, r.get('id', 0)))

        rows = [tuple(r[c] for c in valid_cols) for r in pylist]
        col_str = ', '.join(f'"{c}"' for c in valid_cols)
        execute_values(cur, f'INSERT INTO "{t}" ({col_str}) VALUES %s', rows, page_size=1000)

        cur.execute(f'SELECT COUNT(*) FROM "{t}";')
        ins_cnt = cur.fetchone()[0]
        if ins_cnt != src_rows:
            raise ValueError(f"Mismatch in '{t}': expected {src_rows}, got {ins_cnt}")
        total_ins += ins_cnt
        print(f"{t:<35} | Source: {src_rows:>5} | Inserted: {ins_cnt:>5} | OK")

    # Section 7: Resync PostgreSQL sequences to match MAX(id)
    cur.execute("""
        SELECT c.table_name, c.column_name, pg_get_serial_sequence(format('%I', c.table_name), c.column_name) AS seq
        FROM information_schema.columns c
        WHERE c.table_schema = 'public' 
          AND pg_get_serial_sequence(format('%I', c.table_name), c.column_name) IS NOT NULL;
    """)
    for tname, cname, sname in cur.fetchall():
        cur.execute(f'SELECT COALESCE(MAX("{cname}"), 0) FROM "{tname}";')
        max_val = cur.fetchone()[0]
        if max_val > 0:
            cur.execute(f"SELECT setval('{sname}', {max_val}, true);")
        else:
            cur.execute(f"SELECT setval('{sname}', 1, false);")

    # Section 8: Transaction handling and migration summary
    if APPLY:
        conn.commit()
        print("-" * 65 + f"\nMIGRATION COMPLETE: {total_ins}/{total_src} rows committed successfully.")
    else:
        conn.rollback()
        print("-" * 65 + f"\nDRY-RUN SUCCESS: {total_ins}/{total_src} rows validated (all rolled back).")
        print("Pass '--apply' to truncate and commit the reloaded data into PostgreSQL.")
except Exception as e:
    conn.rollback()
    print(f"\nERROR: Migration rolled back due to error: {e}", file=sys.stderr)
    sys.exit(1)
finally:
    cur.close(); conn.close()
