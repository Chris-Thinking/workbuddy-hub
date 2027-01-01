"""从已核对的模板生成私有工作台入口和 WorkBuddy 创建参数。仅写入新目录。"""
import argparse
import json
from pathlib import Path
import re

FIELDS = ["记录 ID","保单号","保险公司","产品名称","主险类型","投保人","主险被保人","家庭称呼","生效日期","保障期间原文","保障截止日期","缴费方式","缴费频率","合同每期总保费","币种","金额名称","金额数值","文件标识","原件名称","页码或位置","来源","标记","备注"]
SCHEMA = "policy-display/v1.1"


def prepare(template, target, parent_id, space_id):
    html = template.read_text(encoding="utf-8")
    match = re.search(r'<script type="application/json" id="mock-contract">(.*?)</script>', html, re.S)
    if not match:
        raise ValueError("缺少模板契约")
    contract = json.loads(match.group(1))
    if contract.get("schema") != SCHEMA or contract.get("fields") != FIELDS:
        raise ValueError("模板与单表结构不兼容")
    if not re.fullmatch(r"20\d\d-\d\d-\d\d\.\d+", contract.get("version", "")):
        raise ValueError("版本号无效")
    if html.count(f'<meta name="workbuddy-app-version" content="{contract["version"]}">') != 1:
        raise ValueError("页面版本与契约不一致")
    if html.count('data-mode="demo"') != 1 or html.count('data-sp-database-id="db:policies"') != 1:
        raise ValueError("模板缺少唯一数据入口")
    html, count = re.subn(r'<script type="application/json" id="seed">.*?</script>', '', html, flags=re.S)
    if count != 1:
        raise ValueError("示例区不完整")
    html = html.replace('data-mode="demo"', 'data-mode="private"')
    html = html.replace('家庭保单管理工作台 · 演示', '家庭保单管理工作台')
    if "id=\"seed\"" in html or "data-mode=\"demo\"" in html:
        raise ValueError("未清除示例")
    html = re.sub(r'background-image:url\("data:image/[^"]+"\);', 
                  'background-image:linear-gradient(120deg,#f8e1d4,#b8cebb);', html)
    target.mkdir(parents=True, exist_ok=False)
    frontend = target / "index.html"
    frontend.write_text(html, encoding="utf-8")
    spec = {
        "title": "家庭保单管理工作台",
        "frontend": str(frontend.resolve()),
        "entities": [{"key": "policies", "title": "保单清单",
                      "properties": {name: {"text": ""} for name in FIELDS}}]
    }
    if space_id:
        spec["space_id"] = space_id
    if parent_id:
        spec["parent_id"] = parent_id
    (target / "spec.json").write_text(json.dumps(spec, ensure_ascii=False, indent=2), encoding="utf-8")
    print("模板版本", contract["version"], "已准备", target / "spec.json")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("template", type=Path)
    parser.add_argument("target", type=Path)
    parser.add_argument("--parent-id")
    parser.add_argument("--space-id")
    args = parser.parse_args()
    prepare(args.template, args.target, args.parent_id, args.space_id)
