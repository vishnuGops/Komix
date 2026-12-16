@echo off
uv run --quiet --project "%~dp0." python "%~dp0core\engine\cli.py" %*
