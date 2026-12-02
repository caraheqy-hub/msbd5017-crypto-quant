# Windows 清理修复补充包

本包仅包含额外五文件修复；不替换上一级 Qiyuan 的 12 文件补丁、ZIP 或清单。

## 应用顺序

在独立完整官方 checkout 中固定 `5000407e138e3d38bfa98f3318e02dd4fdbcaa17`，依次执行（路径替换为主项目路径）：

```powershell
git apply --check /path/to/vendor/argo-fixes/argo-fixes.patch
git apply /path/to/vendor/argo-fixes/argo-fixes.patch
git apply --check /path/to/vendor/argo-fixes/windows-cleanup-20261130/windows-cleanup.patch
git apply /path/to/vendor/argo-fixes/windows-cleanup-20261130/windows-cleanup.patch
```

`manifest.json` 记录基线、补丁摘要及五文件基线／当前字节摘要。补丁统一按 Git diff 生成，checkout 的 CRLF/LF 可能使应用后的字节摘要不同；核对清单时须保留此区别，不宣称字节完全一致。

本次在独立 Git 目录提取基线涉及文件，顺序执行两补丁的 check 和实际 apply，17 文件统一 LF 后全部与本地 Argo 一致。结果见 `docs/evidence/step0-20261202/patch-validation.json`。该验证不是新完整构建或新 Go 测试。

五文件用途：generate 测试退出临时工作目录后清理；logger 释放／替换文件句柄并恢复 console logger及回归测试；live Run 结束关闭日志及对应测试。

历史完整 Go 测试已通过，但三案例重跑使用清理修复前可执行文件；不得沿用其二进制摘要代表最终源码构建。详见本次证据目录。
