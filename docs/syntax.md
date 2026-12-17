# Writing equations

Every line in the notepad is evaluated on its own; the result shows in the pane
on the right. A line can be bare math, or math wrapped in words — both compute.

## Numbers

- **`,` and `.` are both the decimal point.** `3,5` and `3.5` are the same.
- Because `,` is a decimal point, multi-argument functions use `;` to separate
  arguments: `min(3;9;1)`.
- Amount decimals set result precision: `100,00 + 19%` reads back as
  `119,00` (comma, two places). Lines using a saved variable or `$prev` also inherit
  that value's decimal style, including after a blank line. See
  [inline-variables.md](inline-variables.md#formatting).
- Percent-rate decimals do not pad or round the result. The amount sets precision,
  while the rate can choose the separator: `15.5% of 200` → `31`,
  `15.5% of 200.00` → `31.00`, and `15,625% of 200` → `31,25`.

## Dates and calendar units

Mark typed dates with `@` so they stay distinct from subtraction and decimal
syntax: use ISO `@2027-03-01` or German `@01.03.2027`. A bare `2027-03-01`
keeps its existing arithmetic meaning. Relative words include `today`,
`tomorrow`, `yesterday` and German `heute`, `morgen`, `gestern`; calendar units
include days, weeks, months and years in both languages. For date arithmetic,
month-end clamping and the local-date refresh, see [dates.md](dates.md).

## Thousands, millions and billions

A scale suffix directly after a number multiplies it before the other input rules run. A space is optional.

| Scale | Accepted forms |
|-------|----------------|
| 1,000 | `k`, `thousand(s)`, `tausend` |
| 1,000,000 | capital `M`, `million(s)`, `Millionen`, `Mio`, `Mio.` |
| 1,000,000,000 | `bn`, `billion(s)`, `Milliarde(n)`, `Mrd`, `Mrd.` |

Examples: `500k + 1 million` → `1500000`, `1.5k * 12` → `18000`, `20k - 5%` → `19000`, and `1,2 Mio.` → `1200000`. English `billion` always means 1,000,000,000.

Capital `M` means million; lowercase `m` remains metres. Thus `400 M` is 400 million, while `400 m` is a distance. `10k` means ten thousand; type `10 km` for ten kilometres. A variable named `k` still works in `3 * k`; only a suffix directly after a typed number is expanded. Suffixes after expressions or variables, such as `(2+3)k`, are not supported.

## Operators

| You type | Meaning | Example | Result |
|----------|---------|---------|--------|
| `+` | add | `5 + 5` | `10` |
| `-` | subtract | `9 - 4` | `5` |
| `*` | multiply | `6 * 7` | `42` |
| `x` between two numbers | multiply | `10 x 10` / `10x10` | `100` |
| `/` | divide | `9 / 2` | `4.5` |
| `%` after a number | percent | see below | |
| `%` between numbers | modulo (remainder) | `10 % 3` | `1` |
| `^` | power | `2 ^ 8` | `256` |
| `( )` | grouping | `(2 + 3) * 4` | `20` |
| `-` prefix | negative | `-(3 + 4)` | `-7` |
| `==` `!=` `<` `>` `<=` `>=` | comparison (true/false) | `5 == 5` | `true` |

Comparisons are unit-aware (`5 km == 5000 m` → `true`) and never assign — a
single `=` stays assignment. Full reference: [comparisons.md](comparisons.md).

### Percent

`%` right after a number is Numi-style percent:

| Example | Result | Reads as |
|---------|--------|----------|
| `19%` | `0.19` | 19 percent |
| `100 + 19%` | `119` | 100 plus 19% of 100 |
| `100 - 19%` | `81` | 100 minus 19% of 100 |
| `100 * 19%` | `19` | 100 × 0.19 |
| `100 / 50%` | `200` | 100 ÷ 0.5 |

`in %`, `to %`, `in percent` and `in Prozent` show a plain number as a percentage:
`0.25 in %` → `25%`, `3/8 in %` → `37.5%`, and `1.19 in %` → `119%`.
The value itself stays `0.25` for variables and `$sum`; values with units cannot be
shown as a percentage.

Percent phrases make the base explicit: `20% of 50` (or German `20% von 50`)
is `10`; `5% on 30` is `31.5`; `6% off 40` is `37.6`. You can also write
`50 as % of 200` or `50 as a % of 200` to display `25%`. The stored value remains
the plain number `25`: an assignment such as `r = 50 as % of 200` displays `25%`,
while `r` and `$prev` display `25`. To use it as a rate, divide by 100, for
example `200 * r / 100` gives `50`.

Direct `as % of` rows do not add to a blank-line group total or the group's
average count. A ratio such as `50 km as % of 200 km` works because matching
units cancel; a result that still has units is rejected. The result follows the
usual decimal style and `/round` display limit, while its stored value keeps full
precision. The percent phrases also accept comma decimals. A bare `%` between
two values remains modulo.

### Percentage bars

Successful as % of and as a % of results show a compact bar by default.
For example:

    food = 400
    82.40 + 61.15 as % of food   -> 35.89%   (bar about 36% full)

The bar is display-only: clicking it copies the same 35.89% as clicking the
number, and /copy, /copy-last, selection and paste-last keep their usual text
without bar graphics. Zero and negative ratios have an empty bar; exactly 100%
fills it normally; values above 100% fill the bar in amber while the exact
signed percentage stays readable. /window-bars on and /window-bars off show or
hide bars; /window-bars toggles. Bars start on, and the preference is saved as
window/bars_enabled. Each theme saves concrete track, border, fill and warning
colors; older settings derive visible colors from the current pane background.

Reverse phrases recover the original amount from a discounted, increased, or
percentage result:

| Phrase | Result | Meaning |
|--------|--------|---------|
| `20% off what is 1000` | `1250` | 1000 is the price after a 20% discount |
| `20% on what is 1200` | `1000` | 1200 is the amount after a 20% increase |
| `20% of what is 50` | `250` | 50 is 20% of the original |

German forms include `20% Rabatt auf was ist 1000`, `20% auf was ist 1200`,
and `20% von was ist 50`. Amounts may include arithmetic, units, currencies,
and decimal commas, for example `12,5% off what is 87,5` = `100` or
`20% off what is 1000 eur` = `1250 €`. A zero denominator (such as `100% off`
or `0% of`) reports division by zero. A 20% markup on 1000 is 1200; a price
that becomes 1000 after a 20% discount starts at 1250.

## Radix numbers

Use `0x` for hexadecimal, `0b` for binary, and `0o` for octal input:
`0xFF` = `255`, `0b1010` = `10`, and `0o17` = `15`. To display a whole,
dimensionless value in another base, add a conversion suffix: `255 in hex` →
`0xFF`, `10 in bin` → `0b1010`, or `15 in oct` → `0o17`. Fractions and values
with units cannot be displayed in radix form. Hexadecimal output uses uppercase
digits.

## Word operators (English + German)

Type the operator as a word instead of a symbol. Case-insensitive.

| Words | Symbol |
|-------|--------|
| `multiplied by`, `times`, `mal` | `*` |
| `plus`, `add` | `+` |
| `minus`, `less` | `-` |
| `divided by`, `geteilt durch`, `durch`, `over` | `/` |
| `to the power of`, `hoch` | `^` |
| `modulo`, `mod` | `%` |
| `equals`, `ist gleich` | `==` |

A comparison via `ist gleich` answers in German (`wahr`/`falsch`); every other
form answers `true`/`false`. See [comparisons.md](comparisons.md).

Examples: `5 times 5` → `25`, `10 divided by 2` → `5`, `2 hoch 3` → `8`,
`5 mal 5` → `25`.

## Functions and constants

Whitelisted only — anything else is rejected.

**Functions:** `sqrt` `sin` `cos` `tan` `log` (base 10) `ln` (natural) `round`
`abs` `min` `max` `floor` `ceil`.

**Constants:** `pi`, `e`.

Examples: `sqrt(16)` → `4`, `min(3;9;1)` → `1`, `round(3,7)` → `4`,
`ln(e)` → `1`.

## Variables

Assign with a single `=` (bare name on the left), then reuse the name on any
later line. Scope runs top-to-bottom, so editing an earlier line updates every
line that depends on it.

```
x = 10
x hoch 2      -> 100
price = 20
price minus 5 mal 2   -> 10
```

## Inline variables (`$`)

`$`-prefixed names are built-in variables that reference an aggregate of the
results **above** the line. They stay in the text (unlike `/`-commands) and can
be used inside any expression.

| Variable | Value |
|----------|-------|
| `$sum` | Total of the results above, within the current group. |
| `$prev` | The nearest earlier line with a value, including a shown group total; blank lines do not reset it. |
| `$avg` | The average of the contributing values in the current group, preserving compatible units. |
| `$min` / `$max` | Smallest / largest contributing value. |
| `$count` | Number of contributing lines. |
| `$median` | Median contributing value. |
| `$stdev` | Population standard deviation; zero for one value. |

Statistic rows do not change the group total or contribute to later statistics. Empty
groups have no statistics; incompatible dimensions preserve `$count` but make value
statistics undefined until a blank line resets the group. `$avg` is the arithmetic
mean of contributing line results, including continuation results.

A **group** is a contiguous block of lines; a **blank line starts a new group**,
so `$sum` totals only from the last blank line down to the line above it.
Assignments count toward the total.

```
Angebot: 2000
Rabatt: $sum - 5%     -> 1900   (2000 minus 5% of 2000)

Posten: 10
Posten: 20
$sum                  -> 30     (the blank line above reset the total)
```

Type `$` to autocomplete the available inline variables (Tab fills, same as
`/`-commands). They get their own syntax color, too. Full reference:
[inline-variables.md](inline-variables.md).

## Running units (pace, time, distance, speed)

Distances (`km`, `mi`, `m`) and times (`mm:ss`, `h:mm:ss`, or `min`/`h`/`s`)
carry their unit through the math, so running calculations work directly:

```
50:00 / 10 km      -> 5:00 /km      (time ÷ distance = pace)
10 km / 50:00      -> 12 km/h       (distance ÷ time = speed)
384000 km / 7 km/s -> 15:14:17      (distance ÷ speed = time)
3:22 * 42 km       -> 2:21:24       (a time × a distance-count = finish time)
10 km in mi        -> 6.214 mi      (convert with in/to)
```

Speeds accept `km/h`, `mph`, `m/s` and `km/s`. The unit words `km mi m cm mm
inch ft min h s kmh mph` and their aliases become **reserved names**. Use
`inch`/`inches` for inches; `in` remains the conversion
keyword. Length conversions accept `in` or `to`, and mixed arithmetic keeps the
right operand's display unit (for example, `5 ft + 30 cm` → `182.4 cm`). Mass units
`g`, `kg`, `lb`/`lbs`, and `oz` are real convertible units; mass values display
in kilograms by default. Full reference: [running.md](running.md).

## Labels and unit text

Math can share a line with plain text — the text is ignored, the math computes.

### Leading label

Any words followed by a colon are a label:

```
Price: 5 + 5          -> 10
Tax: 100 * 1,19       -> 119,00
Sum: 3 + 4 + 5        -> 12
Paycheck 1: 1000      -> 1000
```

The label must contain a letter. When it ends in a digit, whitespace must follow
the colon: `Paycheck 1: 1000` is a label, while `Paycheck 1:1000` is not. This
keeps compact times such as `12:30` and `10 km / 50:00` intact. See
[running.md](running.md).

### Trailing / unit text

An **unknown** word attached right after a value is dropped from the math, but
kept as a **display label** on the result (known running units like `km` are real
units — see [running.md](running.md)):

```
5 + 5 apples          -> 10 apples
5 kg + 5 kg           -> 10 kg
3 * 4 widgets         -> 12 widgets
60 Watt               -> 60 Watt
4.992,00 € + 260,00 € -> 5.252,00 €
budget = 100
budget + 20 apples    -> 120 apples
```

The label is display-only: no dimension, no conversion, no `in <unit>`. It
appears only when the line dropped **one distinct** word — `1 apple + 2 orange`
is just `3`. A real unit always wins over a label. Group totals carry the label
when every line in the group agreed on one (see
[inline-variables.md](inline-variables.md)).

Only a **single** word per value is dropped, and only when it directly follows a
number, `)`, or `.`. A word in operand position stays — so `cost + 5` with an
undefined `cost` still reports "unknown name" rather than silently computing.
Multi-word units (`5 square feet`) drop only the last word.

A trailing comment in parentheses is ignored, so pasted invoice lines work:
`Kosten: 1.248,00 Euro (netto)`, `1.248,00 € (19% MwSt)` and
`1.248,00 € (inkl. MwSt)` all give `1.248,00 €`. The group counts as a comment
when it follows a value and holds at least one unknown word. `2 * (x)` with a
defined `x` and `sqrt (x)` stay math. A typo in such a group is ignored too:
`100 (1 + mwts)` gives `100`.

Mass and currency words are real units, unlike display labels. Amounts in one
currency add without a rate, and the symbols `$`, `£`, `€`, and `¥` can precede
the number:

```
$900 + $100 -> 1000 $
```

Converting or mixing currencies uses daily ECB rates when downloads are enabled;
see [currency.md](currency.md).

## Lines that produce nothing

These render blank (no result), by design:

- Blank lines and pure text headers (`Shopping list`, `Notes:`).
- Anything the parser can't turn into a value (`@#$`). (A time like `12:30` now
  *does* compute — see [running.md](running.md).)
- Unknown names or functions (`foo + 1`, `bar(2)`).
- Anything outside the whitelist (attribute access, lambdas, comprehensions) —
  these are rejected as a security measure, never executed.

## Slash commands

`/`-commands (e.g. `/clear`, `/copy`) act on the editor and are not math. See
[commands.md](commands.md).
