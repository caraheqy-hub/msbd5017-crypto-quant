# Step 3B 最终小范围收口证据

- `research-provenance.json`：Record #12 清单直接关联的研究来源与派生展示边界；竞品依据摘要。
- `protected-files.json`：96 个受保护文件原始 SHA-256 不变。
- `public-assets.json`：公开 20 文件、网站 ZIP 摘要及大小、公开帮助与成交数据边界检查。
- `python-regression.log`：本次 56 测试通过；内部负例的 failed 输出为预期测试场景。
- `browser-tests.json`：本地预览 19 检查，真实目录 48/48、0 上传与交易。
- `browser-live-rpc.json`：本次实际浏览器 localhost HTTPS/CORS 只读查询 MATCH。
- `public-preview/public-browser-tests.json`：公开导航、Help、Quick Start、无成交数据和移动检查。
- `public-preview/*-public-desktop.png` / `*-public-mobile.png`：五主页面加 Help 的真实截图。
- `public-preview/contact-*.png`：助手目视复核使用的真实截图缩略汇总。

此前主要人工验收结果记录于中文新手指南附录；本次助手目视截图复核不冒充用户实体手机验收。
核验 15 项测试的输出见原 Step 3B 证据中的 verification-tests.json，本次重跑仍全部通过。
本次没有真实登记交易、部署、推送或回测重跑。
