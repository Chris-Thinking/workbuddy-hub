# 开发与发布
- 开发源码：source/my-policy-keeper/；源模板为 skills/policy-keeper/assets/demo-index.html，开发预览 demo.html。项目规范 DESIGN.md，共享规范 ../../design-system/anma/LATEST.json。
- 日常开发使用Git分支和提交；源码、预览、MANIFEST 与版本核对完成后运行 build_local.py 及 tests/ 下五组回归。build/ 为本地生成，不发布。
- 每次冻结版本放 versions/vX.Y.Z/，独立源码/ZIP/Demo/说明/发布清单与测试记录，归档 Git tag。固定对外旧路径保留真实静态内容，所有机读外链的字节及哈希一致，现有专家不需更新 URL 白名单。
- 新发布前版本递增且明确后台审核版和工作台模板测试版；案例：后台提交 V2.3.8，工作台更新测试 V2.3.10 / 模板 2027-01-01.2。
- 旧地址兼容副本不能通过重构随意改动。未来发布新版本时，在必要时生成最小真实兼容目录（Demo/ZIP/已引用资源）并同步固定更新清单；不设301/302或200代理，除非以后用户单独批准且旧专家实测兼容。
