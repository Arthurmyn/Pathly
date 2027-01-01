# Restore from backup: demonstration (DIP-78)

Done on 1 January 2027. The scripts are in [deploy/backup](../deploy/backup), how to use them on the server in [deploy/README.md](../deploy/README.md#back-up-and-restore-dip-78).

## Setup
- PostgreSQL 16.2 on the developer's computer, not the production server: Docker was not running there. The scripts ran directly (`PG_EXEC=""`), not through `docker compose exec`.
- A database `pathly_demo` with all 24 migrations and the pilot dataset (`python -m app.jobs.seed`): 20 universities, 20 programmes, 126 requirements, 20 deadlines.

## What was done and what came out
1. `backup.sh` made a dump (491 KB, 23 tables) and the file with the row counts.
2. `check-backup.sh` accepted it; `restore-test.sh` restored it into a scratch database, compared all 23 tables (245 rows) with the counts saved at backup time, and dropped the scratch database.
3. Disaster: `TRUNCATE universities CASCADE` emptied the catalogue (and 13 tables that refer to it). `restore.sh ... --yes` put the backup into the live database; the counts are the same as before.
4. A dump cut to 3000 bytes was refused by `restore-test.sh` (exit code 1).

```
### 1. backup
2027-01-01T14:30:28Z backup start backups/pathly-20270101T143028Z.dump
2027-01-01T14:30:29Z backup ok file=backups/pathly-20270101T143028Z.dump bytes=491293 tables=23
total 968
-rw-------@ 1 user  group  491293 Jan  1 19:30 pathly-20270101T143028Z.dump
-rw-------@ 1 user  group     405 Jan  1 19:30 pathly-20270101T143028Z.dump.counts
### 2. rows before the disaster
universities|20
programmes|20
requirements|126
deadlines|20
### 3. restore test on a scratch database
2027-01-01T14:30:29Z backup ok newest=backups/pathly-20270101T143028Z.dump (not older than 26 hours)
2027-01-01T14:30:29Z restore test start dump=backups/pathly-20270101T143028Z.dump scratch=pathly_demo_restore_check
2027-01-01T14:30:29Z restore test ok tables=23 rows=245 last_migration=20261219000100
### 4. disaster: truncate universities (programmes, requirements and deadlines go with them)
universities|0
programmes|0
requirements|0
deadlines|0
### 5. restore into the live database
2027-01-01T14:30:29Z restore start dump=backups/pathly-20270101T143028Z.dump into=pathly_demo
2027-01-01T14:30:29Z restore ok
universities|20
programmes|20
requirements|126
deadlines|20
### 6. scratch database dropped?
0
### 7. a broken dump is refused
2027-01-01T14:30:29Z restore test start dump=bad.dump scratch=pathly_demo_restore_check
pg_restore: error: could not read from input file: end of file
exit=1
```

## What this shows and what it does not
- It shows that a dump made by these scripts restores completely, that the comparison catches a difference, and that a damaged dump fails the test.
- The same steps run in CI against PostgreSQL 16 on every pull request (`tests/scripts/test_backup_scripts.py`).
- It does not show the production set-up: the `backup` container of `deploy/docker-compose.yml`, the `docker compose exec` mode, the cron lines and the GitHub uptime check were written but **not run on the server**. Repeat steps 1 to 3 there once (`backup/backup.sh`, then `backup/restore-test.sh`) and add the date here.
- The counts are read just before the dump, so a write in between would make the test report a difference on a busy database. With one small site this is rare; run the test again.

| Repeated on the server | Date | By | Result |
|---|---|---|---|
| | | | |
