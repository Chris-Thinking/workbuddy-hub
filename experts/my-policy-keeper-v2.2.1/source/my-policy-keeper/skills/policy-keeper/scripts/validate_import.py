"""导入前校验：只接受符合 26 列契约 policy-display/v4 的期次记录。

不通过校验的合同一律不写入「保单清单」，由管家逐条向用户说明原因。
只读校验，不修改任何文件，也不访问网络。

用法：
    python3 validate_import.py <候选记录.json> --existing <现有清单.json> --suppressed <移除记录.json> --database-id <表ID>

候选记录与现有清单均为 JSON 数组，元素为「字段名: 文本」对象。
标准输出为 JSON 结果：{"ok", "accepted", "rejected", "acceptedCount", "rejectedCount"}。
退出码：0 全部通过；3 存在未通过记录（结果见标准输出）；1 候选、现有或移除记录文件无法读取或结构错误；2 命令行参数错误（argparse，标准输出为空）。任何非 0 状态都不得视为通过。
"""
import argparse
import calendar
import json
import re
import sys
from datetime import date, timedelta
from decimal import Decimal, InvalidOperation
from pathlib import Path

FIELDS = ['记录 ID', '保单号', '保险公司', '产品名称', '主险类型', '投保人', '主险被保人', '家庭称呼', '生效日期', '保障期间原文', '保障截止日期', '缴费方式', '缴费频率', '首次缴费日期', '缴费期间原文', '缴费期满日期', '合同每期总保费', '币种', '金额名称', '金额数值', '保障摘要', '文件标识', '原件名称', '页码或位置', '来源', '备注']
REQUIRED = ["记录 ID", "保单号", "保险公司", "产品名称", "主险类型", "投保人", "主险被保人",
            "生效日期", "保障期间原文", "缴费方式", "首次缴费日期", "缴费期间原文", "合同每期总保费", "币种",
            "金额名称", "金额数值", "文件标识", "原件名称", "来源"]
TYPES = ["重疾险", "医疗险", "寿险", "意外险", "年金险", "教育金", "两全险", "车险", "财产险", "其他"]
FREQUENCIES = ["年缴", "半年缴", "季缴", "月缴"]
SOURCES = ["电子保单", "纸质保单"]
UUID_RE = re.compile(r"^[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}$")
LINK_RE = re.compile(r"^https://workbuddy\.(?:cn|com|link)/space/d/[A-Za-z0-9_-]+/?$")
DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
MONEY_RE = re.compile(r"^[0-9]+(?:\.[0-9]{1,2})?$")
CURRENCY_RE = re.compile(r"^[A-Z]{3}$")


def valid_date(value):
    if not DATE_RE.match(value):
        return False
    try:
        return date.fromisoformat(value).isoformat() == value
    except ValueError:
        return False


def positive_money(value):
    if not MONEY_RE.match(value):
        return False
    try:
        return 0 < Decimal(value) <= Decimal("100000000")
    except InvalidOperation:
        return False


def term_months(value):
    # 只识别没有附加条件的明确固定年/月数；复杂期间须保留原文和证据。
    match = re.fullmatch(r"([1-9][0-9]{0,3})(年|个月|月)(?:期)?", value)
    return int(match[1]) * (12 if match[2] == "年" else 1) if match else None


def add_months(value, months):
    try:
        start = date.fromisoformat(value)
        y, m = divmod(start.year * 12 + start.month - 1 + months, 12)
        return date(y, m+1, min(start.day, calendar.monthrange(y,m+1)[1])).isoformat()
    except (ValueError, OverflowError):
        return None


def names(value):
    return [part.strip() for part in value.split("、")]


def check_record(record):
    """返回该记录的问题列表；空列表表示符合导入要求。"""
    reasons = []
    if not isinstance(record, dict):
        return ["记录不是字段对象"]
    absent = [key for key in FIELDS if key not in record]
    if absent:
        reasons.append("缺少契约列：" + "、".join(absent))
    if any(not isinstance(value,str) for value in record.values()):
        reasons.append("所有字段必须是文本")
    extra = [key for key in record if key not in FIELDS]
    if extra:
        reasons.append("包含表头之外的字段：" + "、".join(map(str, extra)))
    values = {key: ("" if record.get(key) is None else str(record.get(key))).strip()
              for key in FIELDS if key in record}
    missing = [key for key in REQUIRED if not values.get(key)]
    if missing:
        reasons.append("缺少必填项：" + "、".join(missing))
    if values.get("记录 ID") and not UUID_RE.match(values["记录 ID"]):
        reasons.append("记录 ID 必须是 UUID")
    if values.get("主险类型") and values["主险类型"] not in TYPES:
        reasons.append("主险类型只能是：" + "、".join(TYPES))
    insured = values.get("主险被保人", "")
    relation = values.get("家庭称呼", "")
    if insured or relation:
        insured_names = names(insured) if insured else []
        relation_names = names(relation) if relation else []
        if len(set(insured_names)) != len(insured_names):
            reasons.append("主险被保人重复")
        if "" in insured_names or "" in relation_names:
            reasons.append("主险被保人或家庭称呼含空项（多人以「、」分隔，无空格）")
        elif insured_names and relation_names and len(insured_names) != len(relation_names):
            reasons.append("主险被保人 %d 人与家庭称呼 %d 个数量不一致" % (len(insured_names), len(relation_names)))
    start, end, period = values.get("生效日期", ""), values.get("保障截止日期", ""), values.get("保障期间原文", "")
    start_ok = valid_date(start)
    if start and not start_ok:
        reasons.append("生效日期不是有效日期（YYYY-MM-DD）")
    if period == "终身":
        if end:
            reasons.append("保障期间原文为「终身」时，保障截止日期必须留空")
    elif period:
        if not end:
            reasons.append("保障期间原文不是「终身」时必须填写保障截止日期")
        elif not valid_date(end):
            reasons.append("保障截止日期不是有效日期（YYYY-MM-DD）")
        elif start_ok and end < start:
            reasons.append("保障截止日期早于生效日期")
    pay, freq = values.get("缴费方式", ""), values.get("缴费频率", "")
    if pay:
        if pay not in ("期交", "趸交"):
            reasons.append("缴费方式只能是「期交」或「趸交」")
        elif pay == "期交":
            if freq not in FREQUENCIES:
                reasons.append("期交时缴费频率必须是：" + "、".join(FREQUENCIES))
        elif freq:
            reasons.append("趸交时缴费频率必须留空")
    first, term, stop = (values.get(k,"") for k in ("首次缴费日期","缴费期间原文","缴费期满日期"))
    if not valid_date(first):
        reasons.append("首次缴费日期必须是有效日期")
    elif end and valid_date(end) and first > end:
        reasons.append("首次缴费日期晚于保障截止日期")
    if pay == "趸交":
        if term != "趸交" or stop:
            reasons.append("趸交的缴费期间原文必须为趸交，缴费期满日期留空")
    elif pay == "期交":
        if term == "终身缴费":
            if period != "终身" or stop:
                reasons.append("终身缴费仅用于终身保障且期满日期留空")
        elif not valid_date(stop) or (valid_date(first) and stop<=first):
            reasons.append("期交必须有晚于首次缴费日期的有效缴费期满日期")
        elif end and valid_date(end) and (date.fromisoformat(stop)-date.fromisoformat(end)).days>1:
            reasons.append("缴费期满日期超出保障截止日次日")
        months=term_months(term)
        if months is not None and valid_date(first) and valid_date(stop) and add_months(first,months)!=stop:
            reasons.append("固定缴费期间与首次缴费日期、缴费期满日期不一致，请核对PDF原件")
    fee = values.get("合同每期总保费", "")
    if fee and not positive_money(fee):
        reasons.append("合同每期总保费必须是大于 0 的数字，最多两位小数，不带货币符号或千分位")
    currency = values.get("币种", "")
    if currency and not CURRENCY_RE.match(currency):
        reasons.append("币种必须是 3 位大写字母代码（如 CNY、USD）")
    if values.get("金额数值") and not positive_money(values["金额数值"]):
        reasons.append("金额数值必须是大于 0 的数字，最多两位小数，不带单位或千分位")
    link = values.get("文件标识", "")
    if link and not LINK_RE.match(link):
        reasons.append("文件标识必须是本人资料库文件链接（https://workbuddy.cn/space/d/节点ID）")
    original = values.get("原件名称", "")
    if original and not original.lower().endswith(".pdf"):
        reasons.append("原件名称必须是 PDF 文件名（以 .pdf 结尾）")
    source = values.get("来源", "")
    if source and source not in SOURCES:
        reasons.append("来源只能是「电子保单」或「纸质保单」")
    if len(reasons) > 0:
        return reasons
    return []


def import_key(values):
    return (values.get("保险公司", ""), values.get("保单号", ""), values.get("生效日期", ""))


def dedupe_key(values):
    position = values.get("页码或位置", "")
    if values.get("文件标识", ""):
        return (values["文件标识"].rstrip("/"), position)
    return None


def validate(candidates, existing=None, *, suppressed=None, database_id=None):
    """分批校验：批次内与已登记清单重复的记录不进入 accepted。"""
    if not isinstance(candidates, list):
        raise ValueError("候选记录必须是 JSON 数组")
    existing = [] if existing is None else existing
    if not isinstance(existing, list):
        raise ValueError("现有清单必须是 JSON 数组")
    from removal_registry import validate as validate_registry, contract_hash
    if (suppressed is None)!=(database_id is None):
        raise ValueError("移除记录与实际绑定表ID缺一不可")
    suppressed_hashes=validate_registry(suppressed,database_id) if suppressed is not None else set()
    existing_ids, existing_keys, existing_pos = set(), set(), set()
    existing_by_key={}
    for row in existing:
        if check_record(row):
            raise ValueError("现有清单不符合当前契约，停止写入并检查原工作台")
        values = {key: ("" if row.get(key) is None else str(row.get(key))).strip() for key in FIELDS}
        if values["记录 ID"]:
            if values["记录 ID"].lower() in existing_ids:
                raise ValueError("现有清单记录 ID 重复，先修复工作台")
            existing_ids.add(values["记录 ID"].lower())
        if all(values[k] for k in ("保险公司", "保单号", "生效日期")):
            if import_key(values) in existing_keys:
                raise ValueError("现有清单合同身份重复，先修复工作台")
            existing_keys.add(import_key(values))
            existing_by_key[import_key(values)]=values
        pos = dedupe_key(values)
        if pos:
            if any(pos[0]==prior[0] and (not pos[1] or not prior[1] or pos[1]==prior[1]) for prior in existing_pos):
                raise ValueError("现有清单原件位置重复或不明确，先修复工作台")
            existing_pos.add(pos)
    accepted, rejected = [], []
    from collections import defaultdict
    batch_by_key = defaultdict(list)
    for row in candidates:
        if isinstance(row,dict) and all(isinstance(row.get(k),str) and row[k].strip() for k in ("保险公司","保单号","生效日期")):
            norm={k:row[k].strip() if isinstance(row.get(k),str) else "" for k in FIELDS}
            batch_by_key[import_key(norm)].append(norm)
    conflict_keys=set()
    by_file=defaultdict(list)
    for group in batch_by_key.values():
        for row in group:
            if dedupe_key(row): by_file[dedupe_key(row)[0]].append(row)
    for group in by_file.values():
        for row in group:
            if any(import_key(row)!=import_key(other) and
                   (not row["页码或位置"] or not other["页码或位置"] or row["页码或位置"]==other["页码或位置"])
                   for other in group):
                conflict_keys.add(import_key(row))
    compare_fields=[k for k in FIELDS if k not in ("记录 ID","文件标识","原件名称","页码或位置","来源","家庭称呼","备注","保障摘要")]
    for key,group in batch_by_key.items():
        if any(len({r[k] for r in group if r[k]})>1 for k in compare_fields): conflict_keys.add(key)
    batch_ids, batch_keys, batch_pos = set(), set(), set()
    for index, record in enumerate(candidates):
        values = {key: ("" if record.get(key) is None else str(record.get(key))).strip()
                  for key in FIELDS} if isinstance(record, dict) else {}
        reasons = check_record(record)
        if not reasons:
            key, rid = import_key(values), values["记录 ID"].lower()
            if key in conflict_keys:
                reasons.append("同合同候选字段或同一 PDF 的合同位置互相冲突，本批相关合同全部拒绝")
            if rid in existing_ids or rid in batch_ids:
                reasons.append("记录 ID 已存在，不能重复导入")
            if contract_hash(values) in suppressed_hashes:
                reasons.append("此前已经移除该合同，普通整理不可重新收录；请明确要求恢复")
            if key in existing_keys:
                if any(values[k]!=existing_by_key[key][k] for k in compare_fields):
                    reasons.append("与已登记合同事实冲突，保留原记录；请核对原件后单独纠错")
                else:
                    reasons.append("与已登记记录重复（同保险公司、保单号、生效日期）")
            elif key in batch_keys:
                reasons.append("与本次其他候选重复（同保险公司、保单号、生效日期）")
            pos = dedupe_key(values)
            if pos and any(pos[0]==old[0] and (not pos[1] or not old[1] or pos[1]==old[1]) for old in existing_pos|batch_pos):
                reasons.append("同一 PDF 的同一位置已登记，不能重复导入")
        if reasons:
            rejected.append({
                "index": index,
                "保单号": values.get("保单号", ""),
                "产品名称": values.get("产品名称", ""),
                "原件名称": values.get("原件名称", ""),
                "reasons": reasons,
            })
            continue
        accepted.append(values)
        batch_ids.add(values["记录 ID"].lower())
        batch_keys.add(import_key(values))
        pos = dedupe_key(values)
        if pos:
            batch_pos.add(pos)
    return {"ok": not rejected, "accepted": accepted, "rejected": rejected,
            "acceptedCount": len(accepted), "rejectedCount": len(rejected)}


def main():
    parser = argparse.ArgumentParser(description="校验待导入的家庭保单记录；不通过的不得写入清单")
    parser.add_argument("records", type=Path, help="候选记录 JSON 数组")
    parser.add_argument("--existing", type=Path, required=True, help="已登记清单 JSON 数组（全部分页导出的字段对象）")
    parser.add_argument("--suppressed",type=Path,required=True,help="实际绑定表的私有移除记录 JSON")
    parser.add_argument("--database-id",required=True,help="实际绑定数据库ID")
    args = parser.parse_args()
    try:
        candidates = json.loads(args.records.read_text(encoding="utf-8"))
        existing = json.loads(args.existing.read_text(encoding="utf-8")) if args.existing else []
        result = validate(candidates, existing, suppressed=json.loads(args.suppressed.read_text(encoding="utf-8")), database_id=args.database_id)
    except Exception as error:
        print("失败：" + str(error), file=sys.stderr)
        sys.exit(1)
    print(json.dumps(result, ensure_ascii=False, indent=2))
    sys.exit(0 if result["ok"] else 3)


if __name__ == "__main__":
    main()
