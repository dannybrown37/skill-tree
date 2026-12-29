# Changing a SQLite table that has data

## What ALTER TABLE can do

| Change | How | Cost |
| --- | --- | --- |
| Add a column | `ADD COLUMN` | [Instant](https://sqlite.org/lang_altertable.html), any size |
| Add it with a `CHECK` | `ADD COLUMN` | Reads every row |
| Rename a table or column | `RENAME` | Instant, but old code breaks at once |
| Drop a column (3.35+) | `DROP COLUMN` | Rewrites every row. Fails if the column is indexed, `UNIQUE`, in a key, or used by a view or trigger |
| Add or drop `NOT NULL` | `ALTER COLUMN` from [3.53](https://sqlite.org/lang_altertable.html); before that, a rebuild | Check the driver's version |
| Change a type, a key, `UNIQUE`, `CHECK` or foreign key; add `STRICT` | Rebuild | Copies the table |

`ADD COLUMN` refuses: `NOT NULL` without a default, `UNIQUE`, `PRIMARY KEY`, and a default of
`CURRENT_TIMESTAMP` or an expression. For the last one, add it empty, fill it, and set the value in the
app. For `UNIQUE`, add the column and then a unique index.

Never edit `sqlite_schema` through `writable_schema` to dodge a rebuild: one typo makes the file
unreadable.

## The rebuild, and the way it goes wrong

This order comes from the [SQLite docs](https://sqlite.org/lang_altertable.html):

```sql
PRAGMA foreign_keys = OFF;            -- 1. BEFORE the transaction
BEGIN IMMEDIATE;                      -- 2.
CREATE TABLE orders_new (...);        -- 3. the new shape
INSERT INTO orders_new (id, total) SELECT id, total FROM orders;  -- 4. name the columns
-- 5. drop views that read orders, and triggers on OTHER tables that name it.
--    AUTOINCREMENT? copy the counter too (below)
DROP TABLE orders;
ALTER TABLE orders_new RENAME TO orders;                          -- 6.
-- 7. create every index, trigger and view again
PRAGMA foreign_key_check;             -- 8. must return no rows; if it does, ROLLBACK
COMMIT;                               -- 9.
PRAGMA foreign_keys = ON;             -- 10.
```

| Mistake | What happens |
| --- | --- |
| `foreign_keys = OFF` **inside** the transaction | It does nothing, with no error. `DROP TABLE` first [deletes all the rows](https://sqlite.org/foreignkeys.html), so `ON DELETE CASCADE` **empties the child tables** and the migration reports success |
| Renaming the old table away first | From 3.26, other tables' foreign keys follow it, and point at a table you then drop |
| Forgetting step 7 | Indexes and triggers go with the old table. Nothing fails; it is just slow, and the search index goes stale |
| `CAST` on old text without a look first | `'12.50'` becomes 12, `'1,250'` becomes 1, `''` becomes 0, with no error. Count the rows where `col <> CAST(CAST(col AS INTEGER) AS TEXT)` first |
| `INSERT INTO new SELECT * FROM old` | Columns land in the wrong place if the order differs |

**Migration tools often wrap each file in a transaction**, which turns the first mistake on without
showing it in the SQL. Read how the runner calls the file, then prove it: fill parent *and* child, run
the migration the way the runner does, count both.

To list what step 7 must bring back:
`SELECT type, name, sql FROM sqlite_schema WHERE tbl_name = 'orders'`. Views, and
triggers on other tables, aren't listed under it, so also search `sql LIKE '%orders%'`.

Two steps the SQLite page doesn't spell out, both from our tests on 3.47.1:

- **Views and other tables' triggers**: left in place, the rename in step 6 fails with
  `error in view ...: no such table: main.orders`. A script that carries on after errors could then commit
  with no `orders` at all.
- **`AUTOINCREMENT`**: the new table counts from the highest id *copied*, so ids of deleted rows are used
  again. After step 4:
  `UPDATE sqlite_sequence SET seq = (SELECT seq FROM sqlite_sequence WHERE name = 'orders') WHERE name = 'orders_new'`.
  If no rows were copied there is nothing to update: `INSERT` the pair instead.

## Doing it live

A rebuild and `CREATE INDEX` hold the write lock to the end. In WAL, readers carry on. Time it on
made-up rows of the same number, then choose:

- **Seconds**: run it with a `busy_timeout` longer than that on the other connections, or stop the app.
- **Too long**: add the new column, have the app write both, fill the old rows in small transactions,
  switch the reads, and drop the old column in a later release.

Fill in batches that can stop and carry on, by key range and never `OFFSET`:

```sql
UPDATE orders SET total_cents = CAST(round(total * 100) AS INTEGER)
WHERE id > :last AND id <= :last + 5000 AND total_cents IS NULL;
```

## The way back

SQLite schema changes are transactional, so before `COMMIT` the way back is `ROLLBACK`. After it, the way
back is a copy taken just before with `VACUUM INTO` ([never `cp`](sqlite.md#copying-a-database-that-is-open)),
which loses every write made since. So:

1. Take the copy, open it, count its rows. It needs as much free disk again, and the rebuild does too.
2. Deploy code that works with both the old and the new shape.
3. Run the change. Compare counts for the table **and its children**.
4. Drop old columns in a later release. That is the step with no way back.
