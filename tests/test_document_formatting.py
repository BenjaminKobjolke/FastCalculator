"""Tests for how evaluated document lines are rendered in the results pane."""

import pytest

from gui.document_evaluator import (
    evaluate_document,
    format_result,
    inherited_styles,
)


def _formatted(text: str) -> list[str]:
    """Render a whole document the way the GUI does: each result formatted with
    its own line and the resolved source/group decimal style."""
    lines = text.split("\n")
    results = evaluate_document(text)
    styles = inherited_styles(lines, results)
    return [
        format_result(r, line, style)
        for line, r, style in zip(lines, results, styles, strict=False)
    ]


def test_format_number_trims_integers() -> None:
    results = evaluate_document("6 / 2\n9 / 2")
    assert format_result(results[0]) == "3"
    assert format_result(results[1]) == "4.5"


def test_radix_output_formats_verbatim_and_copy_last_value() -> None:
    from gui.commands import last_result_text

    lines = ["255 in hex", "10 to bin", "15 in oct"]
    results = evaluate_document("\n".join(lines))
    assert [format_result(result, line) for result, line in zip(results, lines, strict=True)] == [
        "0xFF",
        "0b1010",
        "0o17",
    ]
    assert last_result_text(lines, results) == "0o17"


def test_percent_output_formats_value_and_copy_last_value() -> None:
    from gui.commands import last_result_text

    lines = ["0.25 in %", "3/8 in %", "1.19 in %", "0,125 in Prozent", "-0.5 to %"]
    results = [evaluate_document(line)[0] for line in lines]

    assert [
        format_result(result, line) for result, line in zip(results, lines, strict=True)
    ] == ["25%", "37.5%", "119%", "12,5%", "-50%"]
    assert last_result_text(lines, results) == "-50%"


def test_percent_output_max_decimals_caps_repeating_fraction() -> None:
    assert format_result(evaluate_document("1/3 in %")[0], "1/3 in %", None, 2) == "33.33%"


def test_radix_continuation_replaces_running_total() -> None:
    results = evaluate_document("5\n- 1 in hex\n$sum")
    assert [result.value for result in results] == [5, 4, 4]


def test_output_mirrors_input_decimal_style() -> None:
    line = "100.00 + 19%"
    r = evaluate_document(line)[0]
    assert format_result(r, line) == "119.00"

    line = "100,00 + 19%"
    r = evaluate_document(line)[0]
    assert format_result(r, line) == "119,00"

    # No explicit decimals in input -> keep the plain formatting.
    line = "100 + 19%"
    r = evaluate_document(line)[0]
    assert format_result(r, line) == "119"


def test_max_decimals_caps_long_fractions() -> None:
    r = evaluate_document("10/3")[0]
    assert format_result(r, "10/3", max_decimals=2) == "3.33"


def test_max_decimals_trims_instead_of_padding() -> None:
    # cap, don't pad: whole/short results keep their natural width
    assert format_result(evaluate_document("5+5")[0], "5+5", max_decimals=2) == "10"
    assert format_result(evaluate_document("5/2")[0], "5/2", max_decimals=2) == "2.5"


def test_max_decimals_zero_rounds_to_integer() -> None:
    r = evaluate_document("10/3")[0]
    assert format_result(r, "10/3", max_decimals=0) == "3"


def test_max_decimals_caps_input_style_keeps_separator() -> None:
    line = "100,00 + 19%"
    r = evaluate_document(line)[0]
    assert format_result(r, line, max_decimals=1) == "119,0"


def test_max_decimals_never_extends_input_style() -> None:
    line = "1,5 * 3"
    r = evaluate_document(line)[0]
    assert format_result(r, line, max_decimals=3) == "4,5"


def test_running_results_format() -> None:
    assert _formatted("10 km") == ["10 km"]
    assert _formatted("50:00 / 10 km") == ["5:00 /km"]
    assert _formatted("10 km / 50:00") == ["12 km/h"]
    assert _formatted("1:23:45") == ["1:23:45"]
    assert _formatted("30 min") == ["30:00"]
    assert _formatted("4:30 min/km * 42.195 km") == ["3:09:53"]
    assert _formatted("10 km in mi") == ["6.214 mi"]
    assert _formatted("24:30 - 25:10") == ["-0:40"]
    assert _formatted("-0:40") == ["-0:40"]
    assert _formatted("5:00 /km - 5:10 /km") == ["-0:10 /km"]
    assert _formatted("5:00 /km + 0:10\n5:00 /km - 10 s\n8:00 /mi + 45 s") == [
        "5:10 /km", "4:50 /km", "8:45 /mi"
    ]


def test_length_conversions_and_mixed_arithmetic_format() -> None:
    assert _formatted("186 cm in feet\n150 cm in ft\n50 cm in inches\n6 ft in cm") == [
        "6.102 ft", "4.921 ft", "19.69 inch", "182.9 cm"
    ]
    assert _formatted("5 ft + 30 cm\n30 cm + 5 ft") == ["182.4 cm", "5.984 ft"]
    assert _formatted("2,54 cm in inches") == ["1 inch"]


def test_units_flow_through_leading_operator() -> None:
    # the reported case: "* 42 km" under a pace line = pace * distance = time
    assert _formatted("3:22 / 1 km\n* 42 km") == ["3:22 /km", "2:21:24"]


def test_bare_time_scaled_by_distance() -> None:
    # a duration line then "* 42 km" multiplies the time by 42 -> finish time
    assert _formatted("3:22\n* 42 km") == ["3:22", "2:21:24"]


def test_homogeneous_unit_group_sums_with_unit() -> None:
    assert _formatted("5 km\n3 km\n$sum") == ["5 km", "3 km", "8 km"]


def test_leading_operator_scales_unit_total() -> None:
    assert _formatted("5 km\n3 km\n* 2") == ["5 km", "3 km", "16 km"]


def test_distance_keeps_input_decimal_separator() -> None:
    # comma-locale input -> comma-formatted number, still with the unit suffix
    assert _formatted("5,5 mi + 3 km") == ["11,85 km"]


def test_leading_operator_inherits_group_decimal_style() -> None:
    out = _formatted("2000,00\n- 500")
    assert out == ["2000,00", "1500,00"]


def test_numbered_continuation_label_inherits_decimal_style() -> None:
    assert _formatted("2000,00\nStep 1: - 500") == ["2000,00", "1500,00"]


def test_inline_line_inherits_group_decimal_style() -> None:
    # Euro is now a real unit, so the inline result retains its currency label.
    out = _formatted("Angebot: 2000,00 Euro\nDiscount: $sum - 35%")
    assert out == ["2000,00 €", "1300,00 €"]


def test_inline_line_without_group_decimals_stays_integer() -> None:
    # No decimals anywhere in the group -> no spurious ",00".
    out = _formatted("10\n20\n$sum")
    assert out[2] == "30"


def test_blank_line_resets_inherited_style() -> None:
    # The ",00" group ends at the blank line; the next group is decimal-free.
    out = _formatted("100,00\n\n5\n$sum")
    assert out[3] == "5"


def test_inline_line_with_own_decimals_uses_own_places() -> None:
    # The line carries its own decimals -> they win over the group's place count.
    out = _formatted("100,00\n$sum + 1,5")
    assert out[1] == "101,5"


def test_non_inline_line_does_not_inherit_group_style() -> None:
    # Only "$"-var lines inherit; a plain expression keeps its own formatting.
    out = _formatted("100,00\n5 * 3")
    assert out[1] == "15"


def test_bool_result_formats_as_text() -> None:
    results = evaluate_document("5 == 5\n5 ist gleich 3")
    # Bool text is verbatim: decimal styling and /round caps never touch it.
    assert format_result(results[0], "5 == 5", max_decimals=2) == "true"
    assert format_result(results[1], "5 ist gleich 3") == "falsch"


def test_bool_line_is_transparent_to_sum() -> None:
    results = evaluate_document("5\n3\n5 == 5\n$sum")
    assert results[3].value == 8


def test_bool_line_does_not_restart_unit_group() -> None:
    assert _formatted("5 km\n3 km\n2 == 2\n$sum") == ["5 km", "3 km", "true", "8 km"]


def test_blank_line_shows_the_group_total_with_its_unit() -> None:
    text = "Monitor: 60 Watt\nPC: 100 Watt\nLED: 150 Watt\n"
    results = evaluate_document(text)
    lines = text.split("\n")
    assert [format_result(r, line) for r, line in zip(results, lines, strict=True)] == [
        "60 Watt",
        "100 Watt",
        "150 Watt",
        "310 Watt",
    ]


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        # mixed labels -> the total carries none
        ("2 apples\n3 oranges\n", ["2 apples", "3 oranges", "5"]),
        # one contributing line -> no total, or the blank would echo it
        ("2 + 2\n", ["4", ""]),
        # a run of blanks shows the total once
        ("10\n20\n\n\n", ["10", "20", "30", "", ""]),
        # a continuation already folded the total in; adding again would double it
        ("10000\n- 4000\n", ["10000", "6000", "6000"]),
        # each group totals on its own
        ("10\n20\n\n1\n2\n", ["10", "20", "30", "1", "2", "3"]),
        # the total inherits the group's decimal style
        ("100,00\n50,00\n", ["100,00", "50,00", "150,00"]),
        # a trailing currency symbol is a label like any unknown unit word
        ("10,00 €\n5,00 €\n", ["10,00 €", "5,00 €", "15,00 €"]),
        ("4.992,00 € + 1.248,00 € + 1.170,00 € + 260,00 €\n", ["7.670,00 €", ""]),
        # Euro is a real unit and remains attached to the explicit total.
        (
            "Angebot: 2000,00 Euro\nRabatt: $sum - 35%\n",
            ["2000,00 €", "1300,00 €", "1300,00 €"],
        ),
    ],
)
def test_blank_line_group_totals(text: str, expected: list[str]) -> None:
    assert _formatted(text) == expected


def test_output_mirrors_input_thousands_grouping() -> None:
    line = "34.234,89 + 19%"
    r = evaluate_document(line)[0]
    assert format_result(r, line) == "40.739,52"

    line = "34,234.89 + 19%"
    r = evaluate_document(line)[0]
    assert format_result(r, line) == "40,739.52"


def test_ungrouped_input_stays_ungrouped() -> None:
    line = "20000,00 + 19%"
    r = evaluate_document(line)[0]
    assert format_result(r, line) == "23800,00"


def test_continuation_line_inherits_grouping() -> None:
    # The continuation has no decimals of its own, so it inherits ",00" *and* the grouping.
    assert _formatted("34.234,89\n- 234") == ["34.234,89", "34.000,89"]
