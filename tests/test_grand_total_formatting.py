from gui.document_evaluator import evaluate_document, format_result, inherited_styles
from gui.commands import build_copy_text, last_result_text


def test_total_inherits_completed_group_separator_and_precision() -> None:
    lines = ["10,20", "", "30.500", "", "$total"]
    results = evaluate_document("\n".join(lines))
    styles = inherited_styles(lines, results)

    assert format_result(results[-1], lines[-1], styles[-1]) == "40.700"


def test_total_readout_style_does_not_change_later_total_style() -> None:
    lines = ["10,20", "", "$total", "20.500", "", "$total"]
    results = evaluate_document("\n".join(lines))
    styles = inherited_styles(lines, results)

    assert format_result(results[2], lines[2], styles[2]) == "10,20"
    assert format_result(results[-1], lines[-1], styles[-1]) == "30.700"


def test_clipboard_paths_use_the_completed_total_style() -> None:
    lines = ["10,20", "", "20.500", "", "$total"]
    results = evaluate_document("\n".join(lines))
    styles = inherited_styles(lines, results)

    assert "$total = 30.700" in build_copy_text(lines, results, styles)
    assert last_result_text(lines, results, styles) == "30.700"


def test_total_line_decimals_override_inherited_style_and_round_setting_caps_it() -> None:
    lines = ["10,20", "", "$total + 1.500"]
    results = evaluate_document("\n".join(lines))
    styles = inherited_styles(lines, results)

    assert format_result(results[-1], lines[-1], styles[-1]) == "11.700"
    assert format_result(results[-1], lines[-1], styles[-1], max_decimals=2) == "11.70"


def test_failed_or_noncontributing_lines_do_not_replace_counted_total_style() -> None:
    lines = ["10,20", "", "bad =", "20.500 == 20.500", "", "$total"]
    results = evaluate_document("\n".join(lines))
    styles = inherited_styles(lines, results)

    assert format_result(results[-1], lines[-1], styles[-1]) == "10,20"


def test_total_readout_decimals_do_not_feed_later_current_group_styles() -> None:
    lines = ["10,20", "", "$total + 1.500", "$sum"]
    results = evaluate_document("\n".join(lines))
    styles = inherited_styles(lines, results)

    assert format_result(results[2], lines[2], styles[2]) == "11.700"
    assert format_result(results[3], lines[3], styles[3]) == "0"


def test_latest_completed_group_selects_separator_and_grouping() -> None:
    lines = ["1.234,50", "", "2,500.75", "", "$total"]
    results = evaluate_document("\n".join(lines))
    styles = inherited_styles(lines, results)

    assert format_result(results[-1], lines[-1], styles[-1]) == "3,735.25"
