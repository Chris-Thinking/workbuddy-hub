"""First-installation template selection. Only public, fixed-origin GETs; never deploy or access user data."""
import argparse
from contextlib import redirect_stdout
import io
import subprocess
import hashlib
import json
import tempfile
from pathlib import Path
import check_release as release
import prepare

PKG = Path(__file__).resolve().parents[3]
TIMEOUT = 5
def fetch(url, limit):
    if url != release.RELEASE_URL and not release.URL_RE.fullmatch(url):
        raise ValueError("非正式发布地址")
    def request(target):
        # Normal curl, no user config, credentials or automatic redirects.
        proc=subprocess.run(["curl","-q","--proto","=https","--silent","--show-error",
                             "--fail","--max-time",str(TIMEOUT),"--max-filesize",str(limit),
                             "--write-out","\n%{http_code}\n%{redirect_url}",target],
                            capture_output=True,timeout=TIMEOUT+2)
        parts=proc.stdout.rsplit(b"\n",2)
        if proc.returncode!=0 or len(parts)!=3 or len(parts[0])>limit:
            raise ValueError("正式站点响应异常")
        return parts
    data,code,location=request(url)
    # Cloudflare Pages canonical 308 from /demo.html to /demo. Only that exact
    # same-origin path is allowed; manifest and all other redirects are rejected.
    if release.URL_RE.fullmatch(url) and code==b"308" and location==url[:-5].encode("ascii"):
        data,code,location=request(url[:-5])
    if code!=b"200" or location:
        raise ValueError("正式站点响应异常")
    return data

def sha(data):
    return hashlib.sha256(data).hexdigest()

def validate(data, expected, expected_version):
    if len(data)>release.MAX_BYTES or sha(data)!=expected:
        raise ValueError("模板大小或哈希不符")
    html=data.decode("utf-8")
    contract,_=prepare.inspect_template(html,expected)
    if contract["version"]!=expected_version:
        raise ValueError("模板版本不符")
    # Verify whole local generation (no platform interaction, no actual user IDs).
    with tempfile.TemporaryDirectory(prefix="policy-template-check-") as temp:
        root=Path(temp)
        p=root/"candidate.html"; p.write_bytes(data)
        with redirect_stdout(io.StringIO()):
            prepare.prepare(p,root/"prepared","test_folder","test_space",expected_sha256=expected)

def select(get=fetch, offline=False, pkg=PKG):
    m=json.loads((pkg/"MANIFEST.json").read_text(encoding="utf-8"))
    # bundled input is fixed, not an arbitrary manifest-supplied path.
    local=pkg/"skills/policy-keeper/assets/demo-index.html"
    assert m["template"]["path"]=="skills/policy-keeper/assets/demo-index.html"
    expert=json.loads((pkg/".codebuddy-plugin/plugin.json").read_text())["version"]
    version=m["template"]["version"]; digest=m["template"]["sha256"]
    baseline=local.read_bytes()
    # Validate fallback before attempting network. Corrupt package must be reinstalled.
    validate(baseline,digest,version)
    def fallback(reason):
        return baseline, {"source":"BUNDLED","version":version,"sha256":digest,"reason":reason}
    if offline:return fallback("OFFLINE")
    try:
        data=get(release.RELEASE_URL,32768)
        if len(data)>32768:raise ValueError("发布清单过大")
        doc=json.loads(data.decode("utf-8"))
        args=(version,expert,prepare.SCHEMA,prepare.FIELDS)
        state=release.check(doc,*args)["status"]
        if state not in {"CURRENT","NEEDS_TEMPLATE_VERIFICATION"}:return fallback(state)
        if release.expert_version(expert)<release.expert_version(doc["minimum_expert_version"]):
            return fallback("EXPERT_UPGRADE_REQUIRED")
        if state=="CURRENT" and doc["template_sha256"]!=digest:
            return fallback("SAME_VERSION_HASH_CONFLICT")
        html=get(doc["template_url"],release.MAX_BYTES)
        validate(html,doc["template_sha256"],doc["template_version"])
        if state=="NEEDS_TEMPLATE_VERIFICATION" and release.check(doc,*args,html.decode("utf-8"))["status"]!="AVAILABLE":
            return fallback("INCOMPATIBLE")
        return html,{"source":"REMOTE","version":doc["template_version"],"sha256":doc["template_sha256"],"reason":"VERIFIED"}
    except (OSError,ValueError,TypeError,KeyError,UnicodeError,subprocess.TimeoutExpired):
        return fallback("REMOTE_UNAVAILABLE_OR_INVALID")

def main():
    p=argparse.ArgumentParser(description="从正式站点选择已验证模板，或使用审核包兜底；只写新本地文件，不部署")
    p.add_argument("--output",type=Path,required=True,help="本次独立临时目录内尚不存在的 HTML 文件")
    p.add_argument("--offline",action="store_true",help="仅校验并选择包内模板")
    a=p.parse_args()
    try:
        if a.output.exists():raise ValueError("目标已存在")
        data,result=select(offline=a.offline)
        with a.output.open("xb") as f:f.write(data)
        print(json.dumps(dict(result,path=str(a.output.resolve())),ensure_ascii=False))
    except Exception as exc:
        print(json.dumps({"status":"ERROR","reason":str(exc)},ensure_ascii=False))
        raise SystemExit(1)
if __name__=="__main__":main()
