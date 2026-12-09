"""Build and validate the IEEE course report; no model inference is run."""
import hashlib
import json
from pathlib import Path
import re
import shutil
import subprocess
import sys

from pypdf import PdfReader

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
STEM = "Team_5__Terry_Su__Simon_Kang__Kyle_Wang__Mark_Hu"
subprocess.run([sys.executable, str(HERE / "make_figures.py")], check=True, cwd=ROOT)
for i, command in enumerate((
    ["pdflatex", "-interaction=nonstopmode", "-halt-on-error", "main.tex"],
    ["bibtex", "main"],
    ["pdflatex", "-interaction=nonstopmode", "-halt-on-error", "main.tex"],
    ["pdflatex", "-interaction=nonstopmode", "-halt-on-error", "main.tex"],
)):
    result = subprocess.run(command, cwd=HERE, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
    (HERE / f"build_{i}.log").write_bytes(result.stdout)
    if result.returncode:
        sys.stdout.buffer.write(result.stdout)
        raise SystemExit(result.returncode)
source = (HERE / "main.tex").read_text(encoding="utf-8")
abstract = re.search(r"\\begin\{abstract\}(.*?)\\end\{abstract\}", source, re.S).group(1)
abstract = abstract.replace(r"\times", " times ").replace(r"\%", "%")
abstract = re.sub(r"\\[A-Za-z]+|[{}$]", "", abstract)
word_count = len(abstract.split())
assert word_count <= 150, word_count
pdf = PdfReader(HERE / "main.pdf")
texts = [p.extract_text() for p in pdf.pages]
ref_page = next(i+1 for i, t in enumerate(texts) if re.search(r"\bREFERENCES\b", t))
supp_page = next(i+1 for i, t in enumerate(texts) if "SUPPLEMENT:" in t)
assert ref_page == 4, f"Expected 3 main pages, references start on {ref_page}"
assert supp_page > ref_page
assert all(abs(float(p.mediabox.width)-612)<.1 and abs(float(p.mediabox.height)-792)<.1 for p in pdf.pages)
main_text = "\n".join(texts[:3])
for term in ("Abstract", "INTRODUCTION", "APPROACH", "IMPLEMENTATION", "RESULTS",
             "RELATED WORK", "CONCLUSION", "TEAM CONTRIBUTION STATEMENT"):
    assert re.sub(r"\W", "", term).lower() in re.sub(r"\W", "", main_text).lower(), term
log = (HERE / "main.log").read_text(errors="replace")
assert "Overfull" not in log
assert "undefined" not in log.lower()
dest = ROOT / "output/pdf" / (STEM + ".pdf")
dest.parent.mkdir(parents=True, exist_ok=True)
shutil.copyfile(HERE / "main.pdf", dest)
audit = {"status": "passed", "format": "IEEEtran conference, letterpaper, 10pt, two columns",
         "main_pages": ref_page-1, "reference_pages": supp_page-ref_page,
         "supplement_pages": len(texts)-supp_page+1, "total_pages": len(texts),
         "abstract_words": word_count, "page_size_points": [612, 792],
         "overfull_boxes": 0, "undefined_references": 0,
         "pdf": dest.relative_to(ROOT).as_posix(),
         "sha256": hashlib.sha256(dest.read_bytes()).hexdigest()}
(HERE / "format_audit.json").write_text(json.dumps(audit, indent=2)+"\n")
print(json.dumps(audit, indent=2))
