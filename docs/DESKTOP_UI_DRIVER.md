# Fast Calculator desktop UI driver

`tools/calculator_ui.bat` controls an isolated Fast Calculator window from the current checkout. It works from any current directory. Each command prints one JSON object to stdout; failures exit nonzero and write diagnostics to stderr. The outer response has `id`, `ok`, `result` and `error`; `result` is a JSON string containing the command result. Commands are bounded: startup 20 seconds, an action 10 seconds, graceful close 5 seconds. Requests are limited to 1 MiB and text to 100,000 characters.

## Safety and fixtures

`launch` creates a private temporary profile and a separate child process. QSettings fallbacks are disabled and `currency/download` starts false. An offline network collaborator prevents currency requests from reaching the exchange-rate service, including when `/currency-rates on` is entered. The session uses an empty document, English unless selected otherwise, no seeded rates, and the local date unless `--today YYYY-MM-DD` is supplied. `--language` accepts `en` or `de`; `--offscreen` selects Qt's offscreen backend for deterministic checks. Without it, the window uses the native desktop backend.

The returned session file identifies the owned child and is required for every later command. Keep it private and pass it only to this driver's commands. Independent launches have separate processes, tokens and settings. `reset` closes the owned windows, clears that temporary profile and creates a fresh empty window with the same date, language and backend. `close` closes owned help/auxiliary and main windows, flushes only temporary settings, ends the child and removes its temporary files. Close in a `finally` block even if an action fails; idle sessions expire after 15 minutes. Never point the driver at the user's normal settings or an already-running calculator.

## Commands

Run all commands as `tools/calculator_ui.bat <command> ...`.

| Command | Arguments and behavior |
| --- | --- |
| `launch` | Optional `--today YYYY-MM-DD`, `--language en\|de`, `--offscreen`. Returns session file, readiness, backend, initial snapshot and state. |
| `type` | `--session FILE` and exactly one of `--text TEXT` or `--file UTF8_FILE`. Inserts at the editor cursor. Newlines are delivered as Return events, so slash commands run normally. A file is read as data only. |
| `key` | `--session FILE --target input\|help --chord CHORD`. Sends an allowlisted key to an owned widget. Chords include Return, Tab, Escape, arrows, Home/End, PageUp/PageDown, Shift+Return and Ctrl+A/C/V/X/Z/Y. |
| `command` | `--session FILE --text SLASH_COMMAND`. Submits a command on a new logical line while retaining the document. |
| `click` | `--session FILE --target input\|help --x X --y Y`. Coordinates are local to the named owned widget and must be in bounds; no desktop-level input is sent. Help clicks stay within internal help navigation. |
| `read` | `--session FILE [--target main\|help]`. Main returns exact input and rendered result text, aligned numbered rows and result metadata. Help returns the live browser's rendered plain text. |
| `state` | `--session FILE`. Reports readiness, backend, visibility, size, runtime topmost property and Qt flag, saved topmost preference, currency setting and effective date. |
| `screenshot` | `--session FILE --target main\|help --path PNG_PATH`. Captures the live owned widget after paint/layout and returns resolved path, dimensions and backend. Missing targets, invalid paths and failed saves are errors. |
| `reset` | `--session FILE`. Replaces the session window with an empty one and clears its temporary settings. |
| `close` | `--session FILE`. Shuts down and removes the session; safe to repeat. |

The `input` target is the editor widget; `main` and `help` are read/capture targets. A screenshot from offscreen mode is marked as such and does not prove native window appearance or z-order.

## Examples

PowerShell examples use a session file returned by launch. The wrapper is a cmd batch file, so text containing `%`, `^`, `&`, `|`, `<` or `>` must be supplied through `--file` to avoid cmd expansion.

```powershell
$launch = tools\calculator_ui.bat launch --offscreen | ConvertFrom-Json
$session = (ConvertFrom-Json $launch.result).session
try {
    $inputFile = Join-Path $env:TEMP 'calculator input.txt'
    [IO.File]::WriteAllText($inputFile, "2 + 3`n`$sum", [Text.UTF8Encoding]::new($false))
    tools\calculator_ui.bat type --session $session --file $inputFile
    tools\calculator_ui.bat read --session $session --target main

    tools\calculator_ui.bat command --session $session --text /help
    tools\calculator_ui.bat key --session $session --target help --chord PageDown
    tools\calculator_ui.bat screenshot --session $session --target help --path "$PWD\help-dates.png"
} finally {
    tools\calculator_ui.bat close --session $session
}
```

To capture help's Dates section, submit `/help`, read the help text to locate the section, then send `PageDown` as needed and capture the `help` target. Use `read --target help` to verify the text; a screenshot records what is visible in the help window.

## Coverage and limits

The driver reads text from the actual widgets and result pane; it does not substitute a second evaluator run. Keys and clicks are sent only to owned widgets. Clipboard-changing commands can affect the clipboard and should not be used unless that side effect is intended. Modal dialogs are not automated and return bounded errors. Currency remains offline, so conversions without fixture rates show the application's unavailable-rate behavior. A fixed date makes date checks repeatable; otherwise the local current date is used.

This driver checks the checkout commit, not an installed release. It can report the app's topmost setting and runtime flag, but cannot prove Windows keeps the window above another application. Window z-order, visual taste, and whether results look easy to read or natural still need a person. The native backend supports interactive Windows analysis; offscreen screenshots are useful for deterministic widget evidence but cannot judge native chrome.
