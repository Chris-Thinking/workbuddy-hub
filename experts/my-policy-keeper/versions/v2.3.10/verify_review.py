"""Synthetic review regressions; no WorkBuddy account writes, no external requests."""
import csv
import hashlib
import io
import json
import subprocess
import sys
import tempfile
from pathlib import Path

base=Path(__file__).resolve().parent
pkg=base/"source/my-policy-keeper"
skill=pkg/"skills/policy-keeper"
scripts=skill/"scripts"
refs=skill/"references"
sys.path.insert(0,str(scripts))
import prepare, validate_import as vi, contract_review as cr, removal_registry as rr
count=0
def check(name, expr):
    global count
    assert expr,name
    count+=1
    print("PASS",name)
def call(script,*args):
    return subprocess.run([sys.executable,"-B",str(scripts/script),*map(str,args)],capture_output=True,text=True)
def read(p): return p.read_text(encoding="utf-8")
def digest(p): return hashlib.sha256(p.read_bytes()).hexdigest()

schema=json.loads(read(refs/"ledger-contract.json"))
check("机器可读字段契约 26 列、Python 双入口一致",schema["fields"]==prepare.FIELDS==vi.FIELDS and schema["required"]==vi.REQUIRED and len(vi.FIELDS)==26)
line=read(refs/"ledger-schema.md").split("表头顺序：",1)[1].strip().splitlines()[0]
check("字段文档严格一致",line.split("、")==vi.FIELDS)
check("纯界面报告字段不会变为契约字段","主险金额" not in vi.FIELDS and "金额名称" in vi.FIELDS and "金额数值" in vi.FIELDS)
check("仅预加载自有技能，原生能力运行时发现","skills: [policy-keeper]" in read(pkg/"agents/my-policy-keeper.md") and "capabilities.md" in read(skill/"SKILL.md") and all(x in read(refs/"capabilities.md") for x in ("library","workbuddy-html","官方技能发现/加载机制","不复制平台代码")))
check("缺页时按官方能力分阶段交付、不伪造", all(x in read(refs/"capabilities.md") for x in ("KS_DB_CREATE_OK","--dry-run","不使用 overwrite","不拼接链接","非工作台","E_ENDPOINT_UNTRUSTED")))
check("相同契约精确匹配",cr.compare_columns(vi.FIELDS)["exact_match"])
result=cr.compare_columns([x for x in vi.FIELDS if x not in ("记录 ID","主险类型","保障期间原文")]+["主险金额"])
check("真实缺项与显示别名分离",result["missing_columns"]==["记录 ID","主险类型","保障期间原文"] and result["extra_columns"]==["主险金额"] and not result["formal_import_authorized"])
check("顺序变化不被当成兼容",cr.compare_columns(vi.FIELDS[::-1])["same_columns_different_order"] and not cr.compare_columns(vi.FIELDS[::-1])["exact_match"])
try:cr.compare_columns(["记录 ID","记录 ID"]);dup=False
except ValueError:dup=True
check("重复字段明确拒绝",dup)
r=call("contract_review.py","--empty-csv")
check("空CSV仅一个表头",r.returncode==0 and list(csv.reader(io.StringIO(r.stdout)))==[vi.FIELDS])
r=call("contract_review.py","--fields")
check("26个字段全部为文本",r.returncode==0 and json.loads(r.stdout)==[{"name":x,"config":{"text":""}} for x in vi.FIELDS])
library=Path("/Applications/WorkBuddy.app/Contents/Resources/app.asar.unpacked/resources/plugins/workbuddy-builtin/skills/library/database/db_create.py")
r=subprocess.run([sys.executable,"-B",str(library),"--title","保单清单","--fields",r.stdout,"--space-id","test_space","--parent-id","test_folder","--dry-run"],capture_output=True,text=True)
if r.returncode:print(r.stderr,r.stdout)
check("官方 library 26列空表创建 dry-run",r.returncode==0 and "KS_DB_CREATE_DRYRUN" in r.stdout)
row={k:"" for k in vi.FIELDS}
row.update({"保险公司":"测试公司","保单号":"0001","生效日期":"2026-01-01","原件名称":"测试.pdf","文件标识":"local.pdf","产品名称":"测试保单"})
review=cr.review_records([row])
check("离线诊断不产生 accepted、未核验文件来源不准入",review["status"]=="READ_ONLY_REVIEW" and not review["formal_import_authorized"] and "accepted" not in review and any("本人资料库文件链接" in x for x in review["rows"][0]["diagnostics"]))
check("系统字段和合同缺项分离","记录 ID" in review["rows"][0]["missing_system_or_provenance_fields"] and "记录 ID" not in review["rows"][0]["missing_required_contract_fields"])
with tempfile.TemporaryDirectory() as t:
    t=Path(t); fixture=t/"rows.json"; fixture.write_text(json.dumps([row],ensure_ascii=False)); reg=t/"registry.json"; reg.write_text(json.dumps(rr.init("test_db_01")))
    before=(digest(fixture),digest(reg))
    columns=t/"columns.json"; columns.write_text(json.dumps(vi.FIELDS,ensure_ascii=False),encoding="utf-8"); before_columns=digest(columns)
    review_columns=call("contract_review.py","--columns",columns)
    review_rows=call("contract_review.py","--records",fixture)
    check("文件路径CLI列及记录检查通过、原始JSON不变",review_columns.returncode==0 and json.loads(review_columns.stdout)["exact_match"] and review_rows.returncode==0 and json.loads(review_rows.stdout)["status"]=="READ_ONLY_REVIEW" and before_columns==digest(columns) and before==(digest(fixture),digest(reg)))
    inline=call("contract_review.py","--columns",json.dumps(vi.FIELDS,ensure_ascii=False))
    help_result=call("contract_review.py","--help")
    check("文件路径契约明确、内联JSON不接受",inline.returncode!=0 and "JSON 文件路径" in help_result.stdout and "不接受内联" in help_result.stdout)
    check("原件名称仅来源信息、无准入变更","原件名称来自实际 PDF 文件名" in json.loads(review_rows.stdout)["note"] and "原件名称" in cr.review_records([{}])["rows"][0]["missing_system_or_provenance_fields"])
    r=call("validate_import.py",fixture)
    check("正式导入CLI缺现有表、绑定及移除记录拒绝",r.returncode!=0 and not r.stdout)
    r=call("removal_registry.py","add",reg,fixture,"--database-id","test_db_01")
    check("未确认移除不生成任何改后登记",r.returncode!=0 and not r.stdout and "尚未确认" in r.stderr and before==(digest(fixture),digest(reg)))
    r=call("removal_registry.py","restore",reg,fixture,"--database-id","test_db_01")
    check("未确认恢复同样阻止",r.returncode!=0 and not r.stdout)
    r=call("removal_registry.py","add",reg,fixture,"--database-id","test_db_01","--user-confirmed")
    check("明确确认后仅生成目标合同摘要，不改输入",r.returncode==0 and rr.validate(json.loads(r.stdout),"test_db_01")=={rr.contract_hash(row)} and before==(digest(fixture),digest(reg)))
    template=skill/"assets/demo-index.html"
    target=t/"resume"
    r=call("prepare.py",template,target,"--space-id","test_space","--parent-id","test_folder","--database-id","test_db_01","--resume-existing-table","--expected-sha256",digest(template))
    if r.returncode:print(r.stderr)
    spec=json.loads(read(target/"spec.json"))
    check("续建仅绑定已存在空表，未声明 entities",r.returncode==0 and spec["existing_databases"]==["test_db_01"] and "entities" not in spec and "test_db_01" in read(target/"index.html") and "db:policies" not in read(target/"index.html"))
    r=call("prepare.py",template,t/"invalid","--space-id","test_space","--parent-id","test_folder","--resume-existing-table")
    check("缺实际表ID续建失败不产生半成品",r.returncode!=0 and not (t/"invalid").exists())
    r=call("prepare.py",template,t/"update","--space-id","test_space","--parent-id","test_folder","--database-id","test_db_01")
    check("原有更新模式仍输出 update.json 而非创建 spec",r.returncode==0 and (t/"update/update.json").exists() and not (t/"update/spec.json").exists())
    # Official preflight, local dry-run only; no account or server calls.
    wb=Path("/Applications/WorkBuddy.app/Contents/Resources/app.asar.unpacked/resources/plugins/workbuddy-builtin/skills/workbuddy-html/scripts/workbench_create.py")
    r=subprocess.run([sys.executable,"-B",str(wb),"--spec",str(target/"spec.json"),"--dry-run"],capture_output=True,text=True)
    if r.returncode:print(r.stderr,r.stdout)
    check("官方既有表绑定 spec dry-run 通过",r.returncode==0 and "KS_WORKBENCH_DRYRUN_OK" in r.stdout)
replies=read(refs/"reply-templates.md")
for title in ("新工作台已创建，待用户打开确认（必须给出入口）","初始化完成（用户确认可用后，必须再次给出入口）","打开已有工作台／找回入口（不重建）","导入结果","原件疑似缺失（先自查，再确认）"):
    snippet=replies.split("**"+title+"**",1)[1].strip()
    check("真实入口首行："+title,snippet.startswith("[打开家庭保单管理工作台](<真实页面URL>)"))
check("上传引用文件不伪造正式移除登记",all(x in read(refs/"removals.md") for x in ("原样新增","只作为参考","不改写、伪造、清空、重绑","禁止开启正式写入")))
check("明确无删除确认时禁止快照/登记",all(x in read(refs/"records.md") for x in ("未确认","改后行快照 CSV","不生成登记 JSON")))
check("健康咨询不复述个人病情或数值",all(x in replies for x in ("健康告知（用户主动咨询）","具体检验值","病灶尺寸","持牌顾问")))
check("最终批准的视觉候选仅递增模板版本；历史头像与ZIP基线不变",hashlib.sha256((base/"demo.html").read_bytes().replace(b"2027-01-01.2",b"2026-12-30.5")).hexdigest()=="522d043923b53f3babdd73700da6452ffeb56802f31147df7cbac5752e426801" and digest(pkg/"avatars/expert.png")==digest(base.parent/"my-policy-keeper-v2.3.2/source/my-policy-keeper/avatars/expert.png") and digest(base.parent/"my-policy-keeper-v2.3.2/my-policy-keeper.zip")=="7c465223e01e4b02907805354a799686d4e73a80f18c2d013df35629e1ab6dad")
print("共",count,"项新增检查 PASS；只读/合成/官方dry-run，不代表市场复审通过。")
