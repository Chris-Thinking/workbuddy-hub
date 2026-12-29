# 更新页面

1. 先检查本人工作台与绑定表。用 workbuddy-html 的 workbench_create.py --inspect 读取页面、真实数据源、版本和权限。按 app-source.md 取得模板并核对字段。仅支持 policy-display/v1.1 的 23 列结构。
2. 按数字比较年、月、日和修订号。未知版本、旧版表、模板不兼容、数据源异常或来源不明时停止，说明原因。版本相同则只检查连接。
3. 若有兼容新版，列出版本和变化，得到用户确认后执行 workbench_edit.py prepare --node-id 实际页面ID --target frontend。按 app-build.md 生成临时正式 HTML，使用已核对的真实绑定 ID 替换 db:policies。仅更新 prepare 返回的前端入口文件，保留原页面和权限。不得执行生成的创建 spec。
4. 核对差异和原始版本，使用 workbench_edit.py finalize --work-root 实际工作目录 --message "更新家庭保单展示页"。失败时停止并报告，不重复创建工作台。
5. 复核私有访问、连接、表头、记录数、筛选及原件链接。只更新页面，不修改清单、原件或其他用户文件。
