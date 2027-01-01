# 开发与发布
- 开发源码：source/my-policy-keeper/；源模板为 skills/policy-keeper/assets/demo-index.html，开发预览 demo.html。项目规范 DESIGN.md，共享规范 ../../design-system/anma/LATEST.json。
- 日常开发使用Git分支和提交；源码、预览、MANIFEST 与版本核对完成后运行 build_local.py 及 tests/ 下五组回归。build/ 为本地生成，不发布。
- 每次冻结版本放 versions/vX.Y.Z/，独立源码/ZIP/Demo/说明/发布清单与测试记录，归档 Git tag。只有当前审核提交/已上架版本的机器依赖及必要共享资源保留真实静态旧路径，字节和哈希一致；未上架开发版本仅版本归档。
- 新发布前版本递增且明确后台审核版和工作台模板测试版；当前 V2.3.8 是审核提交版，V2.3.10 专家包仅开发归档；2027-01-01.2 仅独立远端 UI 模板经 Chris 明确批准发布。项目内 workbench-release.json 用于开发验证；根固定更新清单指向 V2.3.8 兼容 URL 的最新已批准模板。
- 现有上架版本使用的地址必须保持实际可达；准备新专家包版本时先核对依赖、官方预检、测试和确认上架，再同步安装入口；独立兼容 UI 模板更新则同步校验清单，之后才移除已无依赖的旧目录。用户统一约定见仓库 AGENTS.md；静态素材 assets/anma/ 独立版本，正式远端模板 templates/YYYY-MM-DD.N/ 独立版本。当前兼容层仅保留 V2.3.8 Demo 单文件及其硬编码 V2.3.2 头像单文件路径；未上架版本不保留旧外链。不得用重定向或代理替代真实资源。
