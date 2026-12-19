import math
from datetime import date

import pytest

from engine import Scope, evaluate
from engine.units import dimensionless


def _val(expr: str) -> float:
    r = evaluate(expr, {})
    assert r.success, r.error
    assert r.value is not None
    return r.value


def test_basic_operators() -> None:
    assert _val("2 + 3") == 5
    assert _val("10 - 4") == 6
    assert _val("6 * 7") == 42
    assert _val("9 / 2") == 4.5
    assert _val("10 % 3") == 1
    assert _val("2 ^ 8") == 256


def test_percent() -> None:
    assert _val("100 * 19%") == 19
    assert _val("100 + 19%") == 119
    assert _val("100 - 19%") == 81
    assert _val("100 / 50%") == 200
    assert _val("19%") == pytest.approx(0.19)
    assert _val("50%") == 0.5
    assert _val("10 % 3") == 1  # bare modulo still works
    assert _val("200 + 10 percent") == 220


def test_percent_phrases_english_and_german() -> None:
    assert _val("20% of 50") == 10
    assert _val("5% on 30") == pytest.approx(31.5)
    assert _val("6% off 40") == pytest.approx(37.6)
    assert _val("50 as % of 200") == 25
    assert _val("50 as a % of 200") == 25
    assert _val("20% von 50") == 10


def test_percent_phrases_keep_units_labels_and_decimal_commas() -> None:
    unit_result = evaluate("20% of 50 km", {})
    assert unit_result.success and unit_result.kind == "distance" and unit_result.unit == "km"
    assert _val("20,5% of 3,5") == pytest.approx(0.7175)
    assert evaluate("Tax: 20% of 50", {}).value == 10


@pytest.mark.parametrize(
    ("expression", "expected"),
    [
        ("2 km", {"value": 2.0, "kind": "distance", "unit": "km", "contributes_to_total": True}),
        ("25%", {"value": 0.25, "kind": None, "contributes_to_total": True}),
        ("50 as % of 200", {"value": 25.0, "kind": "percent_ratio", "contributes_to_total": False}),
        ("15 to hex", {"value": 15.0, "kind": "radix", "text": "0xF"}),
        ("@2027-03-04", {"calendar_date": date(2027, 3, 4), "contributes_to_total": False}),
        ("today + 2 months", {"calendar_date": date(2027, 2, 19), "contributes_to_total": False}),
        ("2 < 3", {"value": 1.0, "kind": "bool", "text": "true"}),
    ],
)
def test_result_families_preserve_complete_metadata(expression: str, expected: dict[str, object]) -> None:
    result = evaluate(expression, {}, today=date(2026, 12, 19))
    assert result.success, result.error
    for field, value in expected.items():
        if field == "calendar_offset":
            assert result.calendar_offset is not None
            assert (result.calendar_offset.amount, result.calendar_offset.unit) == value
        else:
            assert getattr(result, field) == value


def test_result_families_keep_category_spans_and_branch_metadata() -> None:
    result = evaluate('$sum(" Food ") + $sum(Travel)', {}, category_lookup=lambda _: dimensionless(2))
    assert result.success and result.value == 4
    assert result.category_references == ("Food", "Travel")
    assert result.referenced_names == ("_category_0", "_category_1")
    assert result.summary and result.contributes_to_total

    offset = evaluate("today + 2 months", {}, today=date(2026, 12, 19))
    assert offset.success and offset.calendar_date == date(2027, 2, 19)
    assert offset.kind is None and offset.quantity is None
    assert offset.referenced_names == () and not offset.contributes_to_total

    failed = evaluate("x = 1 / 0", {"x": dimensionless(9)})
    assert not failed.success and failed.error == "division by zero"
    assert failed.assigned_name is None and failed.referenced_names == ()


def test_x_as_multiply_between_numbers() -> None:
    assert _val("10 x 10") == 100
    assert _val("10x10") == 100
    assert _val("2,5 x 4") == 10


def test_radix_literals_and_x_multiplication_regression() -> None:
    assert _val("0xFF") == 255
    assert _val("0b1010") == 10
    assert _val("0o17") == 15
    assert _val("0x10") == 16
    assert _val("10x10") == 100


def test_x_stays_a_variable() -> None:
    scope: Scope = {}
    assert evaluate("x = 10", scope).success
    assert evaluate("x hoch 2", scope).value == 100


def test_precedence_and_parens() -> None:
    assert _val("2 + 3 * 4") == 14
    assert _val("(2 + 3) * 4") == 20


def test_unary_minus() -> None:
    assert _val("-5 + 2") == -3
    assert _val("-(3 + 4)") == -7


def test_functions_and_constants() -> None:
    assert _val("sqrt(16)") == 4
    assert _val("abs(-7)") == 7
    assert _val("min(3;9;1)") == 1
    assert _val("max(3;9;1)") == 9
    assert _val("round(3,7)") == 4
    assert _val("floor(3,9)") == 3
    assert _val("ceil(3,1)") == 4
    assert math.isclose(_val("pi"), math.pi)
    assert math.isclose(_val("ln(e)"), 1.0)


def test_comma_as_decimal() -> None:
    assert _val("3,5 + 1,5") == 5.0


def test_colon_label_prefix() -> None:
    assert _val("Price: 5 + 5") == 10
    assert _val("Tax: 100 * 1,19") == 119


def test_numbered_label_prefixes_and_assignment() -> None:
    assert _val("Paycheck 1: 1000") == 1000
    assert _val("Week 1: 50") == 50
    assert _val("Car payment 2: 50") == 50
    scope: Scope = {}
    assert evaluate("Paycheck 1: x = 1000", scope).success
    assert scope["x"] == 1000
    assert not evaluate("lambda: 1", {}).success
    assert not evaluate("lambda x1: 1", {}).success
    assert not evaluate("Budget 1: __import__('os')", {}).success


def test_trailing_unit_text() -> None:
    assert _val("5 + 5 apples") == 10
    assert _val("5 kg + 5 kg") == 10


def test_unit_text_keeps_scope_variables() -> None:
    scope: Scope = {}
    assert evaluate("x = 5", scope).success
    assert evaluate("x + 3 apples", scope).value == 8


@pytest.mark.parametrize(
    "expr",
    [
        "",
        "   ",
    ],
)
def test_empty_line_fails(expr: str) -> None:
    r = evaluate(expr, {})
    assert not r.success
    assert r.error == "empty"


def test_division_by_zero() -> None:
    r = evaluate("1 / 0", {})
    assert not r.success
    assert r.error == "division by zero"


def test_garbage_is_invalid() -> None:
    r = evaluate("@#$", {})
    assert not r.success


def test_unknown_name() -> None:
    r = evaluate("foo + 1", {})
    assert not r.success
    assert r.error is not None and "unknown name" in r.error


def test_unknown_function() -> None:
    r = evaluate("bar(2)", {})
    assert not r.success
    assert r.error is not None and "unknown function" in r.error


@pytest.mark.parametrize(
    "expr",
    [
        "__import__('os')",
        "(1).__class__",
        "[x for x in range(3)]",
        "lambda: 1",
        "().__class__.__bases__",
        "e.real",
        "(1 == 1) + 1",  # Compare nested in arithmetic
        "1 < 2 < 3",  # chained comparison
        "pi is e",  # identity op
        "-(1 == 1)",  # Compare under unary op
        "sqrt(1 == 1)",  # Compare as call argument
    ],
)
def test_security_rejections(expr: str) -> None:
    r = evaluate(expr, {})
    assert not r.success


@pytest.mark.parametrize(
    "expr",
    [
        "sqrt(today)",
        "today * 2",
        "today - 5",
        "today + 24 h",
        "today + @2027-01-01",
        "_date(2027;3)",
        "_date(2027;3;1;0)",
        "_date('2027';3;1)",
        "_date(True;3;1)",
        "_date(2027.5;3;1)",
        "_calendar_month(1)",
        "_calendar_month(1;1;1)",
        "_calendar_month('1';1)",
    ],
)
def test_date_calls_and_operations_fail_safely(expr: str) -> None:
    scope: Scope = {}

    result = evaluate(expr, scope, today=date(2026, 12, 17))

    assert not result.success
    assert scope == {}


def test_invalid_date_assignment_does_not_change_scope() -> None:
    scope: Scope = {"existing": dimensionless(5)}

    result = evaluate("trip = @2027-02-29", scope, today=date(2026, 12, 17))

    assert not result.success
    assert scope == {"existing": dimensionless(5)}


def test_unknown_unit_word_becomes_a_display_label() -> None:
    r = evaluate("60 Watt", {})
    assert r.value == 60 and r.kind is None and r.unit == "Watt"


def test_mass_units_convert_and_format() -> None:
    r = evaluate("5 kg + 5 kg", {})
    assert r.success and r.kind == "mass" and r.unit == "kg" and r.value == 10

    assert evaluate("5 lb in kg", {}).value == pytest.approx(2.26796185)
    assert evaluate("500 g + 1 kg", {}).value == pytest.approx(1.5)
    assert evaluate("16 oz in lb", {}).value == pytest.approx(1)
    assert evaluate("1 kg / 2", {}).value == pytest.approx(0.5)
    assert not evaluate("1 kg + 1 km", {}).success


def test_mixed_unknown_words_carry_no_label() -> None:
    r = evaluate("1 apple + 2 orange", {})
    assert r.value == 3 and r.unit is None


def test_real_unit_wins_over_dropped_word() -> None:
    r = evaluate("2 * 5 km apples", {})
    assert r.kind == "distance" and r.unit == "km"


def test_assignment_keeps_its_label() -> None:
    scope: Scope = {}
    r = evaluate("pc = 100 Watt", scope)
    assert r.assigned_name == "pc" and r.unit == "Watt"
    assert scope["pc"] == 100


def test_grouped_thousands() -> None:
    assert _val("34.234,89 + 19%") == pytest.approx(40739.52)
    assert _val("34,234.89 * 2") == pytest.approx(68469.78)
    assert _val("1.234.567 + 1") == 1234568
    assert _val("1,234,567 + 1") == 1234568
    assert _val("1.000") == 1.0  # single group stays a decimal
    assert _val("10 % 3") == 1  # bare modulo still works
