import base64, json, os, ssl, subprocess, time, urllib.parse, urllib.request
ctx = ssl._create_unverified_context()
AUTH = "Basic " + base64.b64encode(b"admin:password").decode()
def rest(path, data=None):
    body = urllib.parse.urlencode(data).encode() if data is not None else None
    r = urllib.request.Request("https://localhost:8089" + path, body, {"Authorization": AUTH})
    return urllib.request.urlopen(r, context=ctx, timeout=60).read()
def wait():
    for _ in range(400):
        try:
            rest("/services/server/info"); rest("/servicesNS/admin/search/saved/searches?count=1"); return
        except Exception: time.sleep(1)
    raise SystemExit("splunk not ready")
BASE = "/servicesNS/admin/search/saved/searches"
def get(name):
    c = json.loads(rest(f"{BASE}/{urllib.parse.quote(name)}?output_mode=json"))["entry"][0]["content"]
    return c.get("search"), c.get("action.email.message.alert"), c.get("description")
VAL = {
 "one newline": "index=main\n| head 1\n", "two newlines": "index=main\n| head 1\n\n",
 "trailing space": "index=main ", "trailing tab": "index=main\t", "space newline": "index=main \n",
 "leading newline": "\nindex=main", "leading space": "  index=main",
 "inner trailing space": "index=main \n| head 1", "inner blank": "index=main\n\n| head 1",
 "crlf": "index=main\r\n| head 1", "trailing crlf": "index=main\r\n", "trailing backslash": "index=main\\",
}
def probe(stage):
    print(f"\n#### REST round trip: {stage}")
    for k, v in VAL.items():
        for f, got in zip(("search", "message.alert", "description"), get("probe " + k)):
            print(f"{'same   ' if got == v else 'CHANGED'} {k:21} {f:14} sent={v!r} got={got!r}")
os.environ["TF_CLI_CONFIG_FILE"] = os.path.abspath("repro.tfrc")
open("repro.tfrc", "w").write('provider_installation {\n dev_overrides { "splunk/splunk" = "%s" }\n direct {}\n}\n' % os.path.abspath("bin"))
def tf(*a):
    p = subprocess.run(["terraform", "-chdir=repro", *a, "-no-color"], text=True, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
    return p.returncode, p.stdout
def plan(stage):
    rc, out = tf("plan", "-detailed-exitcode")
    print(f"\n#### PLAN: {stage}: exit={rc} ({'no changes' if rc == 0 else 'DIFF' if rc == 2 else 'ERROR'})\n{out}")
    print("splunk returns:", get("issue167 heredoc")[:2])
def splunk(*a):
    p = subprocess.run(["docker", "exec", "-u", "splunk", os.environ["CONTAINER"], *a], text=True, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
    print(p.stdout[-600:]); return p.returncode
wait()
print("version", json.loads(rest("/services/server/info?output_mode=json"))["entry"][0]["content"]["version"])
for k, v in list(VAL.items()):
    try: rest(BASE, {"name": "probe " + k, "search": v, "action.email.message.alert": v, "description": v})
    except urllib.error.HTTPError as e:
        print("REJECTED", k, e.read().decode()[:300]); del VAL[k]
probe("straight after create")
print(tf("apply", "-auto-approve")[1])
plan("straight after apply")
splunk("sh", "-c", "cat -A /opt/splunk/etc/users/admin/search/local/savedsearches.conf | head -60")
rest(BASE + "/_reload"); plan("after _reload"); probe("after _reload")
print("restart rc", splunk("/opt/splunk/bin/splunk", "restart")); wait()
plan("after restart"); probe("after restart")
print(tf("apply", "-auto-approve")); plan("after re-apply")
