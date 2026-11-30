# 修改后的 Argo：源码交接

这是当前本地 Go 源码相对官方基线的差异，不是整套引擎，也不是已经公开的修复分支。

- 官方基线：`5000407e138e3d38bfa98f3318e02dd4fdbcaa17`。
- `argo-fixes.patch`：12个文件的差异，包括新增专项测试。
- `changed-source.zip`：同一批修改后的源文件快照。
- `manifest.json`：基线、文件路径和逐文件 SHA-256。

来源为 `D:/argo_work/argo-trading`。旧纪要中的 `23f1418` 不应作为唯一获取入口；本次读到的本地 HEAD 仍为上述官方基线，实际文件另有修改。

## 如何获取完整工程

在独立目录克隆官方项目，固定基线，再应用本补丁。路径按自己电脑调整：

```bash
git clone https://github.com/rxtech-lab/argo-trading.git argo-group27
cd argo-group27
git switch -c group27-fixes 5000407e138e3d38bfa98f3318e02dd4fdbcaa17
git apply --check /path/to/argo-fixes.patch
git apply /path/to/argo-fixes.patch
```

本次已在隔离的基线文件上执行补丁适用性检查，通过。**这不等于新电脑构建通过，也不等于重新验证完整测试。**依赖生成、工具链和 WASM 夹具仍按官方开发流程准备。之后执行关键包测试，再做完整检查：

```bash
go test ./internal/backtest/engine/engine_v1 ./internal/indicator ./internal/utils
make -C e2e/backtest/wasm build
go test ./...
```

需安装项目要求的 Go 工具链和官方生成依赖；若缺 mocks/SDK，先按官方说明执行 setup 与 make generate。记录命令、退出码、平台、源码状态和日志，不以一条历史提交号代替构建证据。

补丁还包含 MA、WASM API 和测试调用等关联差异。不要把12个文件全部称为独立 bug；由工程复核确认需要保留的改动，再提交成可获取分支并运行测试。

## 三个工程的关系

1. `argo-group27`：Go 引擎与修复，负责真正产生交易。
2. 本协作仓库：策略快照、保存的行情/账本、Python 重放、结果诊断与审计包。
3. 同学的 Hardhat 工程：合约、部署、链上登记与验证。

仅运行协作仓库的 Python 脚本不会重新运行 Go 引擎。最终应把这三个入口接起来，并让同学在新环境复核。
