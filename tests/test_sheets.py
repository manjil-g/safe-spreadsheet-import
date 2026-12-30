from datetime import date

import openpyxl
import pytest

from conftest import ROOT
from sheets import Cost, read_costs

GOOD = ROOT / "sheets" / "open-day.csv"


@pytest.fixture
def csv_file(tmp_path):
    def write(content):
        path = tmp_path / "costs.csv"
        path.write_bytes(content if isinstance(content, bytes) else content.encode())
        return path

    return write


@pytest.fixture
def excel_file(tmp_path):
    def write(*rows):
        book = openpyxl.Workbook()
        for row in rows:
            book.active.append(row)
        path = tmp_path / "costs.xlsx"
        book.save(path)
        return path

    return write


def test_every_row_is_read():
    costs, problems = read_costs(GOOD)
    assert problems == []
    assert costs[0] == Cost(2, "Hall hire", 125000)
    assert sum(cost.pence for cost in costs) == 145494


def test_the_excel_example_matches_the_csv_one():
    assert read_costs(ROOT / "sheets" / "open-day.xlsx") == read_costs(GOOD)


def test_every_problem_is_listed_with_its_row():
    _, problems = read_costs(ROOT / "sheets" / "needs-fixing.csv")
    assert [problem.split(":")[0] for problem in problems] == ["Row 2, Hall hire", "Row 5, Catering", "Row 6, Bunting", "Row 7, Stickers"]


def test_an_amount_split_by_its_own_comma_is_not_read_as_one_pound(csv_file):
    costs, problems = read_costs(csv_file("Item,Amount\nHall hire,£1,250.00\n"))
    assert costs == []
    assert "no heading" in problems[0]


def test_columns_are_found_by_name(csv_file):
    costs, _ = read_costs(csv_file("Date, AMOUNT ,Notes,item\n6 June,12,Paid,Posters\n"))
    assert costs == [Cost(2, "Posters", 1200)]


def test_blank_rows_are_skipped_but_still_counted(csv_file):
    costs, problems = read_costs(csv_file("Item,Amount\n\n , \nPosters,12\n"))
    assert (costs, problems) == ([Cost(4, "Posters", 1200)], [])


def test_a_cell_with_a_line_break_does_not_shift_the_row_numbers(csv_file):
    costs, _ = read_costs(csv_file('Item,Amount\n"Posters\nand flyers",12\nStickers,5\n'))
    assert [cost.row for cost in costs] == [2, 3]


def test_a_row_needs_an_item(csv_file):
    _, problems = read_costs(csv_file("Item,Amount\n,12\n"))
    assert problems == ["Row 2: there’s no item."]


def test_a_short_row_has_no_amount(csv_file):
    _, problems = read_costs(csv_file("Item,Amount\nPosters\n"))
    assert problems == ["Row 2, Posters: there’s no amount."]


@pytest.mark.parametrize("encoding", ["utf-8", "utf-8-sig", "cp1252"])
def test_the_pound_sign_survives_however_excel_saved_it(csv_file, encoding):
    costs, problems = read_costs(csv_file("Item,Amount\nCafé,£5\n".encode(encoding)))
    assert (costs, problems) == ([Cost(2, "Café", 500)], [])


@pytest.mark.parametrize(
    "content, message",
    [
        ("", "headings"),
        ("Item,Cost\nPosters,12\n", "Amount"),
        ("Amount,Item,Amount\n1,Posters,2\n", "more than one Amount"),
        ("Item,Amount\n", "no rows"),
        ('Item,Amount\nPosters,"12\nStickers,5\n', "quote"),
        ("Item,Amount\nPosters,12\n".encode("utf-16"), "headings"),
    ],
)
def test_a_sheet_that_cannot_be_read_is_explained(csv_file, content, message):
    with pytest.raises(ValueError, match=message):
        read_costs(csv_file(content))


def test_excel_numbers_dates_and_empty_cells(excel_file):
    path = excel_file(["Item", "Amount"], ["Sum", 0.1 + 0.2], ["Date", date(2026, 6, 6)], ["Empty", None], ["Text", "(300)"])
    costs, problems = read_costs(path)
    assert costs == [Cost(2, "Sum", 30), Cost(5, "Text", -30000)]
    assert [problem.split(":")[0] for problem in problems] == ["Row 3, Date", "Row 4, Empty"]


def test_an_excel_formula_without_a_saved_answer_is_not_zero(excel_file):
    _, problems = read_costs(excel_file(["Item", "Amount"], ["Total", "=1+1"]))
    assert problems == ["Row 2, Total: there’s no amount."]


@pytest.mark.parametrize("name, content", [("costs.xlsx", b"not a workbook"), ("costs.xls", b""), ("costs.pdf", b"")])
def test_other_files_are_explained(tmp_path, name, content):
    (tmp_path / name).write_bytes(content)
    with pytest.raises(ValueError, match=name):
        read_costs(tmp_path / name)


def test_a_missing_file_is_explained(tmp_path):
    with pytest.raises(ValueError, match="missing.csv"):
        read_costs(tmp_path / "missing.csv")


@pytest.mark.parametrize("style", ["[$€-2] #,##0.00", '"$"#,##0.00', "\\$0", "[$USD] 0.00", "¥0", "0%"])
def test_a_number_shown_in_another_currency_is_not_read_as_pounds(tmp_path, style):
    book = openpyxl.Workbook()
    for row in (["Item", "Amount"], ["Posters", 5]):
        book.active.append(row)
    book.active["B2"].number_format = style
    book.save(tmp_path / "costs.xlsx")
    costs, problems = read_costs(tmp_path / "costs.xlsx")
    assert (costs, len(problems)) == ([], 1)


@pytest.mark.parametrize("style", ["General", "0.00", "£#,##0.00", "[$£-809]#,##0.00;[Red]-[$£-809]#,##0.00", "[$GBP] 0.00", '_-"£"* #,##0.00_-', "[$-809]0.00"])
def test_the_ways_excel_shows_pounds_are_fine(tmp_path, style):
    book = openpyxl.Workbook()
    for row in (["Item", "Amount"], ["Posters", 5]):
        book.active.append(row)
    book.active["B2"].number_format = style
    book.save(tmp_path / "costs.xlsx")
    assert read_costs(tmp_path / "costs.xlsx") == ([Cost(2, "Posters", 500)], [])


def test_a_hidden_sheet_is_never_the_one_imported(tmp_path):
    book = openpyxl.Workbook()
    book.active.append(["Item", "Amount"])
    book.active.append(["Secret", 1])
    book.active.sheet_state = "hidden"
    for row in (["Item", "Amount"], ["Posters", 5]):
        book.create_sheet("Costs").append(row) if row[0] == "Item" else book["Costs"].append(row)
    book.save(tmp_path / "costs.xlsx")
    assert read_costs(tmp_path / "costs.xlsx")[0] == [Cost(2, "Posters", 500)]


def test_two_visible_sheets_are_not_guessed_between(tmp_path):
    book = openpyxl.Workbook()
    book.create_sheet("More costs")
    book.save(tmp_path / "costs.xlsx")
    with pytest.raises(ValueError, match="more than one sheet"):
        read_costs(tmp_path / "costs.xlsx")
