from engine import Scope, evaluate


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


def test_assignment_with_expression_rhs() -> None:
    scope: Scope = {}
    evaluate("a = 2 + 3", scope)
    evaluate("b = a * 4", scope)
    assert scope["a"] == 5
    assert scope["b"] == 20


def test_unknown_variable_errors() -> None:
    r = evaluate("y + 1", {})
    assert not r.success
    assert r.error is not None and "unknown name" in r.error


def test_user_scope_shadows_constant() -> None:
    scope: Scope = {}
    evaluate("e = 5", scope)
    r = evaluate("e + 1", scope)
    assert r.value == 6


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
