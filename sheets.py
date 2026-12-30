"""Read the costs in a .csv or .xlsx file, and list anything that's wrong with them."""
import csv
import io
import re
from dataclasses import dataclass
from pathlib import Path

from amounts import read_amount


@dataclass(frozen=True)
class Cost:
    row: int
    item: str
    pence: int


def read_costs(path):
    """Return the costs and a list of problems. Row numbers match the ones in the spreadsheet."""
    path = Path(path)
    rows = read_rows(path)
    headings = [tidy(cell) for cell in rows[0]] if rows else []
    item_column, amount_column = (find_column(name, headings, path.name) for name in ("Item", "Amount"))

    costs, problems = [], []
    for number, row in enumerate(rows[1:], 2):
        row = [*row, *[None] * (len(headings) - len(row))]
        if not any(tidy(cell) for cell in row):
            continue
        item = tidy(row[item_column])
        where = f"Row {number}, {item}" if item else f"Row {number}"
        if any(tidy(cell) for cell, heading in zip(row, headings + [""] * len(row)) if not heading):
            # £1,250.00 without quotes becomes £1 and 250.00, so don't trust either of them.
            problems.append(f"{where}: there’s something in a column with no heading. An amount with a comma needs quotes around it.")
            continue
        if not item:
            problems.append(f"{where}: there’s no item.")
        try:
            costs.append(Cost(number, item, read_amount(row[amount_column])))
        except ValueError as problem:
            problems.append(f"{where}: {problem}")
    if not costs and not problems:
        raise ValueError(f"{path.name} has no rows under its headings.")
    return costs, problems


def find_column(name, headings, file):
    matches = [n for n, heading in enumerate(headings) if heading.casefold() == name.casefold()]
    if not matches:
        raise ValueError(f"The first row of {file} needs headings called Item and Amount.")
    if len(matches) > 1:
        raise ValueError(f"{file} has more than one {name} column.")
    return matches[0]


def tidy(cell):
    """Show a cell on one line, without any spaces around it."""
    return "" if cell is None else " ".join(str(cell).split())


def read_rows(path):
    readers = {".csv": read_csv, ".xlsx": read_excel}
    if path.suffix.lower() not in readers:
        raise ValueError(f"{path.name} isn’t a .csv or .xlsx file.")
    try:
        return readers[path.suffix.lower()](path)
    except OSError as error:
        raise ValueError(f"Couldn’t open {path.name}: {error.strerror}.") from error


def read_csv(path):
    content = path.read_bytes()
    try:
        text = content.decode("utf-8-sig")
    except UnicodeDecodeError:
        text = content.decode("cp1252", errors="replace")  # What Excel uses for a plain CSV on Windows.
    reader = csv.reader(io.StringIO(text, newline=""), strict=True)
    try:
        return list(reader)
    except csv.Error as error:
        raise ValueError(f"{path.name} has a quote mark that’s out of place or never closed, by line {reader.line_num}.") from error


def read_excel(path):
    try:
        import openpyxl  # Imported here so that .csv files work without installing anything.
    except ModuleNotFoundError as error:
        raise ValueError("Excel files need openpyxl: pip install -r requirements.txt") from error
    try:
        book = openpyxl.load_workbook(path, data_only=True)
    except OSError:
        raise
    except Exception as error:  # A damaged workbook can fail in many different ways.
        raise ValueError(f"{path.name} isn’t a workbook that can be opened.") from error
    visible = [sheet for sheet in book.worksheets if sheet.sheet_state == "visible"]
    if len(visible) != 1:
        raise ValueError(f"{path.name} has {'more than one sheet' if visible else 'no sheets'} to import. Keep the costs on one.")
    return [[as_shown(cell) for cell in row] for row in visible[0].iter_rows(min_row=1)]


def as_shown(cell):
    """Excel stores €5.00 as a plain 5, so put back any sign that means it isn't in pounds."""
    if not isinstance(cell.value, (int, float)):
        return cell.value
    style = re.sub(r"\[\$([^\]-]*)[^\]]*\]", r"\1", cell.number_format)  # [$£-809] is Excel's way of writing £.
    other = re.search(r"[$€¥₹%]|\b(?!GBP\b)[A-Z]{3}\b", style)
    return f"{other[0]} {cell.value}" if other else cell.value
