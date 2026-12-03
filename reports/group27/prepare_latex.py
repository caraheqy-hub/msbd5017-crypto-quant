"""Convert the collaborative Markdown into a self-contained LaTeX project."""
from pathlib import Path
import hashlib
import re
import shutil

HERE=Path(__file__).resolve().parent
SOURCE=HERE/"Group27_终期技术报告_协作稿_20261204.md"
PROJECT=HERE/"latex"

PREAMBLE=r"""% !TeX program = xelatex
\documentclass[11pt,a4paper]{article}
\usepackage[margin=23mm,headheight=15pt]{geometry}
\usepackage{fontspec}
\usepackage{xeCJK}
% Fonts distributed with TeX Live; compile with XeLaTeX.
\setmainfont{lmroman10-regular.otf}[
  BoldFont=lmroman10-bold.otf,
  ItalicFont=lmroman10-italic.otf,
  BoldItalicFont=lmroman10-bolditalic.otf]
\setsansfont{lmsans10-regular.otf}[
  BoldFont=lmsans10-bold.otf,
  ItalicFont=lmsans10-oblique.otf]
\setmonofont{lmmono10-regular.otf}[Scale=MatchLowercase]
\setCJKmainfont{FandolSong-Regular.otf}[
  BoldFont=FandolSong-Bold.otf,
  ItalicFont=FandolKai-Regular.otf]
\setCJKsansfont{FandolHei-Regular.otf}[BoldFont=FandolHei-Bold.otf]
\setCJKmonofont{FandolFang-Regular.otf}
\usepackage{graphicx,array,longtable,booktabs}
\usepackage[table]{xcolor}
\usepackage{caption,float,fvextra,fancyhdr}
\usepackage{tikz}
\usetikzlibrary{arrows.meta,positioning}
\usepackage[unicode,colorlinks=true,linkcolor=black,urlcolor=blue!45!black]{hyperref}
\hypersetup{pdftitle={Argo 加密策略研究与审核工作台},pdfauthor={HE Qiyuan and ZHANG Xinyue}}
\usepackage{bookmark}
\setlength{\parindent}{0pt}
\setlength{\parskip}{6pt}
\linespread{1.15}
\setlength{\emergencystretch}{4em}
\clubpenalty=10000
\widowpenalty=10000
\displaywidowpenalty=10000
\setlength{\tabcolsep}{5pt}
\renewcommand{\arraystretch}{1.3}
\arrayrulecolor{gray!45}
\setcounter{secnumdepth}{0}
\setcounter{tocdepth}{2}
\renewcommand{\contentsname}{目录与章节分工}
\renewcommand{\figurename}{图}
\captionsetup{font=small,labelfont=bf,justification=raggedright,singlelinecheck=false}
\pagestyle{fancy}
\fancyhf{}
\fancyhead[L]{\small MSBD5017 \quad Group 27}
\fancyhead[R]{\small 小组报告协作稿}
\fancyfoot[L]{\scriptsize HE Qiyuan / ZHANG Xinyue}
\fancyfoot[R]{\thepage}
\renewcommand{\headrulewidth}{0.3pt}
\Urlmuskip=0mu plus 1mu
\begin{document}
"""


def esc(t):
    t=t.replace("−","-")
    return "".join({"\\":r"\textbackslash{}","&":r"\&","%":r"\%","$":r"\$","#":r"\#","_":r"\_","{":r"\{","}":r"\}","~":r"\textasciitilde{}","^":r"\textasciicircum{}"}.get(c,c) for c in t)


def inline(t):
    pattern=r"(\[[^\]]+\]\(https?://[^\s)]+\)|\*\*.+?\*\*|`[^`]+`|https?://[^\s\u3002\uff0c\uff1b\uff09]+|[A-Za-z0-9_.-]+(?:/[A-Za-z0-9_.-]+)+)"
    pieces=re.split(pattern,t);out=[]
    for part in pieces:
        link=re.fullmatch(r"\[([^\]]+)\]\((https?://[^\s)]+)\)",part)
        if link:out.append(r"\href{"+link[2]+"}{"+esc(link[1])+"}")
        elif part.startswith("**") and part.endswith("**"):out.append(r"\textbf{"+esc(part[2:-2])+"}")
        elif part.startswith("`") and part.endswith("`"):out.append(r"\nolinkurl{"+part[1:-1]+"}")
        elif part.startswith(("http://","https://")):out.append(r"\url{"+part+"}")
        elif re.fullmatch(r"[A-Za-z0-9_.-]+(?:/[A-Za-z0-9_.-]+)+",part):out.append(r"\nolinkurl{"+part+"}")
        else:out.append(esc(part))
    return "".join(out)


def owner(title):
    if title.startswith("1.5"):return "共同确认"
    if title.startswith(("1.","2.")):return "Qiyuan主写"
    if title.startswith(("3.10","3.11","3.12","3.1 ","3.2 ","3.4 ","3.9 ")):return "Xinyue修改初稿"
    if title.startswith(("3.3 ","3.13")):return "共同复核"
    if title.startswith(("3.5","3.6","3.7","3.8","3.14")):return "Qiyuan主写"
    if title.startswith("5.4"):return "Qiyuan主写"
    if title.startswith("5."):return "Xinyue核对初稿"
    if title.startswith("II "):return "Qiyuan主写"
    return ""


def heading(level,title):
    role=owner(title)
    shown=esc(title)
    toc_title=title.replace("　Xinyue初稿","").replace("　共同复核","").replace("　共同完善","")
    toc=esc(toc_title)+(r"\quad ["+esc(role)+"]" if role else "")
    cmd="section" if level==2 else "subsection"
    return "\\"+cmd+"*{"+shown+"}\n\\addcontentsline{toc}{"+cmd+"}{"+toc+"}\n"


def render_table(rows):
    cells=[[x.strip() for x in row.strip().strip("|").split("|")] for row in rows]
    cells=[row for row in cells if not all(re.fullmatch(r":?-+:?",c) for c in row)]
    n=len(cells[0]);scores=[max(len(row[i]) for row in cells) for i in range(n)]
    if n==5:weights=[1.5,1.5,1,1,1]
    elif n==4:weights=[1.2,1.1,2.0,1.8]
    elif n==3:weights=[1.1,2.25,2]
    else:weights=[1]*n
    fractions=[w/sum(weights) for w in weights]
    widths=[f">{{\\raggedright\\arraybackslash}}p{{\\dimexpr {f:.5f}\\linewidth-2\\tabcolsep-1.6\\arrayrulewidth\\relax}}" for f in fractions]
    head=r"\rowcolor{blue!7}"+" & ".join(r"\textbf{"+inline(x)+"}" for x in cells[0])+r" \\ \hline"
    short=len(cells)<=10
    if short:
        out=[r"\begin{table}[H]\centering\small",r"\begin{tabular}{|"+"|".join(widths)+"|}",r"\hline",head]
    else:
        out=[r"\begingroup\small",r"\begin{longtable}{|"+"|".join(widths)+"|}",r"\hline",head,r"\endfirsthead",r"\hline",head,r"\endhead"]
    for row in cells[1:]:out.append(" & ".join(inline(x) for x in row)+r" \\ \hline")
    out.extend([r"\end{tabular}",r"\end{table}"] if short else [r"\end{longtable}",r"\endgroup"])
    return "\n".join(out)+"\n"


ARCHITECTURE=r"""\begin{figure}[H]
\centering
\begin{tikzpicture}[node distance=12mm and 12mm,box/.style={draw=gray!60,fill=blue!3,rounded corners=1pt,text width=36mm,minimum height=15mm,align=center,font=\small},arr/.style={-{Stealth[length=2mm]},gray!75}]
\node[box] (argo) {Argo回测\\原始运行结果};
\node[box,right=of argo] (work) {本地工作台\\导入 分析 复算};
\node[box,right=of work] (package) {固定交付包\\材料及清单};
\node[box,below=of argo] (public) {公开研究页\\聚合结果展示};
\node[box,below=of work] (review) {接收方审核\\文件 计算 版本};
\node[box,below=of package] (chain) {链上登记\\摘要及记录};
\draw[arr] (argo)--(work);\draw[arr] (work)--(package);
\draw[arr] (work.south west)--(public.north east);
\draw[arr] (package.south west)--(review.north east);
\draw[arr] (package)--(chain);\draw[arr] (chain)--(review);
\end{tikzpicture}
\end{figure}
"""


def figure(path,caption):
    source=SOURCE.parent/path
    dest=PROJECT/"images"/source.name
    shutil.copyfile(source,dest)
    trim={
        "research-nav-drawdown.jpg":"280bp 92bp 55bp 0bp",
        "research-exposure-concentration.jpg":"295bp 197bp 70bp 65bp",
        "research-annual-state.jpg":"295bp 7bp 70bp 75bp",
    }.get(source.name)
    options=r"width=\linewidth,height=0.47\textheight,keepaspectratio"
    if trim:options+=",trim="+trim+",clip"
    caption=re.sub(r"^图\d+[\s\u3000]*","",caption)
    return "\n".join([r"\begin{figure}[H]",r"\centering",r"\includegraphics["+options+"]{images/"+dest.name+"}",r"\caption{"+inline(caption)+"}",r"\end{figure}"])+"\n"


def main():
    (PROJECT/"images").mkdir(parents=True,exist_ok=True)
    lines=SOURCE.read_text(encoding="utf-8").splitlines();out=[PREAMBLE];i=0
    while i<len(lines):
        line=lines[i].strip()
        if not line:i+=1;continue
        if line=="## 目录与章节分工":
            out.append(r"\clearpage{\small\setlength{\parskip}{0pt}\tableofcontents}\clearpage"+"\n")
            while i<len(lines) and not lines[i].startswith("## I Executive"):i+=1
            continue
        if line.startswith("# "):
            out.append(r"\thispagestyle{empty}\begin{center}\vspace*{15mm}{\LARGE\bfseries "+esc(line[2:])+r"\par}\vspace{8mm}\end{center}")
        elif line.startswith("### "):out.append(heading(3,line[4:]))
        elif line.startswith("## "):
            if line.startswith("## 附录B"):out.append(r"\clearpage")
            out.append(heading(2,line[3:]))
        elif line.startswith("```"):
            kind=line[3:];block=[];i+=1
            while i<len(lines) and not lines[i].startswith("```"):block.append(lines[i]);i+=1
            if kind=="mermaid":out.append(ARCHITECTURE)
            else:out.append(r"\begin{Verbatim}[breaklines=true,breakanywhere=true,fontsize=\small]"+"\n"+"\n".join(block)+"\n"+r"\end{Verbatim}"+"\n")
        elif line.startswith("|"):
            block=[]
            while i<len(lines) and lines[i].strip().startswith("|"):block.append(lines[i]);i+=1
            out.append(render_table(block));continue
        elif (m:=re.fullmatch(r"!\[[^\]]*\]\(([^)]+)\)",line)):
            j=i+1
            while j<len(lines) and not lines[j].strip():j+=1
            caption=lines[j] if j<len(lines) and re.match(r"图\d",lines[j]) else m[1]
            out.append(figure(m[1],caption))
            if j<len(lines) and re.match(r"图\d",lines[j]):i=j
        else:out.append(inline(line)+"\n\n")
        i+=1
    out.append(r"\end{document}"+"\n")
    (PROJECT/"main.tex").write_text("\n".join(out),encoding="utf-8",newline="\n")
    (PROJECT/"source-manifest.txt").write_text("Markdown source: "+SOURCE.name+"\nSHA-256: "+hashlib.sha256(SOURCE.read_bytes()).hexdigest()+"\n",encoding="utf-8",newline="\n")
    print(PROJECT/"main.tex")


if __name__=="__main__":main()
