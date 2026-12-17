"""Unit tests for the Qt-free help-markdown builder (`gui/help_content.py`)."""

from __future__ import annotations

import pytest

from gui import i18n
from gui.help_content import build_help_markdown


@pytest.fixture(autouse=True)
def _reset_language() -> None:
    i18n.set_language("en")


def test_markdown_has_title_and_all_headings() -> None:
    md = build_help_markdown()
    assert "# FastCalculator — Help" in md
    assert "## Basics" in md
    assert "## Commands" in md
    assert "## Variables" in md


def test_markdown_includes_body_text() -> None:
    assert "decimal point" in build_help_markdown()


def test_markdown_title_carries_version() -> None:
    from gui.app_version import read_version

    assert f"v{read_version()}" in build_help_markdown()


def test_markdown_follows_language() -> None:
    i18n.set_language("de")
    md = build_help_markdown()
    assert "# FastCalculator — Hilfe" in md
    assert "## Grundlagen" in md


def test_command_help_documents_on_top_in_english_and_german() -> None:
    try:
        i18n.set_language("en")
        english = build_help_markdown()
        assert "/window-on-top" in english
        assert "on" in english and "off" in english
        assert "toggle" in english and "restart" in english

        i18n.set_language("de")
        german = build_help_markdown()
        assert "/window-on-top" in german
        assert "on" in german and "off" in german
        assert "umschalten" in german and "Neustart" in german
    finally:
        i18n.set_language("en")


def test_variables_help_documents_grand_total_in_english_and_german() -> None:
    try:
        i18n.set_language("en")
        assert "$total" in build_help_markdown()

        i18n.set_language("de")
        assert "$total" in build_help_markdown()
    finally:
        i18n.set_language("en")


def test_percent_help_documents_reverse_phrases_in_both_languages() -> None:
    try:
        i18n.set_language("en")
        assert "20% off what is 1000" in build_help_markdown()
        i18n.set_language("de")
        assert "20% Rabatt auf was ist 1000" in build_help_markdown()
    finally:
        i18n.set_language("en")


def test_result_bars_help_documents_example_toggle_and_overflow_in_both_languages() -> None:
    try:
        i18n.set_language("en")
        english = build_help_markdown()
        assert "/window-bars" in english
        assert "food = 400" in english
        assert "100%" in english
        assert "amber" in english

        i18n.set_language("de")
        german = build_help_markdown()
        assert "/window-bars" in german
        assert "food = 400" in german
        assert "100%" in german
        assert "amber" in german.lower()
    finally:
        i18n.set_language("en")


def test_date_help_documents_input_clock_and_month_end_policy_in_both_languages() -> None:
    try:
        i18n.set_language("en")
        english = build_help_markdown()
        assert "## Dates" in english
        assert "today + 75 days" in english
        assert "trip = @2027-07-12" in english
        assert "local date" in english
        assert "last day of the destination month" in english

        i18n.set_language("de")
        german = build_help_markdown()
        assert "## Daten" in german
        assert "heute + 75 Tage" in german
        assert "trip = @2027-07-12" in german
        assert "lokale Datum" in german
        assert "letzten Tag des Zielmonats" in german
    finally:
        i18n.set_language("en")
