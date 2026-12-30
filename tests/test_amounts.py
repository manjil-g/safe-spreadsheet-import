from datetime import datetime

import pytest

from amounts import pounds, read_amount


@pytest.mark.parametrize(
    "cell, pence",
    [
        ("£1,250.00", 125000),
        ("1250", 125000),
        ("1,234,567.89", 123456789),
        ("(300)", -30000),
        ("(£300.50)", -30050),
        ("-4.5", -450),
        ("-£5", -500),
        ("£-5", -500),
        ("−5", -500),  # The longer minus sign that websites and Word use.
        ("£ 84.5 ", 8450),
        ("0.29", 29),
        ("1.15", 115),
        ("0", 0),
        ("(0)", 0),
    ],
)
def test_text_becomes_exact_pence(cell, pence):
    assert read_amount(cell) == pence


@pytest.mark.parametrize("cell, pence", [(1250, 125000), (84.5, 8450), (-300.0, -30000), (0.1 + 0.2, 30), (1.15, 115), (0, 0)])
def test_a_number_cell_is_read_as_excel_shows_it(cell, pence):
    assert read_amount(cell) == pence


@pytest.mark.parametrize("cell", [None, "", "   ", "\u00a0"])
def test_a_missing_amount_is_not_zero(cell):
    with pytest.raises(ValueError, match="no amount"):
        read_amount(cell)


@pytest.mark.parametrize(
    "cell",
    ["twelve", "12a", "1.2.3", "--5", "(-5)", "-(5)", "££5", "(5", "5)", "()", "£", "$5", "€5", "5%", "1e3", "#REF!", "+5", ".5", "5.", "٣"],
)
def test_anything_unclear_is_refused(cell):
    with pytest.raises(ValueError, match="isn’t an amount"):
        read_amount(cell)


@pytest.mark.parametrize("cell", ["12,50", "1,2,3", "1,25.00", "1250,000", ",250", "1.250,00"])
def test_a_comma_only_counts_between_thousands(cell):
    # 12,50 could be £12.50 or £1,250, so it's not ours to decide.
    with pytest.raises(ValueError, match="isn’t an amount"):
        read_amount(cell)


@pytest.mark.parametrize("cell", ["19.999", 19.999, 1 / 3, "0.001", "5.000"])
def test_part_pennies_are_never_rounded(cell):
    with pytest.raises(ValueError, match="two decimal places"):
        read_amount(cell)


@pytest.mark.parametrize("cell", ["9" * 13, 1e20, "9" * 100_000])
def test_a_huge_amount_is_refused_and_shortened_in_the_message(cell):
    with pytest.raises(ValueError, match="too large") as error:
        read_amount(cell)
    assert len(str(error.value)) < 80


@pytest.mark.parametrize("cell", [True, False, datetime(2026, 6, 6)])
def test_ticks_and_dates_are_not_amounts(cell):
    with pytest.raises(ValueError, match="isn’t an amount"):
        read_amount(cell)


@pytest.mark.parametrize("pence, text", [(125000, "£1,250.00"), (-30005, "-£300.05"), (7, "£0.07"), (0, "£0.00")])
def test_pence_are_shown_as_pounds(pence, text):
    assert pounds(pence) == text
