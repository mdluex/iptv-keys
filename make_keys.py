"""Builds keys.json for the Mdluex IPTV app.

The secrets live only in this repository's Actions secrets. What is published:
  tmdb  the TMDB read key (the same kind of key every TMDB app ships)
  qf    a short-lived Quran Foundation access token (about one hour, read-only content scope) and the client id.
        The client secret that makes these tokens is never written anywhere.
A run that cannot get a new token keeps the last published one while it is still valid, and never publishes a
broken file: on any doubt the old file stays as it is.
"""
import base64, json, os, sys, time, urllib.parse, urllib.request

OUT = sys.argv[1] if len(sys.argv) > 1 else "out/keys.json"
OLD = sys.argv[2] if len(sys.argv) > 2 else ""
ENVS = {
    "production": ("https://oauth2.quran.foundation", "https://apis.quran.foundation/content/api/v4"),
    "prelive": ("https://prelive-oauth2.quran.foundation", "https://apis-prelive.quran.foundation/content/api/v4"),
}

def call(url, data=None, headers=None, tries=3):
    last = None
    for n in range(tries):
        try:
            h = {"User-Agent": "mdluex-iptv-keys/1.0", "Accept": "application/json"}; h.update(headers or {})
            req = urllib.request.Request(url, data=data, headers=h)
            with urllib.request.urlopen(req, timeout=20) as r:
                return json.loads(r.read().decode("utf-8"))
        except Exception as e:      # the reason only: never the request, which carries the secret
            last = type(e).__name__ + " " + str(getattr(e, "code", ""))
            try: last += " " + e.read().decode("utf-8", "replace")[:300].replace("\n", " ")   # the service's own reason
            except Exception: pass
            time.sleep(3 * (n + 1))
    raise RuntimeError(last)

def quran_token():
    cid, sec = os.environ.get("QF_CLIENT_ID", "").strip(), os.environ.get("QF_CLIENT_SECRET", "").strip()
    if not cid or not sec:
        print("Quran Foundation: no client id / secret set, skipped")
        return None
    # the client may be a production or a pre-production one: the configured kind first, then the other
    first = os.environ.get("QF_ENV", "").strip() or "production"
    order = [first] + [e for e in ENVS if e != first]
    basic = base64.b64encode((cid + ":" + sec).encode()).decode()
    last = None
    for env in order:
        auth, api = ENVS[env]
        for scope in ("content.quran.read content.tafsirs.read content.audio.read", "content.quran.read content.tafsirs.read", "content",
                      "content.quran.read", ""):
            form = {"grant_type": "client_credentials"}
            if scope: form["scope"] = scope
            try:
                t = call(auth + "/oauth2/token", urllib.parse.urlencode(form).encode(),
                         {"Authorization": "Basic " + basic, "Content-Type": "application/x-www-form-urlencoded"}, tries=1)
            except Exception as e:
                last = "%s: token request (scope '%s') refused: %s" % (env, scope, e); print(last); continue
            token = t["access_token"]
            print("::add-mask::" + token)
            try:      # proof that the token works before anyone is given it
                ok = call(api + "/chapters/1", None, {"x-auth-token": token, "x-client-id": cid}, tries=2)
                if (ok.get("chapter") or {}).get("id") != 1: raise RuntimeError("unexpected answer")
            except Exception as e:
                last = "%s: token given (scope '%s', granted '%s') but the content API refused it: %s" % (env, scope, t.get("scope"), e); print(last); continue
            print("Quran Foundation: %s token works (scope '%s', %s s)" % (env, t.get("scope"), t.get("expires_in")))
            return {"token": token, "clientId": cid, "exp": int(time.time()) + int(t.get("expires_in", 3600)) - 30, "api": api}
    raise RuntimeError(last or "no answer")

# The file is not published as readable text: it is scrambled (a stream cipher keyed by a phrase the app also has and
# a fresh random salt each time), so opening the link shows nothing usable. This keeps the keys away from anyone who
# only has the link; it is not a vault: the phrase is in the app, which is public. What really protects the Quran
# Foundation account is that its client secret is never in this file at all.
PHRASE = "mdx-iptv/keys/v2:7f3c9a1e5b2d4860"
def scramble(data, salt):
    key = (PHRASE + salt).encode()
    S = list(range(256)); j = 0
    for i in range(256):
        j = (j + S[i] + key[i % len(key)]) & 255; S[i], S[j] = S[j], S[i]
    i = j = 0; out = bytearray()
    for n in range(768 + len(data)):
        i = (i + 1) & 255; j = (j + S[i]) & 255; S[i], S[j] = S[j], S[i]
        if n >= 768: out.append(data[n - 768] ^ S[(S[i] + S[j]) & 255])
    return bytes(out)
old = {}
try:
    if OLD:
        old = json.load(open(OLD, encoding="utf-8"))
        if old.get("v") == 2: old = json.loads(scramble(base64.b64decode(old["d"]), old["s"]).decode())
except Exception:
    old = {}

keys = {"v": 1, "made": int(time.time())}
# the relay that carries "add a playlist from your phone" (not a secret: a repository variable)
relay = os.environ.get("RELAY_URL", "").strip()
if relay.startswith("https://"): keys["relay"] = relay
tmdb = os.environ.get("TMDB_KEY", "").strip()
if tmdb: keys["tmdb"] = tmdb
elif old.get("tmdb"): keys["tmdb"] = old["tmdb"]

try:
    qf = quran_token()
except Exception as e:
    print("Quran Foundation token failed:", e)
    qf = old.get("qf") if (old.get("qf") or {}).get("exp", 0) > time.time() + 120 else None
    if qf: print("kept the last token, still valid for %d s" % (qf["exp"] - time.time()))
if qf: keys["qf"] = qf

plain = json.dumps(keys, separators=(",", ":")).encode()
salt = base64.b64encode(os.urandom(12)).decode()
os.makedirs(os.path.dirname(OUT) or ".", exist_ok=True)
json.dump({"v": 2, "s": salt, "d": base64.b64encode(scramble(plain, salt)).decode()}, open(OUT, "w", encoding="utf-8"), separators=(",", ":"))
json.dump(keys, open(OUT + ".plain", "w", encoding="utf-8"), separators=(",", ":"))   # for the next run only, never published
print("published:", ", ".join(k for k in keys if k not in ("v", "made")) or "nothing yet")
