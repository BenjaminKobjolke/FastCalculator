@echo off
REM Run the engine and GUI integration suites with streaming verbose output.
uv run python -m pytest tests/test_integration.py tests/test_integration_running.py tests/test_main_window_integration.py tests/test_main_window_bars_integration.py tests/test_integration_result_copy.py tests/test_integration_dates.py -v
exit /b %errorlevel%
