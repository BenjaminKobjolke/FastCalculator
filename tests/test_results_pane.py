"""Click behavior for the results pane."""

from __future__ import annotations

from datetime import date

import pytest
from PySide6.QtCore import QPoint, Qt
from PySide6.QtTest import QTest

from engine import EvalResult
from gui.results_pane import ResultsPane
from gui.themes import THEMES


def test_click_copies_successful_row_and_ignores_blank(qapp) -> None:
    pane = ResultsPane()
    pane.resize(240, 100)
    pane.update_rows(["42", ""], [EvalResult.ok(42), EvalResult.fail("empty")])
    pane.show()
    qapp.processEvents()
    clipboard = qapp.clipboard()

    row = pane.blockBoundingGeometry(pane.document().firstBlock()).translated(pane.contentOffset())
    point = QPoint(20, int(row.center().y()))
    QTest.mouseClick(
        pane.viewport(),
        Qt.MouseButton.LeftButton,
        Qt.KeyboardModifier.NoModifier,
        point,
    )
    qapp.processEvents()
    assert clipboard.text() == "42"

    pane.close()


def test_click_copies_date_row_without_numeric_value_and_skips_failure(qapp) -> None:
    pane = ResultsPane()
    pane.resize(240, 100)
    pane.update_rows(
        ["Mon, 2027-03-01", ""],
        [EvalResult(success=True, calendar_date=date(2027, 3, 1)), EvalResult.fail("bad")],
    )
    pane.show()
    qapp.processEvents()
    row = pane.blockBoundingGeometry(pane.document().firstBlock()).translated(pane.contentOffset())
    QTest.mouseClick(
        pane.viewport(), Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier,
        QPoint(20, int(row.center().y())),
    )
    qapp.processEvents()

    assert qapp.clipboard().text() == "Mon, 2027-03-01"
    pane.close()


def test_bar_gutter_click_copies_the_unchanged_result_text(qapp) -> None:
    pane = ResultsPane()
    pane.resize(260, 100)
    pane.set_bars_enabled(True)
    pane.set_bar_palette(THEMES["dracula"].result_bars)
    pane.update_rows(["25%"], [EvalResult(success=True, value=25.0, kind="percent_ratio")])
    pane.show()
    qapp.processEvents()

    row = pane.blockBoundingGeometry(pane.document().firstBlock()).translated(pane.contentOffset())
    point = QPoint(pane._gutter.width() // 2, int(row.center().y()))
    QTest.mouseClick(
        pane._gutter,
        Qt.MouseButton.LeftButton,
        Qt.KeyboardModifier.NoModifier,
        point,
    )
    qapp.processEvents()

    assert qapp.clipboard().text() == "25%"
    pane.close()


@pytest.mark.parametrize(
    ("value", "filled", "warning"),
    [
        (0.0, 0.0, False),
        (-40.0, 0.0, False),
        (35.8875, 0.358875, False),
        (100.0, 1.0, False),
        (125.0, 1.0, True),
    ],
)
def test_bar_pixels_show_the_fill_width_and_color_of_each_row(
    qapp, value: float, filled: float, warning: bool
) -> None:
    palette = THEMES["dracula"].result_bars
    pane = ResultsPane()
    pane.resize(300, 180)
    pane.set_bars_enabled(True)
    pane.set_bar_palette(palette)
    # The plain first row must stay empty, so the bar is also checked for row alignment.
    pane.update_rows(
        ["7", f"{value}%"],
        [EvalResult.ok(7), EvalResult(success=True, value=value, kind="percent_ratio")],
    )
    pane.show()
    qapp.processEvents()

    image = pane._gutter.grab().toImage()

    def row_colors(number: int) -> list[str]:
        block = pane.document().findBlockByNumber(number)
        row = pane.blockBoundingGeometry(block).translated(pane.contentOffset())
        y = int(row.center().y())
        return [image.pixelColor(x, y).name() for x in range(image.width())]

    plain, bar = row_colors(0), row_colors(1)
    pane.close()

    bar_colors = {palette.border, palette.track, palette.fill, palette.warning}
    assert bar_colors.isdisjoint(plain)

    left = bar.index(palette.border)
    right = len(bar) - 1 - bar[::-1].index(palette.border)
    inside = bar[left + 1 : right]
    expected = round(len(inside) * filled)
    color = palette.warning if warning else palette.fill
    assert len(inside) > 20
    assert inside == [color] * expected + [palette.track] * (len(inside) - expected)
