"""Prepare clearly labelled excerpts of saved competitor output for the report."""
from pathlib import Path
import hashlib
import json
import shutil
from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parents[2]
HERE = Path(__file__).resolve().parent
ASSETS = HERE / "assets"
ASSETS.mkdir(exist_ok=True)


def log_figure(name, title, subtitle, content, source):
    body = ImageFont.truetype("C:/Windows/Fonts/consola.ttf", 20)
    heading = ImageFont.truetype("C:/Windows/Fonts/arialbd.ttf", 31)
    small = ImageFont.truetype("C:/Windows/Fonts/arial.ttf", 18)
    rows = content.splitlines()
    measure = ImageDraw.Draw(Image.new("RGB", (1, 1)))
    width = max(1150, int(max(measure.textlength(row, font=body) for row in rows)) + 90)
    height = 158 + len(rows)*29 + 62
    im = Image.new("RGB", (width, height), "#f5f7f8")
    d = ImageDraw.Draw(im)
    d.text((35, 22), title, font=heading, fill="#18333e")
    d.text((35, 68), subtitle, font=small, fill="#566a73")
    d.rectangle((26, 112, width-26, height-58), fill="#14242d")
    for i, row in enumerate(rows):d.text((43, 127+i*29), row, font=body, fill="#e1edf3")
    d.text((35, height-37), "Saved native output excerpt | 30 Nov 2026 | " + source.name, font=small, fill="#566a73")
    im.save(ASSETS/name)
    return dict(file=name, type="rendered original CLI output excerpt", source=str(source.relative_to(ROOT)),
                source_sha256=hashlib.sha256(source.read_bytes()).hexdigest())


def main():
    f=ROOT/"build/freqtrade-study/show.log"
    t=f.read_text(encoding="utf-8")
    start=t.index("SUMMARY METRICS")
    excerpt=t[start:].splitlines()[:20]
    freq=log_figure("freqtrade-output.png", "Freqtrade 2026.10", "MA60 | Native backtesting-show output excerpt", "\n".join(excerpt), f)
    q=ROOT/"build/quantconnect-study/group27-ma60-e7b397748a6c/console.log"
    t=q.read_text(encoding="utf-8")
    start=t.index("STATISTICS:: Total Orders")
    end=t.index("STATISTICS:: Estimated Strategy Capacity",start)
    lean=log_figure("lean-output.png", "QuantConnect LEAN local engine", "C# crypto backtest | Native statistics output excerpt", t[start:end].rstrip(), q)
    source=ROOT/"competitors/vectorbt/evidence/study-overview.png"
    shutil.copyfile(source,ASSETS/"vectorbt-study.png")
    records=[freq,lean,dict(file="vectorbt-study.png",type="project chart of actual vectorbt results",source=str(source.relative_to(ROOT)),source_sha256=hashlib.sha256(source.read_bytes()).hexdigest())]
    (ASSETS/"competitor-figure-sources.json").write_text(json.dumps(records,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
    print("Prepared",len(records),"competitor evidence figures")


if __name__=="__main__":main()
