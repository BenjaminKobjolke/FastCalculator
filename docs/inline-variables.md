# Inline `$`-variables

`$`-prefixed names are **built-in variables** that resolve to an aggregate of the
results **above** the current line. Unlike `/`-commands (which act on the editor
and vanish), a `$`-variable stays in the text and is part of the math — you can
use it inside any expression.

| Variable | Value |
|----------|-------|
| `$sum`   | Total of the results above, within the current group. |
| `$prev`  | Value from the nearest earlier line that produced a result; a `$prev`-based calculation is a derived row. |
| `$avg`   | Average of the successful values in the current group. |
| `$min` | Smallest contributing value. |
| `$max` | Largest contributing value. |
| `$count` | Number of contributing lines. |
| `$median` | Median contributing value. |
| `$stdev` | Population standard deviation (zero for one value). |
| `$total` | Total of the final values in completed groups above this line. |

Statistics describe successful quantity results above them. Non-continuation rows
that use a statistic or `$prev` are derived readouts: they update `$prev`, but do not
change the running total, contributor count, unit labels, or later statistics.
Empty groups have no statistics; `$count` is also undefined. Incompatible
dimensions keep the count but make value statistics undefined until a blank line
resets the group. When a group mixes currencies without rates, `$sum`, `$avg`,
`$min`, `$max`, `$median`, and `$stdev` show the currency hint; `$count` remains
available. Continuation rows contribute their resulting value once. `$avg` is the
arithmetic mean of the same values. Population standard deviation divides the
squared deviations by the number of values.

```
320\n356\n55\n150\n$min     -> 55\n$max     -> 356\n$count   -> 4\n$median  -> 235\n$stdev   -> 123.1064072\n          -> 881
```

`$prev` searches upward across blank lines and includes a displayed group total.
It has no value before the first successful result. `$avg` uses successful
contributing lines in the current group, respects compatible units, and is
undefined when that group has no values. Both variables can be used inside any
expression, for example:

```
10
20
$avg       -> 15
$prev + 5  -> 20
```

`$prev` can also hold a calendar date. For example, after
`trip = @2027-07-12`, `trip - today` gives the number of calendar days until the
trip, and `$prev + 2 days` shifts that date. Dates and month offsets do not
contribute to group totals or statistics; day-count quantities do. See
[dates.md](dates.md) for the date arithmetic and month-end rules.

Derived rows can sit between the items and their automatic total without changing
that total. The average does not count as another week, and a check based on the
previous result remains available to the following line:

```
First week: 82.40
Second week: 95.10
Third week: 77.25
Fourth week: 101.65
Average week: $avg       -> 89.10
                         -> 356.40

100
200
Check: $prev - 20%       -> 160
$sum                     -> 300
```

## Groups

A **group** is a contiguous block of lines. A **blank line starts a new group**,
so `$sum` totals only from the last blank line down to the line above it — not
the whole document. This lets one notepad hold several independent tallies.

```
Angebot: 2000
Rabatt: $sum - 5%     -> 1900   (2000 minus 5% of 2000)

Posten: 10
Posten: 20
$sum                  -> 30     (blank line above reset the total)
```

### Automatic group total

The **blank line that closes a group shows that group's total** — no `$sum`
needed. It appears only when the group had **two or more** contributing lines,
so a lone line never echoes itself and a run of blank lines shows the number
once:

```
Monitor: 60 Watt      -> 60 Watt
PC: 100 Watt          -> 100 Watt
LED: 150 Watt         -> 150 Watt
                      -> 310 Watt   (the blank line carries the total)
```

`$sum` is still there for using the total **inside** an expression
(`$sum - 5%`); the blank-line total is the read-only version of the same number.
Because it is a real result, `/copy-last` and `/paste-last-result` pick it up
when the document ends with a blank line. `/copy` skips blank lines, so its
`input = result` listing is unchanged.

What counts toward the total:

- Successful ordinary results above in the group — bare expressions, labeled
  lines, and assignments such as `price = 20` all contribute their value.
- Non-continuation expressions using `$avg`, another statistic, or `$prev` are
  derived rows. They still become the next `$prev` value, and a derived assignment
  still stores its variable, but they do not add an item, change unit labels, or
  satisfy the two-contributor automatic-total threshold. A later ordinary use of
  an assigned variable contributes normally.
- A group with any variable assignment shows no automatic blank-line total; `$sum` still counts assignment values.
- The current line and everything below it are **excluded** ("above it").
- Error / blank lines contribute nothing (a blank line also resets the group).
- A line that **already holds the total replaces it instead of adding to it** —
  both a leading-operator line (`- 4000`) and an explicit `$sum - 35%`. Adding
  either back would count the same money twice. This continuation rule takes
  precedence when the expression also uses a statistic or `$prev`.

### Grand total across completed groups

`$total` adds the final quantity from every **completed, nonempty group**. A
group is completed only when a blank line closes it; the final group at the end
of the document is still open until a blank line is added. Unlike the visible
blank-line subtotal, `$total` includes groups with just one contributing line.
It also includes a group's final adjusted value, once:

```
Tea: 5 * 3

Snacks: 7 * 5

$total                 -> 50
```

An unfinished group does not count yet. With `10`, a blank line, then `20` and
`$total`, the result is `10`; adding another blank line closes the `20` group
and changes it to `30`. Repeated blank lines close empty groups and add nothing.
With no completed groups `$total` is dimensionless zero. A completed group that
sums to zero still counts, including its unit and decimal style.

Adjustments and assignments contribute their resulting values as ordinary
group lines. A direct `$total` expression is a readout: it does not change the
current group's quantity, subtotal line count, labels or counted formatting,
even when it also references `$sum` or assigns its value:

```
100
$sum - 5%

50
- 5.00

$total                 -> 140
saved = $total         -> 140
```

Repeating `$total` or leaving blank lines after a readout never counts it again.
The successful assignment above still stores `saved`, and the readout still
updates `$prev`. Later lines that use `saved` contribute normally because only
direct `$total` references are excluded; the value carries no special history.

Completed groups use the same physical-unit addition rules as ordinary
quantities. Compatible units and currencies are added by `Quantity`; if the
completed groups have incompatible dimensions, every later `$total` readout
shows an error until the document is edited to remove the mismatch. No partial
total or stale assignment is returned, while unrelated calculations continue.

`$total` inherits formatting from counted successful quantity lines in
completed groups. The latest explicit decimal separator and grouping style win,
while the largest decimal-place count is retained. A `$total` line's own
decimals override inherited formatting. Unfinished groups, failures,
comparisons, and readouts cannot change later `$total` formatting.

## Units

The running total is **unit-aware**, so `$sum` (and leading-operator lines like
`* 2` or `- 5 km`) carry units through a group. Same-currency amounts are
compatible without rates; mixing currencies needs rates:

```
5 km
3 km
$sum             -> 8 km
```

A group of a single unit sums in that unit. Adding a **dimension-incompatible**
result (e.g. a pace after a distance) is undefined — the total restarts from that
line rather than erroring. A group that mixes currencies without rates keeps a
currency-unavailable total and shows the hint rather than displaying only its
last amount. Plain-number groups behave exactly as before. See
[running.md](running.md) and [currency.md](currency.md).

## Formatting

A `$sum` or statistic line **inherits the decimal style of its current group**. A line
that reads a named variable or `$prev` inherits the effective decimal style of that
source. This keeps saved values consistent when they are reused in a later group:

```
Angebot: 2000,00 Euro     -> 2000,00 Euro
Discount: $sum - 35%      -> 1300,00   (inherits ",00" from the group)

price = 20,00             -> 20,00
price / 4                 -> 5,00
```

Rules:

- Named variables keep the effective style of their latest successful assignment,
  including inherited style. A failed reassignment leaves the prior value and style
  available. Self-reassignment reads the old binding before replacing it.
- `$prev` keeps the style of the exact prior quantity it reads, including a displayed
  group total. Blank lines, errors and comparisons do not clear that remembered style;
  a successful plain number does.
- Lines using `$sum` or a statistic inherit the current group's style. A blank line
  carries the closing group's style before resetting group style. Remembered variable
  and `$prev` styles remain available across that reset.
- A variable-only or `$prev`-only expression does not adopt an unrelated group's style.
  For multiple styled references, the largest decimal-place count wins and the last
  styled reference supplies the separator and grouping. Plain references do not erase
  another reference's decimal style.
- A line with **its own decimals wins**: `$sum + 1,5` uses one place, not the
  group's two. `/round` can cap displayed decimals without changing stored values.
- A group with **no decimals stays integer**: `$sum` over `10` / `20` is `30`.
- `$total` uses counted completed-group style across blank lines.

## Autocomplete

Type `$` and the available inline variables are offered as ghost text, exactly
like `/`-command autosuggest — **Tab** fills, works anywhere in a line. See
[commands.md](commands.md#inline-autosuggest) for the full autosuggest behavior.

## Coloring

Inline variables have their own syntax color category, `inline` (default Dracula
orange `#ffb86c`), distinct from user `variable` names. Recolor it with
`/window-inline-color <hex>` or swap the whole palette with `/window-theme`. See
[syntax-coloring.md](syntax-coloring.md).

## Implementation

The design mirrors the postfix-percent (`_pct`) rewrite: a sugar token is
rewritten in preprocessing to a safe internal name, and its value is supplied
through `scope`. No new AST node types, so the evaluator's whitelist (the
security boundary) is untouched.

- `engine/inline.py` — data-only source of truth: `INLINE_VARS` (the names) and
  `scope_key(name)` (`"sum"` → `"_inline_sum"`). Extend the feature by adding a
  name here.
- `engine/preprocess.py` — `normalize()` rewrites each `$name` to `scope_key(name)`
  via `_DOLLAR_RE`. Only defined names are rewritten; a stray `$foo` is left for
  `ast.parse` to reject as an invalid expression. `has_inline_var()` reports any
  registered token for current-group formatting; `uses_inline_var()` strips
  labels, assignment targets and trailing annotations to classify inline readouts.
- `gui/document_evaluator.py` — `evaluate_document()` is the only layer that knows
  line order. It keeps a per-group running total **as a `Quantity`** (so units
  flow through — [Units](#units)), resets it on blank lines, and writes it into
  `scope[_SUM_KEY]` **before** each `evaluate()` call, folding the line's own
  `result.quantity` in afterward. `gui/group_statistics.py` owns `add_to_total()`
  (which restarts on a dimension mismatch but preserves a mixed-currency marker)
  and `group_total_result()` (which turns that marker into the localized currency
  hint). `$prev`
  receives the nearest prior result quantity and is not reset between groups;
  `$avg` receives the current group's compatible total divided by its contributing
  result count. Non-continuation rows using a statistic or `$prev` do not contribute
  to totals, counts, labels, or later statistics, but their successful value still
  becomes `$prev`. Explicit `$sum` and leading-operator continuations replace the
  total even when they use either kind of derived value. Missing values are removed
  from scope so the evaluator reports
  them as unknown names. `CompletedGroupTotal`
  commits each nonempty group's final quantity on its closing blank line,
  including singleton groups, and rejects incompatible completed dimensions
  without exposing a partial result. Direct total readouts do not contribute to
  the current group.
- `gui/result_formatting.py` — `Style`, `inherited_styles()` and `format_result()`
  keep pane and clipboard output consistent. Evaluation outcomes determine which
  styles count for completed groups; assignment and previous-result styles follow
  successful source values across group boundaries.
- `gui/syntax.py` — the `inline` token category and its `$`-token regex group.
- `gui/themes.py` — the `inline` color field, per-theme values, and
  `syntax_colors()` entry.
- `gui/commands.py` — `INLINE_TOKENS` (autocomplete) and the `$`-aware
  `command_at`/`suggest`; the `/window-inline-color` command; `build_copy_text`
  and `last_result_text` thread the inherited style so the clipboard matches the pane.
- Tests: `tests/test_preprocess.py` (rewrite, `has_inline_var`),
  `tests/test_document_evaluator.py` (grouping / reset / assignments / style
  inheritance), `tests/test_syntax.py` (coloring), `tests/test_themes.py`
  (palette), `tests/test_commands.py` (autocomplete, inherited-style copy).

### Adding another inline variable

1. Add its name to `INLINE_VARS` in `engine/inline.py`.
2. Compute its value in `evaluate_document()` or a focused helper and inject it
   into `scope` under `scope_key(name)`. Define its group boundaries, unit and
   formatting behavior, whether it contributes to later aggregates, and tests for
   assignments and labels if it is a readout.

Everything else — preprocessing, autocomplete, and coloring — follows from the
shared `INLINE_VARS` with no further wiring.
# Category sums

Use `$sum(Food)` to add earlier rows with the same leading label, even across blank lines. Names with spaces or punctuation can be quoted, as in `$sum("Car payment")`. Matching ignores capitalization; a category with no earlier entries is zero. Category readouts do not contribute to group totals. Incompatible units show an error.

```text
Food: 82.40
Fuel: 61.15
Food: 35
Fun: 20

$sum(Food)       -> 117.40
400 - $sum(Food) -> 282.60
```
