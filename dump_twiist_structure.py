"""Diagnostic 2: decode the glucoseForecast blob and print its LAYOUT only.

Run logs are public, so this prints counts, spacing and timing offsets
(minutes relative to now) - no glucose values. glucoseHistory is decoded
the same way as a control, since its format is already known.
"""
import base64
import json
import os
import struct
import time
import urllib.error
import urllib.request
import zlib

REGION = "us-east-1"
CLIENT_ID = "65ev2vbkr2mle7uu4cqkn7ohgl"
BASE = "https://follower-service.mytwiistportal.com"
EPOCH_2008 = 1199145600  # 2008-01-01 00:00:00 UTC


def http(url, data=None, headers=None):
    req = urllib.request.Request(url, data=data, headers=headers or {})
    with urllib.request.urlopen(req, timeout=30) as r:
        return json.loads(r.read().decode())


def login(user, pw):
    body = json.dumps({
        "AuthFlow": "USER_PASSWORD_AUTH",
        "ClientId": CLIENT_ID,
        "AuthParameters": {"USERNAME": user, "PASSWORD": pw},
    }).encode()
    res = http(
        f"https://cognito-idp.{REGION}.amazonaws.com/",
        data=body,
        headers={
            "Content-Type": "application/x-amz-json-1.1",
            "X-Amz-Target": "AWSCognitoIdentityProviderService.InitiateAuth",
        },
    )
    return res["AuthenticationResult"]


def get(path, tokens):
    last = None
    for key in ("IdToken", "AccessToken"):
        try:
            return http(BASE + path, headers={"Authorization": f"Bearer {tokens[key]}"})
        except urllib.error.HTTPError as e:
            last = e
            if e.code not in (401, 403):
                raise
    raise last


def decode_blob(b64):
    raw = base64.b64decode(b64)
    for wbits in (-15, 15, 31):
        try:
            return zlib.decompress(raw, wbits), wbits
        except zlib.error:
            pass
    return raw, None  # maybe not compressed at all


def analyze(name, b64, now):
    print(f"--- {name} ---")
    data, wbits = decode_blob(b64)
    print(f"base64 len {len(b64)}, decoded {len(data)} bytes, zlib wbits={wbits}")
    print(f"length % 8 = {len(data) % 8}, % 6 = {len(data) % 6}, % 12 = {len(data) % 12}")
    any_ok = False
    if len(data) % 8 == 0 and data:
        n = len(data) // 8
        for endian in "<>":
            recs = [struct.unpack(endian + "II", data[i * 8:i * 8 + 8]) for i in range(n)]
            ts = [EPOCH_2008 + r[0] for r in recs]
            vals = [r[1] / 100 for r in recs]
            ts_ok = all(now - 6 * 3600 < t < now + 12 * 3600 for t in ts)
            v_ok = all(10 <= v <= 700 for v in vals)
            diffs = sorted(set(ts[i + 1] - ts[i] for i in range(n - 1)))[:6]
            asc = all(ts[i + 1] >= ts[i] for i in range(n - 1))
            print(f"  8-byte u32 pairs, endian '{endian}': records={n}, "
                  f"first={round((ts[0] - now) / 60)} min, last={round((ts[-1] - now) / 60)} min vs now, "
                  f"ascending={asc}, step seconds={diffs}, timestamps plausible={ts_ok}, values plausible={v_ok}")
            any_ok = any_ok or (ts_ok and v_ok)
    if not any_ok:
        print("  No 8-byte layout fit. First 16 bytes (hex):", data[:16].hex())


def main():
    tokens = login(os.environ["TWIIST_USERNAME"], os.environ["TWIIST_PASSWORD"])
    overviews = get("/pwd/overviews", tokens)
    pwd_id = overviews[0]["pwdId"]
    status = get(f"/pwd/{pwd_id}/package", tokens)["status"]
    now = int(time.time())
    analyze("glucoseHistory (control)", status["glucoseHistory"]["data"], now)
    analyze("glucoseForecast", status["glucoseForecast"]["data"], now)


if __name__ == "__main__":
    main()
