@echo off
:: -----------------------------------------------------------------------------
::+ Authors: 	Ran# <ran.hash@proton.me>
::+ Created: 	2026/12/25 13:52:31.040746
::+ Revised: 	2026/12/25 13:52:31.040746
:: -----------------------------------------------------------------------------

rem Links armv7-linux-androideabi for dx on Windows: see ndk_link.py.
python "%~dp0ndk_link.py" armv7a-linux-androideabi28 %*
