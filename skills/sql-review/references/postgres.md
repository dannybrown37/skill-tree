# Postgres: changing live tables, locks, isolation

Read against the version 19 docs. Check the server's version before using anything marked with one.

## Two questions for every change

1. **Which lock?** [Unless the docs say otherwise](https://www.postgresql.org/docs/current/sql-altertable.html),
   `ALTER TABLE` takes `ACCESS EXCLUSIVE`, which blocks reads too.
2. **For how long?** Metadata only: milliseconds. A scan or rewrite: as long as the table is big.

And one trap: a fast `ALTER` that is *waiting* for a long query makes every later query wait behind it.
So a "safe" change can still stop the site. Always set
[a short lock timeout](https://github.com/ankane/strong_migrations#migration-timeouts) and try again:

```sql
SET lock_timeout = '5s';        -- how long to wait for the lock
SET statement_timeout = '1h';   -- how long to run; an app-wide 15s would kill the build
```

Behind PgBouncer in transaction mode, set them on the role instead.

## Changes

| Change | Blocks | Do this |
| --- | --- | --- |
| `CREATE INDEX` | Writes, for the whole build | [`CREATE INDEX CONCURRENTLY`](https://www.postgresql.org/docs/current/sql-createindex.html) |
| Add a column, no default or a constant one | Briefly | Safe |
| Add a column with a volatile default (`gen_random_uuid()`, `clock_timestamp()`), identity or stored generated column | Everything, during a rewrite | Add it empty, set the default, fill in batches |
| `SET NOT NULL` | Everything, during a scan | `CHECK (c IS NOT NULL) NOT VALID`, then `VALIDATE`, then `SET NOT NULL` (skips the scan), then drop the check |
| Add a foreign key | Writes on **both** tables, during a scan | `NOT VALID`, then `VALIDATE CONSTRAINT` |
| Add a `CHECK` | Everything, during a scan | The same |
| Add `UNIQUE` | Everything, during the build | `CREATE UNIQUE INDEX CONCURRENTLY`, then `ADD CONSTRAINT ... USING INDEX` |
| Change a type | Usually everything, during a rewrite | New column, write both, fill, switch. `varchar(50)` to `varchar(100)` or `text` is fine |
| Rename a column or table | Briefly | Running code breaks. New column, write both, switch |
| Drop a column | Briefly | First release code that no longer names it |

Notes on two of them:

- **`CONCURRENTLY`** can't run in a transaction, and most migration tools open one: turn that off for
  the file, and put nothing else in it. If it fails it leaves an `INVALID` index that slows writes and
  serves no reads. Drop it (`DROP INDEX CONCURRENTLY`) and start again. `IF NOT EXISTS` would find the broken
  one and skip.
- **`NOT VALID`** still checks new writes. Run `VALIDATE` in a later transaction: it takes a lock that
  [lets reads and writes through](https://www.postgresql.org/docs/current/sql-altertable.html). In the same
  transaction as the `ADD`, you hold the strong lock during the scan and gain nothing.

On a table with a few thousand rows, or one that no one uses yet, the plain form is fine. Say so.

## Filling old rows

[Small batches, a pause between them, outside a transaction](https://github.com/ankane/strong_migrations#backfilling-data).
One big `UPDATE` holds its row locks to the end and leaves a dead copy of each row behind.

## The way back

Name it for each step: `DROP INDEX CONCURRENTLY`, `DROP CONSTRAINT`, or the previous release. Dropping a
column and changing data in place have none except a restore, so they go last, in their own release.

## Isolation

- The default, [Read Committed](https://www.postgresql.org/docs/current/transaction-iso.html), gives each
  *statement* a fresh view. "Read the balance, then write the new one" from the app loses updates. Use one
  `UPDATE ... SET balance = balance - $1 WHERE ... AND balance >= $1`, or `SELECT ... FOR UPDATE`.
- Rules that span rows ("at least one admin") need a constraint, a lock, or `SERIALIZABLE`.
- With Repeatable Read or `SERIALIZABLE`, the app must
  [retry on `40001`](https://www.postgresql.org/docs/current/mvcc-serialization-failure-handling.html). No retry
  loop is a finding.
- Transactions left open while the app calls another service hold locks and stop cleanup.
  [`idle_in_transaction_session_timeout`](https://www.postgresql.org/docs/current/runtime-config-client.html)
  limits the harm.
