# Group 27 小组报告协作入口

当前共同编辑的正文是 [Group27 终期技术报告协作稿](Group27_终期技术报告_协作稿_20261204.md)。

报告用小组口吻介绍完整项目，目录标注主写和复核责任。Qiyuan部分已经写成正文并加入研究demo和竞品材料；Xinyue的技术实现、安全和工程测试已整理为初稿，接下来由她修改。

## 两人的工作与报告位置

| 成员 | 已有工作 | 主要写作位置 |
| --- | --- | --- |
| HE Qiyuan | 需求、策略与基准口径、独立复算、收益诊断、参数实验、竞品实测和报告解释 | I 1.1–1.4、II、III 3.5–3.8及3.14 |
| ZHANG Xinyue | 本地工作台、公开网站、交付与审核工程、链上集成、安全与测试 | III 3.1–3.2、3.4、3.9–3.12及V工程部分 |
| 共同 | 平台修复复核、联调、演示和贡献确认 | I 1.5、III 3.3及3.13、IV |

界面截图归Xinyue实现；Qiyuan在自己的产品章节中解释界面需求、统计口径和研究用途。

## 配图

assets中包含八幅配图：研究员和审核员工作台、公开Research的净值/回撤、仓位/集中度、年度/状态，以及Freqtrade、vectorbt、LEAN实测材料。

- Research为12月4日网页实拍区域截图。
- 本地工作台为Xinyue提供的公开ZIP内原截图。
- Freqtrade和LEAN为保存的原生命令行日志摘录图；原文字段和数值保留。
- vectorbt为已运行实验的结果图。

来源说明放在报告附录A；竞品图另有assets/competitor-figure-sources.json记录源文件摘要。

## Xinyue从哪里改

正文标注“Xinyue初稿”的章节以及附录B是修改入口。优先确认最终架构、实际构建与测试、交付包和Proof关系、可信配置、安全流程及复现步骤；补充最终版本的结果截图。

两人修改后统一1.5的贡献表、3.14的反馈进展，以及演示采用的网络与材料版本。

## Markdown与LaTeX

正文在Markdown中共同编辑，排版工程为[latex/main.tex](latex/main.tex)。LaTeX工程包含完整正文和images目录，可独立编译；目录自动生成页码，并标明各节主写责任。

修改Markdown后，在仓库根目录同步LaTeX：

```powershell
python reports/group27/prepare_latex.py
```

在Codex中打开latex目录可查看源码与PDF预览。也可以在该目录运行：

```powershell
tectonic main.tex
```

使用XeLaTeX时连续编译两次以更新目录页码。字体使用TeX Live自带的Latin Modern和Fandol，兼容本机与Overleaf。Overleaf项目的Compiler选择XeLaTeX，主文件选择latex/main.tex。版式或转换规则统一在prepare_latex.py中调整，再生成main.tex。

本次LaTeX编译已通过。报告配图包括网页实拍、本地工作台截图和竞品实验材料；修改后重新检查图、表、目录与分页。

该文档作为两人的共同底稿；课程要求每人提交自己的版本，提交时保留具体贡献表并按各自负责内容整理。
