# experts

专家目录：每款专家只有一个当前推荐发布入口；版本目录独立归档。

- [家庭保险大管家 · V2.3.10 Beta 1](./my-policy-keeper/)（工作台更新测试候选，未提交市场审核）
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

英文小写 + 短横线命名。发布新版本时更新稳定入口和专家目录，保持历史版本不变，Git Tag 和 GitHub Release 记录公测或正式基线。

旧版根路径作为真实静态兼容目录保留。不在旧路径开发；V2.3.8 为提交审核基线，V2.3.10 为工作台更新测试候选。
