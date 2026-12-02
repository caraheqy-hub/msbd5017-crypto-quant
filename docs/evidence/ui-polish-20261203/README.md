# 小范围视觉收口

修改 `final_project/workbench.html`、`workbench.css`、`workbench.js`。

- 移除顶部公网提示和可见版本号、侧栏旧工作台链接及旁注；旧历史入口路由仍保留，不删除材料。
- 简化角色切换、侧栏、标题、按钮、表格和边框，调整移动布局。
- 未选择运行时不显示导入历史；所有业务动作和审核结论保持原有实现。

正式 8765 浏览器检查：红框元素不再可见；双语切换和导航正常；真实运行及现有诊断数据可读取；390px 中英文没有整页横向溢出，无 JS 异常。纯 UI 改动没有重复运行完整回归或发送交易。

[中文首页](empty-zh.png) / [英文首页](empty-en.png) / [选择运行](selected-zh.png) / [诊断](diagnostics-zh.png) / [审核员](reviewer-en.png) / [中文移动](mobile-zh.png) / [英文移动](mobile-en.png)

3260 个受保护基线文件 SHA-256 保持不变，见 protected-check.json。
