"""Import a spreadsheet of costs: every row, or none of them."""
import argparse
import sqlite3
import sys
from pathlib import Path

from amounts import pounds
from sheets import read_costs

TABLE = """
CREATE TABLE IF NOT EXISTS costs (
    id INTEGER PRIMARY KEY,
    sheet TEXT NOT NULL,
    row INTEGER NOT NULL,
    item TEXT NOT NULL,
    pence INTEGER NOT NULL
)"""


def save(costs, sheet, database):
    """Save every cost in one transaction. If anything stops it, even a power cut, none of them are kept."""
    connection = sqlite3.connect(database)
    try:
        with connection:
            connection.execute(TABLE)
            connection.executemany(
                "INSERT INTO costs (sheet, row, item, pence) VALUES (?, ?, ?, ?)",
                ((sheet, cost.row, cost.item, cost.pence) for cost in costs),
            )
    finally:
        connection.close()


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("sheet", type=Path, help="a .csv or .xlsx file with Item and Amount columns")
    parser.add_argument("--database", type=Path, default=Path("costs.db"), help="where to save the costs (costs.db)")
    options = parser.parse_args(argv)

    try:
        costs, problems = read_costs(options.sheet)
        if problems:
            count = "1 row needs" if len(problems) == 1 else f"{len(problems)} rows need"
            raise ValueError("\n- ".join([f"{count} fixing:", *problems]))
        save(costs, options.sheet.name, options.database)
    except ValueError as error:
        print(f"Nothing was saved. {error}", file=sys.stderr)
        return 1
    except sqlite3.Error as error:
        print(f"Nothing was saved. Couldn’t use {options.database.name}: {error}.", file=sys.stderr)
        return 1

    rows = "1 row" if len(costs) == 1 else f"{len(costs)} rows"
    print(f"Saved {rows} from {options.sheet.name}. Total {pounds(sum(cost.pence for cost in costs))}.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
