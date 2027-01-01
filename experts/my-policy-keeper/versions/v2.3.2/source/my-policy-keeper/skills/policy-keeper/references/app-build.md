# 创建私有只读工作台

使用 WorkBuddy 内置 workbuddy-html 的数据工作台流程和 library 的目录能力。先确认本人空间、实际目录 ID、页面与表权限。下列路径均按当前技能绝对目录替换，参数来自实际工具返回值。

1. 使用 policy-keeper 的 scripts/prepare.py 将已核对的模板转换成正式页面。输出目录必须是新的本地临时目录；--space-id 与 --parent-id 为必填。可加 --expected-sha256 <哈希> 固定模板来源。

   ```sh
   python3 "<policy-keeper>/scripts/prepare.py" "<模板路径>" "<新临时目录>" --space-id "<个人空间ID>" --parent-id "<工作台数据目录ID>" --expected-sha256 "<MANIFEST 中的 template.sha256>"
   ```

   prepare.py 只接受契约 policy-display/v4、mode=read-only、26 列顺序一致、含唯一数据入口的模板；拒绝外部脚本、iframe、表单、网络请求、eval、innerHTML 等未核实内容；示例清除不完整或目标目录已存在时失败且不留下半成品。

2. 生成的 index.html 为 private 模式，去除示例，使用 WorkBuddy Database SDK 只读查询。spec.json 指定一个 policies 实体，26 个文本列，零初始记录，space_id 与 parent_id 取自参数，并在 `trusted_image_urls` 中附带左上角 logo 头像的可信图片地址（`prepare.py` 的 `LOGO_IMAGE_URL`，即 GitHub 仓库内 `avatars/expert.png` 经 workbuddy-hub.pages.dev 提供的公开地址；创建时随 spec 原样提交，不要改动地址、不要改写成 base64 或本地路径）。不要将用户真实数据写进 HTML。
3. 在创建前运行预检。仅在用户明确要求初始化、目标空间/目录无歧义且预检通过后才创建；旧资产冲突需另行明确确认。路径按内置技能实际位置替换。

   ```sh
   python3 "<workbuddy-html>/scripts/workbench_create.py" --spec "<新临时目录>/spec.json" --dry-run
   python3 "<workbuddy-html>/scripts/workbench_create.py" --spec "<新临时目录>/spec.json"
   ```

4. 读取实际结果和页面绑定。保留正式创建输出 KS_WORKBENCH_CREATED 的 page_id、page.id、page.url、url、databases 和 placement，同时读取 KS_USER_REPLY；按 workbench-link.md 核验并交付真实私有页面链接（不用 publish_url、表链接、公开 demo）。工具输出中的链接必须出现在最终面向客户的回复中，不能只留在命令输出。WorkBuddy 应将 db:policies 替换为真实 CSV ID。检查页面与表所在个人空间、工作台数据目录和访问权限。平台默认把新表挂在工作台页面下面，按实际绑定定位。关闭公开发布。若平台未按预期落位，仅报告实际位置，禁止移动原件。部分成功时核对已创建的节点，按内置技能的部分恢复流程复用已建表，不重复创建。
5. 用 get_database_schema.py、query_database_record.py 核对字段、行数、权限及实际连接。检查页面是否显示真实记录数，空表为「已收录保单 0份」，四个页签（保单清单、缴费计划、结构分析、保单重要日期）、搜索、筛选和打印入口可用。确认无示例、无写入入口。验证原件链接确实定位本人文件。创建并核验与真实表 ID 绑定的移除记录文件（removals.md）后，在最终回复中按 workbench-link.md 和 reply-templates.md 提供可点击的私有页面，待确认后再录入。
6. 不支持私有工作台或无法读取 CSV 时，直接报告受阻步骤。不能用静态 demo 替代正式工作台。保留用户文件。
