#!/usr/bin/env python3
"""Flattrade auto-login.

Fill in the credentials below, choose IPv4 or IPv6, then run:

    python flattrade_autologin.py

Requires: pip install requests pyotp

If a token already exists for today, it is replaced automatically.

WARNING: do not commit this file after filling in your credentials.
"""

import hashlib
import socket
from urllib.parse import parse_qs, urlparse

import pyotp
import requests
import urllib3.util.connection as urllib3_connection

# ==================== EDIT THESE ====================
USER_ID = "YOUR_USER_ID"
PASSWORD = "YOUR_PASSWORD"
TOTP_KEY = "YOUR_TOTP_SECRET"   # base32 secret, not the 6-digit code
API_KEY = "YOUR_API_KEY"
API_SECRET = "YOUR_API_SECRET"

USE_IPV6 = False                 # False = IPv4, True = IPv6
# ====================================================

AUTH_HOST = "https://authapi.flattrade.in"
UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"


def public_ip(family: int) -> str:
    urls = (
        ("https://api64.ipify.org?format=json", "https://ipv6.icanhazip.com")
        if family == socket.AF_INET6
        else ("https://api.ipify.org?format=json", "https://ipv4.icanhazip.com")
    )
    for url in urls:
        try:
            resp = requests.get(url, timeout=5)
            ip = (resp.json()["ip"] if "json" in url else resp.text).strip()
            socket.inet_pton(family, ip)
            return ip
        except Exception:
            pass
    version = 6 if family == socket.AF_INET6 else 4
    raise RuntimeError(f"could not find this machine's public IPv{version}")


def as_json(resp: requests.Response, what: str) -> dict:
    try:
        return resp.json()
    except ValueError:
        raise RuntimeError(f"{what} returned non-JSON: {resp.text[:200]!r}") from None


def fresh_login() -> str:
    family = socket.AF_INET6 if USE_IPV6 else socket.AF_INET
    urllib3_connection.allowed_gai_family = lambda: family

    ip = public_ip(family)
    print(f"Login IP: {ip} (IPv{6 if USE_IPV6 else 4})")

    auth = requests.Session()
    headers = {"User-Agent": UA, "Referer": "https://auth.flattrade.in/"}
    try:
        sid = auth.post(f"{AUTH_HOST}/auth/session", headers=headers, timeout=15).text.strip()
        if not sid:
            raise RuntimeError("could not obtain SID")

        headers.update({"X-Forwarded-For": ip, "Content-Type": "application/json"})
        payload = {
            "UserName": USER_ID,
            "Password": hashlib.sha256(PASSWORD.encode()).hexdigest(),
            "PAN_DOB": pyotp.TOTP(TOTP_KEY).now(),
            "APIKey": API_KEY,
            "Sid": sid,
            "Source": "AUTHPAGE",
            "IP": ip,
        }

        redirect = ""
        for attempt in range(2):
            body = as_json(
                auth.post(f"{AUTH_HOST}/ftauth", headers=headers, timeout=30, json=payload),
                "/ftauth",
            )
            redirect = body.get("RedirectURL", "")
            if redirect:
                break
            emsg = str(body.get("emsg") or "").strip()
            if emsg.upper() == "DUPLICATE" and attempt == 0:
                print("Token already exists today; replacing it")
                payload["Override"] = "Y"
                continue
            raise RuntimeError(emsg or f"auth failed: {body}")
        if not redirect:
            raise RuntimeError("auth failed: no RedirectURL")

        code = parse_qs(urlparse(redirect).query).get("code", [None])[0]
        if not code:
            raise RuntimeError(f"no request code in redirect: {redirect}")

        body = as_json(
            auth.post(
                f"{AUTH_HOST}/trade/apitoken",
                headers=headers,
                timeout=30,
                json={
                    "api_key": API_KEY,
                    "request_code": code,
                    "ip": ip,
                    "api_secret": hashlib.sha256(
                        (API_KEY + code + API_SECRET).encode()
                    ).hexdigest(),
                },
            ),
            "/trade/apitoken",
        )
        token = str(body.get("token") or "").strip()
        if not token:
            raise RuntimeError(body.get("emsg") or f"token not issued: {body}")
        return token
    finally:
        auth.close()


if __name__ == "__main__":
    values = (USER_ID, PASSWORD, TOTP_KEY, API_KEY, API_SECRET)
    if any(not value or "YOUR_" in value for value in values):
        raise SystemExit(
            "Fill in USER_ID, PASSWORD, TOTP_KEY, API_KEY and API_SECRET at the top of this file."
        )
    try:
        token = fresh_login()
    except Exception as exc:
        raise SystemExit(f"Login failed: {exc}")
    print(f"\nToken: {token}")
