# 更新页面

1. 先检查本人工作台与绑定表。用 workbuddy-html 的 workbench_create.py --inspect 读取页面、真实数据源与权限，用数据库查询命令确认绑定表仍是 26 列契约 policy-display/v4。旧版表（20 列 1.x、23 列 policy-display/v2、22 列 policy-display/v3 等）或旧版契约停止并说明原因。
2. 按 app-source.md 取得候选模板并校验（`prepare.py <模板> --check` 或 `--expected-sha256`），记下候选版本。取不到或校验不过时停止，保留原页面。
3. 用 `workbench_edit.py prepare --node-id <实际页面ID> --target frontend` 打开编辑工作区。读取工作区内原页面 HTML 的 `<meta name="workbuddy-app-version" content="...">` 作为当前版本；缺失或契约不是 policy-display/v4 视为旧版，停止并说明。
4. 用 `prepare.py --compare <候选版本> <当前版本>` 按数字比较：输出「更新」才继续；「相同」则只检查连接后结束；「更旧」或无法比较时停止。绝不降级，也不重复安装同版本。
5. 得到用户确认后，用真实数据表 ID 生成新前端（同时给出 space-id 与 parent-id 作为必填定位参数）：

   ```sh
   python3 "<policy-keeper>/scripts/prepare.py" "<候选模板>" "<新临时目录>" --space-id "<个人空间ID>" --parent-id "<工作台数据目录ID>" --database-id "<真实数据表ID>" --expected-sha256 "<MANIFEST 中的 template.sha256>"
   ```

   确认 index.html 中 db:policies 已被替换为真实 ID 共两处、未生成 spec.json（更新不创建新表），只把该 index.html 覆盖到第 3 步返回的前端入口文件。保留原页面与权限，不得执行创建 spec。
6. 用 `workbench_edit.py finalize --work-root <工作目录> --message "更新家庭保单展示页"` 提交。失败时停止并报告，不重复创建工作台。
7. 复核私有访问、连接、表头、记录数、筛选、异常记录排除与修复提示及原件链接。只更新页面，不修改清单、原件或其他用户文件。
