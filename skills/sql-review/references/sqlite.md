# SQLite in a running app

Check the version first (`select sqlite_version()`): it is the one *inside the driver*, not the
`sqlite3` command on the machine.

## Driver defaults

Settings other than WAL belong to **each connection**, so look at how every connection is opened,
including scripts and workers. Read from the current docs in December 2026:

| Driver | Foreign keys | Waits when locked | `BEGIN` |
| --- | --- | --- | --- |
| SQLite itself, and most bindings | [off](https://sqlite.org/foreignkeys.html) | 0 ms | deferred |
| Python `sqlite3` | off | [5 s](https://docs.python.org/3/library/sqlite3.html) | deferred, opened before a write, not before a `SELECT` |
| `better-sqlite3` | [**on**](https://github.com/WiseLibs/better-sqlite3/blob/master/docs/compilation.md) | [5 s](https://github.com/WiseLibs/better-sqlite3/blob/master/docs/api.md) | deferred; `.immediate()` on a transaction |
| `node:sqlite` | [**on**](https://nodejs.org/api/sqlite.html) | 0 ms | whatever you write |

A good start for a server app, run on every connection:

```sql
PRAGMA journal_mode = WAL;     -- stored in the file; the rest are not
PRAGMA busy_timeout = 5000;
PRAGMA foreign_keys = ON;      -- does nothing inside a transaction
PRAGMA synchronous = NORMAL;   -- see below before you copy this one
```

Turning foreign keys on does not check old rows. Run `PRAGMA foreign_key_check` first.

## "database is locked"

There is [one writer at a time](https://sqlite.org/isolation.html), in every mode. Find which case it is:

| Sign | Cause | Fix |
| --- | --- | --- |
| Fails **at once**, though a timeout is set | A transaction read first, then wrote, and someone else wrote in between. Waiting can't help: its view is [out of date](https://sqlite.org/isolation.html) (`SQLITE_BUSY_SNAPSHOT` in WAL) | `BEGIN IMMEDIATE` for any transaction that will write |
| Fails at once, no timeout set | The default is not to wait | `PRAGMA busy_timeout`, on each connection |
| Fails after the full wait | Someone holds the write lock too long | Take network calls and slow work out of the transaction; split big writes |
| Readers block writers | Rollback-journal mode | WAL |
| Rare, at start or stop | [Recovery or the last close](https://sqlite.org/wal.html) | The timeout covers it |

A longer timeout is the wrong fix for the first row, and the most common wrong advice. The same
read-then-write shape without a transaction doesn't fail; it silently loses an update. Prefer one
statement (`UPDATE stock SET n = n - 1 WHERE id = ? AND n > 0`, then check the changed-row count).

If many processes must write at the same instant and can't take turns, SQLite is
[the wrong engine](https://sqlite.org/whentouse.html). Milliseconds-long writes from a few processes
are fine.

## WAL

- Readers and the writer stop blocking each other. Suggest it when both happen at once; a one-process
  script gains little.
- [All processes must be on one machine](https://sqlite.org/wal.html).
- `-wal` and `-shm` are **part of the database**. Never delete them or copy the main file alone.
- A `-wal` file that keeps growing means a reader never finishes: look for an open cursor or a
  forgotten transaction.
- **WAL-reset bug**: versions 3.7.0 to 3.51.2 can, very rarely, corrupt a WAL database when two
  connections write or checkpoint at the same instant. [Fixed in 3.51.3](https://sqlite.org/wal.html),
  and in 3.50.7 and 3.44.6. SQLite's authors say to upgrade, and that it is no emergency: at most a
  low row.

## `synchronous` and lost data

An app crash loses nothing at any setting. [This is about power loss or an OS crash](https://sqlite.org/pragma.html#pragma_synchronous):

| Setting | WAL | Rollback journal |
| --- | --- | --- |
| `FULL` (default) | Safe, every commit kept | Safe; the very last commit may be lost |
| `NORMAL` | Safe, but the last commits may be lost | Very small risk of corruption |
| `OFF` | **Can corrupt** | **Can corrupt** |

`NORMAL` with WAL suits most apps. Keep `FULL` where a commit is a promise: payments, or a message
you have told the sender you stored. `OFF` only for a file you can rebuild.

## Copying a database that is open

`cp` is not safe: it can [mix old and new pages](https://sqlite.org/howtocorrupt.html) and misses what is
still in `-wal`. In our test the copy of a small, live WAL database had **no tables at all**. Use:

- `VACUUM INTO '/path/copy.db'`: a clean, compact copy. The target must not exist yet.
- `.backup` in the shell, or the driver's [backup call](https://sqlite.org/backup.html).
- `sqlite3_rsync` for another machine (3.47 and up).

Check the copy: open it, `PRAGMA integrity_check`, count rows. Where copies go, how often, and restore
drills belong to `skill-tree:reliability-review`.

To restore, stop the app, then remove the old `-wal` and `-shm` along with the old file. An old `-wal`
beside a new database can corrupt it.

## Network drives

NFS, SMB, EFS and synced folders (Dropbox, OneDrive): [locks and syncs can't be trusted](https://sqlite.org/useovernet.html),
and WAL doesn't work across machines. Working in tests proves nothing. Put the file on a local disk
with one service in front, or use Postgres. A block volume (EBS, a cloud disk) mounted on one machine
is a local disk: not a finding.

## Statistics

`PRAGMA optimize` [refreshes what the planner knows](https://sqlite.org/lang_analyze.html): before closing a
short connection; for a long one, `PRAGMA optimize=0x10002` on opening and `PRAGMA optimize` daily;
and after adding an index. From 3.46 it limits its own time. A cheap habit, but rarely worth a row alone.

## FTS5

- An index with `content='notes'` [does not follow the table](https://sqlite.org/fts5.html). It needs insert,
  update **and** delete triggers, where delete and update pass the *old* values through the special
  `'delete'` command. One missing trigger means stale or ghost results.
- Triggers don't add old rows. After creating them: `INSERT INTO notes_fts(notes_fts) VALUES('rebuild')`.
- Check it, on a copy: `INSERT INTO notes_fts(notes_fts, rank) VALUES('integrity-check', 1)`. On a stale index it
  fails with "database disk image is malformed". That means the index, not the file; `rebuild` fixes it.
- With `content_rowid`, point at a real `INTEGER PRIMARY KEY`.
  [`VACUUM` may renumber](https://sqlite.org/lang_vacuum.html) plain rowids.
- What a person types is parsed as a query even when bound: `it's` or `c++` raises a syntax error. Put
  each word in double quotes, and double any quote inside it.

## Small traps

- `WHERE status = "open"`: double quotes mean a column, and a typo
  [silently becomes a string](https://sqlite.org/quirks.html). Use single quotes.
- A connection opened before a `fork()` and used in the child
  [can corrupt the file](https://sqlite.org/howtocorrupt.html). Open it in the child (gunicorn `--preload`, worker pools).
