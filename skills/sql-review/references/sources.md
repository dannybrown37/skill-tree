# Sources

Read on 2026-12-29. Linked where each rule is used. Timings marked "our test" ran on SQLite 3.47.1
with made-up rows; expect the shape to repeat, not the numbers.

| Source | Used for | Know this |
| --- | --- | --- |
| SQLite: [query planner](https://sqlite.org/queryplanner.html), [optimizer](https://sqlite.org/optoverview.html), [EXPLAIN QUERY PLAN](https://sqlite.org/eqp.html), [ANALYZE](https://sqlite.org/lang_analyze.html), [partial indexes](https://sqlite.org/partialindex.html) | Indexes, plans | The plan's wording is not a stable format |
| SQLite: [isolation](https://sqlite.org/isolation.html), [transactions](https://sqlite.org/lang_transaction.html), [WAL](https://sqlite.org/wal.html), [pragmas](https://sqlite.org/pragma.html) | Locks, settings | The WAL page covers the 2026 WAL-reset bug |
| SQLite: [ALTER TABLE](https://sqlite.org/lang_altertable.html), [foreign keys](https://sqlite.org/foreignkeys.html), [STRICT](https://sqlite.org/stricttables.html), [types](https://sqlite.org/datatype3.html), [NULLs](https://sqlite.org/nulls.html), [quirks](https://sqlite.org/quirks.html), [AUTOINCREMENT](https://sqlite.org/autoinc.html) | Tables, rebuilds | `ALTER COLUMN` is new in 3.53 (April 2026) |
| SQLite: [backup](https://sqlite.org/backup.html), [VACUUM](https://sqlite.org/lang_vacuum.html), [How To Corrupt](https://sqlite.org/howtocorrupt.html), [over a network](https://sqlite.org/useovernet.html), [Appropriate Uses](https://sqlite.org/whentouse.html), [N+1](https://sqlite.org/np1queryprob.html), [FTS5](https://sqlite.org/fts5.html) | Copies, limits, search | |
| PostgreSQL 19: [ALTER TABLE](https://www.postgresql.org/docs/current/sql-altertable.html), [CREATE INDEX](https://www.postgresql.org/docs/current/sql-createindex.html), [locks](https://www.postgresql.org/docs/current/explicit-locking.html), [isolation](https://www.postgresql.org/docs/current/transaction-iso.html), [timeouts](https://www.postgresql.org/docs/current/runtime-config-client.html) | Live changes | Links follow the newest version |
| PostgreSQL 19: [EXPLAIN](https://www.postgresql.org/docs/current/using-explain.html), [multicolumn](https://www.postgresql.org/docs/current/indexes-multicolumn.html), [examining index usage](https://www.postgresql.org/docs/current/indexes-examine.html), [constraints](https://www.postgresql.org/docs/current/ddl-constraints.html) | Plans, tables | Nothing here was run on a Postgres server |
| Markus Winand, [Use The Index, Luke](https://use-the-index-luke.com/) | Column order, covering, paging, N+1 | Written for client/server databases |
| Andrew Kane, [strong_migrations](https://github.com/ankane/strong_migrations) | Safe order of steps, lock timeout | A Rails tool; the SQL carries over |
| Drivers: [Python](https://docs.python.org/3/library/sqlite3.html), [better-sqlite3](https://github.com/WiseLibs/better-sqlite3/blob/master/docs/compilation.md), [node:sqlite](https://nodejs.org/api/sqlite.html) | Defaults | Check the installed version |

## Where they disagree

| Question | They say | We follow |
| --- | --- | --- |
| Is N+1 a bug? | Winand and most guides: yes. SQLite: not when the database runs inside the app | **Both.** It is the round trip that costs, so it depends on the engine |
| `synchronous` in WAL? | SQLite's default is `FULL`. Its docs call `NORMAL` the best balance for most WAL apps, and `better-sqlite3` ships that | **`NORMAL`**, but `FULL` where a commit is a promise |
| Does column 2 of an index help alone? | Winand: no. SQLite and Postgres 18+: sometimes, by skip scan | **Plan as if it doesn't.** Skip scan needs few distinct values in column 1 |
| Four columns in an index? | strong_migrations warns above three. Winand and SQLite set no number | **No number.** Each column needs a query that uses it |
| Lock timeout? | strong_migrations: 10 s. Postgres names no value | **5 s** *(ours)*: queries pile up while it waits |
