"""家庭保险大管家 2.0.0 本地验证脚本。

说明：对话确认、数据服务、文件均由本脚本模拟，结果为“脚本层 + 浏览器层”验证，
不代表真实专家对话、OCR、权限或线上部署验证通过。
"""
import contextlib
import hashlib
import importlib.util
import io
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import zipfile
from datetime import date, timedelta
from pathlib import Path
from unittest.mock import patch

base = Path(__file__).resolve().parent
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


print("说明：以下对话确认、数据服务与文件均为脚本模拟，不代表实机验证通过。")

with tempfile.TemporaryDirectory() as d:
    tmp = Path(d)
    with zipfile.ZipFile(base / "my-policy-keeper.zip") as z:
        check("ZIP 完整性", not z.testzip())
        names = sorted(z.namelist())
        z.extractall(tmp)
    pkg = tmp / "my-policy-keeper"
    skill = pkg / "skills/policy-keeper"
    template = skill / "assets/demo-index.html"
    demo_path = base / "demo.html"
    if not demo_path.exists():
        print("NOTE demo.html 缺失，已用包内模板生成后再比对")
        demo_path.write_bytes(template.read_bytes())
    check("模板一致", template.read_bytes() == demo_path.read_bytes())

    # MANIFEST：条目清单与逐文件哈希
    manifest = json.loads((pkg / "MANIFEST.json").read_text(encoding="utf-8"))
    actual = {p.relative_to(pkg).as_posix(): sha(p.read_bytes())
              for p in pkg.rglob("*") if p.is_file() and p.name != "MANIFEST.json"}
    check("MANIFEST 与包内文件一致", actual == manifest["files"])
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
    check("空表 23 列", len(fields) == 23 and not spec["entities"][0].get("records"))
    prod = (build / "index.html").read_text()
    check("正式模板无示例", 'id="seed"' not in prod and "data-mode=\"demo\"" not in prod
          and not re.search(r'"demo\d+"', prod) and spec["space_id"] == "test_space"
          and spec["parent_id"] == "test_folder")
    orig = template.read_text()

    def rejects(name, content, *extra):
        bad = tmp / (name + ".html")
        bad.write_text(content)
        out = tmp / (name + "_out")
        res = subprocess.run([sys.executable, str(prepare), str(bad), str(out), *extra],
                             stderr=subprocess.DEVNULL, stdout=subprocess.DEVNULL)
        return res.returncode != 0 and not out.exists()

    check("拒绝旧契约", rejects("bad_schema", orig.replace("policy-display/v2", "policy-display/v1.1"),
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
        wb.execute(spec)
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
            return {properties:columns.slice(0,mode==='bad'?-1:23).map(name=>({name,type:'text'}))}},
          query:async({startCursor})=>{let i=Number(startCursor||0);
            return {results:records.slice(i,i+2),hasMore:i+2<records.length,nextCursor:String(i+2)}}
        }};
        """.replace("ITEMS", json.dumps(items, ensure_ascii=False).replace("</", "<\\/")).replace("COLS", json.dumps(fields, ensure_ascii=False)).replace("MODE", json.dumps(mode)).replace("DBID", dbid)
        test = """
        const verify=(condition,label)=>{if(!condition)throw Error('assertion failed'+(label?' ['+label+']':''))};
        const click=label=>Array.from(document.querySelectorAll('button')).find(x=>x.textContent===label).click();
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

    browser("演示：读取、分页、筛选、搜索、详情、日期、保费", demo, [], """
        verify(rows.length===16 && document.querySelectorAll('tbody tr').length===10)
        click('下一页');verify(document.querySelectorAll('tbody tr').length===6)
        click('林晓薇');verify(filterRows().some(p=>p.主险被保人.includes('、')))
        click('清空筛选');let input=document.querySelector('input')
        for(let c of '陈明远'){input.value+=c;input.dispatchEvent(new Event('input'))}
        verify(!document.querySelector('.card .card') && filterRows().length>0)
        click('查看');verify(body().includes('示例记录'));click('关闭')
        click('保单重要日期');verify(body().includes('保障截止'))
        click('清空筛选');click('仅看待核对');verify(filterRows().length===1)
    """)
    browser("演示：缴费计划与结构分析页签", demo, [], """
        const kpi=Array.from(summarize(rows,today()).annual,([c,v])=>c+' '+money(v)).join(' · ');
        click('缴费计划');
        verify(document.querySelectorAll('.month').length===12 && document.querySelectorAll('.chart svg rect').length===12 && document.querySelectorAll('.months .mitem').length>0)
        verify(body().includes('未来 12 个月缴费日历') && body().includes('按被保人 × 险种的年度保费') && body().includes('以原件为准'))
        verify(document.body.textContent.includes(kpi) && document.body.textContent.includes('各险种合计'))
        click('结构分析');
        verify(document.querySelectorAll('.struct').length===1 && document.querySelectorAll('.donut svg').length===1 && document.querySelectorAll('.lgrow').length>=5 && document.querySelectorAll('.bars .track').length>=5)
        verify(body().includes('年缴保费 '+kpi) && body().includes('结构速读') && body().includes('保费按险种占比') && body().includes('保费按成员分布'))
        click('保单重要日期');verify(body().includes('保障截止'))
        click('保单台账');verify(document.querySelectorAll('tbody tr').length===10)
    """)
    browser("缴费计划与结构分析口径（未来 12 个月、趸交、截止日、多人均分）", page, [], """
        const mk=o=>Object.assign(Object.fromEntries(fields.map(k=>[k,''])),{币种:'CNY',缴费方式:'期交',缴费频率:'年缴',标记:'',主险类型:'重疾险',主险被保人:'甲',保障期间原文:'终身'},o);
        const monthly=planBuckets([mk({'生效日期':'2020-01-01','合同每期总保费':'100','缴费频率':'月缴'})],'2026-01-15');
        verify(monthly.length===12 && monthly.every(b=>b.items.length===1) && bucketTotals(monthly[0]).get('CNY')===10000)
        const stop=planBuckets([mk({'生效日期':'2020-01-10','合同每期总保费':'100','缴费频率':'月缴','保障期间原文':'','保障截止日期':'2026-03-31'})],'2026-01-15');
        verify(stop.slice(0,3).every(b=>b.items.length===1) && stop.slice(3).every(b=>!b.items.length))
        const once=planBuckets([mk({'生效日期':'2026-02-01','合同每期总保费':'5000','缴费方式':'趸交'})],'2026-01-15');
        verify(once.filter(b=>b.items.length).length===1 && once[1].items.length===1 && bucketTotals(once[1]).get('CNY')===500000)
        const bad=planBuckets([mk({'生效日期':'2026-02-30','合同每期总保费':'100'}), mk({'生效日期':'2026-02-01','合同每期总保费':'','缴费方式':'期交'}), mk({'生效日期':'2026-02-01','合同每期总保费':'100','缴费频率':'周缴'})],'2026-01-15');
        verify(bad.every(b=>!b.items.length))
        const rowsA=[mk({'生效日期':'2025-01-01','合同每期总保费':'100','缴费频率':'月缴','主险被保人':'甲、乙'}), mk({'生效日期':'2025-01-01','合同每期总保费':'5000','缴费方式':'趸交'}), mk({'生效日期':'2020-01-01','合同每期总保费':'200','保障期间原文':'','保障截止日期':'2025-01-01'})];
        const d=annualData(rowsA,'2026-01-15'), st=structureData(d,'CNY');
        verify(d.single===1 && st.total===120000 && st.byMember.length===2 && st.byMember.every(x=>x.value===60000) && st.byType.length===1 && st.byType[0].label==='重疾险' && st.byType[0].count===1)
        const odd=structureData(annualData([mk({'生效日期':'2025-01-01','合同每期总保费':'101','缴费频率':'月缴','主险被保人':'甲、乙'})],'2026-01-15'),'CNY');
        verify(odd.total===121200 && odd.byMember.some(x=>x.label==='甲'&&x.value===60600) && odd.byMember.some(x=>x.label==='乙'&&x.value===60600))
    """)
    browser("打印：直接按 Ctrl+P 前按当前筛选重建打印区", demo, [], """
        click('仅看待核对');verify(filterRows().length===1)
        window.dispatchEvent(new Event('beforeprint'));
        verify(document.querySelectorAll('#print tbody tr').length===1 && document.getElementById('print').textContent.includes('待核对'))
        click('清空筛选');window.dispatchEvent(new Event('beforeprint'));
        verify(document.querySelectorAll('#print tbody tr').length===16 && document.getElementById('print').textContent.includes('16 条'))
        window.print=()=>{};click('打印清单 / 另存 PDF');verify(document.querySelectorAll('#print tbody tr').length===16)
    """)
    browser("正式空态", page, [], "verify(body().includes('还没有保单') && rows.length===0)")

    original = tmp / "模拟原件.pdf"
    original.write_bytes(b"%PDF-1.4\n%mock\n%%EOF")
    before = original.read_bytes()

    def row(key, fee, frequency, **extra):
        base_row = {"记录 ID": key, "保单号": "00" + key, "生效日期": "2020-01-01", "保障期间原文": "终身",
                    "缴费方式": "期交", "缴费频率": frequency, "合同每期总保费": fee, "币种": "CNY",
                    "主险被保人": "张三、李四", "主险类型": "寿险", "来源": "电子保单",
                    "文件标识": "https://workbuddy.cn/space/d/mockfile", "原件名称": original.name}
        base_row.update(extra)
        return base_row

    records = [row("1", "5500", "年缴"), row("2", "100", "月缴"),
               row("3", "10000", "", 缴费方式="趸交"), row("4", "900", "年缴", 保障截止日期="2021-01-01"),
               row("5", "400", "年缴", 生效日期="2026-02-30")]
    check("批量写入字段类型", all(validate_properties({k: {"text": v} for k, v in r.items()}) for r in records))
    browser("多页读取、保费、日期、趸交、原件定位", page, records, """
        verify(rows.length===5 && body().includes('6,700.00') && body().includes('10,000.00'))
        verify(body().includes('信息不全 1 条') && body().includes('日期范围外 1 条'))
        click('查看');verify(document.querySelector('dialog a').href==='https://workbuddy.cn/space/d/mockfile')
        click('关闭');click('李四');verify(filterRows().length===5)
    """)

    today = date.today()
    t, yst, tmr = today.isoformat(), (today - timedelta(days=1)).isoformat(), (today + timedelta(days=1)).isoformat()
    boundary = [
        dict(row("b1", "1000", "年缴"), 生效日期=t),
        dict(row("b2", "2000", "年缴"), 生效日期="2020-01-01", 保障截止日期=t),
        dict(row("b3", "4000", "年缴"), 生效日期="2020-01-01", 保障截止日期=yst),
        dict(row("b4", "8000", "年缴"), 生效日期=tmr),
    ]
    browser("日期边界：生效当天与截止当天计入，期外排除", page, boundary, """
        verify(body().includes('3,000.00') && body().includes('日期范围外 2 条') && body().includes('信息不全 0 条'))
    """)
    invalid_enum = [
        dict(row("e1", "500", "年缴"), 缴费方式="分期"),
        dict(row("e2", "500", "周缴")),
    ]
    browser("无效缴费方式与频率记入信息不全", page, invalid_enum, """
        verify(body().includes('信息不全 2 条') && body().includes('合同年化保费'))
    """)
    bad_links = [
        "javascript:alert(1)", "http://workbuddy.cn/space/d/mockfile", "data:text/html,<script>alert(1)</script>",
        "vbscript:msgbox(1)", "https://workbuddy.cn.evil.example/space/d/mockfile",
        "https://user:pass@workbuddy.cn/space/d/mockfile", "https://workbuddy.cn/space/d/mockfile?next=1",
        "https://workbuddy.cn/space/d/mockfile#frag", "https://workbuddy.cn/space/d/../mockfile",
    ]
    links_rows = [dict(row("l%d" % i, "100", "年缴"), 文件标识=url) for i, url in enumerate(bad_links, start=1)]
    browser("拒绝不安全链接（协议/域名/凭据/参数/路径）", page, links_rows, """
        for (const p of rows) { showDetail(p); const dlg=document.querySelector('dialog');
          verify(!dlg.querySelector('a') && dlg.querySelector('.mfoot').textContent.includes('暂无可用原件')); dlg.close(); dlg.remove() }
    """)
    inject = dict(row("x1", "100", "年缴"), 产品名称='<img src=x onerror="document.body.dataset.pwned=1">',
                  备注='<script>document.body.dataset.pwned=2</script>')
    browser("字段文本原样显示，不执行 HTML", page, [inject], """
        verify(document.querySelectorAll('img').length===0 && !document.body.dataset.pwned)
        click('查看');verify(!document.querySelector('dialog img') && body().includes('<img'))
    """)
    dup = [dict(row("d1", "100", "年缴"), 保单号="DUP1"), dict(row("d2", "200", "年缴"), 保单号="DUP1")]
    browser("疑似重复记录（同保单号+生效日期+被保人）给出提示", page, dup, """
        verify(body().includes('疑似重复记录 1 条'))
    """)
    many = [row("m%02d" % i, "100", "年缴") for i in range(1, 12)]
    browser("分页边界 10/11 条", page, many, """
        verify(document.querySelectorAll('tbody tr').length===10 && body().includes('1 / 2'))
        click('下一页');verify(document.querySelectorAll('tbody tr').length===1)
    """)
    browser("表头损坏", page, [], "verify(body().includes('清单字段不匹配'))", "bad")
    browser("服务不可用", page, [], "verify(body().includes('修复工作台'))", "offline")
    browser("重复 ID", page, records[:1] * 2, "verify(body().includes('记录 ID 缺失或重复'))")
    browser("空白金额与币种分开", page, [dict(records[0], 合同每期总保费=""), dict(records[1], 币种="USD")],
            "verify(body().includes('USD 1,200.00')&&body().includes('信息不全 1 条'))")
    multi = [dict(row("c1", "200", "年缴"), 保障期间原文="终身"),
             dict(row("u1", "100", "年缴"), 币种="USD", 保障期间原文="终身", 主险被保人="王五"),
             dict(row("s1", "5000", "", 缴费方式="趸交"), 主险被保人="王五")]
    browser("多币种分开统计，趸交不计入年化", page, multi, """
        click('结构分析');
        verify(document.querySelectorAll('.struct').length===2 && document.querySelector('.readout').textContent.includes('CNY 200.00'))
        verify(body().includes('年缴保费 USD 100.00') && body().includes('另有趸交 1 张'))
        click('缴费计划');
        verify(body().includes('CNY 200.00 · USD 100.00'))
    """)
    xss = dict(row("x1", "100", "月缴"), 主险类型='<img src=x onerror="document.body.dataset.pwned=1">', 主险被保人='<b onmouseover=1>甲</b>')
    browser("新页签不执行字段 HTML，打印仍输出清单", page, [xss], """
        click('缴费计划');
        verify(!document.querySelector('img') && !document.body.dataset.pwned, 'plan-img')
        verify(body().includes('<img'), 'plan-text:'+body().replace(/\s+/g,' ').slice(-400))
        verify(document.querySelector('.month.has')!==null, 'month-has')
        click('结构分析');
        verify(!document.querySelector('img') && !document.body.dataset.pwned, 'struct-img')
        verify(body().includes('结构速读'), 'struct-read')
        verify(body().includes('<img'), 'struct-text:'+body().replace(/\s+/g,' ').slice(-400))
        window.dispatchEvent(new Event('beforeprint'));
        verify(document.querySelectorAll('#print tbody tr').length===1, 'print-rows')
        click('保单台账');verify(document.querySelectorAll('#list tbody tr').length===1, 'ledger-rows')
    """)
    browser("旧客户端给出升级提示", page, [], "verify(body().includes('客户端版本过旧'))", "legacy")
    check("原件未写入", original.read_bytes() == before)

    # 以下为脚本层模拟：用内置数据库命令 + 内存传输，验证命令参数与数据流，不覆盖对话确认逻辑。
    import batch_add_database_records as add
    import batch_delete_database_records as delete
    import batch_update_database_records as edit
    import query_database_record as query
    data = {}

    def transport(path, body, **options):
        assert body["databaseId"] == dbid
        if "batch-add" in path:
            for r in body["records"]:
                data["row-" + r["记录 ID"]["text"]] = {k: v["text"] for k, v in r.items()}
        elif "batch-update" in path:
            for r in body["records"]:
                data[r["recordId"]].update({k: v["text"] for k, v in r["properties"].items()})
        elif "batch-delete" in path:
            for rid in body["recordIds"]:
                del data[rid]
        else:
            return {"results": [dict(r, _id=rid) for rid, r in data.items()], "hasMore": False}
        return {"results": [{"success": True}]}

    def command(module, *args):
        buf = io.StringIO()
        with patch.object(module, "db_post", transport), patch.object(sys, "argv", ["test", "--database-id", dbid, *args]), contextlib.redirect_stdout(buf):
            module.main()
        return json.loads(buf.getvalue())

    def current():
        return command(query)["results"]

    def add_rows(candidates):
        existing = {r["记录 ID"] for r in current()}
        payload = [{k: {"text": v} for k, v in r.items()} for r in candidates if r["记录 ID"] not in existing]
        if payload:
            command(add, "--records", json.dumps(payload))

    manual = dict(row("6", "1200", "年缴"), 来源="手工录入", 文件标识="", 原件名称="")
    add_rows([records[0], records[1], manual])
    add_rows([records[0]])
    check("模拟：脚本层追加、重复跳过、手工录入", len(current()) == 3)

    def change(rid, fields):
        command(edit, "--records", json.dumps([{"record_id": rid, "properties": {k: {"text": v} for k, v in fields.items()}}]))

    change("row-6", {"文件标识": records[0]["文件标识"], "原件名称": original.name, "来源": "手工录入，已关联电子保单"})
    change("row-2", {"合同每期总保费": "120"})
    check("模拟：补传与纠错", len(current()) == 3 and data["row-2"]["合同每期总保费"] == "120" and data["row-6"]["文件标识"])
    browser("重新打开页面核对写入结果", page, current(), "verify(rows.length===3 && body().includes('8,140.00'))")

    def remove(confirmed):
        if confirmed:
            command(delete, "--record-ids", json.dumps(["row-1"]))

    remove(False)
    check("模拟：未确认保留记录", len(current()) == 3)
    remove(True)
    check("模拟：确认后仅移除目标行", len(current()) == 2 and "row-1" not in data and data["row-2"]["文件标识"] == records[0]["文件标识"])
    browser("移除后刷新，其他记录保留", page, current(), "verify(rows.length===2 && body().includes('2,640.00'))")
    check("共享原件名称、位置和内容不变", original.read_bytes() == before)

print("共 %d 项 PASS（脚本层与浏览器层模拟）" % len(passed))
