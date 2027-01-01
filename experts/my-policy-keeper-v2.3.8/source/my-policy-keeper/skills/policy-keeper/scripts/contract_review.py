"""Read-only contract comparison or an empty template. No API, mutation or admitted records."""
import argparse
import csv
import json
import sys
from pathlib import Path
from validate_import import FIELDS, REQUIRED, check_record

def compare_columns(columns):
    if not isinstance(columns,list) or any(not isinstance(x,str) or not x.strip() for x in columns):
        raise ValueError("列名必须是非空字符串数组")
    if len(set(columns)) != len(columns):
        raise ValueError("列名重复，不能自动映射")
    return {"status":"READ_ONLY_REVIEW","schema":"policy-display/v4",
            "exact_match":columns == FIELDS,"missing_columns":[x for x in FIELDS if x not in columns],
            "extra_columns":[x for x in columns if x not in FIELDS],
            "same_columns_different_order":set(columns)==set(FIELDS) and columns!=FIELDS,
            "formal_import_authorized":False}

def review_records(rows):
    if not isinstance(rows,list): raise ValueError("记录必须是数组")
    details=[]
    for i,row in enumerate(rows):
        reasons=check_record(row)
        missing=[k for k in REQUIRED if not isinstance(row,dict) or not isinstance(row.get(k),str) or not row[k].strip()]
        details.append({"index":i,"missing_required_contract_fields":[k for k in missing if k not in ("记录 ID","文件标识","原件名称","来源")],
                        "missing_system_or_provenance_fields":[k for k in missing if k in ("记录 ID","文件标识","原件名称","来源")],
                        "diagnostics":reasons})
    return {"status":"READ_ONLY_REVIEW","formal_import_authorized":False,"row_count":len(rows),
            "note":"未核验真实文件节点、现有表或移除记录，不是导入回执。系统与原件来源信息缺项：记录 ID 为系统生成；原件名称来自实际 PDF 文件名；文件标识、来源须据实核实。","rows":details}

def main():
    p=argparse.ArgumentParser(description=__doc__)
    g=p.add_mutually_exclusive_group(required=True)
    g.add_argument("--fields",action="store_true",help="输出官方 CSV 数据表的文本列定义")
    g.add_argument("--empty-csv",action="store_true",help="仅输出 UTF-8 空 CSV 表头")
    g.add_argument("--columns",type=Path,metavar="JSON_FILE",help="有序列名 JSON 文件路径（UTF-8，内容为字符串数组；不接受内联 JSON）")
    g.add_argument("--records",type=Path,metavar="JSON_FILE",help="本地提取记录 JSON 文件路径（UTF-8，内容为对象数组；不接受内联 JSON）")
    a=p.parse_args()
    try:
        if a.empty_csv:
            csv.writer(sys.stdout,lineterminator="\n").writerow(FIELDS);return
        if a.fields: out=[{"name":name,"config":{"text":""}} for name in FIELDS]
        elif a.columns: out=compare_columns(json.loads(a.columns.read_text(encoding="utf-8")))
        else: out=review_records(json.loads(a.records.read_text(encoding="utf-8")))
        print(json.dumps(out,ensure_ascii=False,indent=2))
    except Exception as e:
        p.exit(1,"只读核对失败："+str(e)+"\n")

if __name__=="__main__": main()
