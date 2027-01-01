import hashlib,json,sys,tempfile,subprocess,zipfile
from pathlib import Path
from unittest.mock import patch
base=Path(__file__).resolve().parent.parent
pkg=base/"source/my-policy-keeper"
sys.path.insert(0,str(pkg/"skills/policy-keeper/scripts"))
import select_template as s
import check_release as r
import prepare
data=(pkg/"skills/policy-keeper/assets/demo-index.html").read_bytes()
manifest=json.loads((base/"workbench-release.json").read_text())
manifest["template_url"]="https://workbuddy-hub.pages.dev/experts/my-policy-keeper-v2.3.2/demo.html"
latest=data.replace(b"2027-01-01.2",b"2027-01-01.3")
new=dict(manifest,template_version="2027-01-01.3",template_sha256=s.sha(latest))
count=0
def test(label,ok):
 global count
 assert ok,label
 count+=1;print("PASS",label)
def run(doc,body=data):
 calls=[]
 def get(url,lim):
  calls.append((url,lim))
  return json.dumps(doc).encode() if url==r.RELEASE_URL else body
 result=s.select(get=get)
 return result,calls
(result,calls)=run(manifest)
test("同版本同哈希，远端优先",result[0]==data and result[1]["source"]=="REMOTE" and calls==[(r.RELEASE_URL,32768),(manifest["template_url"],r.MAX_BYTES)])
(result,calls)=run(new,latest)
test("远端更新且兼容，严格验证并采用新版",result[0]==latest and result[1]["source"]=="REMOTE" and result[1]["version"]=="2027-01-01.3")
test("只允许已有主站固定发布清单和版本路径",all(url.startswith(r.ORIGIN+"/") for url,_ in calls))
for label,doc,body in [
 ("远端旧版本",dict(manifest,template_version="2026-12-29.1"),data),
 ("远端需更新专家",dict(new,minimum_expert_version="9.0.0"),latest),
 ("同版专家版本不兼容",dict(manifest,minimum_expert_version="9.0.0"),data),
 ("不同契约",dict(new,schema="policy-display/v5"),latest),
 ("字段顺序变化",dict(new,fields=new["fields"][::-1]),latest),
 ("非主站",dict(new,template_url="https://example.org/demo.html"),latest),
 ("同版本不同哈希",dict(manifest,template_sha256="0"*64),data),
 ("新版哈希不符",new,data),
 ("错误模板版本",dict(manifest,template_version="2027-01-01.3"),data),
 ("远端 HTML 超限",new,b"x"*(r.MAX_BYTES+1)),
 ("脚本危险写法",dict(new,template_sha256=s.sha(latest+b"<script>fetch('x')</script>")),latest+b"<script>fetch('x')</script>"),
 ("远端模板示例无法清除",dict(new,template_sha256=s.sha(latest.replace(b'id="seed"',b'id="not-seed"'))),latest.replace(b'id="seed"',b'id="not-seed"')),
 ("发布清单缺字段",{},data),
]:
 (result,calls)=run(doc,body)
 test(label+"回退包内",result[0]==data and result[1]["source"]=="BUNDLED")
def fail(*args):raise TimeoutError()
test("网络异常回退",s.select(get=fail)[1]["source"]=="BUNDLED")
test("非法来源尚未发网络请求",run(dict(new,template_url="https://evil.example/demo.html"),latest)[1]==[(r.RELEASE_URL,32768)])
try: s.fetch("https://example.org/demo.html",100);refused=False
except ValueError:refused=True
test("传输入口拒绝非主站",refused)
with patch.object(s.subprocess,"run",return_value=subprocess.CompletedProcess([],0,b"\n302\nhttps://evil.example/",b"")) as transport:
 try:s.fetch(r.RELEASE_URL,32768);redirect_blocked=False
 except ValueError:redirect_blocked=True
 argv=transport.call_args.args[0]
 test("禁止重定向、禁外部协议和用户curl配置",redirect_blocked and "--location" not in argv and "-L" not in argv and argv[1:4]==["-q","--proto","=https"])
with patch.object(s.subprocess,"run",side_effect=[
    subprocess.CompletedProcess([],0,b"\n308\n"+manifest["template_url"][:-5].encode(),b""),
    subprocess.CompletedProcess([],0,data+b"\n200\n",b""),
]) as transport:
 test("仅允许主站 Demo 308 去除 html 后缀一次",s.fetch(manifest["template_url"],r.MAX_BYTES)==data and transport.call_count==2 and transport.call_args.args[0][-1]==manifest["template_url"][:-5])
with patch.object(s.subprocess,"run",return_value=subprocess.CompletedProcess([],0,b"\n308\nhttps://evil.example/demo",b"")) as transport:
 try:s.fetch(manifest["template_url"],r.MAX_BYTES);blocked=False
 except ValueError:blocked=True
 test("拒绝跨站或非规范 308 跳转",blocked and transport.call_count==1)
test("离线不用网络",s.select(get=lambda *a:(_ for _ in ()).throw(AssertionError("network")),offline=True)[1]["source"]=="BUNDLED")
with tempfile.TemporaryDirectory() as td:
 root=Path(td)
 with zipfile.ZipFile(base/"build/my-policy-keeper.zip") as z:z.extractall(root)
 script=root/"my-policy-keeper/skills/policy-keeper/scripts/select_template.py";out=root/"selected.html"
 result=subprocess.run([sys.executable,"-B",str(script),"--offline","--output",str(out)],capture_output=True,text=True)
 test("独立解包真实 CLI 离线首次模板",result.returncode==0 and out.read_bytes()==data and json.loads(result.stdout)["source"]=="BUNDLED")
 result=subprocess.run([sys.executable,"-B",str(script),"--offline","--output",str(out)],capture_output=True,text=True)
 test("已有输出文件拒绝覆盖",result.returncode!=0 and out.read_bytes()==data)
 (root/"my-policy-keeper/skills/policy-keeper/assets/demo-index.html").write_bytes(b"invalid")
 result=subprocess.run([sys.executable,"-B",str(script),"--offline","--output",str(root/"bad.html")],capture_output=True,text=True)
 test("包损坏拒绝部署",result.returncode!=0 and not (root/"bad.html").exists())
print(f"共 {count} 项首装模板选择检查 PASS；远端场景使用模拟 HTTP 返回，未模拟市场审核。")
