"""Build current source into ignored build/my-policy-keeper.zip; never publish."""
from pathlib import Path
import hashlib,json,zipfile
base=Path(__file__).resolve().parent
root=base/"source/my-policy-keeper"
manifest=json.loads((root/"MANIFEST.json").read_text())
sha=lambda b:hashlib.sha256(b).hexdigest()
for name,h in manifest["files"].items():
    assert sha((root/name).read_bytes())==h,f"Update manifest hash for {name}"
t=root/manifest["template"]["path"]
assert t.read_bytes()==(base/"demo.html").read_bytes(),"Sync current demo from source"
assert sha(t.read_bytes())==manifest["template"]["sha256"]
assert json.loads((root/".codebuddy-plugin/plugin.json").read_text())["version"]==manifest["version"]
out=base/"build";out.mkdir(exist_ok=True)
with zipfile.ZipFile(out/"my-policy-keeper.zip","w",zipfile.ZIP_DEFLATED,compresslevel=9) as z:
    for n in sorted(list(manifest["files"])+["MANIFEST.json"]):
        z.writestr("my-policy-keeper/"+n,(root/n).read_bytes())
print("LOCAL BUILD OK",out/"my-policy-keeper.zip")
