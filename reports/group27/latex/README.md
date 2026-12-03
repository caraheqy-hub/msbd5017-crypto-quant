# Group 27 LaTeX排版工程

入口为main.tex，配图在images目录。该文件包含小组报告完整正文、自动目录、章节主写标记、表格、功能截图和参考文献。

日常修改先编辑上级目录的Markdown，再运行prepare_latex.py同步正文。独立拿到本目录时，也可以直接修改main.tex。

编译使用Tectonic或XeLaTeX。XeLaTeX连续运行两次以更新目录。当前使用TeX Live自带的Latin Modern和Fandol字体。Overleaf项目设置中将Compiler选为XeLaTeX，主文件选择main.tex；若从完整协作包导入，主文件为latex/main.tex。

源码已经通过Codex内置LaTeX编译器检查。source-manifest.txt记录本次转换所用Markdown的SHA-256。
