# Queries, indexes and plans

## Reading a SQLite plan

[`EXPLAIN QUERY PLAN`](https://sqlite.org/eqp.html) shows the plan without running the query. The top
line is the outer loop.

| Line | Means | Worry? |
| --- | --- | --- |
| `SEARCH t USING INDEX i (a=? AND b>?)` | Jumps to the matching rows, using the columns shown | No, but check that *all* the columns you hoped for are listed |
| `SEARCH t USING INTEGER PRIMARY KEY` | Direct lookup | No |
| `USING COVERING INDEX` | Never visits the table | No |
| `SCAN t` | Reads every row | Yes, if the table is big and few rows come back |
| `SCAN t USING INDEX i` | Reads every row, in index order | Fine with a small `LIMIT`; otherwise like a scan |
| `USE TEMP B-TREE FOR ORDER BY` | Collects all matches, then sorts | Yes, with many matches and a `LIMIT` |
| `AUTOMATIC ... INDEX` | [Builds an index for this one query](https://sqlite.org/optoverview.html), then drops it | Usually a missing index on a join column |
| `CORRELATED SCALAR SUBQUERY` | Runs once per outer row | Only if its own line is a `SCAN` |

The wording changes between versions, so don't write tests against the exact text.

## Reading a Postgres plan

`EXPLAIN (ANALYZE, BUFFERS)` [really runs the statement](https://www.postgresql.org/docs/current/sql-explain.html).
For a write, wrap it in `BEGIN; ... ROLLBACK;`, on a test database. Look for, [in this order](https://www.postgresql.org/docs/current/using-explain.html):

1. Estimated rows far from actual rows: run `ANALYZE` before touching indexes.
2. A large `Rows Removed by Filter`: read and thrown away, so an index is missing a column.
3. A high `loops`: time and rows are per loop, so multiply.
4. `Seq Scan` is right for small tables and for queries that return much of the table.

## Index column order

**Columns compared with `=` first, then the one range or `ORDER BY` column.** After the first range
column, the rest no longer
[narrow the part that is read](https://use-the-index-luke.com/sql/where-clause/searching-for-ranges/greater-less-between-tuning-sql-access-filter-predicates).
"Most selective column first" is
[a myth](https://use-the-index-luke.com/sql/myth-directory/most-selective-first).

`WHERE customer_id = ? AND created_at >= ? ORDER BY created_at DESC LIMIT 20`, 300k made-up rows:

| Index | Plan | Time |
| --- | --- | --- |
| none | `SCAN` + `TEMP B-TREE` | 31 ms |
| `(created_at, customer_id)` | `SEARCH (created_at>?)` | 21 ms |
| `(customer_id, created_at)` | `SEARCH (customer_id=? AND created_at>?)` | 0.03 ms |

The second row is the trap: the plan says `SEARCH ... USING INDEX` and it is still slow.

- An index on `(a, b)` already serves queries on `a` alone. A separate index on `a` is spare.
- An index on `(a, b)` rarely helps a query on `b` alone. Both engines have a "skip scan", but it
  needs few distinct values of `a`, and in SQLite [a prior `ANALYZE`](https://sqlite.org/optoverview.html).

## Why an index is ignored

| Query | Fix |
| --- | --- |
| `WHERE date(created_at) = '2026-03-01'` | A range: `created_at >= '2026-03-01' AND created_at < '2026-03-02'` |
| `WHERE lower(email) = ?` | [Index the expression](https://use-the-index-luke.com/sql/where-clause/functions): `(lower(email))`. SQLite can also use a `COLLATE NOCASE` column |
| `LIKE '%word%'` | Full-text search, or accept the scan |
| `LIKE 'word%'` in SQLite | `LIKE` ignores case, so it needs a [`NOCASE` index](https://sqlite.org/optoverview.html), or use `GLOB 'word*'` |
| `a = ? OR b = ?` | An index on each |
| Text column compared with a number | Store and bind the same type |

## Covering and partial

- **Covering** (adding the selected columns): a
  [second step, not a first one](https://use-the-index-luke.com/sql/clustering/index-only-scan-covering-index),
  for a hot query that reads many rows. Postgres has `INCLUDE (col)`. SQLite has no `INCLUDE`; add the
  column at the end.
- **Partial**: `CREATE INDEX jobs_waiting ON jobs(run_at) WHERE status = 'waiting'`, for a small hot part
  of a big table. The query must repeat the condition
  [in the same form](https://sqlite.org/partialindex.html). Write it as a literal, not a parameter,
  so that every prepared plan can use it.

## Too many indexes

[Every insert pays for every index](https://use-the-index-luke.com/sql/dml/insert). Before advising a drop:

- Name the index that takes over, or show that no query in the repo uses it. It may serve reports or
  ad-hoc work, so say "no query in this repo" and not "unused".
- Never drop a `UNIQUE` index for speed. It is a rule, not a shortcut.
- Postgres counts uses in [`pg_stat_user_indexes.idx_scan`](https://www.postgresql.org/docs/current/monitoring-stats.html),
  but replicas count apart and the numbers can be reset. SQLite keeps no count.

## N+1 queries

One query for a list, then one more per row.

- **Postgres, or any database over a network**: a finding. Each query is a
  [round trip](https://use-the-index-luke.com/sql/join/nested-loops-join-n1-problem). Use a join, or one
  `WHERE id = ANY($1)`.
- **SQLite inside the app**: [mostly not a problem](https://sqlite.org/np1queryprob.html); there is no
  trip. Check only that the inner query uses an index. If it scans, fix the index, not the loop.
  Hosted SQLite reached over a network counts as Postgres here.

## Paging

`OFFSET 250000` [reads and throws away](https://use-the-index-luke.com/no-offset) 250,000 rows, and rows
repeat or go missing when data changes between pages. Remember the last row instead:

```sql
SELECT id, total FROM orders
WHERE (created_at, id) < (:last_created_at, :last_id)
ORDER BY created_at DESC, id DESC LIMIT 20;     -- index on (created_at, id)
```

End the sort with a unique column, or rows with the same time get lost between pages. The price: no
"jump to page 37". `OFFSET` is fine for a few pages, an admin screen or a small table.
