"""One-time diagnostic: print the STRUCTURE of the twiist follower data.

Run logs in this repo are public, so this prints key names, types, and
lengths only. Scalar values are never printed. Look for keys flagged
with >>> (predict / forecast / future / eventual / projected).
"""
import json
import os
import sys
import urllib.error
import urllib.request

REGION = "us-east-1"
CLIENT_ID = "65ev2vbkr2mle7uu4cqkn7ohgl"
BASE = "https://follower-service.mytwiistportal.com"
HINTS = ("predict", "forecast", "future", "eventual", "projected", "proj")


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
    """Try the ID token first, then the access token."""
    last = None
    for key in ("IdToken", "AccessToken"):
        try:
            return http(BASE + path, headers={"Authorization": f"Bearer {tokens[key]}"})
        except urllib.error.HTTPError as e:
            last = e
            if e.code not in (401, 403):
                raise
    raise last


def describe(node, path="$", depth=0, out=None):
    out = out if out is not None else []
    flag = ">>> " if any(h in path.lower() for h in HINTS) else "    "
    if isinstance(node, dict):
        out.append(f"{flag}{path}: object, {len(node)} keys")
        for k, v in node.items():
            describe(v, f"{path}.{k}", depth + 1, out)
    elif isinstance(node, list):
        out.append(f"{flag}{path}: array, len={len(node)}")
        if node:
            describe(node[0], f"{path}[0]", depth + 1, out)
    elif isinstance(node, str):
        kind = "long string (possible encoded blob)" if len(node) > 60 else "string"
        out.append(f"{flag}{path}: {kind}, len={len(node)}")
    else:
        out.append(f"{flag}{path}: {type(node).__name__}")
    return out


def find_ids(node):
    """Heuristic: collect id-like values from the overviews response."""
    found = []
    if isinstance(node, dict):
        for k, v in node.items():
            if k.lower() in ("id", "pwdid", "patientid", "userid", "followeeid") and isinstance(v, (str, int)):
                found.append(str(v))
            else:
                found += find_ids(v)
    elif isinstance(node, list):
        for v in node:
            found += find_ids(v)
    return found


def main():
    tokens = login(os.environ["TWIIST_USERNAME"], os.environ["TWIIST_PASSWORD"])

    overviews = get("/pwd/overviews", tokens)
    print("=== /pwd/overviews structure ===")
    print("\n".join(describe(overviews)))

    ids = find_ids(overviews)
    if not ids:
        print("\nCould not find an id in overviews; copy the ID lookup from fetch_twiist_status.py.")
        sys.exit(1)

    package = get(f"/pwd/{ids[0]}/package", tokens)
    print("\n=== /pwd/<id>/package structure ===")
    lines = describe(package)
    print("\n".join(lines))

    hits = [l for l in lines if l.startswith(">>>")]
    print("\n=== Possible prediction fields ===")
    print("\n".join(hits) if hits else "none matched by name (check long encoded blobs above)")


if __name__ == "__main__":
    main()
