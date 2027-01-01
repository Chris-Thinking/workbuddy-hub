"""Conservative read-only recycle position planning from verified evidence.
No network, platform mutation, or permission/authentication claim.
The caller must verify the actual node, every contract in the PDF, permissions,
all active rows and external references, and the customer's exact confirmation.
"""
import argparse
import json
import re
from pathlib import Path
from validate_import import check_record, import_key

NODE = re.compile(r"^https://workbuddy\.(?:cn|com|link)/space/d/([A-Za-z0-9_-]+)/?$")
def node(row):
    match=NODE.fullmatch(row.get("文件标识",""))
    if not match:
        raise ValueError("记录的真实节点链接尚未核验")
    return match.group(1)

def key(row):
    result=import_key(row)
    if not all(isinstance(x,str) and x.strip() for x in result):
        raise ValueError("PDF合同身份不完整")
    return tuple(x.strip() for x in result)

def plan(confirmed, current, files):
    if not isinstance(confirmed,list) or not confirmed or not isinstance(current,list) or not isinstance(files,list):
        raise ValueError("目标、当前完整清单与文件证据必须是数组；目标不能为空")
    if any(check_record(row) for row in confirmed+current):
        raise ValueError("目标或当前表不符合契约；不得计划移动")
    if len({row["记录 ID"].lower() for row in confirmed})!=len(confirmed):
        raise ValueError("目标行重复")
    if len({row["记录 ID"].lower() for row in current})!=len(current):
        raise ValueError("当前行 ID 重复")
    removed_ids={row["记录 ID"].lower() for row in confirmed}
    if removed_ids & {row["记录 ID"].lower() for row in current}:
        raise ValueError("目标行尚未确认移除；不得移动")
    groups={}
    for row in confirmed:
        groups.setdefault(node(row),set()).add(key(row))
    live_nodes={node(row) for row in current}
    live_keys={key(row) for row in current}
    indexed={}
    for f in files:
        if not isinstance(f,dict) or not isinstance(f.get("node_id"),str) or f["node_id"] in indexed:
            raise ValueError("文件证据缺实际节点或重复")
        indexed[f["node_id"]]=f
    if set(indexed)-set(groups):
        raise ValueError("证据包含未确认目标文件")
    result=[]
    for nid,keys in sorted(groups.items()):
        f=indexed.get(nid,{})
        reasons=[]
        if nid in live_nodes or keys & live_keys:
            reasons.append("仍有活动合同引用或合同仍存在")
        if f.get("verified_private_same_space") is not True:
            reasons.append("同一私有空间与写权限未核实")
        if f.get("full_pdf_review") is not True:
            reasons.append("PDF完整合同范围未核实")
        if f.get("other_references_clear") is not True:
            reasons.append("其他引用未排除")
        if f.get("confirmed_file_move") is not True:
            reasons.append("文件移动未明确确认")
        if f.get("destination_conflict_free") is not True:
            reasons.append("目标目录或同名冲突未核实")
        try:
            contracts=f.get("contracts")
            if not isinstance(contracts,list) or not contracts:
                raise ValueError("无合同")
            found={key(row) for row in contracts}
            if found!=keys:
                reasons.append("原件包含未获移除授权的合同或证据不一致")
        except (ValueError,TypeError,AttributeError):
            reasons.append("原件合同身份证据不完整")
        result.append({"node_id":nid,"status":"KEEP" if reasons else "ELIGIBLE","reasons":reasons})
    return {"mode":"READ_ONLY_MOVE_PLAN","files":result,
            "note":"ELIGIBLE 仅表示输入证据满足规划条件，不是平台权限、实际移动或真实确认回执。移动前仍必须重新核验实际状态。"}

def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--confirmed",type=Path,required=True)
    ap.add_argument("--current",type=Path,required=True)
    ap.add_argument("--files",type=Path,required=True)
    a=ap.parse_args()
    try:
        result=plan(*[json.loads(x.read_text(encoding="utf-8")) for x in (a.confirmed,a.current,a.files)])
    except (ValueError,TypeError,OSError,AttributeError) as e:
        ap.exit(1,"只读规划失败："+str(e)+"\n")
    print(json.dumps(result,ensure_ascii=False,indent=2))
if __name__=="__main__":
    main()
