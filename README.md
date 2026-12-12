# Flattrade Auto Login (Python, TOTP)

Get your daily Flattrade Pi API access token from the command line, with no browser.

> **Unofficial project. Not affiliated with or endorsed by Flattrade.**
>
> This script logs in through `/auth/session` and `/ftauth`, which the browser
> login page uses and which are not part of the documented API flow.
> [Flattrade's API terms](https://flattrade.in/algo-terms/) prohibit using
> undocumented interfaces. Using it may get your API access restricted, and it
> can stop working without notice. The documented method is the
> [browser login](https://pi.flattrade.in/docs). Use this at your own risk.

## Features

- Single file, two dependencies
- Generates the TOTP code for you
- IPv4 or IPv6
- Replaces today's token if one already exists
- Credentials come from `.env` or environment variables, not the source code

## Before you start

You need:

- Python 3.8 or newer
- A Flattrade account with TOTP enabled, and the TOTP **secret key** (not the 6-digit code)
- An API key and secret from [wall.flattrade.in](https://wall.flattrade.in) (Pi menu)
- The static IP you registered for that API key. Run the script from that IP.

## Install

```bash
git clone https://github.com/Azhagesan-dev/flattrade-autologin.git
cd flattrade-autologin
pip install -r requirements.txt
```

## Configure

Copy `.env.example` to `.env` and fill in your credentials (`.env` is gitignored):

```bash
cp .env.example .env
```

Or on Windows PowerShell:

```powershell
Copy-Item .env.example .env
```

| Variable | Meaning |
|---|---|
| `FLATTRADE_USER_ID` | Client ID |
| `FLATTRADE_PASSWORD` | Login password |
| `FLATTRADE_TOTP_KEY` | TOTP secret (base32) |
| `FLATTRADE_API_KEY` | API key |
| `FLATTRADE_API_SECRET` | API secret |
| `FLATTRADE_USE_IPV6` | Optional. `1` for IPv6, default is IPv4 |

Or set environment variables directly (shell variables override `.env`):

Linux / macOS:

```bash
export FLATTRADE_USER_ID="..."
export FLATTRADE_PASSWORD="..."
export FLATTRADE_TOTP_KEY="..."
export FLATTRADE_API_KEY="..."
export FLATTRADE_API_SECRET="..."
```

Windows PowerShell:

```powershell
$env:FLATTRADE_USER_ID="..."
$env:FLATTRADE_PASSWORD="..."
$env:FLATTRADE_TOTP_KEY="..."
$env:FLATTRADE_API_KEY="..."
$env:FLATTRADE_API_SECRET="..."
```

## Run

```bash
python flattrade_autologin.py
```

```
Login IP: 203.0.113.10 (IPv4)

Token: <your token>
```

Or call it from your own code (with `.env` or environment variables set):

```python
from flattrade_autologin import fresh_login

token = fresh_login()  # raises an exception if config or login fails
```

Note: `fresh_login()` forces all later `urllib3`/`requests` connections in the
same process to the chosen IP version.

## Troubleshooting

| Message | What to check |
|---|---|
| `could not find this machine's public IPv4/IPv6` | Your network has no such address, or the lookup sites are blocked |
| `could not obtain SID` | The login service is down or has changed |
| `Token already exists today; replacing it` | Not an error. Tools still using the old token may need the new one |
| `returned non-JSON` | The endpoint changed or the request was blocked |
| Any other message after `Login failed:` | Usually Flattrade's own error: check password, TOTP secret, API key and system clock |

## Security

- Your password and TOTP secret together give **full access to your trading account**.
- Never commit them, paste them into an issue, or run this on a shared machine.
- Redact tokens, request codes and IP addresses from logs before sharing them.
- Read the code before running it. That applies to any copy or fork too.
- If a secret leaks, reset your password, TOTP and API secret immediately.

The script sends credentials only to `authapi.flattrade.in`. It contacts
`ipify.org` or `icanhazip.com` to find your public IP.

## Disclaimer

For personal use with your own account. No warranty. The author is not
responsible for account restrictions, failed logins or trading losses.

## License

MIT
