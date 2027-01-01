# 创建私有只读工作台

使用 WorkBuddy 内置 workbuddy-html 的数据工作台流程和 library 的目录能力。先确认本人空间、实际目录 ID、页面与表权限。本包脚本按本技能绝对目录替换；平台原生入口必须先按 capabilities.md 加载，再依据其当前官方文档及真实 Base directory 定位，参数取实际工具回执。

1. 先按 app-source.md 运行模板选择，取得已核对模板的实际 path 和 sha256，再使用 policy-keeper 的 scripts/prepare.py 转换成正式页面。输出目录必须是新的本地临时目录；--space-id 与 --parent-id 为必填。可加 --expected-sha256 <哈希> 固定模板来源。

   ```sh
   python3 "<policy-keeper>/scripts/prepare.py" "<模板路径>" "<新临时目录>" --space-id "<个人空间ID>" --parent-id "<工作台数据目录ID>" --expected-sha256 "<模板选择回执的 sha256>"
   ```

   prepare.py 只接受契约 policy-display/v4、mode=read-only、26 列顺序一致、含唯一数据入口的模板；拒绝外部脚本、iframe、表单、网络请求、eval、innerHTML 等未核实内容；示例清除不完整或目标目录已存在时失败且不留下半成品。

2. 生成的 index.html 为 private 模式，去除示例，使用 WorkBuddy Database SDK 只读查询。spec.json 指定一个 policies 实体，26 个文本列，零初始记录，space_id 与 parent_id 取自参数，并在 `trusted_image_urls` 中附带左上角 logo 头像的可信图片地址（`prepare.py` 的 `LOGO_IMAGE_URL`，即 GitHub 仓库内 `avatars/expert.png` 经 workbuddy-hub.pages.dev 提供的公开地址；创建时随 spec 原样提交，不要改动地址、不要改写成 base64 或本地路径）。不要将用户真实数据写进 HTML。
3. 在创建前运行预检。仅在用户明确要求初始化、目标空间/目录无歧义且预检通过后才创建；旧资产冲突需另行明确确认。从已实际加载的 workbuddy-html 官方创建说明定位 workbench_create.py 入口。以当前官方说明确认 --spec 与 --dry-run；下列“官方创建入口绝对路径”必须替换为该真实脚本，不是专家包内文件。

   ```sh
   python3 "<官方创建入口绝对路径>" --spec "<新临时目录>/spec.json" --dry-run
   python3 "<官方创建入口绝对路径>" --spec "<新临时目录>/spec.json"
   ```

4. 读取实际结果和页面绑定。保留正式创建输出 KS_WORKBENCH_CREATED 的 page_id、page.id、page.url、url、databases、existing_databases 和 placement（新建表取 databases.policies.id；续建按实际 existing_databases 及绑定核验），同时读取 KS_USER_REPLY；按 workbench-link.md 核验并交付真实私有页面链接（不用 publish_url、表链接、公开 demo）。工具输出中的链接必须出现在最终面向客户的回复中，不能只留在命令输出。WorkBuddy 应将 db:policies 替换为真实 CSV ID。检查页面与表所在个人空间、工作台数据目录和访问权限。平台默认把新表挂在工作台页面下面，按实际绑定定位。关闭公开发布。若平台未按预期落位，仅报告实际位置，初始化/修复部署不移动原件；已确认移除/恢复的回收位置移动仅按 recycle.md。部分成功时核对已创建的节点，按内置技能的部分恢复流程复用已建表，不重复创建。
5. 用 get_database_schema.py、query_database_record.py 核对字段、行数、权限及实际连接。检查页面是否显示真实记录数，空表为「已收录保单 0份」，四个页签（保单清单、缴费计划、结构分析、保单重要日期）、搜索、筛选和打印入口可用。确认无示例、无写入入口。验证原件链接确实定位本人文件。创建并核验与真实表 ID 绑定的移除记录文件（removals.md）后，在最终回复中按 workbench-link.md 和 reply-templates.md 提供可点击的私有页面。单独初始化邀请确认；已有明确收录或更新数据授权时，所有实际核验通过可同轮开始导入。
6. 不支持私有工作台或无法读取 CSV 时，先按 capabilities.md 处理可恢复的能力缺失与已授权独立步骤；返回实际已生成的目录、清单、文件入口并标记受阻阶段。不能用静态 demo 替代正式工作台。保留用户文件。

## 续建已有空表（第一次创建阶段的可恢复部分成功）
只有确认唯一私有工作台目录中的实际空「保单清单」表属于本次初始化，严格26列、零记录、无既有页面且无其他冲突，并核验真实表 ID 后，才使用此方式：
```sh
python3 "<policy-keeper>/scripts/prepare.py" "<已核验模板>" "<新临时目录>" --space-id "<实际空间ID>" --parent-id "<实际目录ID>" --database-id "<已核验表ID>" --resume-existing-table --expected-sha256 "<模板SHA256>"
```
该 spec 使用官方 existing_databases，绝不声明新 entities。先官方 dry-run，再执行创建并核验实际页面与同一表的绑定和私有访问。已有页面、非本次空表或未确定部分结果时，先只读定位，不执行续建。接下来按 removals.md 核对移除记录，交付真实页面入口；不能把空表链接当作工作台。
