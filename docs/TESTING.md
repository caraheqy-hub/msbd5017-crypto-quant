# 精简交接的测试与夹具

本分支只带代码和必要夹具，不上传整套历史截图、运行日志和完整交付包。本文记录实际检查摘要；原始本轮日志保留在本机 build 目录。

## 标准回归

在仓库根目录，按 README 安装 Python 和 JavaScript 依赖后：

```powershell
.\.venv\Scripts\python.exe -m unittest discover -s final_project -p 'test_*.py'
bun run build
bun run typecheck
bun run test
```

Python 单元/集成测试生成自己的隔离运行和交付夹具；Proof 下载及版本绑定测试不要求私有的 Record #13 运行库。模拟 Proof 仅用于本地绑定边界测试，不是链上成功证据。

`test/fixtures/batch-delivery-manifest.json` 是原 #12 清单的固定字节测试夹具，只含声明路径和摘要，不包含其研究文件。本地模拟链测试用它检验原承诺，不修改生产核验算法或正式原件。需要私有真实 #13 ZIP 的模拟链验收案例，在该目录缺失时会明确跳过；不能把跳过说成通过。

现有配置按严格原字节哈希审核来源。新检出中 review_workflow.py、requirements-demo.txt、audit-tools.ts、delivery-tools.ts、verify-delivery.ts 需要 CRLF 才匹配原有基线；.gitattributes 已明确固定这 5 项。已验证这些字节的 SHA-256 正好等于既有批准值，未更改校验规则或批准任意新版本。

## 真实 Record #13 接收审核（另行授权材料）

向审核者受控提供原 ZIP 和对应 Proof，不提供私钥或原始研究目录。解压后在审核员工作台选择目录＋Proof，手动摘要留空，预期文件/复算/链核验分别通过，168 笔成交、1765 日 NAV 匹配，历史来源仍未认证。

没有 Proof 时应显示未建立登记事实；网络不可用与摘要不一致分别报告。异常实验只用副本，不能改正式交付。完整本地版本此前已经完成该真实验收；本分支若未实际读链，不冒称刚刚读链成功。

## 网站测试

web/argo-research-audit 下测试保留代码，默认结果输出到忽略的 build/qa/website。完整网站导出和浏览器测试还需授权的 #12 冻结材料及本机浏览器，不是干净源码单元测试的前提，也不会默认将内部 preview 发布公网。

旧本地工作台的历史演示浏览器脚本依赖多份私有 Run/Analysis 和保存的截图样例，留在本机完整分支，不加入精简候选。原生文件选择和完整双语流程可由双方在正式 8765 工作台手工验收。

## 本次精简分支实际结果

2026-12-03，在独立精简工作目录中实际执行：

- Python：104 项全部通过。
- Bun frozen-lockfile 安装、Hardhat 编译和 TypeScript 类型检查通过。
- 合约及 TypeScript：8 项 Solidity＋12 项 Mocha 通过；1 项依赖私有真实 ZIP 的模拟链测试明确跳过（Hardhat 总结显示 21，包含该跳过项，实际通过 20）。模拟链测试不发送 Chainlab 交易。
- 网站浏览器测试脚本语法检查通过；本次未重复完整网站浏览器验收。
- 使用另行提供的原始 MA60 ZIP，在精简目录解压后，仅传目录与正式 Proof、不传手工可信摘要，实际完成接收方独立审核：文件、元数据、诊断、复算及真实 Chainlab 只读核验均通过；168 笔成交、1765 日 NAV 一致，freshness=current，errors=[]。来源身份继续 unknown/unverified。
- 对照既有保护清单，原工作目录 2744 项受保护文件 SHA-256 全部未变。
- 新增/修改候选文件未检出个人电脑绝对路径或密钥格式命中；Qiyuan 新增文件保持原样。此前 master 已有的历史文档和研究源码不在此次清理中改写。

测试完整日志与接收审核记录仅保留本机 build 目录，不纳入 Git。Python 测试使用本机已有数值依赖环境，Node 依赖在精简目录独立安装；这不是全新 Windows 或跨电脑安装验收。真实读链只代表执行时的网络观察，不保证后续 RPC 一直可用。
