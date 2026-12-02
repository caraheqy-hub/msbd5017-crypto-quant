# Step 0 基线证据（2026-12-02）

## 本次实际执行

- 来源测试：3 通过；workflow：16 通过；server：5 通过。
- 三案例六项来源检查：全部通过。
- 原有 replay_check 在独立 UUID 输入目录执行 Python：三案例 730 笔通过；完整结果见 isolated-replay.log。
- Hardhat build：退出 0；模拟链测试 8 Solidity + 7 Mocha 通过，不连接 Chainlab。
- typecheck 初次误扫 build 内第三方 Go 缓存，退出 2；仅补 tsconfig 生成目录排除后退出 0。
- 两补丁在隔离基线文件目录实际应用并核对：17 文件统一行尾一致，非完整重新构建。
- protected-files.json：六份包／proof 测试前后 SHA-256 全部不变。

所有日志均为本次执行，historical/ 除外。环境版本见 environment.json；Python 命令和退出码见 tests.json。未执行真实交易、部署或完整 Go 重测。

## 历史证据

historical/ 原样复制自 build/argo-review，原始摘要及复制文件哈希见 historical-index.json。里面的绝对路径是历史环境定位，不是可移植启动入口。

- 三案例重跑：168/390/172 共 730 笔、1765 日，交易语义、NAV 和 Merkle roots 对齐；Parquet 字节可能不同。
- Windows 修复后完整 Go 测试：退出 0；45 包通过，8 包 skip；1866 pass 事件含父 suite；2 个既有测试自行跳过。
- Go 1.26.2、Windows amd64、MSYS2 UCRT GCC 14.2.0-3。曾出现其他 GCC 与 DuckDB 链接不兼容。
- 历史关键包摘要早于完整测试，里面 full_suite_run=false 不代表后续没跑。
- 三案例使用清理修复前 executable；当前五文件修复有完整 Go 测试证据，但没有最终 executable 的新三案例重跑。
- 不涵盖 Swift/macOS、race、生产网络或独立现实发布者身份。

## 文件与依赖检查

review-files-check.json 记录七个现有未跟踪文件指纹及绝对路径／常见密钥模式扫描；无命中。该扫描不是整个仓库的秘密审计。源文件均未修改。
服务标准库；复算使用 requirements.txt；图表使用 requirements-demo.txt；链工具使用 package.json + bun.lock。复算参数文件部分扩展名为 YAML 实际用 JSON 解析，是现有格式约定。

当前隔离复算依赖本机已有 venv；跨电脑按声明安装，不复制 build 虚拟环境。网页没有使用本机硬编码路径；历史包的 source_run/commit 是声明，不能作为新构建身份。
