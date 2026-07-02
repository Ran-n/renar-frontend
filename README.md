# Xoutaim Frontend

Flet app (desktop, web and mobile) for Xoutaim — save and track films, TV shows and YouTube videos.

Requires the [backend](../backend) running (default `http://127.0.0.1:8000`).

## Setup

```powershell
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
```

## Run

```powershell
# Desktop window
flet run main.py

# Web browser
flet run --web --port 8550 main.py

# Point at a different backend
$env:XOUTAIM_API_URL = "http://192.168.0.50:8000"; flet run main.py
```

## Mobile

Test on a phone with the [Flet](https://flet.dev/docs/getting-started/testing-on-android) app,
or build installables:

```powershell
flet build apk    # Android
flet build ipa    # iOS (requires macOS)
```

When testing on a phone, set `XOUTAIM_API_URL` to your PC's LAN IP and add that
origin to the backend's `CORS_ORIGINS`.
