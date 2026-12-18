@echo off
REM Fast Calculator desktop UI driver (Tickets Watcher desktop_ui_driver).
REM Runs the checkout build from any working directory; see docs\DESKTOP_UI_DRIVER.md.
REM Relative paths in arguments stay relative to the caller's working directory.
setlocal
for %%I in ("%~dp0..") do set "CALC_ROOT=%%~fI"
set "PYTHONPATH=%CALC_ROOT%;%PYTHONPATH%"
uv run --quiet --project "%CALC_ROOT%" python -m desktop_driver %*
exit /b %ERRORLEVEL%
