from engine.units import dimensionless
from gui.category_sums import CategorySums


def test_category_sums_keep_a_shared_display_label() -> None:
    categories = CategorySums()
    categories.add("Food", dimensionless(10), "apples")
    categories.add("food", dimensionless(5), "apples")

    assert categories.lookup("FOOD").mag == 15
    assert categories.display_label("Food") == "apples"


def test_category_sums_omit_mixed_display_labels_and_remember_conflicts() -> None:
    categories = CategorySums()
    categories.add("Food", dimensionless(10), "apples")
    categories.add("Food", dimensionless(5), "oranges")

    assert categories.display_label("Food") is None


def test_category_unit_conflict_is_persistent_and_local_to_category() -> None:
    from engine.errors import IncompatibleUnitsError
    from engine.units import UNITS, unit_quantity

    categories = CategorySums()
    categories.add("Food", unit_quantity(UNITS["km"]))
    categories.add("Food", unit_quantity(UNITS["min"]))

    try:
        categories.lookup("Food")
    except IncompatibleUnitsError:
        pass
    else:
        raise AssertionError("conflicting category quantity must fail")

    assert categories.lookup("Fuel").mag == 0
