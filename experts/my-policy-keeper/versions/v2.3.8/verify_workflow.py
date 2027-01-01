"""Flow-level synthetic fixtures and actual read-only recycle guard.
No production files, real WorkBuddy account, or live agent execution.
"""
import json,sys,uuid,hashlib,zipfile,subprocess,tempfile
from pathlib import Path
base=Path(__file__).resolve().parent
pkg=base/"source/my-policy-keeper"
skill=pkg/"skills/policy-keeper"; ref=skill/"references"
sys.path.insert(0,str(skill/"scripts"))
import validate_import as vi, removal_registry as rr, recycle_plan as rp
count=0
def test(title,condition):
 global count
 assert condition,title
 count+=1;print("PASS",title)
def row(n, node="fixture_a",**extra):
 x=dict.fromkeys(vi.FIELDS,"")
 x.update({"记录 ID":str(uuid.uuid5(uuid.NAMESPACE_DNS,n)),"保险公司":"合成公司","保单号":n,"产品名称":"合成保单","主险类型":"寿险","投保人":"测试甲","主险被保人":"测试甲","生效日期":"2025-01-01","保障期间原文":"30年","保障截止日期":"2054-12-31","缴费方式":"期交","缴费频率":"年缴","首次缴费日期":"2025-01-01","缴费期间原文":"20年","缴费期满日期":"2045-01-01","合同每期总保费":"100","币种":"CNY","金额名称":"基本保额","金额数值":"10000","文件标识":"https://workbuddy.cn/space/d/"+node,"原件名称":node+".pdf","来源":"电子保单","页码或位置":n})
 x.update(extra);return x
a=row("P20230101001")
b=row("P20220401008","fixture_b")
assert not vi.check_record(a) and not vi.check_record(b),(vi.check_record(a),vi.check_record(b))
def evidence(*contracts,**over):
 f=dict(node_id=rp.node(contracts[0]),verified_private_same_space=True,full_pdf_review=True,other_references_clear=True,confirmed_file_move=True,destination_conflict_free=True,contracts=list(contracts))
 f.update(over);return f
def status(target,live,files):
 return rp.plan(target,live,files)["files"][0]["status"]
test("确认独占原件且行已移除可规划移动",status([a],[],[evidence(a)])=="ELIGIBLE")
same_pdf=row("OTHER")
test("同节点另有活跃合同则保留",status([a],[same_pdf],[evidence(a,same_pdf)])=="KEEP")
alias=dict(same_pdf,**{"文件标识":"https://workbuddy.com/space/d/fixture_a/"})
test("跨域名别名仍按实际节点判断",status([a],[alias],[evidence(a,same_pdf)])=="KEEP")
test("PDF中未入库的其他合同也不移动",status([a],[],[evidence(a,same_pdf)])=="KEEP")
test("全部明确移除的多合同PDF只产生一项计划",len(rp.plan([a,same_pdf],[],[evidence(a,same_pdf)])["files"])==1 and status([a,same_pdf],[],[evidence(a,same_pdf)])=="ELIGIBLE")
for field in ["verified_private_same_space","full_pdf_review","other_references_clear","confirmed_file_move","destination_conflict_free"]:
 test("未核实 "+field+" 保留",status([a],[],[evidence(a,**{field:False})])=="KEEP")
test("缺文件证据保留",status([a],[],[])=="KEEP")
try:rp.plan([a],[a],[evidence(a)]);bad=False
except ValueError:bad=True
test("部分移除/未知时目标仍在表：拒绝移动",bad)
try:rp.plan([a],[],[evidence(a),evidence(b)]);bad=False
except ValueError:bad=True
test("未确认文件不进入规划",bad)
# Existing approved contract rules; reference JSON is never passed as the official registry.
db="test_db_01"; registry=rr.empty_registry(db) if hasattr(rr,"empty_registry") else None
if registry is None:
 registry=json.loads(subprocess.check_output([sys.executable,"-B",str(skill/"scripts/removal_registry.py"),"init","--database-id",db]))
dup=dict(a,**{"记录 ID":str(uuid.uuid4())})
bad3=dict(row("bad3","bad3"),**{"原件名称":"bad3.txt"})
bad4=dict(row("bad4","bad4"),**{"保障截止日期":""})
bad5=dict(row("bad5","bad5"),**{"文件标识":"local.pdf"})
batch=[a,dup,b,bad3,bad4,bad5]
result=vi.validate(batch,[],suppressed=registry,database_id=db)
test("六行合成混合批次真实校验2合格/4拒绝，重复保留首条",[v["保单号"] for v in result["accepted"]]==[a["保单号"],b["保单号"]] and result["rejectedCount"]==4)
try:vi.validate(batch,[],suppressed={"wrong":"reference"},database_id=db);bad=True
except ValueError:bad=False
test("正式历史损坏不当作空登记",not bad)
# Route and evidence consistency across actual shipped handbook, not a live agent.
agent=(pkg/"agents/my-policy-keeper.md").read_text()
routing=(skill/"SKILL.md").read_text()
records=(ref/"records.md").read_text()
on=(ref/"onboarding.md").read_text()
cap=(ref/"capabilities.md").read_text()
recycle=(ref/"recycle.md").read_text()
link=(ref/"workbench-link.md").read_text()
reply=(ref/"reply-templates.md").read_text()
test("明确导入与只读核对独立路由",all(x in routing for x in ["明确收录、整理新保单、更新保单数据","用户明确只要求核对字段"]))
test("本地PDF明确授权原样私有副本，不要求重复初始化",all(x in records for x in ["明确收录就是原样保存指定 PDF 副本的同意","不要求用户重说","不猜测必填字段"]))
test("明确收录初始化真实绑定成功后同轮继续",all("同轮" in t for t in [agent,on,link]) and "核验" in on)
test("不存在真实平台能力时不假报正式入库","决不写正式清单" in cap)
test("数据更新与前端升级分离","更新工作台」仅是页面版本更新" in records)
test("原件缺失不自动删除","缺失或移入回收站并不等于确认移除" in records)
test("完整回收站子树排除、无清空、本人永久删除",all(x in recycle for x in ["整个子树","永久删除由客户本人","不自动重新收录、清空"]))
test("回收站采用已核验原生移动而非复制删除","space.workspace.move-node" in recycle and "重新上传后删除源文件" in recycle)
test("证据与回执分离","不可把文档或模块说明冒充真实运行回执" in reply)
test("固定保障期间计算仅依据原件明确规则","不仅凭“30年”" in (ref/"ledger-schema.md").read_text())
test("PDF-only、无手工录入与模板字段不变","不提供手工录入" in records and (ref/"ledger-contract.json").read_bytes()==(base.parent/"my-policy-keeper-v2.3.4/source/my-policy-keeper/skills/policy-keeper/references/ledger-contract.json").read_bytes())
with tempfile.TemporaryDirectory() as d:
 t=Path(d); fixtures=[([a],"confirmed"),([],"current"),([evidence(a)],"files")]
 for val,n in fixtures:(t/(n+".json")).write_text(json.dumps(val,ensure_ascii=False))
 before={f.name:hashlib.sha256(f.read_bytes()).hexdigest() for f in t.iterdir()}
 q=subprocess.run([sys.executable,"-B",str(skill/"scripts/recycle_plan.py"),"--confirmed",str(t/"confirmed.json"),"--current",str(t/"current.json"),"--files",str(t/"files.json")],capture_output=True,text=True)
 test("真实 CLI 只读规划，不写输入文件",q.returncode==0 and json.loads(q.stdout)["files"][0]["status"]=="ELIGIBLE" and before=={f.name:hashlib.sha256(f.read_bytes()).hexdigest() for f in t.iterdir()})
test("直接新增移除完成后提示发送明确更新命令，非仅刷新",all("更新保单数据" in x for x in [agent,routing,records,reply,link]) and "非仅刷新" in agent.replace("不得仅让客户刷新页面","非仅刷新") and "不以刷新替代" in reply)
test("原件缺失在对话引导自查、确认及复核，未确认不改行",all(x in records for x in ["客户自行搜索","原件疑似"]) if "原件疑似" in records else all(x in records for x in ["客户自行搜索","等待客户对具体文件与目标行确认","未查清","保留该行","不能断言文件已删除"]) and "请你先在「家庭保单」" in reply)
test("本轮已经是更新指令时反馈刷新而不要求重复更新","不再要求重复发送该指令" in agent and "不循环要求重复发送指令" in routing and "不要求重复发送" in reply)
test("疑似缺失确认模板真实入口首行、无法核实不编造",reply.split("**原件疑似缺失（先自查，再确认）**",1)[1].lstrip().startswith("[打开家庭保单管理工作台](<真实页面URL>)") and "中间回复" in link and "本轮无法核实" in link)
test("明确收录同轮初始化及导入使用导入结果模板，不用旧引导","收尾按「导入结果」模板" in on and "不得使用纯初始化模板" in on and "仅用于纯初始化" in reply and "直接新增/整理须提示「更新保单数据」" in on)
test("更新核对一致不算重复失败","核对一致，清单未新增" in reply and "不描述为重复未导入或失败" in reply)
plugin=json.loads((pkg/".codebuddy-plugin/plugin.json").read_text())
test("快捷命令三项保留初始提示并提供更新保单数据",len(plugin["quickPrompts"])==3 and plugin["quickPrompts"][0]==plugin["defaultInitPrompt"] and any(x["zh"]=="更新保单数据" for x in plugin["quickPrompts"]))
print("共",count,"项新流程与只读防误移检查通过（合成状态和文档契约；非真实账号/市场评审）。")
