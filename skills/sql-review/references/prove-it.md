# Prove it on a made-up database

Python's standard library is enough; the `sqlite3` command is often not installed. Build in memory, or
under a fresh `/tmp` folder when you need two connections. Load the repo's own schema and migration
files, so that you test what is really there.

Pipe the script in (`python3 - <<'EOF'`) so it needs no file of its own. For a database file, name `/tmp`
outright: `tempfile.mkdtemp(dir="/tmp")`. In a sandbox `$TMPDIR` is often read-only while `/tmp` itself is
not, so try that before you report that nothing can be written.

## Make rows that look like the real ones

Plans depend on size and on how values are spread.

- **Number**: what the app will hold in a year or two, or 100k to 1M if unknown. Below a few thousand rows
  every plan looks fast. Postgres's docs call tiny test sets
  [especially fatal](https://www.postgresql.org/docs/current/indexes-examine.html).
- **Spread**: 2% open and 98% done, a few customers with many orders, some NULLs. Not all the same, and
  not all different.
- **Order**: don't insert already sorted by the column you are testing.
- **Values**: invented. Never copied from a real database, a log or a fixture that looks real.

## Speed: before and after

```python
import sqlite3, statistics, time

SETUP = """
CREATE TABLE orders (id INTEGER PRIMARY KEY, customer_id INT NOT NULL,
                     status TEXT NOT NULL, created_at TEXT NOT NULL, total_cents INT NOT NULL);
WITH RECURSIVE n(i) AS (SELECT 1 UNION ALL SELECT i + 1 FROM n WHERE i < 300000)
INSERT INTO orders SELECT i, (i * 7919) % 5000, iif(i % 50 = 0, 'open', 'done'),
  datetime('2025-01-01', '+' || ((i * 7907) % 700000) || ' minutes'), i % 900 FROM n;
"""
QUERY = "SELECT id, total_cents FROM orders WHERE customer_id = ? AND created_at >= ? ORDER BY created_at DESC LIMIT 20"
ARGS = (42, "2025-06-01")
CHANGE = "CREATE INDEX orders_customer_created ON orders(customer_id, created_at)"

db = sqlite3.connect(":memory:", isolation_level=None)
db.executescript(SETUP)
db.execute("ANALYZE")


def show(label: str) -> list[tuple]:
    for *_, detail in db.execute("EXPLAIN QUERY PLAN " + QUERY, ARGS):
        print(f"{label}: {detail}")
    times = []
    for _ in range(30):
        start = time.perf_counter()
        rows = db.execute(QUERY, ARGS).fetchall()
        times.append((time.perf_counter() - start) * 1000)
    print(f"{label}: {statistics.median(times):.3f} ms, {len(rows)} rows")
    return rows


print("SQLite", sqlite3.sqlite_version)
before = show("before")
db.execute(CHANGE)
db.execute("ANALYZE")
assert show("after") == before, "the change altered the result"
```

- **Always compare the rows too.** A faster query that returns something else is a bug. When the sort has
  ties, the order may differ rightly: add a unique column to the sort and compare again.
- `ANALYZE` runs before *both* measurements. Fresh statistics alone can change a plan, and the index would
  get the credit. If the app never runs it, measure without it too: `PRAGMA optimize` may be the whole fix.
- For a new index, time 10,000 inserts with and without it, so the cost is on the table as well.
- Say which SQLite version you ran. If the app's is different, the plan may be too.

## Locks: two connections

Use a file in a new `tempfile.mkdtemp(dir="/tmp")` folder, and the settings the app uses. Connection A does
`BEGIN` and reads; B writes; A writes. Print the error name (`exc.sqlite_errorname`, Python 3.11+) and how
long it waited. Failing at 0.0 s with a 5 s timeout set is the proof that waiting can't help. Run it again
with `BEGIN IMMEDIATE`.

## A migration

1. Build the **old** schema from the earlier migrations. Fill the table and every table that points at it.
2. Open the connection with the app's settings: `foreign_keys` on, if its driver has that on.
3. Record `SELECT count(*)` for every table and the list from `sqlite_schema`.
4. Run the migration **as the project's runner does**, transaction included. Copy how it calls the file;
   don't start the runner itself.
5. Compare. Then run `PRAGMA foreign_key_check` and `PRAGMA integrity_check`.

Python traps: `executescript()` commits any open transaction before it starts, so to copy a runner that
uses one, put `BEGIN; ... COMMIT;` in the script text. Use `isolation_level=None`, or Python opens
transactions of its own.

## Postgres

Only with a server you started for this: `initdb` in a `/tmp` folder with its own port and socket, or a
container you name yourself. Never a `DATABASE_URL` you found, and never a server that was already
running. Fill it with `generate_series`, run `ANALYZE`, then `EXPLAIN (ANALYZE, BUFFERS)`. Stop it when done. To
see a lock, run the change in an open transaction and read `pg_locks`. No server to hand: say so, and quote the docs.
