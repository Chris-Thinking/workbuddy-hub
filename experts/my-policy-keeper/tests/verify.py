"""家庭保险大管家 2.3.10 本地验证脚本。

说明：对话确认、数据服务、文件均由本脚本模拟，结果为“脚本层 + 浏览器层”验证，
不代表真实专家对话、OCR、权限或线上部署验证通过。
"""
import base64
import contextlib
import hashlib
import importlib.util
import io
import json
import os
import re
import secrets
import shutil
import socket
import struct
import subprocess
import sys
import tempfile
import time
import urllib.request
import zipfile
from datetime import date, timedelta
from pathlib import Path
from unittest.mock import patch

base = Path(__file__).resolve().parent.parent
skills = Path(os.getenv("WB_SKILLS", "/Applications/WorkBuddy.app/Contents/Resources/app.asar.unpacked/resources/plugins/workbuddy-builtin/skills"))
chrome = os.getenv("CHROME", "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome")
scripts = skills / "workbuddy-html/scripts"
sys.path.insert(0, str(scripts))
import workbench_create as wb
sys.path.insert(0, str(scripts / "database"))
from _db_types import validate_properties

passed = []


def check(name, condition):
    if not condition:
        raise AssertionError(name)
    passed.append(name)
    print("PASS", name)


def sha(data):
    return hashlib.sha256(data).hexdigest()


def _free_port():
    s = socket.socket(); s.bind(("127.0.0.1", 0)); port = s.getsockname()[1]; s.close(); return port


class _WS:
    """最小 WebSocket 客户端，仅用于本机 Chrome DevTools 协议。"""
    def __init__(self, url):
        host, port, path = re.match(r"ws://([^/:]+):(\d+)(/.*)", url).groups()
        self.sock = socket.create_connection((host, int(port)), timeout=15)
        key = base64.b64encode(secrets.token_bytes(16)).decode()
        self.sock.sendall((f"GET {path} HTTP/1.1\r\nHost: {host}:{port}\r\nUpgrade: websocket\r\n"
                           f"Connection: Upgrade\r\nSec-WebSocket-Key: {key}\r\nSec-WebSocket-Version: 13\r\n\r\n").encode())
        self.buf = b""
        while b"\r\n\r\n" not in self.buf:
            chunk = self.sock.recv(4096)
            if not chunk: raise RuntimeError("WebSocket 握手失败")
            self.buf += chunk
        header, self.buf = self.buf.split(b"\r\n\r\n", 1)
        if b" 101 " not in header.split(b"\r\n", 1)[0]:
            raise RuntimeError("WebSocket 握手被拒绝")

    def _read(self, n):
        while len(self.buf) < n:
            chunk = self.sock.recv(65536)
            if not chunk: raise RuntimeError("WebSocket 连接被关闭")
            self.buf += chunk
        out, self.buf = self.buf[:n], self.buf[n:]
        return out

    def send(self, text):
        data = text.encode("utf-8")
        mask = secrets.token_bytes(4)
        n = len(data)
        if n < 126: head = b"\x81" + bytes([0x80 | n])
        elif n < 65536: head = b"\x81" + bytes([0x80 | 126]) + struct.pack(">H", n)
        else: head = b"\x81" + bytes([0x80 | 127]) + struct.pack(">Q", n)
        self.sock.sendall(head + mask + bytes(b ^ mask[i % 4] for i, b in enumerate(data)))

    def recv(self):
        parts = []
        while True:
            b1, b2 = self._read(2)
            n = b2 & 0x7F
            if n == 126: n = struct.unpack(">H", self._read(2))[0]
            elif n == 127: n = struct.unpack(">Q", self._read(8))[0]
            payload = self._read(n)
            op = b1 & 0x0F
            if op == 0x9:
                self.sock.sendall(b"\x8a\x80" + secrets.token_bytes(4)); continue
            if op == 0x8: raise RuntimeError("WebSocket 已被服务端关闭")
            if op in (0x0, 0x1):
                parts.append(payload)
                if b1 & 0x80: return b"".join(parts).decode("utf-8")

    def close(self):
        try: self.sock.close()
        except OSError: pass


class _CDP:
    def __init__(self, ws_url):
        self.ws = _WS(ws_url); self.n = 0

    def call(self, method, **params):
        self.n += 1; mid = self.n
        self.ws.send(json.dumps({"id": mid, "method": method, "params": params}))
        while True:
            msg = json.loads(self.ws.recv())
            if msg.get("id") == mid:
                if "error" in msg: raise RuntimeError(f"{method}: {msg['error']}")
                return msg.get("result", {})

    def js(self, expr):
        r = self.call("Runtime.evaluate", expression=expr, returnByValue=True, awaitPromise=True)
        if "exceptionDetails" in r: raise RuntimeError(str(r["exceptionDetails"]))
        return r.get("result", {}).get("value")


def mobile_emulation(demo_uri, tmp_dir, width, height):
    """CDP 设备仿真验证真实窄屏；Chrome CLI 的 --window-size 最小只有 500px，无法覆盖 360/390。"""
    port = _free_port()
    proc = subprocess.Popen([chrome, "--headless", "--no-sandbox", "--disable-gpu", "--use-angle=swiftshader",
                             "--enable-unsafe-swiftshader", "--remote-debugging-port=" + str(port),
                             "--user-data-dir=" + str(tmp_dir / ("cdp-" + str(width))), "--no-first-run",
                             "--disable-background-networking", "about:blank"],
                            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    cdp = None
    try:
        for _ in range(80):
            try:
                urllib.request.urlopen(f"http://127.0.0.1:{port}/json/version", timeout=1).read(); break
            except Exception:
                time.sleep(0.25)
        else:
            raise RuntimeError("Chrome 调试端口未就绪")
        req = urllib.request.Request(f"http://127.0.0.1:{port}/json/new?about:blank", method="PUT")
        target = json.loads(urllib.request.urlopen(req, timeout=5).read().decode())
        cdp = _CDP(target["webSocketDebuggerUrl"])
        cdp.call("Page.enable"); cdp.call("Runtime.enable")
        cdp.call("Emulation.setDeviceMetricsOverride", width=width, height=height, deviceScaleFactor=2, mobile=True)
        cdp.call("Page.navigate", url=demo_uri)
        for _ in range(100):
            if cdp.js("document.readyState==='complete' && document.querySelectorAll('#list tbody tr').length>0"): break
            time.sleep(0.1)
        measure = """JSON.stringify((()=>{const vw=window.innerWidth,de=document.documentElement;
            const cards=[...document.querySelectorAll('#list tbody tr')].slice(0,3).map(tr=>{
              const b=[...tr.querySelectorAll('.card-actions button')].map(x=>x.getBoundingClientRect());
              return {btns:b.length,inside:b.every(r=>r.width>0&&r.left>=0&&r.right<=vw+0.5)};});
            const tabs=[...document.querySelectorAll('.tabs .tab')];
            const cols=getComputedStyle(document.querySelector('.tabs')).gridTemplateColumns.split(' ').filter(Boolean).length;
            return {vw,clientWidth:de.clientWidth,scrollWidth:de.scrollWidth,bodyScroll:document.body.scrollWidth,
              tabs:tabs.length,tabVisible:tabs.every(t=>t.getBoundingClientRect().width>0),cols,
              expand:!!document.querySelector('#list tbody tr .mobile-expand[aria-expanded="false"]'),cards,
              plan:document.querySelectorAll('.month').length,
              struct:document.body.innerText.includes('结构速读'),
              dates:document.querySelectorAll('.date-table').length,
              vis:tabs.map(t=>t.textContent)};})())"""
        out = {"first": json.loads(cdp.js(measure))}
        for key, label in (("plan", "缴费计划"), ("structure", "结构分析"), ("dates", "保单重要日期"), ("ledger", "保单清单")):
            cdp.js("(()=>{const b=[...document.querySelectorAll('.tabs button')].find(x=>x.textContent===%s);b.click();return true})()" % json.dumps(label, ensure_ascii=False))
            time.sleep(0.15)
            out[key] = json.loads(cdp.js(measure))
        return out
    finally:
        if cdp: cdp.ws.close()
        proc.kill(); proc.wait(timeout=5)


print("说明：以下对话确认、数据服务与文件均为脚本模拟，不代表实机验证通过。")

with tempfile.TemporaryDirectory() as d:
    tmp = Path(d)
    with zipfile.ZipFile(base / "build/my-policy-keeper.zip") as z:
        check("ZIP 完整性", not z.testzip())
        names = sorted(z.namelist())
        z.extractall(tmp)
    pkg = tmp / "my-policy-keeper"
    skill = pkg / "skills/policy-keeper"
    template = skill / "assets/demo-index.html"
    demo_path = base / "demo.html"
    assert demo_path.exists(), 'demo.html missing'
    check("模板一致", template.read_bytes() == demo_path.read_bytes())

    # MANIFEST：条目清单与逐文件哈希
    manifest = json.loads((pkg / "MANIFEST.json").read_text(encoding="utf-8"))
    actual = {p.relative_to(pkg).as_posix(): sha(p.read_bytes())
              for p in pkg.rglob("*") if p.is_file() and p.name != "MANIFEST.json"}
    check("MANIFEST 与包内文件一致", actual == manifest["files"])
    avatar=(pkg/"avatars/expert.png").read_bytes()
    check("已选头像完整且为512×512 PNG", sha(avatar)=="60abddecd2e50735c966cc7e4bc2a004bd7e90bbc311236b9753cbe7f64472f5" and avatar[:8]==b"\x89PNG\r\n\x1a\n" and struct.unpack(">II",avatar[16:24])==(512,512))
    check("ZIP 条目与 MANIFEST 一致", names == sorted(["my-policy-keeper/MANIFEST.json"] +
                                                     ["my-policy-keeper/" + k for k in actual]))

    prepare = skill / "scripts/prepare.py"
    spec_mod = importlib.util.spec_from_file_location("prepare", prepare)
    prep = importlib.util.module_from_spec(spec_mod)
    spec_mod.loader.exec_module(prep)
    check("版本比较按数字（.10 > .9，相同不算更新）",
          prep.is_newer("2026-12-29.10", "2026-12-29.9")
          and not prep.is_newer("2026-12-29.9", "2026-12-29.10")
          and not prep.is_newer("2026-12-29.9", "2026-12-29.9"))

    build = tmp / "deploy"
    subprocess.run([sys.executable, str(prepare), str(template), str(build),
                    "--space-id", "test_space", "--parent-id", "test_folder"], check=True)
    spec = json.loads((build / "spec.json").read_text())
    fields = list(spec["entities"][0]["properties"])
    check("空表 26 列且无「标记」列", len(fields) == 26 and "标记" not in fields and not spec["entities"][0].get("records"))
    prod = (build / "index.html").read_text()
    check("正式模板无示例", 'id="seed"' not in prod and "data-mode=\"demo\"" not in prod
          and not re.search(r'"demo\d+"', prod) and spec["space_id"] == "test_space"
          and spec["parent_id"] == "test_folder"
          and spec.get("trusted_image_urls") == [prep.LOGO_IMAGE_URL]
          and f'url("{prep.LOGO_IMAGE_URL}")' in prod)
    orig = template.read_text()
    import base64
    pdf_match=re.search(r'<script type="application/json" id="demo-policy-pdf">(.*?)</script>', orig, re.S)
    assert pdf_match
    pdf_payload=json.loads(pdf_match.group(1))
    pdf_bytes=base64.b64decode(pdf_payload,validate=True)
    check("演示PDF合法且正式模板完全移除样本",
          pdf_bytes.startswith(b"%PDF-") and pdf_bytes.rstrip().endswith(b"%%EOF")
          and pdf_payload not in prod and 'id="demo-policy-pdf"' not in prod)


    def rejects(name, content, *extra):
        bad = tmp / (name + ".html")
        bad.write_text(content)
        out = tmp / (name + "_out")
        res = subprocess.run([sys.executable, str(prepare), str(bad), str(out), *extra],
                             stderr=subprocess.DEVNULL, stdout=subprocess.DEVNULL)
        return res.returncode != 0 and not out.exists()

    check("拒绝旧契约", rejects("bad_schema", orig.replace("policy-display/v4", "policy-display/v3"),
                                "--space-id", "s", "--parent-id", "p"))
    check("拒绝非只读契约", rejects("bad_mode", orig.replace('"mode":"read-only"', '"mode":"read-write"'),
                                    "--space-id", "s", "--parent-id", "p"))
    check("拒绝外部脚本注入", rejects("bad_script", orig.replace("</body>", '<script src="https://evil.example/x.js"></script></body>'),
                                      "--space-id", "s", "--parent-id", "p"))
    check("拒绝网络请求注入", rejects("bad_fetch", orig.replace("\nload()\n", "\nfetch('https://evil.example/x')\nload()\n"),
                                      "--space-id", "s", "--parent-id", "p"))
    check("拒绝哈希不符", rejects("bad_hash", orig, "--space-id", "s", "--parent-id", "p",
                                  "--expected-sha256", "0" * 64))
    check("拒绝缺少定位参数", subprocess.run([sys.executable, str(prepare), str(template), str(tmp / "no_loc")],
                                              stderr=subprocess.DEVNULL, stdout=subprocess.DEVNULL).returncode != 0
          and not (tmp / "no_loc").exists())
    check("拒绝已存在的目标目录", subprocess.run([sys.executable, str(prepare), str(template), str(build),
                                                   "--space-id", "s", "--parent-id", "p"],
                                                  stderr=subprocess.DEVNULL, stdout=subprocess.DEVNULL).returncode != 0)

    wb.execute(spec, dry_run=True)
    dbid = "mock_db_123456789012345678"
    private = tmp / "private.html"

    def tables(schemas):
        return {"policies": {"database_id": dbid, "space_id": "test_space",
                             "properties": schemas["policies"]["properties"]}}, {}

    def upload(path, **kwargs):
        assert kwargs["databases"] == [dbid]
        shutil.copyfile(path, private)
        return {"node_block_id": "mock_page", "url": "https://workbuddy.cn/space/d/mock_page"}

    with contextlib.ExitStack() as stack:
        for name, func in dict(create_tables=tables, import_page=upload,
                               ensure_relations=lambda *a: {"confirmed": [dbid], "linked": [dbid], "missing": [], "unverified": []},
                               move_nodes=lambda *a: []).items():
            stack.enter_context(patch.object(wb, name, func))
        stack.enter_context(patch("socket.socket.connect", side_effect=AssertionError("network disabled")))
        creation_stdout=io.StringIO()
        with contextlib.redirect_stdout(creation_stdout):
            wb.execute(spec)
    out=creation_stdout.getvalue()
    native_result=next(json.loads(line.split(" ",1)[1]) for line in out.splitlines() if line.startswith("KS_WORKBENCH_CREATED "))
    native_reply=next(line for line in out.splitlines() if line.startswith("KS_USER_REPLY"))
    check("内置正式创建回执和用户回复均提供同一真实格式页面URL",
          native_result["page_id"]==native_result["page"]["id"]=="mock_page"
          and native_result["page"]["url"]==native_result["url"]=="https://workbuddy.cn/space/d/mock_page"
          and native_result["publish_url"]=="" and native_result["url"] in native_reply
          and native_result["databases"]["policies"]["id"]==dbid)
    page = private.read_text()
    check("模拟部署替换真实格式 ID", page.count(dbid) == 2 and "db:policies" not in page)

    upd = tmp / "update"
    subprocess.run([sys.executable, str(prepare), str(template), str(upd),
                    "--space-id", "s", "--parent-id", "p", "--database-id", dbid], check=True)
    upd_html = (upd / "index.html").read_text()
    check("更新模式替换绑定 ID 且不生成创建 spec",
          upd_html.count(dbid) == 2 and "db:policies" not in upd_html
          and not (upd / "spec.json").exists()
          and json.loads((upd / "update.json").read_text())["database_id"] == dbid)

    demo = template.read_text()

    def browser(name, source, items, actions, mode="ok"):
        js = """
        const records=ITEMS,columns=COLS,mode=MODE;
        if(mode==='legacy'){Object.defineProperty(HTMLDialogElement.prototype,'showModal',{value:undefined,configurable:true})}
        window.__SMART_PAGE__={database:{
          getSchema:async({databaseId})=>{if(databaseId!=='DBID'||mode==='offline')throw Error('offline');
            return {properties:columns.slice(0,mode==='bad'?-1:columns.length).map(name=>({name,type:mode==='badtype'?'number':'text'}))}},
          query:async({startCursor})=>{let i=Number(startCursor||0);
            return {results:records.slice(i,i+2).map(r=>Object.fromEntries(Object.entries(r).map(([k,v])=>[k,v===''?null:v]))),hasMore:i+2<records.length,nextCursor:String(i+2)}}
        }};
        """.replace("ITEMS", json.dumps(items, ensure_ascii=False).replace("</", "<\\/")).replace("COLS", json.dumps(fields, ensure_ascii=False)).replace("MODE", json.dumps(mode)).replace("DBID", dbid)
        test = """
        const verify=(condition,label)=>{if(!condition)throw Error('assertion failed'+(label?' ['+label+']':''))};
        const click=label=>Array.from(document.querySelectorAll('button')).find(x=>(x.textContent===label||x.textContent.startsWith(label+' · '))).click();
        const body=()=>document.body.innerText;
        const done=msg=>{document.body.replaceChildren();let p=document.createElement('pre');p.textContent=msg;document.body.append(p)};
        (async()=>{try{await load(); ACTIONS;done('OK')}catch(e){done(String(e))}})();
        """.replace("ACTIONS", actions)
        anchor1 = "<script>\n'use strict'"
        anchor2 = "\nload()\n"
        assert anchor1 in source and anchor2 in source, "模板注入锚点缺失"
        content = source.replace(anchor1, "<script>" + js + "</script>" + anchor1, 1).replace(anchor2, "\n" + test + "\n", 1)
        path = tmp / "test.html"
        path.write_text(content)
        output = subprocess.check_output([chrome, "--headless", "--no-sandbox", "--disable-gpu",
                                          "--use-angle=swiftshader", "--enable-unsafe-swiftshader",
                                          "--virtual-time-budget=3000", "--disable-background-networking",
                                          "--disable-extensions", "--user-data-dir=" + str(tmp / "chrome"),
                                          "--dump-dom", path.as_uri()],
                                         stderr=subprocess.DEVNULL, text=True, timeout=40)
        match = re.search("<pre>(.*?)</pre>", output, re.S)
        if not match or match[1] != "OK":
            print(match[1] if match else output[-300:])
        check(name, bool(match) and match[1] == "OK")


    check("插件、MANIFEST 和模板版本一致",
          json.loads((pkg/".codebuddy-plugin/plugin.json").read_text())["version"] == manifest["version"] == "2.3.10"
          and manifest["schema"] == prep.SCHEMA == "policy-display/v4"
          and manifest["template"]["sha256"] == sha(template.read_bytes()))
    check("品牌一致且不暴露个人作者或主动引流",
          "安妈的小记录 · 家庭管理专家系列" in template.read_text()
          and "安妈的小记录 出品" in template.read_text()
          and "微信搜索关注" not in template.read_text()
          and "安爸" not in template.read_text()
          and json.loads((pkg/".codebuddy-plugin/plugin.json").read_text())["author"]["name"]=="安妈的小记录")
    check("演示/生产页左上角 logo 使用仓库头像图片（pages.dev 地址）而非「保」字方块",
          "el('div','logo','保')" not in template.read_text()
          and "el('div','logo')" in template.read_text()
          and '.logo{width:52px;height:52px;border-radius:14px;flex:0 0 auto;overflow:hidden;' in template.read_text()
          and f'background:#f7ede0 url("{prep.LOGO_IMAGE_URL}") center/cover no-repeat;' in template.read_text()
          and 'data:image/png;base64' not in template.read_text())
    replies=(skill/"references/reply-templates.md").read_text()
    agent=(pkg/"agents/my-policy-keeper.md").read_text()
    check("首次使用AI说明和可选反馈仅首次不重复",
          "AI 家庭保单整理助手" in agent and "只提示一次" in replies
          and "请勿在公开留言中发送保单或个人隐私信息" in replies
          and "不得要求关注" in agent and "安爸" not in agent and "安爸" not in replies)
    link_rule=(skill/"references/workbench-link.md").read_text()
    onboarding=(skill/"references/onboarding.md").read_text()
    build_rules=(skill/"references/app-build.md").read_text()
    skill_rules=(skill/"SKILL.md").read_text()
    check("初始化待确认及确认后最终回复均具备明确的私有工作台入口模板",
          replies.count("[打开家庭保单管理工作台](<真实页面URL>)")==5
          and "初始化完成（用户确认可用后，必须再次给出入口）" in replies
          and "最终面向客户的回复" in agent and "再次在回复开头显示同一真实私有链接" in onboarding)
    check("已存在页面只读定位，链接缺失不重建或假报完成",
          "工作台链接" in skill_rules and "仅只读定位，不重建" in skill_rules
          and "node-info" in link_rule and "不得采用 publish_url" in link_rule
          and "不得拼接未验证 ID" in link_rule and "不建新表、新页" in link_rule
          and "不能报告「初始化完成」" in link_rule)
    check("创建交付直接依据官方回执而非猜测或静态演示",
          all(x in build_rules for x in ["KS_WORKBENCH_CREATED","page_id","page.url","KS_USER_REPLY","workbench-link.md"])
          and "不能只留在命令输出" in build_rules)
    records_rules=(skill/"references/records.md").read_text()
    import_reply=replies.split("**导入结果**",1)[1].split("**为什么没显示**",1)[0]
    check("每次整理保单结果报告包含真实工作台链接和零新增分支",
          "[打开家庭保单管理工作台](<真实页面URL>)" in import_reply
          and all(x in import_reply for x in ["实际写后重读","全部重复","全部未通过","无新增","原清单保持不变","不虚构链接"])
          and "每次整理新保单" in agent and "每次整理新保单" in link_rule
          and "整理/导入及修复工作台时加读 workbench-link.md、reply-templates.md" in skill_rules
          and "不能为找链接重复导入、重建或公开发布" in records_rules)
    sys.path.insert(0,str(skill/"scripts"))
    import removal_registry as rr
    import check_release as cr
    vspec=importlib.util.spec_from_file_location("validate_import",skill/"scripts/validate_import.py")
    vi=importlib.util.module_from_spec(vspec);vspec.loader.exec_module(vi)
    check("导入、表头、模板三方契约一致", vi.FIELDS == fields == prep.FIELDS)
    id_cases=["", "a", "a"*7, "a"*8, "0"*8, "-"+"a"*7, "a"*64, "a"*65, "mock_db_123456789012345678", "test_db_01", "test db 01", "表"*8]
    check("数据库 ID 校验规则统一（prepare 与移除记录边界一致）",
          prep.DATABASE_ID_RE == rr.DATABASE_ID_RE
          and all(prep.valid_database_id(x) == rr.valid_database_id(x) for x in id_cases)
          and [prep.valid_database_id(x) for x in ["a"*7, "a"*8, "-"+"a"*7, "a"*64, "a"*65]] == [False, True, False, True, False])
    import uuid
    def row(key, **kw):
        r={k:"" for k in fields}
        r.update({"记录 ID":str(uuid.uuid5(uuid.NAMESPACE_DNS,"fixture-"+key)),
            "保单号":"000"+key,"保险公司":"测试承保人","产品名称":"测试产品 "+key,
            "主险类型":"重疾险","投保人":"甲","主险被保人":"甲","家庭称呼":"本人",
            "生效日期":"2020-01-31","保障期间原文":"终身","缴费方式":"期交","缴费频率":"年缴",
            "首次缴费日期":"2020-01-31","缴费期间原文":"20年","缴费期满日期":"2040-01-31",
            "合同每期总保费":"100","币种":"CNY","金额名称":"基本保险金额（万元）","金额数值":"50",
            "文件标识":"https://workbuddy.cn/space/d/fixture_"+key,"原件名称":"原件"+key+".pdf","来源":"电子保单"})
        r.update(kw);return r
    def ok(r):return vi.validate([r])["acceptedCount"]==1
    def reject(r):return vi.validate([r])["rejectedCount"]==1
    good=row("good")
    check("完整且原件来源正确通过（字段校验，不等于真实PDF核验）",ok(good))
    check("字段缺失即拒绝，即便该字段允许留空",reject({k:v for k,v in good.items() if k!="备注"}))
    check("拒绝非文本值、非UUID和额外标记",reject(dict(good,保单号=1)) and reject(dict(good,**{"记录 ID":"fake"})) and reject(dict(good,标记="待核对")))
    check("非PDF、错误链接、手工来源拒绝",reject(dict(good,原件名称="x.jpg")) and reject(dict(good,文件标识="https://evil.example/x")) and reject(dict(good,来源="手工录入")))
    check("空称呼允许，合同事实不允许空",ok(dict(good,家庭称呼="")) and reject(dict(good,投保人="")))
    check("同合同多人不重复、称呼与人数一致",ok(dict(good,主险被保人="甲、乙",家庭称呼="本人、配偶")) and reject(dict(good,主险被保人="甲、甲",家庭称呼="本人、本人")) and reject(dict(good,主险被保人="甲、乙")))
    check("未提供期满日期的普通期交拒绝",reject(dict(good,缴费期满日期="")) and reject(dict(good,首次缴费日期="")))
    check("终身缴费需明确且保障终身",ok(dict(good,缴费期间原文="终身缴费",缴费期满日期="")) and reject(dict(good,缴费期间原文="终身缴费",缴费期满日期="",保障期间原文="20年",保障截止日期="2040-01-31")))
    once=row("once",缴费方式="趸交",缴费频率="",缴费期间原文="趸交",缴费期满日期="")
    check("趸交的正常不适用字段允许空",ok(once) and reject(dict(once,缴费频率="年缴")))
    check("拒绝非法日期、终身带截止及期满倒置",reject(dict(good,生效日期="2026-02-30")) and reject(dict(good,保障截止日期="2030-01-01")) and reject(dict(good,缴费期满日期="2019-01-01")))
    check("金额边界与格式校验",all(reject(dict(good,合同每期总保费=x)) for x in ["0","-1","1,000","100000000.01","1.001"]) and reject(dict(good,币种="rmb")))
    same=dict(good,**{"记录 ID":row("other")["记录 ID"],"文件标识":row("other")["文件标识"],"原件名称":row("other")["原件名称"]})
    check("同公司同号同期仅登记一次",vi.validate([good,same])["acceptedCount"]==1)
    check("同合同相互矛盾候选均拒绝",vi.validate([good,dict(same,主险被保人="乙")])["acceptedCount"]==0)
    check("不同公司同号不是重复",vi.validate([good,dict(same,保险公司="另一公司")])["acceptedCount"]==2)
    check("已登记合同及大小写UUID不重复",vi.validate([same], [good])["acceptedCount"]==0 and vi.validate([dict(row("other2"),**{"记录 ID":good["记录 ID"].upper()})],[good])["acceptedCount"]==0)
    pos1=dict(good,页码或位置="1-2")
    pos2=dict(row("p2"),文件标识=good["文件标识"],页码或位置="3-4")
    check("同PDF不同合同明确页码允许",vi.validate([pos1,pos2])["acceptedCount"]==2)
    check("同PDF没有区分位置或位置相同不写入",vi.validate([good,pos2])["acceptedCount"]==0 and vi.validate([pos1,dict(pos2,页码或位置="1-2")])["acceptedCount"]==0)
    try:vi.validate([row("third")],[good,good]);broken=False
    except ValueError:broken=True
    check("现有表损坏/重复时停止导入",broken)
    cand=tmp/"candidates.json"; ex=tmp/"existing.json"
    cand.write_text(json.dumps([good,dict(row("bad"),缴费期满日期="")],ensure_ascii=False));ex.write_text("[]")
    suppressed=tmp/"suppressed.json"; suppressed.write_text(json.dumps(rr.init("test_db_01")))
    r=subprocess.run([sys.executable,str(skill/"scripts/validate_import.py"),str(cand),"--existing",str(ex),"--suppressed",str(suppressed),"--database-id","test_db_01"],capture_output=True,text=True)
    check("CLI混合批次只返回合格记录及拒绝原因",r.returncode==3 and json.loads(r.stdout)["acceptedCount"]==1 and json.loads(r.stdout)["rejectedCount"]==1)
    check("明确20年却明年期满拒绝",reject(dict(good,缴费期满日期="2021-01-31")))
    check("闰年和月末固定缴费期按原首期日",ok(dict(good,首次缴费日期="2020-02-29",缴费期间原文="1年",缴费期满日期="2021-02-28")) and reject(dict(good,首次缴费日期="2020-02-29",缴费期间原文="1年",缴费期满日期="2021-03-01")))
    check("一份缺字段但存在合同金额冲突时两份均拒",vi.validate([good,dict(same,合同每期总保费="200",缴费频率="")])["acceptedCount"]==0)
    check("与已经收录的合同事实冲突时报告纠错", "冲突" in vi.validate([dict(same,合同每期总保费="200")],[good])["rejected"][0]["reasons"][0])
    reg=rr.change(rr.init("test_db_01"),"test_db_01",[good],"add")
    check("移除摘要跨不同PDF阻止普通重新导入",vi.validate([same,row("unrelated")],suppressed=reg,database_id="test_db_01")["acceptedCount"]==1)
    check("明确恢复只解除指定合同",rr.change(rr.change(reg,"test_db_01",[row("unrelated")],"add"),"test_db_01",[good],"restore")["suppressed"]==[rr.contract_hash(row("unrelated"))])
    try:vi.validate([good],suppressed=reg,database_id="wrong_db");mismatch=False
    except ValueError:mismatch=True
    check("移除记录绑定不符即停止",mismatch)
    try: rr.validate(dict(reg,suppressed=["bad"]),"test_db_01"); malformed=False
    except ValueError: malformed=True
    check("移除记录损坏即停止",malformed)
    rel_path=base/"workbench-release.json"
    rel=json.loads(rel_path.read_text())
    latest_path=base.parent/"my-policy-keeper-workbench-release.json"
    template_version=re.search(r'<meta name="workbuddy-app-version" content="([^"]+)"',template.read_text()).group(1)
    check("本版本发布清单与模板、地址、最低专家版本一致",
          template_version==manifest["template"]["version"]==rel["template_version"]
          and rel["schema"]==prep.SCHEMA and rel["fields"]==prep.FIELDS
          and rel["minimum_expert_version"]=="2.2.1"
          and rel["template_sha256"]==sha(template.read_bytes())
          and rel["template_url"]==f"https://workbuddy-hub.pages.dev/experts/my-policy-keeper-v{manifest['version']}/demo.html")
    # 仅当本目录是仓库当前发行版本（根最新清单指向本目录）时，才要求与根最新清单一致；历史版本目录不参与比较。
    if latest_path.exists() and f"/experts/my-policy-keeper-v{manifest['version']}/" in json.loads(latest_path.read_text())["template_url"]:
        check("当前发行版本发布清单与仓库最新清单一致（不约束历史版本目录）", latest_path.read_bytes()==rel_path.read_bytes())
    cr_args=("2026-12-29.10","2.2.1",prep.SCHEMA,prep.FIELDS)
    check("检查工作台仅在候选HTML验证后可更新",cr.check(rel,*cr_args)["status"]=="NEEDS_TEMPLATE_VERIFICATION" and cr.check(rel,*cr_args,template.read_text())["status"]=="AVAILABLE")
    check("相同版本不更新、更旧不降级",cr.check(rel,rel["template_version"],"2.2.1",prep.SCHEMA,prep.FIELDS)["status"]=="CURRENT" and cr.check(rel,"2027-01-01.3","2.2.1",prep.SCHEMA,prep.FIELDS)["status"]=="OLDER")
    check("旧专家及不同契约拒绝更新",cr.check(rel,"2026-12-29.10","2.2.0",prep.SCHEMA,prep.FIELDS)["status"]=="EXPERT_UPGRADE_REQUIRED" and cr.check(dict(rel,schema="policy-display/v5"),*cr_args)["status"]=="SCHEMA_INCOMPATIBLE")
    try:cr.check(dict(rel,template_sha256="f"*64),*cr_args,template.read_text());tampered=False
    except ValueError:tampered=True
    try:cr.check(dict(rel,template_url="https://other.example/demo.html"),*cr_args);foreign=False
    except ValueError:foreign=True
    check("拒绝篡改模板和非官方URL",tampered and foreign)
    check("更新检查入口不联网", "检查工作台更新" in template.read_text() and "检查工作台更新" in prod and 'id="seed"' not in prod)
    browser("演示：四个视图、分页、品牌、成员筛选、打印摘要",demo,[],"""
        verify(rows.length===16 && document.querySelectorAll('.kpi').length===4 && body().includes('安妈的小记录')&&!body().includes('微信搜索关注')&&!body().includes('安爸'));verify(body().includes('已收录保单')&&body().includes('当前每年保费预算')&&body().includes('月均保费预算')&&body().includes('未来12个月预计缴费')&&body().includes('保单清单')&&!body().includes('合同缴费期内年化'))
        verify(document.querySelectorAll('#list tbody tr').length===10);
        const row=document.querySelector('.ledger-table tbody tr'),expand=row.querySelector('.mobile-expand');verify(expand&&expand.getAttribute('aria-expanded')==='false');
        expand.click();verify(row.classList.contains('is-expanded')&&expand.getAttribute('aria-expanded')==='true'&&expand.textContent==='收起信息');
        expand.click();verify(!row.classList.contains('is-expanded')&&expand.getAttribute('aria-expanded')==='false');
        click('下一页');verify(document.querySelectorAll('#list tbody tr').length===6)
        click('林晓薇');verify(filterRows().some(p=>p.主险被保人.includes('、')))
        click('清空筛选');click('缴费计划');verify(body().includes('未来 12 个月缴费日历')&&document.querySelector('.month.has'))
        click('结构分析');verify(document.querySelector('.donut svg')&&body().includes('结构速读'))
        click('保单重要日期');verify(body().includes('预计缴费')&&body().includes('项合同日期'));
        const upcoming=document.querySelector('.date-table tbody tr');verify(upcoming&&upcoming.querySelectorAll('td').length===6);
        upcoming.querySelector('button').click();verify(document.querySelector('dialog a').download==='示例电子保单-仅演示.pdf');click('关闭');
        const history=document.querySelector('#list details');verify(history&&!history.open);history.open=true;verify(history.querySelector('.date-table tbody tr'));history.open=false
        click('保单清单');click('查看');verify(body().includes('示例记录'));
        const link=document.querySelector('dialog a');verify(link.textContent==='查看 / 下载电子保单（PDF）' && link.download==='示例电子保单-仅演示.pdf' && atob(link.href.split(',')[1]).startsWith('%PDF-'),'demo PDF');
        click('关闭')
        window.dispatchEvent(new Event('beforeprint'));verify(document.getElementById('print').textContent.includes('按险种年度保费'))
        verify(document.querySelectorAll('#print tbody tr').length===16)
        verify(!body().includes('待核对')&&!body().includes('手工录入'))
    """)
    browser("合同日期边界、闰年/月末及50年以上保单计划",page,[],"""
        const mk=(o={})=>Object.assign({币种:'CNY',缴费方式:'期交',缴费频率:'月缴',主险类型:'重疾险',主险被保人:'甲',保障期间原文:'终身',生效日期:'2020-01-31',首次缴费日期:'2020-01-31',缴费期间原文:'10年',缴费期满日期:'2030-01-31',合同每期总保费:'100',保障截止日期:''},o);
        const p=mk(), day='2026-01-15', from=toDate(day),to=addMonthsDate(from,12)
        const dates=paymentDates(p,from,to);verify(dates.length===12&&dates[1].date==='2026-02-28'&&dates[2].date==='2026-03-31','month end')
        const leap=paymentDates(mk({生效日期:'2020-02-29',首次缴费日期:'2020-02-29',缴费频率:'年缴'}),toDate('2024-02-01'),toDate('2025-03-01'))
        verify(leap.map(x=>x.date).join(',')==='2024-02-29,2025-02-28','leap')
        const old=mk({生效日期:'1960-01-31',首次缴费日期:'1960-01-31',缴费期间原文:'终身缴费',缴费期满日期:''})
        verify(paymentDates(old,from,to).length===12,'no 600 installment truncation')
        const paid=mk({缴费期满日期:'2026-01-15'});verify(!inPayWindow(paid,day)&&paymentDates(paid,from,to).length===0,'end exclusive')
        const byDate=mk({缴费频率:'年缴',缴费期满日期:'2027-01-31'})
        verify(paymentDates(byDate,toDate('2027-01-31'),toDate('2028-01-31')).length===0)
        const stop=mk({保障期间原文:'定期',保障截止日期:'2026-02-28',缴费期满日期:'2026-03-01'})
        verify(paymentDates(stop,from,to).map(x=>x.date).join(',')==='2026-01-31,2026-02-28','coverage end inclusive')
        const buckets=planBuckets([p],day)
        verify(buckets.length===13&&buckets.flatMap(b=>b.items).length===12,'rolling window')
        verify(summarize([paid,p],day).annual.get('CNY')===120000&&summarize([paid,p],day).next12.get('CNY')===120000)
        const d=annualData([paid,p],day);verify(structureData(d,'CNY').total===120000,'structure same base')
        const one=mk({缴费方式:'趸交',缴费频率:'',缴费期间原文:'趸交',缴费期满日期:'',首次缴费日期:'2026-02-01'})
        verify(paymentDates(one,from,to).length===1&&!summarize([one],day).annual.size,'single')
        const multi=mk({主险被保人:'甲、乙',合同每期总保费:'100.01',缴费频率:'年缴'})
        const st=structureData(annualData([multi],day),'CNY')
        verify(st.total===10001&&st.byMember.reduce((s,x)=>s+x.value,0)===10001,'shared not double')
    """)
    # Private page uses exactly the 26 real-format fields but synthetic contents.
    fixture=[row("a",合同每期总保费="5500"),row("b",缴费频率="月缴",合同每期总保费="100"),
             row("u",币种="USD",合同每期总保费="99"),row("end",缴费期间原文="5年",缴费期满日期="2025-01-31"),
             row("once2",缴费方式="趸交",缴费频率="",缴费期间原文="趸交",缴费期满日期="",合同每期总保费="5000")]
    assert vi.validate(fixture)["ok"]
    browser("正式模拟：已缴费期满排除、币种分图、正确原件链接、打印",page,fixture,"""
        verify(rows.length===5&&body().includes('CNY 6,700.00')&&body().includes('USD 99.00'))
        verify(body().includes('1 份缴费期已满'))
        click('缴费计划');verify(document.querySelectorAll('.chart svg').length===2,'separate currencies')
        verify(document.querySelectorAll('.chart').length===2)
        click('结构分析');verify(document.querySelectorAll('.struct').length===2)
        click('保单清单');click('查看');verify(document.querySelector('dialog a').href.startsWith('https://workbuddy.cn/space/d/fixture_') && !document.querySelector('dialog a').hasAttribute('download') && document.querySelector('dialog a').textContent==='查看 / 下载电子保单（PDF）' && document.querySelector('dialog a').target==='_blank');click('关闭')
        window.dispatchEvent(new Event('beforeprint'));verify(document.getElementById('print').textContent.includes('CNY 6,700.00'))
    """)
    invalid=[row("goodx"),row("x1",缴费期满日期=""),row("x2",来源="手工录入"),row("x3",文件标识="javascript:bad"),row("x4",金额数值=""),row("x5",主险类型='<img src=x onerror=alert(1)>'),row("x6",缴费期满日期="2025-01-31")]
    browser("正式模拟：异常行不得显示或统计",page,invalid,"""
        verify(rows.length===1&&excluded===6&&body().includes('已从展示和统计排除'))
        verify(!document.querySelector('img')&&!body().includes('测试产品 x1')&&!body().includes('待核对'))
        window.dispatchEvent(new Event('beforeprint'));verify(document.querySelectorAll('#print tbody tr').length===1)
    """)
    duplicates=[row("du"),dict(row("du2"),保单号=row("du")["保单号"])]
    browser("异常重复合同全部排除而非重复计费",page,duplicates,"verify(rows.length===0&&excluded===2&&body().includes('已从展示和统计排除'))")
    browser("正式空表不出现样本",page,[],"verify(rows.length===0&&body().includes('还没有保单'))")
    browser("旧版或错误表头停止读取",page,[],"verify(body().includes('清单字段不匹配'))","bad")
    browser("表字段类型不匹配拒绝",page,[],"verify(body().includes('清单字段不匹配'))","badtype")
    browser("数据服务断开显示修复提示",page,[],"verify(body().includes('修复工作台'));window.dispatchEvent(new Event('beforeprint'));verify(document.getElementById('print').textContent.includes('未成功读取'))","offline")
    browser("合法文本字段按纯文本呈现，不执行HTML",page,[row("textx",产品名称='<img src=x onerror="document.body.dataset.pwned=1">')],"""
        verify(rows.length===1&&!document.querySelector('img')&&!document.body.dataset.pwned&&body().includes('<img'))
        click('查看');verify(!document.querySelector('img')&&body().includes('<img'));click('关闭')
        window.dispatchEvent(new Event('beforeprint'));verify(!document.querySelector('img')&&document.getElementById('print').textContent.includes('<img'))
    """)
    browser("SDK空字段返回null仍保留合规记录",page,[good,once],"verify(rows.length===2&&excluded===0)")
    browser("分页与筛选后直接打印",page,[row(str(i),主险被保人=('甲' if i<6 else '乙'),家庭称呼='') for i in range(11)],"""
        verify(rows.length===11&&document.querySelectorAll('#list tbody tr').length===10)
        click('下一页');verify(document.querySelectorAll('#list tbody tr').length===1)
        click('甲');window.dispatchEvent(new Event('beforeprint'));verify(document.querySelectorAll('#print tbody tr').length===6)
        click('清空筛选');window.dispatchEvent(new Event('beforeprint'));verify(document.querySelectorAll('#print tbody tr').length===11)
    """)
    browser("旧客户端提示升级",page,[],"verify(body().includes('客户端版本过旧'))","legacy")
    single_mixed=[row("s1",缴费方式="趸交",缴费频率="",缴费期间原文="趸交",缴费期满日期="",合同每期总保费="5000",币种="CNY"),
                  row("s2",缴费方式="趸交",缴费频率="",缴费期间原文="趸交",缴费期满日期="",合同每期总保费="300",币种="USD"),
                  row("s3",合同每期总保费="1200",缴费频率="年缴",币种="CNY")]
    assert vi.validate(single_mixed)["ok"]
    browser("结构分析：一次性缴费保单按币种分别统计",page,single_mixed,"""
        click('结构分析');
        const t=document.body.innerText;
        verify(t.includes('一次性缴费（趸交）保单'),'single card');
        verify(t.includes('CNY：1 张，一次性缴费合同金额 CNY 5,000.00'),'CNY single');
        verify(t.includes('USD：1 张，一次性缴费合同金额 USD 300.00'),'USD single');
        verify(!t.includes('另有一次性缴费'),'no merged note');
        verify(document.querySelectorAll('.struct').length===1&&t.includes('结构速读'),'periodic card');
    """)
    single_only=[row("s4",缴费方式="趸交",缴费频率="",缴费期间原文="趸交",缴费期满日期="",合同每期总保费="5000",币种="CNY"),
                 row("s5",缴费方式="趸交",缴费频率="",缴费期间原文="趸交",缴费期满日期="",合同每期总保费="300",币种="USD")]
    assert vi.validate(single_only)["ok"]
    browser("结构分析：只有趸交保单时按币种显示且不出现空态",page,single_only,"""
        click('结构分析');
        const t=document.body.innerText;
        verify(t.includes('一次性缴费（趸交）保单'),'single card');
        verify(t.includes('CNY：1 张，一次性缴费合同金额 CNY 5,000.00')&&t.includes('USD：1 张，一次性缴费合同金额 USD 300.00'),'both currencies');
        verify(!t.includes('当前筛选下没有可统计的保费'),'not empty state');
        verify(document.querySelectorAll('.struct').length===0,'no periodic struct');
    """)
    for w,h,expect_cols in ((360,780,2),(390,844,4)):
        m=mobile_emulation(demo_path.as_uri(),tmp,w,h)
        f=m["first"]
        check(f"窄屏 {w}px 设备仿真：宽度生效、无页面级横向溢出、四页签可见",
              f["vw"]==w and f["clientWidth"]==w and f["scrollWidth"]<=w and f["bodyScroll"]<=w
              and f["tabs"]==4 and f["tabVisible"] and f["vis"]==["保单清单","缴费计划","结构分析","保单重要日期"])
        check(f"窄屏 {w}px 设备仿真：手机卡片操作按钮在视口内、页签为 {expect_cols} 列网格",
              f["expand"] and any(c["btns"]>0 for c in f["cards"])
              and all(c["btns"]>=2 and c["inside"] for c in f["cards"] if c["btns"]>0) and f["cols"]==expect_cols)
        check(f"窄屏 {w}px 设备仿真：四页签切换后无横向溢出且内容正常",
              all(m[k]["vw"]==w and m[k]["scrollWidth"]<=w and m[k]["bodyScroll"]<=w for k in ("plan","structure","dates","ledger"))
              and m["plan"]["plan"]>0 and m["structure"]["struct"] and m["dates"]["dates"]>0 and m["ledger"]["expand"])
    # 使用真实 SDK 字段验证与模拟数据库传输；不连接外部服务。
    check("SDK批量写入字段格式",all(validate_properties({k:{"text":v} for k,v in rec.items()}) for rec in fixture))
    import batch_add_database_records as add
    import batch_delete_database_records as delete
    import batch_update_database_records as edit
    import query_database_record as query
    data={}
    def transport(path,body,**options):
        assert body["databaseId"]==dbid
        if "batch-add" in path:
            for r in body["records"]:
                values={k:v["text"] for k,v in r.items()}
                data[values["记录 ID"]]=values
        elif "batch-update" in path:
            for r in body["records"]:data[r["recordId"]].update({k:v["text"] for k,v in r["properties"].items()})
        elif "batch-delete" in path:
            for rid in body["recordIds"]:data.pop(rid)
        else:return {"results":list(data.values()),"hasMore":False}
        return {"results":[{"success":True}]}
    def call(module,*args):
        buf=io.StringIO()
        with patch.object(module,"db_post",transport),patch.object(sys,"argv",["test","--database-id",dbid,*args]),contextlib.redirect_stdout(buf):
            module.main()
        return json.loads(buf.getvalue())
    original=tmp/"synthetic.pdf";original.write_bytes(b"%PDF-1.4\n%synthetic fixture\n%%EOF")
    before=original.read_bytes()
    accepted=vi.validate([fixture[0],fixture[1],dict(row("fail"),缴费期满日期="")])["accepted"]
    call(add,"--records",json.dumps([{k:{"text":v} for k,v in r.items()} for r in accepted]))
    check("模拟：不合格不写入",len(data)==2 and vi.validate(accepted,list(data.values()))["acceptedCount"]==0)
    target=fixture[1]["记录 ID"]; corrected=dict(data[target],合同每期总保费="120")
    assert vi.validate([corrected],[r for k,r in data.items() if k!=target])["ok"]
    call(edit,"--records",json.dumps([{"record_id":target,"properties":{"合同每期总保费":{"text":"120"}}}]))
    check("模拟：原件依据纠错后仅目标字段变化",data[target]["合同每期总保费"]=="120")
    # No deletion before a simulated explicit confirmation.
    check("模拟：未确认保持所有记录",len(data)==2)
    reg=rr.change(rr.init(dbid),dbid,[fixture[0]],"add")
    call(delete,"--record-ids",json.dumps([fixture[0]["记录 ID"]]))
    check("模拟：确认后仅移除展示行，未改原件",len(data)==1 and target in data and original.read_bytes()==before)
    check("模拟：移除后下一次目录整理不复活",vi.validate([fixture[0]],list(data.values()),suppressed=reg,database_id=dbid)["acceptedCount"]==0)
    restored=rr.change(reg,dbid,[fixture[0]],"restore")
    restored_row=vi.validate([fixture[0]],list(data.values()),suppressed=restored,database_id=dbid)["accepted"]
    call(add,"--records",json.dumps([{k:{"text":v} for k,v in r.items()} for r in restored_row]))
    check("模拟：明确恢复且重读原件可重新登记",len(data)==2 and original.read_bytes()==before)
print("共 %d 项 PASS（脚本层与浏览器层模拟）"%len(passed))
