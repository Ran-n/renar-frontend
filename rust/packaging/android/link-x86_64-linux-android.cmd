@echo off
rem Links x86_64-linux-android for dx on Windows: see ndk_link.py.
python "%~dp0ndk_link.py" x86_64-linux-android28 %*
