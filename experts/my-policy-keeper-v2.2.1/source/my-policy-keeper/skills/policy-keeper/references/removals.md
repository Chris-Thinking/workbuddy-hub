# 移除记录（不属于保单清单，也不是待处理队列）

仅使用工作台数据目录下一个由管家创建的私有 drive JSON「保单移除记录.json」，格式 policy-removal/v1，绑定实际 database_id；存储合同身份 SHA-256 摘要，不保存保单内容、姓名、原件链接或文件。唯一主清单仍为26列。任何改动仅限该管家自建内部文件，原件永远只读。同名、类型、位置、所有者、绑定ID有歧义即停止。

- 初始化：只在确认属于全新空表时用 scripts/removal_registry.py init --database-id 实际ID 生成空 JSON（stdout），保存为本次独立临时文件，使用内置 library/drive/upload_drive_file.py <localpath> --file-name 保单移除记录.json --space-id 实际个人空间 --parent-id 实际工作台数据目录。仅创建缺失文件，不覆盖。重读确认绑定、格式、内容、权限。若现有旧26列且从未使用本机制，必须先经用户确认首次建立空记录或依据其明确指定的已移除合同补登记；历史无法自动追溯，不承诺恢复旧移除历史。遗失/无法读取已有文件则暂停所有写入，不重新建空。
- 普通导入/纠错：先由真实 library node-info/drive/get_download_link.py 读取绑定专用文件，下载至本次临时目录并校验；调用 validate_import.py 的 --suppressed 和 --database-id 参数。匹配被移除合同摘要时跳过并报告，不能从其他PDF自动导入。查询和刷新不修改文件。核对记录 JSON 和全部当前清单出现变动时停止旧批次，按最新结果验证。
- 移除：在用户看过并明确确认目标行后，重读清单与 JSON。用 removal_registry.py add <现有JSON> <目标完整26列数组JSON> --database-id 实际ID 生成新 JSON；按 library/drive/replace_drive_file.py prepare --node-id 固定专用节点，校验 baseline 的哈希及版本与刚才读取一致后写入 edit_path，commit --work-dir 实际目录并重读真实节点/version/content。并发状态不确定或断线则暂停查明，不重复覆盖。只有已确认每个目标摘要持久写入成功后，才按 records.md 移除具体 CSV 行。JSON 写成而 CSV 移除失败：保留标记、保留原件，核实真实行后在同一已确认范围重试移除或报告；不自动撤销标记。
- 恢复：客户明确指定已移除合同、重读PDF并校验完整26列，确认恢复对象。保留原 JSON；先用 helper restore 仅在临时副本移除此合同摘要，对照全部真实记录校验指定候选（不是对所有合同放行）。确认仍未登记才写入该行；实际重读验证已登记后才按上述 private drive 版本流程提交仅删除指定摘要的新 JSON。若已登记（此前恢复部分完成），核实与该合同完全一致后只清理指定摘要；不重复写行。任一步失败先查实际结果，不盲重试。不同合同的摘要一律保留。
- 修复/迁移：不得因换表而丢弃移除历史。检查旧 JSON，明确授权另建候选并保留所有旧摘要，绑定新实际ID；旧清单和旧 JSON 不覆盖。
- 并发：只串行处理单个家庭工作台的写入；平台如果无法确认当前节点、版本或实际写入结果，停止并报告。禁止把普通工作台数据文件当成本专用 JSON 替换或自行删除。
