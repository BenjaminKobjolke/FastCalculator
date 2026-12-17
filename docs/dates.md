# Calendar dates

FastCalculator can shift dates and calculate the number of calendar days between
them. Date values are calendar dates, separate from elapsed times such as
seconds and hours.

## Enter dates

Start a typed date with `@` to keep it unambiguous with existing arithmetic:

| Format | Example |
|--------|---------|
| ISO | `@2027-03-01` |
| German day, month, year | `@01.03.2027` |

The bare expression `2027-03-01` keeps its existing subtraction meaning. Marked
dates require a valid day, month and four-digit year. Invalid or malformed
marked dates produce no result.

Relative dates are `today`, `tomorrow` and `yesterday`, or German `heute`,
`morgen` and `gestern`. Calendar units accept English `day(s)`, `week(s)`,
`month(s)`, `year(s)` and German `Tag`, `Tage`, `Tagen`, `Woche`, `Wochen`,
`Monat`, `Monate`, `Monaten`, `Jahr`, `Jahre`, `Jahren`. Put a space between
the number and unit. The time units `min`, `h` and `s` keep their existing
meanings.

## Add and compare dates

Days and weeks move by calendar days; one week is seven days:

```
today + 75 days
today + 2 weeks
today + 2 weeks - 5 days
heute + 2 Wochen
@2027-03-01 - 30 days
```

Subtracting one date from another gives a signed number of calendar days:

```
trip = @2027-07-12
trip - today
```

Date assignments can be reused. A successful date updates `$prev`, so a later
line such as `$prev + 2 days` shifts the prior date. Date plus date, number plus
date, date comparisons and multiplication or division on dates are unsupported.

## Month and year shifts

Months and years are calendar offsets, not fixed day counts. A shift clamps to
the last valid day in its destination month: `@2027-01-31 + 1 month` becomes
February 28, and `@2028-02-29 + 1 year` becomes February 28, 2029. A year is
twelve months. Each shift starts from its current date, so a clamped result does
not retain a separate end-of-month marker.

When a combined offset contains months and days, the month shift is applied
first, then the day shift. Explicit successive date operations keep their
written order.

## Local date and results

The caller supplies the date used for `today`; the expression engine has no
system-clock dependency. A document evaluation uses one date snapshot for all
its lines. The open notepad checks for a local date change and recalculates its
results, including after the app becomes active again following sleep. This
refresh does not edit the notepad text.

Dates and month offsets do not add to group totals, `$sum`, or statistics. Day
and week quantities do contribute, and date subtraction results are displayed
in days. Dates display with a localized weekday: for example, `Tue,
2027-03-02` in English and `Di., 02.03.2027` in German. Calendar dates and whole
day counts are not affected by decimal precision settings.
