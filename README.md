# Safe spreadsheet import

Spreadsheets are full of amounts that make sense to a person and confuse a computer. (300) often means minus 300, 19.999 isn’t a real price, and 12,50 could be £12.50 or £1,250.

This imports a sheet of costs into a database. It reads every amount to the exact penny and flags anything it can’t be sure of. Either the whole sheet is saved or none of it is.

The club and its costs are made up.

## What it does with a messy sheet

```text
$ python3 import_sheet.py sheets/needs-fixing.csv
Nothing was saved. 4 rows need fixing:
- Row 2, Hall hire: there’s something in a column with no heading. An amount with a comma needs quotes around it.
- Row 5, Catering: “twelve” isn’t an amount I can be sure of.
- Row 6, Bunting: “12,50” isn’t an amount I can be sure of.
- Row 7, Stickers: “19.999” has more than two decimal places.
```

Row 2 is the sneaky one. The file says `Hall hire,£1,250.00` without quotes, so a simple import would read it as £1.

Once those are fixed, it saves everything:

```text
$ python3 import_sheet.py sheets/open-day.csv
Saved 6 rows from open-day.csv. Total £1,454.94.
```

## How it works

1. **Amounts become whole pence.** £84.50 is stored as 8450, so there are no tiny rounding errors to add up. This part is in [`amounts.py`](./amounts.py).
2. **Nothing is guessed or rounded.** Commas only count between thousands. In Excel, a cell shown as €5.00 is stored as a plain 5, so it checks how the cell is displayed too.
3. **Every problem is listed at once**, with the same row number you see in the spreadsheet. This part is in [`sheets.py`](./sheets.py).
4. **Rows are saved in one transaction.** One of the [tests](./tests/test_import.py) kills the program halfway through saving, then checks that none of the new rows were kept.

## Run it

You’ll need Python 3.11 or later. CSV files don’t need anything else.

```sh
python3 import_sheet.py sheets/needs-fixing.csv
python3 import_sheet.py sheets/open-day.csv
```

The costs go into `costs.db`, or wherever you choose with `--database`. For Excel files and the tests:

```sh
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
.venv/bin/python import_sheet.py sheets/open-day.xlsx
.venv/bin/python -m pytest -q
```

## What it leaves out

- **Spotting a repeat.** Import the same file twice and its costs are saved twice.
- **Total rows.** A row called “Total” is saved like any other, so leave it out of the sheet.
- **Other currencies.** Everything is in pounds, and anything else is flagged.
- **More than one sheet.** It won’t choose between them, so keep the costs on one.
