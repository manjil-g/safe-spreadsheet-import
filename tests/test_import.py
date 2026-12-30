import sqlite3
import subprocess
import sys

import pytest

from conftest import ROOT
from import_sheet import main, save
from sheets import Cost

GOOD, WRONG = ROOT / "sheets" / "open-day.csv", ROOT / "sheets" / "needs-fixing.csv"


@pytest.fixture
def database(tmp_path):
    return tmp_path / "costs.db"


def saved(database):
    with sqlite3.connect(database) as connection:
        return connection.execute("SELECT sheet, row, item, pence FROM costs ORDER BY row").fetchall()


def test_a_clear_sheet_is_saved(database, capsys):
    assert main([str(GOOD), "--database", str(database)]) == 0
    assert capsys.readouterr().out == "Saved 6 rows from open-day.csv. Total £1,454.94.\n"
    assert len(saved(database)) == 6
    assert saved(database)[1] == ("open-day.csv", 3, "Deposit returned", -30000)


def test_one_bad_row_stops_the_whole_sheet(database, capsys):
    assert main([str(WRONG), "--database", str(database)]) == 1
    output = capsys.readouterr()
    assert output.out == ""
    assert output.err.startswith("Nothing was saved. 4 rows need fixing:\n- Row 2, Hall hire: ")
    assert not database.exists()


def test_a_bad_sheet_leaves_earlier_costs_alone(database):
    main([str(GOOD), "--database", str(database)])
    main([str(WRONG), "--database", str(database)])
    assert len(saved(database)) == 6


def test_an_error_halfway_through_saving_keeps_nothing(database):
    costs = [Cost(2, "Posters", 1200), Cost(3, None, 500)]  # The database refuses a cost without an item.
    with pytest.raises(sqlite3.IntegrityError):
        save(costs, "costs.csv", database)
    assert saved(database) == []


def test_a_crash_halfway_through_saving_keeps_nothing(database):
    save([Cost(2, "Earlier", 100)], "earlier.csv", database)
    script = f"""
import os, sys
sys.path.insert(0, {str(ROOT)!r})
from import_sheet import save
from sheets import Cost
def costs():
    for row in range(2, 50_000):
        yield Cost(row, "Posters", 1200)
    os._exit(9)  # As sudden as a power cut.
save(costs(), "costs.csv", {str(database)!r})
"""
    assert subprocess.run([sys.executable, "-c", script], timeout=30).returncode == 9
    assert [item for _, _, item, _ in saved(database)] == ["Earlier"]


def test_a_problem_with_the_file_is_explained(database, capsys):
    assert main(["missing.csv", "--database", str(database)]) == 1
    assert "missing.csv" in capsys.readouterr().err


def test_a_database_that_cannot_be_used_is_explained(tmp_path, capsys):
    path = tmp_path / "costs.db"
    path.write_text("This isn't a database, it's a shopping list.")
    assert main([str(GOOD), "--database", str(path)]) == 1
    assert "costs.db" in capsys.readouterr().err
    assert path.read_text().endswith("shopping list.")
