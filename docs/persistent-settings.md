# Persistent settings

The app stores a handful of values with `QSettings` (org `BenjaminKobjolke`,
app `FastCalculator`), so they survive a restart. On Windows these live in the
registry under `HKEY_CURRENT_USER\Software\BenjaminKobjolke\FastCalculator`.

| Key | Meaning | Default | Read by | Written by |
|-----|---------|---------|---------|-----------|
| `window/geometry` | window size and position | primary-screen centered | `_restore_geometry` | `closeEvent` |
| `editor/font_point_size` | notepad font size (pt) | `12` | `MainWindow.__init__` | `_adjust_font` |
| `window/frameless` | title bar hidden (via `FramelessWindow.set_frameless`) | `False` (visible) | `WindowChrome.restore` | `/window-title` (`WindowChrome.toggle_title`) |
| `window/on_top` | keep calculator above other windows | `False` (off) | `WindowChrome.restore` | `/window-on-top` (`WindowChrome.set_on_top`) |
| `window/bars_enabled` | show percentage-result bars | `True` (on) | `EditorPrefs.restore_bars` | `/window-bars` (`EditorPrefs.set_bars`) |
| `window/result_bar_track` | neutral bar track color, hex | theme default, derived for legacy settings | `Appearance.restore_colors` | `/window-theme` |
| `window/result_bar_border` | bar outline color, hex | theme default, derived for legacy settings | `Appearance.restore_colors` | `/window-theme` |
| `window/result_bar_fill` | normal progress color, hex | theme accent, derived for legacy settings | `Appearance.restore_colors` | `/window-theme` |
| `window/result_bar_warning` | over-100% bar color, hex | amber theme color, derived for legacy settings | `Appearance.restore_colors` | `/window-theme` |
| `window/opacity` | window opacity, percent (clamped 10–100) | `100` (opaque) | `WindowChrome.restore` | `/window-opacity` (`WindowChrome.set_opacity`) |
| `window/bg_color` | pane background, hex (`#rrggbb`) | unset → Qt palette | `_restore_colors` | `/window-background-color`, `/window-theme` |
| `window/font_color` | pane text color, hex (`#rrggbb`) | unset → Qt palette | `_restore_colors` | `/window-font-color`, `/window-theme` |
| `window/margin` | editor text margin, px (clamped 0–200) | `8` | `EditorPrefs.restore_margin` | `/window-margin` (`EditorPrefs.set_margin`) |
| `window/round_decimals` | max decimals for displayed results (clamped 0–10) | unset → full precision | `EditorPrefs.restore_round` | `/round` (`EditorPrefs.set_round`; `/round off` removes the key) |
| `window/highlighting` | syntax coloring on/off | `True` (on) | `_restore_syntax` | `/window-highlighting` (`_set_highlighting`) |
| `window/syntax_number` | number token color, hex | `#bd93f9` (Dracula) | `_restore_syntax` | `/window-number-color`, `/window-theme` |
| `window/syntax_operator` | operator token color, hex | `#ff79c6` | `_restore_syntax` | `/window-operator-color`, `/window-theme` |
| `window/syntax_function` | function/constant token color, hex | `#8be9fd` | `_restore_syntax` | `/window-function-color`, `/window-theme` |
| `window/syntax_variable` | variable token color, hex | `#50fa7b` | `_restore_syntax` | `/window-variable-color`, `/window-theme` |
| `window/syntax_inline` | inline `$`-variable token color, hex | `#ffb86c` | `_restore_syntax` | `/window-inline-color`, `/window-theme` |
| `document/text` | notepad contents (autosaved while typing, on exit; `/clear` resets it) | `""` (empty) | `MainWindow.__init__` | `_save_document` (debounced `textChanged` + `closeEvent`) |
| `document/cursor` | cursor character offset in the notepad | `0` | `MainWindow.__init__` | `_save_document` |
| `currency/download` | whether daily exchange-rate downloads are enabled | `False` (off) | `CurrencyPrefs.restore` | `/currency-rates on\|off` (no argument toggles) |
| `currency/rates` | validated cached ECB rates as JSON | unset | `CurrencyPrefs` when enabled | successful ECB fetch |
| `currency/date` | publication date of the cached ECB rates | unset | stored with the cache | successful ECB fetch |

Keys are read/written in `gui/main_window.py`, `gui/window_chrome.py`, `gui/currency_prefs.py`,
`gui/window_prefs.py` (`EditorPrefs`: margin, rounding) and `gui/window_appearance.py`
(`Appearance`: colors, themes). Opacity is clamped to
**10–100** (`clamp_opacity`, `gui/window_limits.py`) so the window can never
become fully invisible — a frameless, transparent window would be unrecoverable.

The results pane has no fixed width: `_update_results_width` derives it from the
current font metrics and document margin (`results_width`, `gui/font_scale.py`)
and re-runs on startup, zoom (`_adjust_font`) and `/window-margin`, so restored
large fonts never clip the results. A graphical gutter is reserved only while
bars are enabled and a percentage row is visible; it collapses first in a
narrow pane.

## Document restore

`document/text` and `document/cursor` reload the notepad on startup:

- Text is autosaved ~800 ms after typing stops (single-shot `QTimer` on
  `textChanged`) and flushed on exit via `closeEvent`, so a crash loses at most
  the last unsaved keystrokes.
- On launch `MainWindow.__init__` restores the text, moves the cursor to the
  saved offset (clamped to text length), then calls `_recalculate()` once so the
  results pane is populated immediately — no need to edit a line first.
- Cursor offset only changes with `textChanged`; arrow-key-only moves are
  captured on exit by `closeEvent`.
- `/clear` empties the document, which saves an empty string — the cleared
  state persists.

See `docs/commands.md` for the `/window-opacity`, `/window-on-top` and `/window-title` commands.
