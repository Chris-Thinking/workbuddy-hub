"""从已核对的模板生成私有工作台入口、WorkBuddy 创建参数与更新文件。只读校验，仅写入新目录。"""
import argparse
import hashlib
import json
from pathlib import Path
import re
import shutil
import sys

CONTRACT = json.loads((Path(__file__).resolve().parent.parent / "references/ledger-contract.json").read_text(encoding="utf-8"))
FIELDS = CONTRACT["fields"]
SCHEMA = CONTRACT["schema"]
VERSION_RE = r"20\d\d-\d\d-\d\d\.\d+"
# 与 removal_registry.py 的 DATABASE_ID_RE 及 valid_database_id 保持一致（8–64 位，字母或数字开头）。
DATABASE_ID_RE = r"[A-Za-z0-9][A-Za-z0-9_-]{7,63}"
# 安妈头像（GitHub 仓库内头像文件，经 workbuddy-hub.pages.dev 站点提供）：
# 模板左上角 logo 引用，创建 spec 需作为可信图片地址一并提交。
LOGO_IMAGE_URL = "https://workbuddy-hub.pages.dev/experts/my-policy-keeper-v2.3.2/source/my-policy-keeper/avatars/expert.png"


def valid_database_id(value):
    return isinstance(value, str) and bool(re.fullmatch(DATABASE_ID_RE, value))
# 模板只允许只读展示：出现下列任一写法即视为被篡改或来源不明。
DANGEROUS = (
    (r"<script\b[^>]*\bsrc\s*=", "外部脚本"),
    (r"<link\b", "外部资源"),
    (r"<iframe\b", "内嵌框架"),
    (r"<object\b|<embed\b", "内嵌对象"),
    (r"<form\b", "表单"),
    (r"\bfetch\s*\(|XMLHttpRequest|WebSocket|EventSource|sendBeacon", "网络请求"),
    (r"\beval\s*\(|new\s+Function\b", "动态执行"),
    (r"innerHTML|outerHTML|insertAdjacentHTML|document\.write", "HTML 注入"),
    (r"postMessage\s*\(", "跨窗口消息"),
)


def parse_version(text):
    match = re.fullmatch(r"(20\d\d)-(\d\d)-(\d\d)\.(\d+)", str(text or ""))
    if not match:
        raise ValueError("版本号无效")
    return tuple(int(part) for part in match.groups())


def is_newer(candidate, current):
    """候选版本是否严格新于当前版本；相同时返回 False（不重复、不降级）。"""
    return parse_version(candidate) > parse_version(current)


def inspect_template(html, expected_sha256=None):
    """只读校验模板，返回 (契约, sha256)。不修改任何文件。"""
    digest = hashlib.sha256(html.encode("utf-8")).hexdigest()
    if expected_sha256 and digest != expected_sha256.strip().lower():
        raise ValueError("模板哈希与白名单不一致")
    match = re.search(r'<script type="application/json" id="mock-contract">(.*?)</script>', html, re.S)
    if not match:
        raise ValueError("缺少模板契约")
    contract = json.loads(match.group(1))
    if contract.get("schema") != SCHEMA or contract.get("fields") != FIELDS:
        raise ValueError("模板与单表结构不兼容")
    if contract.get("mode") != "read-only":
        raise ValueError("模板不是只读模式")
    if not re.fullmatch(VERSION_RE, contract.get("version", "")):
        raise ValueError("版本号无效")
    if html.count(f'<meta name="workbuddy-app-version" content="{contract["version"]}">') != 1:
        raise ValueError("页面版本与契约不一致")
    if html.count('data-mode="demo"') != 1 or html.count('data-sp-database-id="db:policies"') != 1:
        raise ValueError("模板缺少唯一数据入口")
    for pattern, label in DANGEROUS:
        if re.search(pattern, html, re.I):
            raise ValueError("模板含未核实内容：" + label)
    return contract, digest


def prepare(template, target, parent_id, space_id, database_id=None, expected_sha256=None, resume_existing_table=False):
    if resume_existing_table and not valid_database_id(database_id):
        raise ValueError("继续创建必须使用已核验的真实表 ID")
    html = template.read_text(encoding="utf-8")
    contract, digest = inspect_template(html, expected_sha256)
    html, count = re.subn(r'<script type="application/json" id="seed">.*?</script>', "", html, flags=re.S)
    if count != 1:
        raise ValueError("示例区不完整")
    # 演示 PDF 与示例清单一样不进入正式工作台；旧模板没有此区块时仍兼容。
    html, pdf_count = re.subn(r'<script type="application/json" id="demo-policy-pdf">.*?</script>', "", html, flags=re.S)
    if pdf_count > 1 or 'id="demo-policy-pdf"' in html:
        raise ValueError("示例 PDF 区不完整")
    html = html.replace('data-mode="demo"', 'data-mode="private"')
    html = html.replace('家庭保单管理工作台 · 演示', '家庭保单管理工作台')
    if 'id="seed"' in html or 'data-mode="demo"' in html or re.search(r'"demo\d+"', html):
        raise ValueError("未清除示例")
    html = re.sub(r'background-image:url\("data:image/[^"]+"\);',
                  'background-image:linear-gradient(120deg,#f8e1d4,#b8cebb);', html)
    if database_id is not None:
        # 更新已有页面：绑定已核对的真实数据表 ID，替换必须恰好命中两处（属性 + 常量）。
        if not valid_database_id(database_id):
            raise ValueError("数据表 ID 无效")
        html, replaced = re.subn(r"\bdb:policies\b", database_id, html)
        if replaced != 2 or "db:policies" in html:
            raise ValueError("数据表 ID 替换次数异常")
        if not re.search(r'data-sp-database-id="' + re.escape(database_id) + r'"', html):
            raise ValueError("页面绑定与数据表 ID 不一致")
    if target.exists():
        raise FileExistsError("目标目录已存在，必须是全新的目录")
    target.mkdir(parents=True)
    try:
        frontend = target / "index.html"
        frontend.write_text(html, encoding="utf-8")
        if database_id is None or resume_existing_table:
            spec = {
                "title": "家庭保单管理工作台",
                "frontend": str(frontend.resolve()),
                "entities": [{"key": "policies", "title": "保单清单",
                              "properties": {name: {"text": ""} for name in FIELDS}}],
                "space_id": space_id,
                "parent_id": parent_id,
            }
            if resume_existing_table:
                spec.pop("entities")
                spec["existing_databases"] = [database_id]
            if LOGO_IMAGE_URL in html:
                spec["trusted_image_urls"] = [LOGO_IMAGE_URL]
            (target / "spec.json").write_text(json.dumps(spec, ensure_ascii=False, indent=2), encoding="utf-8")
        else:
            meta = {"version": contract["version"], "schema": contract["schema"], "database_id": database_id}
            (target / "update.json").write_text(json.dumps(meta, ensure_ascii=False, indent=2), encoding="utf-8")
    except Exception:
        shutil.rmtree(target, ignore_errors=True)
        raise
    print("模板版本", contract["version"], "sha256", digest,
          "已准备", target / ("spec.json" if database_id is None or resume_existing_table else "update.json"))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="校验模板并生成只读工作台文件")
    parser.add_argument("template", type=Path)
    parser.add_argument("target", type=Path, nargs="?")
    parser.add_argument("--space-id")
    parser.add_argument("--parent-id")
    parser.add_argument("--database-id", help="更新已有页面时替换 db:policies 的真实数据表 ID")
    parser.add_argument("--resume-existing-table", action="store_true", help="只为已核验的现有空表生成续建页面 spec，禁止重建表")
    parser.add_argument("--expected-sha256", help="线上模板白名单哈希，不匹配即拒绝")
    parser.add_argument("--check", action="store_true", help="只校验模板并输出版本与哈希")
    parser.add_argument("--compare", nargs=2, metavar=("CANDIDATE", "CURRENT"),
                        help="比较版本：候选更新返回 0，相同返回 1，更旧返回 2")
    args = parser.parse_args()
    try:
        if args.compare:
            newer = parse_version(args.compare[0]) > parse_version(args.compare[1])
            same = parse_version(args.compare[0]) == parse_version(args.compare[1])
            print("相同" if same else ("更新" if newer else "更旧"))
            sys.exit(0 if newer else (1 if same else 2))
        if args.check:
            contract, digest = inspect_template(args.template.read_text(encoding="utf-8"), args.expected_sha256)
            print("模板版本", contract["version"], "契约", contract["schema"], "sha256", digest)
            sys.exit(0)
        if not args.target or not args.space_id or not args.parent_id:
            raise ValueError("创建需要 target、--space-id 与 --parent-id")
        prepare(args.template, args.target, args.parent_id, args.space_id, args.database_id, args.expected_sha256, args.resume_existing_table)
    except Exception as error:
        print("失败：" + str(error), file=sys.stderr)
        sys.exit(1)
