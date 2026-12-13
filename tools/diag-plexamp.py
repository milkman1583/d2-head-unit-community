"""Checks why Now Playing can't get Plexamp track details. Writes probe2.txt (no secrets)."""
import os, re, sys, traceback, urllib.parse
HU = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(HU, "app"))
import plexamp as P
out = []
def log(*a): out.append(" ".join(str(x) for x in a))
p = P.Plexamp()
raw_path = os.path.join(p.settings_dir, "%40Plexamp%3Auser%3Atoken")
try:
    raw = open(raw_path).read()
    log("token file: length", len(raw), "starts with quote:", raw.strip()[:1] == '"', "has braces:", "{" in raw)
except Exception as e:
    log("token file error:", e)
tl = p.timeline()
st = p._server_token(tl.get("server") and None)
import xml.etree.ElementTree as ET
raw_tl = P._get(p.base + "/player/timeline/poll?wait=0&commandID=99")
mid = next((t.get("machineIdentifier") for t in ET.fromstring(raw_tl).iter("Timeline") if t.get("type") == "music"), None)
st = p._server_token(mid)
log("server key from resources: length", len(st))
try:
    rraw = open(os.path.join(p.settings_dir, "%40Plexamp%3Aresources")).read()
    log("resources file: length", len(rraw), "first char", rraw[:1], "mentions server id:", (mid or "x") in rraw)
except Exception as e:
    log("resources error", e)
tok = st or p._token()
log("using", "server key" if st else "account key")
log("timeline state:", tl.get("state"), "key:", tl.get("key"))
srv = tl.get("server")
log("server bases:", srv and srv["bases"])
if srv and tl.get("key"):
    for b in srv["bases"]:
        url = f"{b}{tl['key']}?" + urllib.parse.urlencode({"X-Plex-Token": tok})
        try:
            data = P._get(url, timeout=5)
            log("OK", b, "bytes", len(data), data[:300].decode(errors="replace"))
        except Exception as e:
            msg = str(e).replace(tok, "<token>") if tok else str(e)
            log("FAIL", b, type(e).__name__, msg[:300])
open(os.path.join(HU, "probe2.txt"), "w").write("\n".join(out) + "\n")
print("Saved probe2.txt")
