# workbuddy-hub

WorkBuddy 个人资源库：集中存放我自建的专家、技能、应用与连接器配置。

## 目录结构

| 目录 | 放什么 | 命名方式 |
|---|---|---|
| `experts/` | 专家包（一个专家一个目录） | 英文小写 + 短横线，如 `policy-keeper` |
| `skills/` | 独立技能（一个技能一个目录） | 同上 |
| `apps/` | 应用 / 页面源码 | 同上 |
| `connectors/` | 连接器配置与脚本（可选） | 同上 |

## 已收录（当前推荐发布）

| 分类 | 项目 | 入口 | 演示 |
|---|---|---|---|
| `experts/` | 家庭保险大管家 · V2.3.8（已提交后台评审，未确认上架） | [专家入口](./experts/my-policy-keeper/) | [交互演示](./experts/my-policy-keeper/templates/2027-01-01.2/demo.html) |

- [在线专家入口](https://workbuddy-hub.pages.dev/experts/my-policy-keeper/)
- [审核提交专家包](./experts/my-policy-keeper/versions/v2.3.8/my-policy-keeper.zip)
- [版本历史](./experts/my-policy-keeper/history.html)：历史代码、演示和安装包归档，不作为推荐入口。

## 版本管理

- 每款专家固定一个公开入口 `experts/<expert-name>/index.html`，只推荐当前发布版。
- 发布时建立独立版本目录 `experts/<expert-name>/versions/v<version>/`，冻结已发布文件并使用带专家名的 Git Tag 与 GitHub Release 保存基线；测试版标为 Pre-release。
- 历史开发者测试基线：`my-policy-keeper-v2.3.10-beta.1`，模板 `2027-01-01.2`；旧公测基线 V2.3.2 保持独立归档。本次不代表市场审核通过。
- 新专家包经 WorkBuddy 后台审核并确认上架后，才切换当前推荐安装入口；独立兼容 UI 更新经用户明确批准和现有安全、契约、平台要求验证后可切换固定远端模板清单；历史版本仅在专家内部 versions/ 和 Git 中归档。固定入口只存放导航与介绍，不存放历史或重复专家包。不静默覆盖已发布专家包。

## 约定

- 开发与发布规范见 [AGENTS.md](./AGENTS.md)。公共素材见 [assets/](./assets/README.md)，远端模板各自放在专家 templates/。

- 目录名一律英文小写、短横线分词；中文名写在各自的 `README.md` 或元数据里。
- 每个子项目录自带一个 `README.md`，说明用途、入口和用法。
- 不提交任何密钥、令牌，以及身份证号、保单等敏感信息。

## 专家开发与兼容目录
- 每个专家的开发源码、测试、项目设计规范都在同一个 `experts/<expert-name>/`；正式/保留测试版本在 `versions/`。日常开发使用Git分支和提交，不再新增顶层版本目录。
- 只保留实际审核提交/已上架版本使用的旧路径真实静态目录及其必要资源；未上架版本不保留独立远端更新目录。已上架版本的依赖在下次上架前保持可用，不改动其内容哈希。旧固定发布清单 `experts/my-policy-keeper-workbench-release.json` 继续服务已安装专家，禁止HTTP跳转。
- 公共仓库不上传私有保单、运营审核记录、密钥和未确认素材。
- 当前固定发布清单通过 V2.3.8 兼容 URL 提供模板 2027-01-01.2（独立 UI 更新）；V2.3.8 专家包仍为审核提交基线，未确认上架；V2.3.10 专家包仅开发归档，不通过固定清单分发。旧地址兼容层仅留两项文件：V2.3.8 的 Demo 与 V2.3.2 硬编码头像；固定发布清单不变。规范化素材与模板目录已建立，新专家版本采用新路径。
