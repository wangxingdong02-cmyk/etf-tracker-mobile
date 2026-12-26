#!/usr/bin/env python3
"""Create V2.1 deployable site from generated pages, without modifying data."""
import argparse
import hashlib
import json
import re
import shutil
from pathlib import Path
from urllib.parse import quote
import research
import flow_rank
from build_gjd import render_html

ROOT = Path(__file__).resolve().parents[1]
PAGES = ROOT / "网页"
MOBILE = ROOT / "mobile"
MARK = re.compile(r"<!-- ETF MOBILE V2\.1 START -->.*?<!-- ETF MOBILE V2\.1 END -->\n?", re.S)

def asset(name):
    # Older service workers ignore query parameters. Give each build immutable asset paths.
    digest=hashlib.sha256((MOBILE/name).read_bytes()).hexdigest()[:12]
    return name.replace('.',f'.{digest}.')

def inject(path, page, prefix):
    html = MARK.sub("", path.read_text(encoding="utf-8"))
    block = f'''<!-- ETF MOBILE V2.1 START -->
<link rel="manifest" href="{prefix}manifest.webmanifest">
<link rel="apple-touch-icon" href="{prefix}icon-180.png">
<meta name="apple-mobile-web-app-capable" content="yes">
<meta name="apple-mobile-web-app-status-bar-style" content="default">
<meta name="theme-color" content="#0969da">
<link rel="stylesheet" href="{prefix}{asset('mobile.css')}">
<script defer src="{prefix}{asset('mobile.js')}" data-page="{page}"></script>
<!-- ETF MOBILE V2.1 END -->'''
    if "</head>" not in html:
        raise ValueError(f"HTML missing head: {path}")
    path.write_text(html.replace("</head>", block+"\n</head>", 1), encoding="utf-8")

def assemble(output, previous=None):
    output = output.resolve()
    previous = previous.resolve() if previous else None
    # Guard against overwriting the source, previous snapshot or arbitrary folder.
    if output in (ROOT, PAGES, MOBILE, previous) or output == ROOT.parent or output in ROOT.parents or PAGES in output.parents or MOBILE in output.parents:
        raise ValueError("Unsafe output directory")
    if output.exists():
        if not (output / ".etf-build").is_file():
            raise ValueError("Output exists without .etf-build marker; choose a new directory")
        shutil.rmtree(output)
    output.mkdir(parents=True)
    (output / ".etf-build").touch()
    shutil.copy2(PAGES / "index.html", output / "index.html")
    library=PAGES/'echarts.min.js'
    if hashlib.sha256(library.read_bytes()).hexdigest()!='42f8329d989b6f6539dd2b15bbdf0d82025762ac112fbb60dc57b27d7bcf3946':
        raise ValueError('ECharts file differs from original V2.0 package')
    for name, page in [("国家队站","gjd"),("行业站","industry")]:
        source = PAGES / name
        if not (source / "index.html").is_file() and previous:
            source = previous / name
        if not (source / "index.html").is_file():
            raise FileNotFoundError(f"Missing {name}: build both sites or restore previous snapshot")
        shutil.copytree(source, output / name)
        if page == "gjd" and source != PAGES / name:
            # Fallback must retain the previous data, but use the current chart renderer.
            old = (source / "index.html").read_text(encoding="utf-8")
            match = re.search(r'<script type="application/json" id="data-json">.*?</script>', old, re.S)
            if not match:
                raise ValueError("National snapshot missing embedded data")
            (output/name/"index.html").write_text(
                render_html().replace("<!--DATAJSON-->", match.group(0)), encoding="utf-8")
        shutil.copy2(library,output/name/"echarts.min.js")
        if page == "industry":
            mapping = json.loads((ROOT / "scripts/mapping_final.json").read_text(encoding="utf-8"))
            if not all((output/name/"charts"/(cid+".js")).is_file() for cid in mapping):
                raise FileNotFoundError("Industry snapshot missing one or more category shards")
        inject(output/name/"index.html",page,"../")
    inject(output/"index.html","home","./")
    for name in ("mobile.css","mobile.js","manifest.webmanifest","icon-180.png","icon-192.png","icon-512.png"):
        shutil.copy2(MOBILE/name,output/name)
    for name in ('mobile.css','mobile.js'):
        shutil.copy2(MOBILE/name,output/asset(name))
    # Preserve the old link as a normal browsing page. Fullscreen is user-initiated only.
    wide=output/'wide'
    wide.mkdir()
    national=(output/'国家队站/index.html').read_text(encoding='utf-8')
    (wide/'index.html').write_text(national,encoding='utf-8')
    (output/'manual-landscape.txt').write_text('Landscape opens on user click only.\n',encoding='utf-8')
    shutil.copy2(library,wide/'echarts.min.js')
    # New direct URL: older service workers do not have this route in their snapshot,
    # so even a phone stuck on a previous release can fetch the corrected page online.
    current=output/'national-current'
    current.mkdir()
    (current/'index.html').write_text(national,encoding='utf-8')
    shutil.copy2(library,current/'echarts.min.js')
    dest = output/'research'
    shutil.copytree(MOBILE/'research',dest)
    for source in [ROOT/'supplement.json', previous/'research/supplement.json' if previous else None]:
        if source and source.is_file():
            shutil.copy2(source,dest/'supplement.json')
            break
    research.build(dest)
    inject(dest/'index.html','research','../')
    flows = output/'fund-flows'
    shutil.copytree(MOBILE/'flows',flows)
    flow_rank.build(flows)
    inject(flows/'index.html','flows','../')
    files = [{"path":quote(p.relative_to(output).as_posix()),"sha256":hashlib.sha256(p.read_bytes()).hexdigest()}
             for p in sorted(output.rglob("*")) if p.is_file() and not p.name.startswith(".")]
    template=(MOBILE/"sw.template.js").read_text(encoding="utf-8")
    release=hashlib.sha256((template+json.dumps(files,sort_keys=True)).encode()).hexdigest()[:24]
    (output/"sw.js").write_text(template.replace("__RELEASE__",json.dumps(release)).replace("__FILES__",json.dumps(files)),encoding="utf-8")
    print(f"V3.1 release {release}: {len(files)} verified cache entries; {sum(p.stat().st_size for p in output.rglob('*') if p.is_file()):,} bytes")

if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("--output",type=Path,default=ROOT/"site")
    parser.add_argument("--previous",type=Path,default=ROOT/"site_prev")
    args=parser.parse_args()
    assemble(args.output,args.previous)
