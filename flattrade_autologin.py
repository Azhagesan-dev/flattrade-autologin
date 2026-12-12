#!/usr/bin/env python3
"""Flattrade auto-login (unofficial).

Copy .env.example to .env and fill in your values (or set environment variables):

    FLATTRADE_USER_ID, FLATTRADE_PASSWORD, FLATTRADE_TOTP_KEY,
    FLATTRADE_API_KEY, FLATTRADE_API_SECRET
    FLATTRADE_USE_IPV6=1   (optional, default is IPv4)

    python flattrade_autologin.py

Requires: pip install -r requirements.txt

If a token already exists for today, it is replaced automatically.

WARNING: uses login endpoints that are not part of the documented API.
Read the README before using it.
"""

import hashlib
import os
import socket
from pathlib import Path
from typing import Tuple
from urllib.parse import parse_qs, urlparse

import pyotp
import requests
import urllib3.util.connection as urllib3_connection

AUTH_HOST = "https://authapi.flattrade.in"
UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"


def load_dotenv() -> None:
    """Load key=value pairs from .env if present, without overriding env vars."""
    candidates = (Path.cwd() / ".env", Path(__file__).resolve().parent / ".env")
    seen = set()
    for path in candidates:
        resolved = path.resolve()
        if resolved in seen or not resolved.is_file():
            continue
        seen.add(resolved)
        for raw in resolved.read_text(encoding="utf-8").splitlines():
            line = raw.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            key, _, value = line.partition("=")
            key = key.strip()
            value = value.strip()
            if len(value) >= 2 and value[0] == value[-1] and value[0] in ("'", '"'):
                value = value[1:-1]
            if key:
                os.environ.setdefault(key, value)


def load_config() -> Tuple[str, str, str, str, str, bool]:
    """Read and validate Flattrade credentials from .env or environment."""
    load_dotenv()
    user_id = os.getenv("FLATTRADE_USER_ID", "").strip()
    password = os.getenv("FLATTRADE_PASSWORD", "")
    totp_key = os.getenv("FLATTRADE_TOTP_KEY", "").strip()
    api_key = os.getenv("FLATTRADE_API_KEY", "").strip()
    api_secret = os.getenv("FLATTRADE_API_SECRET", "").strip()
    use_ipv6 = os.getenv("FLATTRADE_USE_IPV6", "0").strip() == "1"
    if not all((user_id, password, totp_key, api_key, api_secret)):
        raise RuntimeError(
            "Set FLATTRADE_USER_ID, FLATTRADE_PASSWORD, FLATTRADE_TOTP_KEY, "
            "FLATTRADE_API_KEY and FLATTRADE_API_SECRET in .env or environment."
        )
    return user_id, password, totp_key, api_key, api_secret, use_ipv6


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
    user_id, password, totp_key, api_key, api_secret, use_ipv6 = load_config()
    family = socket.AF_INET6 if use_ipv6 else socket.AF_INET
    urllib3_connection.allowed_gai_family = lambda: family

    ip = public_ip(family)
    print(f"Login IP: {ip} (IPv{6 if use_ipv6 else 4})")

    auth = requests.Session()
    headers = {"User-Agent": UA, "Referer": "https://auth.flattrade.in/"}
    try:
        sid = auth.post(f"{AUTH_HOST}/auth/session", headers=headers, timeout=15).text.strip()
        if not sid:
            raise RuntimeError("could not obtain SID")

        headers.update({"X-Forwarded-For": ip, "Content-Type": "application/json"})
        payload = {
            "UserName": user_id,
            "Password": hashlib.sha256(password.encode()).hexdigest(),
            "PAN_DOB": pyotp.TOTP(totp_key).now(),
            "APIKey": api_key,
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
                    "api_key": api_key,
                    "request_code": code,
                    "ip": ip,
                    "api_secret": hashlib.sha256(
                        (api_key + code + api_secret).encode()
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
    try:
        load_config()
    except RuntimeError as exc:
        raise SystemExit(str(exc))
    try:
        token = fresh_login()
    except Exception as exc:
        raise SystemExit(f"Login failed: {exc}")
    print(f"\nToken: {token}")
