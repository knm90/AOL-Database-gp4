# KoDes Retail Database

A 3NF MySQL 8.0 database built from the KoDes Retail transaction CSV (1,048,575 rows).

| Folder | Contents | Status |
|---|---|---|
| `Phase_1_Design/` | data profiling, ERD | Done |
| `Phase_2_Schema/` | `schema.sql`, `preprocess.py`, tests | Done |
| `Phase_3_Queries/` | `queries.sql` | Not started |
| `Phase_4_Advanced/` | `advanced.sql` | Not started |
| `backup/` | full database export | Phase 2 state |
| `docs/` | [design report](docs/KoDes_Retail_Report.md), [progress report](docs/Progress_Report.md) | |
| `setup/` | login templates | |

Run the commands below in PowerShell from this folder. `mysql` is short for `& "C:/Program Files/MySQL/MySQL Server 8.0/bin/mysql.exe"` if it is not on your PATH.

## Option A: restore the backup (no CSV needed)

Restoring replaces the tables of any existing `kodes_retail` database.

```powershell
mysql -u root -p -e "source backup/kodes_retail_backup.sql"
```

## Option B: build from the CSV

Needs Python 3 and a Windows MySQL 8.0 server with the default `secure-file-priv` folder (`C:/ProgramData/MySQL/MySQL Server 8.0/Uploads`). `schema.sql` **drops and rebuilds** `kodes_retail`.

1. Put `online_retail_data(in).csv` in `dataset/` (not in the repository).
2. In `setup/`, copy both `.example` files without that ending and replace `CHANGE_ME` with one password in both.
3. Create the login (as root), clean the data, build and test:

```powershell
mysql -u root -p -e "source setup/create_dev_user.sql"
python -I Phase_2_Schema/preprocess.py
mysql --defaults-extra-file=setup/kodes_dev.cnf -t -e "source Phase_2_Schema/schema.sql"
python -I Phase_2_Schema/tests/test_schema.py
```
