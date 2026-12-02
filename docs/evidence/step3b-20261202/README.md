# Step 3B 本次验证证据

所有结果为 2026-12-02 本机执行；没有公网发布或新链上交易。

- `verification-tests.json`：15 项核验测试；实际冻结目录 48 项文件摘要匹配；RPC mock 分支明确标注。
- `browser-tests.json`：Chrome/CDP 本地预览 19 项检查、0 未捕获异常、0 上传、0 交易。
- `browser-live-rpc.json`：真实浏览器 HTTPS/CORS 只读 Record #12 核验 MATCH；仅保留必要响应头。
- `public-preview/public-browser-tests.json`：公开构建五页、清单核验及成交数据隔离检查。
- `*-desktop.png` / `*-mobile.png`：五页真实桌面及 390px 移动端截图。
- `verification-live.png`：真实只读链核验截图；`public-preview/` 下为无成交公开构建截图。
- `python-regression.log`：56 通过；预期失败测试的内部 failed 文本不是套件失败。
- `simulated.log`：17 通过（8 Solidity + 9 Mocha）；与真实 Chainlab 分开。
- `hardhat-build.log`、`typecheck.log`：均退出 0；`site-build.log`：两种静态构建输出。
- `protected-files.json`：96 个原始受保护文件前后原字节 SHA-256 相同。
- `public-assets.json`：19 个公开文件及哈希、网站 ZIP 对照、ethers 6.17.0、公开内容边界和有限模式扫描。

审核记录本身仍是历史证据。网页的实时文件和链核验不重新执行 Python 复算。
部分回归日志中的个人临时目录已替换为 `<isolated-test-temp>`，测试结果未改动。
图片为本机实拍，不是设计稿；本机隔离测试不等于跨电脑或公网验收。
