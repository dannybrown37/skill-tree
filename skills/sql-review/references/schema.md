# Tables: keys, types, constraints, NULLs

The database is the last place that can refuse bad data. A rule that lives only in app code is
broken by the next script, import or race.

## Look for

| Smell | Goes wrong when | Smallest fix |
| --- | --- | --- |
| "Check, then insert" in code, no `UNIQUE` | Two requests check at the same moment | `UNIQUE`, then `INSERT ... ON CONFLICT` |
| Nullable column the code always reads | One old row or script leaves it empty | `NOT NULL`, after filling the gaps |
| Reference with no foreign key | The parent is deleted, orphans stay | `REFERENCES`, with a chosen `ON DELETE` |
| `ON DELETE CASCADE` onto records people need (invoices, audit) | Someone deletes a user | `RESTRICT`, or a `deleted_at` column |
| Money in `REAL` or `float` | Sums drift by a cent | Whole cents in an integer, or Postgres `numeric` |
| Status as free text | A typo makes a new status | `CHECK (status IN (...))` |
| Local time with no zone | Clocks change, or a second region | UTC. Postgres: `timestamptz`. SQLite: one ISO format or epoch, never both |
| A list packed into one column, then searched | It needs a lookup, a join or a constraint | A child table. Leave it alone if only ever read whole |

## NULL

- `x NOT IN (SELECT y ...)` returns **no rows** if one `y` is NULL. Use `NOT EXISTS`.
- `UNIQUE` allows many NULLs by default in both engines
  ([SQLite](https://sqlite.org/nulls.html), [Postgres](https://www.postgresql.org/docs/current/indexes-unique.html)).
  In Postgres 15 and up, `NULLS NOT DISTINCT` changes that. In SQLite, use a unique index on
  `COALESCE(col, '')` or make the column `NOT NULL`.
- A `CHECK` [passes when it works out to NULL](https://www.postgresql.org/docs/current/ddl-constraints.html).
  Add `NOT NULL` as well.
- `x <> 'done'` skips rows where `x` is NULL.

## "Only one active per user"

A unique [partial index](https://sqlite.org/partialindex.html) says it exactly, in both engines:

```sql
CREATE UNIQUE INDEX one_active_plan ON plans(user_id) WHERE ended_at IS NULL;
```

## SQLite types

A declared type is a [preference, not a rule](https://sqlite.org/datatype3.html): an `INTEGER` column
stores `'12,50'` as text without complaint. The preference comes from the letters in the name, so
`STRING` means *numeric* and turns `'007'` into `7`. Use `TEXT`.

[`STRICT`](https://sqlite.org/stricttables.html) (3.37 and up) makes types real. Suggest it for **new**
tables. Changing an old table means a [rebuild](sqlite-changes.md), rarely worth it for this alone. A
`CHECK (typeof(price) = 'integer')` gives the same for one column. `STRICT` allows only `INT`,
`INTEGER`, `REAL`, `TEXT`, `BLOB` and `ANY`; every tool that opens the file needs 3.37 too.

## SQLite keys

- `INTEGER PRIMARY KEY` *is* the row's id: no extra index. `INT PRIMARY KEY` is not the same thing.
- Any other primary key [accepts NULLs](https://sqlite.org/quirks.html) unless you add `NOT NULL`,
  `STRICT` or `WITHOUT ROWID`.
- [`AUTOINCREMENT`](https://sqlite.org/autoinc.html) only stops ids of deleted rows from being used
  again. Keep it when ids leave the database (links, invoices); otherwise it is just extra work.

## Foreign keys need an index on the child side

Neither engine makes one for you ([SQLite](https://sqlite.org/foreignkeys.html),
[Postgres](https://www.postgresql.org/docs/current/ddl-constraints.html)). Without it, deleting a
parent scans the child table for each row. It matters only if parents are deleted, their key changes,
or you look up children by parent. In our test, deleting 201 parents of a 100k-row child took 1.9 s
without the index and 1 ms with it.
