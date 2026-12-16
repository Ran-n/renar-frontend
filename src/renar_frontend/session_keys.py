#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/12/13 22:50:09.055884
Revised: 2026/12/14 00:53:17.750472

Keys of the device storage that the sign-in session lives in. Kept in a module
of their own so the views can use them without importing main.py, which
imports the views (and runs as __main__, so importing it again would start the
app twice).
"""

# secure-storage key of the saved sign-in token
TOKEN_KEY = "renar.token"

# secure-storage key of the last account answer the server gave for the saved sign-in (JSON: the token's digest
# and the account), read when the server can't be reached at start; see views/auth/current_account.py
ACCOUNT_KEY = "renar.account"
