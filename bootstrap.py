import urllib.request, json, hashlib, zipfile, io, pathlib

dest = pathlib.Path(".tools")
dest.mkdir(exist_ok=True)
data = json.load(urllib.request.urlopen("https://pypi.org/pypi/uv/json", timeout=30))
item = next(x for x in data["urls"] if x["filename"].endswith("win_amd64.whl"))
print(item["filename"], flush=True)
raw = urllib.request.urlopen(item["url"], timeout=120).read()
if hashlib.sha256(raw).hexdigest() != item["digests"]["sha256"]:
    raise ValueError("SHA256")
z = zipfile.ZipFile(io.BytesIO(raw))
(dest / "uv.exe").write_bytes(
    z.read(next(n for n in z.namelist() if n.endswith("/uv.exe")))
)
