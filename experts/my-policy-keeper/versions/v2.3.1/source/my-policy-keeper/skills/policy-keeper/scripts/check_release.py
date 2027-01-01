"""Verify metadata and optional HTML for a compatible, read-only workbench release.
No network or deployment. The caller retrieves the manifest from the one fixed origin.
"""
import argparse
import json
import re
from datetime import date
from pathlib import Path
import prepare

RELEASE_SCHEMA="policy-workbench-release/v1"
ORIGIN="https://workbuddy-hub.pages.dev"
RELEASE_URL=ORIGIN+"/experts/my-policy-keeper-workbench-release.json"
URL_RE=re.compile(r"https://workbuddy-hub\.pages\.dev/experts/my-policy-keeper-v[0-9]+\.[0-9]+\.[0-9]+/demo\.html")
MAX_BYTES=2*1024*1024
KEYS={"format","template_version","schema","fields","minimum_expert_version","template_url","template_sha256","changes"}

def expert_version(v):
    if not isinstance(v,str) or not re.fullmatch(r"[0-9]+\.[0-9]+\.[0-9]+",v):
        raise ValueError("专家版本无效")
    return tuple(map(int,v.split(".")))

def template_version(v):
    y,m,d,n=prepare.parse_version(v)
    date(y,m,d)
    if n<1: raise ValueError("页面版本无效")
    return y,m,d,n

def check(doc,current,expert,current_schema,current_fields,html=None):
    cv=template_version(current)
    ev=expert_version(expert)
    if current_schema!=prepare.SCHEMA or current_fields!=prepare.FIELDS:
        return {"status":"SCHEMA_INCOMPATIBLE","reason":"现有工作台或数据表契约不兼容，保留原页面"}
    if not isinstance(doc,dict) or set(doc)!=KEYS or doc["format"]!=RELEASE_SCHEMA:
        raise ValueError("正式发布清单格式无效")
    version=template_version(doc["template_version"])
    minimum=expert_version(doc["minimum_expert_version"])
    if not isinstance(doc["template_url"],str) or not URL_RE.fullmatch(doc["template_url"]):
        raise ValueError("模板地址不是固定官方站点版本路径")
    if not isinstance(doc["template_sha256"],str) or not re.fullmatch(r"[0-9a-f]{64}",doc["template_sha256"]):
        raise ValueError("模板哈希无效")
    if not isinstance(doc["changes"],list) or not 1<=len(doc["changes"])<=8 or any(not isinstance(x,str) or not 1<=len(x)<=200 for x in doc["changes"]):
        raise ValueError("更新摘要格式无效")
    out={"current":current,"latest":doc["template_version"],"minimum_expert_version":doc["minimum_expert_version"]}
    if doc["schema"]!=prepare.SCHEMA or doc["fields"]!=prepare.FIELDS:
        return {**out,"status":"SCHEMA_INCOMPATIBLE"}
    if version==cv: return {**out,"status":"CURRENT"}
    if version<cv: return {**out,"status":"OLDER"}
    if ev<minimum:
        return {**out,"status":"EXPERT_UPGRADE_REQUIRED"}
    out.update(template_url=doc["template_url"],template_sha256=doc["template_sha256"],changes=doc["changes"])
    if html is None:
        return {**out,"status":"NEEDS_TEMPLATE_VERIFICATION"}
    if len(html.encode("utf-8"))>MAX_BYTES: raise ValueError("候选模板过大")
    c,h=prepare.inspect_template(html,doc["template_sha256"])
    if c["version"]!=doc["template_version"]: raise ValueError("模板版本与发布清单不一致")
    return {**out,"status":"AVAILABLE"}

def main():
    p=argparse.ArgumentParser()
    p.add_argument("manifest",type=Path)
    p.add_argument("--current",required=True)
    p.add_argument("--expert-version",required=True)
    p.add_argument("--current-schema",required=True)
    p.add_argument("--current-fields",required=True,type=Path,help="真实绑定表的精确有序字段名JSON，工具须先核字段类型")
    p.add_argument("--template",type=Path)
    a=p.parse_args()
    try:
        if a.manifest.stat().st_size>32768: raise ValueError("发布清单过大")
        if a.template and a.template.stat().st_size>MAX_BYTES: raise ValueError("候选模板过大")
        out=check(json.loads(a.manifest.read_text()),a.current,a.expert_version,a.current_schema,json.loads(a.current_fields.read_text()),a.template.read_text() if a.template else None)
        print(json.dumps(out,ensure_ascii=False))
    except Exception as e:
        print(json.dumps({"status":"ERROR","reason":str(e)},ensure_ascii=False))
        raise SystemExit(1)
if __name__=="__main__":main()
