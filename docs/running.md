# Running calculations (pace, time, distance, speed)

FastCalculator tracks **units** for running math, so pace, finish time and speed
work directly — no manual second-conversions. Distances and times carry their
unit through arithmetic; the result is shown in the natural unit.

```
50:00 / 10 km             -> 5:00 /km        (time ÷ distance = pace)
4:30 min/km * 42.195 km   -> 3:09:53         (pace × distance = finish time)
marathon * 5:00 /km       -> 3:30:58
45:00 / 5:00 /km          -> 9 km
10 km / 50:00             -> 12 km/h         (distance ÷ time = speed)
Run 1: 50:00              -> 50:00           (numbered label before a time)
Run 1: 50:00 / 10 km      -> 5:00 /km
Run 1: 10 km / 50:00      -> 12 km/h
10 km in mi               -> 6.214 mi
```

A numbered label such as `Run 1` needs whitespace after its colon. The time
inside the expression stays compact, so `Run 1: 50:00` separates the label
colon from the `mm:ss` time literal.

## Distances

| Unit | Aliases |
|------|---------|
| `km` | `kms`, `kilometer(s)`, `kilometre(s)` |
| `mi` | `mile`, `miles` |
| `m`  | `meter(s)`, `metre(s)` |
| `cm` | `centimeter(s)`, `centimetre(s)` |
| `mm` | `millimeter(s)`, `millimetre(s)` |
| `inch` | `inches` |
| `ft` | `foot`, `feet` |

Write a number then the unit: `10 km`, `42.195 km`, `5 mi`, `400 m`. Metres use a lowercase `m`; `10k` means ten thousand, so type `10 km` for ten kilometres.
Compatible distances add and auto-convert, taking the **right** operand's unit:

```
5 mi + 3 km      -> 11.05 km
186 cm in feet   -> 6.102 ft
150 cm in ft     -> 4.921 ft
50 cm in inches  -> 19.69 inch
6 ft in cm       -> 182.9 cm
5 ft + 30 cm     -> 182.4 cm
30 cm + 5 ft     -> 5.984 ft
1 inch in mm     -> 25.4 mm
2,54 cm in inches -> 1 inch
1 ft == 12 inches -> true
```

Canonical display labels are `cm`, `mm`, `inch`, and `ft`. Explicit conversions
choose their target label; mixed addition and subtraction display in the right
operand's unit. Use `inch` or `inches` for inches. The word `in` remains the
conversion keyword, as in `10 km in mi`.

## Times

Type a clock literal — `mm:ss` or `h:mm:ss` (1–2 digit fields):

```
50:00        -> 50:00       (50 min)
1:23:45      -> 1:23:45
12:30        -> 12:30       (12 min 30 s)
```

Or a duration word — `min`, `h`, `s` — which you can chain (adjacent durations
add):

```
30 min       -> 30:00
1 h 30 min   -> 1:30:00
```

A time result always renders as `h:mm:ss` (or `m:ss` under an hour).
Negative durations use one leading minus sign, for example `24:30 - 25:10`
renders as `-0:40`.

## Pace = time ÷ distance

Divide a time by a distance. The suffix `/km` or `/mi` (with an optional `min`)
is shorthand for "per that distance":

```
50:00 / 10 km      -> 5:00 /km
3:22 / 1 km        -> 3:22 /km
4:30 min/km        -> 4:30 /km        (a pace literal on its own)
```

A typed pace literal acts as one value in an expression, so either operand order
works without manual parentheses. The same applies to mile paces and to dividing
a time by a pace:

```
marathon * 5:00 /km   -> 3:30:58
5:00 /km * marathon   -> 3:30:58
45:00 / 5:00 /km      -> 9 km
10 mi * 8:00 /mi      -> 1:20:00
```

Add or subtract a duration to adjust a pace. The duration is counted per the
pace's displayed distance unit, and the result keeps `/km` or `/mi`:

```
5:00 /km + 0:10   -> 5:10 /km
5:00 /km - 10 s   -> 4:50 /km
8:00 /mi + 45 s   -> 8:45 /mi
pace = 3:30:00 / 42.195 km
pace + 0:10       -> 5:09 /km
```

Negative pace differences also keep their sign, such as
`5:00 /km - 5:10 /km -> -0:10 /km`. Implicit group totals still restart when
time and pace rows meet; use an explicit pace expression for an adjustment.

## Finish time = pace × distance

Multiply a pace by a distance to get the total time:

```
4:30 min/km * 42.195 km   -> 3:09:53
```

A **plain time** multiplied by a distance also works — the distance's number is
the multiplier, and the result stays a time. So all of these agree:

```
3:22 * 42        -> 2:21:24
3:22 * 42 km     -> 2:21:24
3:22 /km * 42 km -> 2:21:24
```

This is why, under a lone time line, a leading-operator continuation just works:

```
3:22
* 42 km          -> 2:21:24
```

## Speed = distance ÷ time

```
10 km / 50:00    -> 12 km/h
```

Enter a speed directly with `km/h` (`kmh`, `kph`), `mph`, `m/s` or `km/s`:
`12 km/h`, `7 mph`, `15 m/s`, `7 km/s`. A computed speed displays in `km/h`
unless you convert it to another unit.

```
384000 km / 7 km/s       -> 15:14:17
3 m / 0.2 s in m/s       -> 15 m/s
```

## Converting units — `in` / `to`

Re-express a result in another unit. Speed and pace are reciprocals, so an
explicit `in` or `to` conversion can switch between them:

```
10 km in mi          -> 6.214 mi
5:00 /km in min/mi   -> 8:03 /mi        (pace between systems)
12 km/h in mph       -> 7.456 mph
12 km/h in min/km    -> 5:00 /km
5:00 /km in km/h     -> 12 km/h
8:00 /mi in mph      -> 7.5 mph
10 km / 50:00 in min/km -> 5:00 /km
6:20 /km in km/h     -> 9.474 km/h   (treadmill target)
```

Speed targets include `km/h` (`kmh`, `kph`), `mph`, `m/s` and `km/s`; pace
targets include
`/km`, `min/km`, `/mi`, and `min/mi`. Distance targets are `km`, `mi`, `m`,
`cm`, `mm`, `inch`, and `ft`. Converting time units is a no-op (time always
shows as a clock). Zero speed or pace has no reciprocal, so the result is
blank. Pace and speed remain incompatible for addition, subtraction, and
comparisons; convert explicitly before combining or comparing them.

## `$sum` and leading operators carry units

Within a group, `$sum` and leading-operator lines (`* 2`, `- 5 km`) continue from
a **unit-aware** running total:

```
5 km
3 km
$sum             -> 8 km

marathon = 42.195 km
50:00 / 10 km
marathon * 5:00 /km    -> 3:30:58 (use variables to reuse units across lines)
```

A group of one unit sums with that unit. Mixing incompatible units in one `$sum`
group is undefined — the total restarts from the incompatible line rather than
erroring. See [inline-variables.md](inline-variables.md).

## Reserved names

Because units resolve like constants, these words are **reserved** and cannot be
used as variable names: `km mi m cm mm inch ft min h s kmh mph` and the accepted
unit aliases such as `centimeter`, `inches`, and `feet`. `min` still works as the
`min(…)` function — the reservation only affects it as a bare name.

An unknown trailing word such as `apples` is **not** a unit: it is
dropped from the math and kept only as a display label, so `5 kg + 5 kg` = `10 kg`
— a plain number that happens to print `kg`, with no dimension and no conversion.
See [syntax.md](syntax.md).

## Under the hood

The engine stays `float`-free of GUI code and keeps its `ast` whitelist intact —
units are modeled as **whitelisted names**, never strings.

- `engine/units.py` — the `Quantity` value type (a magnitude in canonical base
  units — metre, second — plus a `(length, time)` dimension), the `UNITS`
  registry, `apply_binop` (dimensional algebra, incl. the `time × distance`
  rule), `convert`, and `render` (→ display magnitude + `kind` + unit label).
  A dimensionless `Quantity` compares equal to a plain number, so non-running
  math is unchanged.
- `engine/preprocess.py` — `normalize()` rewrites surface syntax into whitelisted
  names/calls: time literals → `_time(<seconds>)`, typed pace literals →
  `(_time(<seconds>) / <distance unit>)`, unit words → `(<n> * <name>)`,
  `in`/`to` → `_to(<expr>, <name>)`. A unit word is
  rewritten only when known, so unknown trailing words still get stripped.
- `engine/walker.py` — the walker returns `Quantity`; unit names resolve like
  constants; `_time`/`_to` are special-cased calls beside `_pct`. No new AST node
  types, so the security boundary is unchanged.
- `engine/result.py` — `EvalResult` carries `kind`, `unit`, and the raw
  `quantity` (so `$sum` can keep units).
- `gui/document_evaluator.py` — `format_result` renders each `kind` (`time`,
  `pace`, `distance`, `speed`); `evaluate_document` keeps the `$sum` running total
  as a `Quantity`.
- Tests: `tests/test_units.py` (algebra), `tests/test_units_speed_pace.py`
  (speed/pace conversion), `tests/test_preprocess.py` (rewrites),
  `tests/test_integration_running.py` (end-to-end table),
  `tests/test_document_evaluator.py` (display + `$sum`).

### Adding a unit

Add an entry to `UNITS` in `engine/units.py` and its accepted surface spellings
to `UNIT_ALIASES` in `engine/unit_words.py`; conversion targets derive from that
map. A spelling that is not a plain word, such as `m/s`, gets an internal key
with a leading underscore so it stays out of the syntax highlighter's names.
Distance,
time, speed and pace kinds already render; a genuinely new dimension also needs a
default display unit and a `render` branch.
