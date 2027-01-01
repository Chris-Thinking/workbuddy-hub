"""Local, deterministic removal metadata. No remote file actions."""
import argparse
import hashlib
import json
import re
from pathlib import Path

SCHEMA = "policy-removal/v1"
IDENTITY = ("保险公司", "保单号", "生效日期")
# 与 prepare.py 的 DATABASE_ID_RE 及 valid_database_id 保持一致（8–64 位，字母或数字开头）。
DATABASE_ID_RE = r"[A-Za-z0-9][A-Za-z0-9_-]{7,63}"


def valid_database_id(value):
    return isinstance(value, str) and bool(re.fullmatch(DATABASE_ID_RE, value))

def contract_hash(row):
    if not isinstance(row, dict) or any(not isinstance(row.get(k),str) or not row[k].strip() for k in IDENTITY):
        raise ValueError("合同身份不完整")
    data = json.dumps([row[k].strip() for k in IDENTITY],ensure_ascii=False,separators=(",",":")).encode("utf-8")
    return hashlib.sha256(data).hexdigest()

def init(database_id):
    if not valid_database_id(database_id):
        raise ValueError("实际表 ID 无效")
    return {"schema":SCHEMA,"database_id":database_id,"suppressed":[]}

def validate(doc,database_id):
    base=init(database_id)
    if not isinstance(doc,dict) or set(doc)!=set(base) or doc["schema"]!=SCHEMA or doc["database_id"]!=database_id:
        raise ValueError("移除记录结构或绑定不匹配")
    values=doc["suppressed"]
    if not isinstance(values,list) or any(not isinstance(v,str) or not re.fullmatch(r"[0-9a-f]{64}",v) for v in values) or len(values)!=len(set(values)):
        raise ValueError("移除记录损坏")
    return set(values)

def change(doc,database_id,rows,action):
    values=validate(doc,database_id)
    if action not in ("add","restore") or not isinstance(rows,list) or not rows:
        raise ValueError("需要明确的非空目标数组")
    targets={contract_hash(row) for row in rows}
    if action=="restore" and not targets<=values:
        raise ValueError("指定合同没有移除记录")
    return {**init(database_id),"suppressed": sorted(values|targets if action=="add" else values-targets)}

def main():
    ap=argparse.ArgumentParser()
    ap.add_argument("action",choices=["init","add","restore"])
    ap.add_argument("registry",nargs="?",type=Path)
    ap.add_argument("rows",nargs="?",type=Path)
    ap.add_argument("--database-id",required=True)
    ap.add_argument("--user-confirmed",action="store_true",help="仅在客户看到具体目标行并明确确认后提供；沙箱/测试不代表确认")
    args=ap.parse_args()
    try:
        if args.action=="init":
            if args.registry or args.rows: raise ValueError("初始化不接受旧文件")
            out=init(args.database_id)
        else:
            if not args.user_confirmed: raise ValueError("尚未确认具体目标行；不生成移除或恢复后的记录")
            if not args.registry or not args.rows: raise ValueError("缺少实际目录读取的记录或目标")
            out=change(json.loads(args.registry.read_text()),args.database_id,json.loads(args.rows.read_text()),args.action)
        print(json.dumps(out,ensure_ascii=False,indent=2))
    except Exception as e:
        ap.exit(1,"移除记录检查失败："+str(e)+"\n")

if __name__=="__main__":
    main()
