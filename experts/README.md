# experts

专家目录：每款专家只有一个当前推荐发布入口；版本目录独立归档。

- [家庭保险大管家 · V2.3.8](./my-policy-keeper/)（后台审核提交版，未确认上架）
- [版本历史](./my-policy-keeper/history.html)

```
experts/<expert-name>/index.html               # 稳定展示入口
experts/<expert-name>/versions/v<version>/      # 冻结的版本目录
├── README.md
├── demo.html
├── <expert-name>.zip
├── source/
└── workbench-release.json                     # 如该专家提供工作台更新
```

英文小写 + 短横线命名。新版本确认上架后才更新稳定入口和正式远端更新清单，保持历史版本不变，Git Tag 和 GitHub Release 记录公测或正式基线。

只保留审核提交/实际已上架版本所需真实外链文件和必要依赖；不在旧路径开发。V2.3.8 为提交审核基线，V2.3.10 仅开发归档；旧目录只保留 V2.3.8 Demo 与其引用的 V2.3.2 头像。统一素材位于仓库 assets/，新远端模板位于专家 templates/。
