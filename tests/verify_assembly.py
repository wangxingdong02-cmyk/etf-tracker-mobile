"""Run after generators + assemble_site in a disposable project copy."""
from pathlib import Path
import sys
import tempfile
import shutil
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"scripts"))
from assemble_site import ROOT, MARK, assemble
for name in ("国家队站","行业站"):
    raw=ROOT/"网页"/name
    built=ROOT/"site"/name
    assert MARK.sub("",(built/"index.html").read_text(encoding="utf-8"))==(raw/"index.html").read_text(encoding="utf-8")
    for p in raw.rglob("*.js"):
        assert p.read_bytes()==(built/p.relative_to(raw)).read_bytes()
print("Original generated HTML (except inserted PWA head block) and JS: unchanged")
with tempfile.TemporaryDirectory() as tmp:
    folder=Path(tmp)
    industry=ROOT/"网页"/"行业站"
    saved=folder/"industry_saved"
    assert industry.is_dir()
    shutil.move(industry,saved)
    try:
        assemble(folder/"fallback",ROOT/"site")
        assert (folder/"fallback/行业站/index.html").read_bytes()==(ROOT/"site/行业站/index.html").read_bytes()
        assert (folder/"fallback/sw.js").read_bytes()==(ROOT/"site/sw.js").read_bytes()
        print("Previous snapshot fallback and deterministic reassembly: PASS")
    finally:
        shutil.move(saved,industry)
