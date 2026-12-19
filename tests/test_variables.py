from engine import Scope, evaluate
from engine.units import dimensionless


def test_assignment_stores_and_reports_name() -> None:
    scope: Scope = {}
    r = evaluate("x = 10", scope)
    assert r.success
    assert r.assigned_name == "x"
    assert r.value == 10
    assert scope["x"] == 10


def test_variable_reuse_across_calls() -> None:
    scope: Scope = {}
    evaluate("x = 10", scope)
    r = evaluate("x hoch 2", scope)
    assert r.success
    assert r.value == 100
    assert r.referenced_names == ("x",)


def test_references_report_scope_reads_in_expression_order() -> None:
    scope: Scope = {}
    evaluate("first = 2", scope)
    evaluate("second = 3", scope)

    result = evaluate("min(second; first) + second", scope)

    assert result.success
    assert result.referenced_names == ("second", "first")


def test_reference_metadata_excludes_call_targets_and_unread_scope_names() -> None:
    scope: Scope = {"unused": 9}
    result = evaluate("min(3; unused)", scope)

    assert result.success
    assert result.referenced_names == ("unused",)


def test_inline_scope_names_are_reported_but_failures_are_empty() -> None:
    scope: Scope = {"_inline_prev": dimensionless(4), "price": dimensionless(2)}

    result = evaluate("$prev + price", scope)
    failed = evaluate("price / 0", scope)

    assert result.referenced_names == ("_inline_prev", "price")
    assert failed.referenced_names == ()


def test_assignment_with_expression_rhs() -> None:
    scope: Scope = {}
    evaluate("a = 2 + 3", scope)
    evaluate("b = a * 4", scope)
    assert scope["a"] == 5
    assert scope["b"] == 20
    assert evaluate("b = 2", scope).referenced_names == ()


def test_failed_assignment_preserves_scope_and_success_reports_complete_metadata() -> None:
    scope: Scope = {"keep": dimensionless(7)}
    failed = evaluate("keep = 1 / 0", scope)
    assert not failed.success
    assert scope == {"keep": dimensionless(7)}

    result = evaluate("subtotal = 25%", scope)
    assert result.success
    assert result.assigned_name == "subtotal"
    assert result.kind is None
    assert result.value == 0.25
    assert result.referenced_names == ()
    assert scope["subtotal"] == dimensionless(0.25)


def test_unknown_variable_errors() -> None:
    r = evaluate("y + 1", {})
    assert not r.success
    assert r.error is not None and "unknown name" in r.error


def test_user_scope_shadows_constant() -> None:
    scope: Scope = {}
    evaluate("e = 5", scope)
    r = evaluate("e + 1", scope)
    assert r.value == 6
    assert r.referenced_names == ("e",)


def test_unit_names_and_aliases_are_reserved_for_assignments() -> None:
    scope: Scope = {"safe": 7}
    for spelling in ("cm", "CENTIMETER", "inches", "FEET", "km", "min", "kg"):
        result = evaluate(f"{spelling} = 2", scope)
        assert not result.success
        assert result.error == "unit names cannot be assigned"
        assert scope == {"safe": 7}


def test_unit_names_are_reserved_for_radix_assignments() -> None:
    scope: Scope = {}
    result = evaluate("ft = 10 to hex", scope)
    assert not result.success
    assert result.error == "unit names cannot be assigned"
    assert scope == {}


def test_unit_words_remain_unambiguous_with_functions_and_variables() -> None:
    scope: Scope = {}
    assert evaluate("ordinary = 4", scope).success
    assert evaluate("min(3;9;1)", scope).success
    assert evaluate("e = 5", scope).success
    assert scope["ordinary"] == 4 and scope["e"] == 5
