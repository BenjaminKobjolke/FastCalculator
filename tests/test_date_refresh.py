from __future__ import annotations

from datetime import date

from gui.date_refresh import DateRefresh


def test_refreshes_once_when_date_changes_in_either_direction(qapp) -> None:
    current = [date(2026, 12, 17)]
    refreshed: list[date] = []
    refresh = DateRefresh(qapp, lambda: current[0], lambda today: refreshed.append(today))
    refresh.record_evaluated(current[0])

    refresh.check_date()
    assert refreshed == []
    current[0] = date(2026, 12, 18)
    refresh.check_date()
    refresh.check_date()
    assert refreshed == [date(2026, 12, 18)]
    current[0] = date(2026, 12, 16)
    refresh.check_date()
    assert refreshed == [date(2026, 12, 18), date(2026, 12, 16)]

    refresh.stop()


def test_activation_catches_date_change_after_sleep(qapp) -> None:
    current = [date(2026, 12, 17)]
    refreshed: list[date] = []
    refresh = DateRefresh(qapp, lambda: current[0], lambda today: refreshed.append(today))
    refresh.record_evaluated(current[0])
    current[0] = date(2026, 12, 20)

    refresh.check_date()

    assert refreshed == [date(2026, 12, 20)]
    refresh.stop()


def test_stop_disconnects_and_stops_timer(qapp) -> None:
    refresh = DateRefresh(qapp, date.today, lambda _today: None)
    refresh.start()

    refresh.stop()

    assert not refresh.timer.isActive()
    assert refresh.stopped

