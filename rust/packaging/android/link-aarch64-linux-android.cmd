@echo off
rem Links aarch64-linux-android for dx on Windows: see ndk_link.py.
python "%~dp0ndk_link.py" aarch64-linux-android28 %*
