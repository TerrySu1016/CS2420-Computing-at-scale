"""Package the narrative revision alongside the unchanged original release."""

import hashlib
import json
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent.parent
original = ROOT / 'output/OneShot_CC_Research_Package_2026-11-24.zip'
destination = ROOT / 'output/OneShot_CC_Quality_Focus_Package_2026-11-24.zip'

with ZipFile(original) as archive:
    assert archive.testzip() is None
    members = {name: archive.read(name) for name in archive.namelist()}

# Confirm that the revision has not changed either original deliverable.
for name in (
    'paper/oneshot_cc_20261124/paper.tex',
    'output/pdf/OneShot_CC_Transformer_Paper_2026-11-24.pdf',
):
    assert members[name] == (ROOT / name).read_bytes(), name

additions = [
    'paper_quality_focus.tex', 'revise_narrative.py',
    'build_quality_focus.ps1', 'package_quality_focus.py',
    'quality_focus_checks.json', 'quality_focus_qa.json',
    'figures/quality_work_advantage.pdf',
    'figures/quality_work_advantage.png',
]
paths = [HERE / name for name in additions]
paths.append(ROOT / 'output/pdf/OneShot_CC_Transformer_Paper_Quality_Focus_2026-11-24.pdf')
for path in paths:
    members[path.relative_to(ROOT).as_posix()] = path.read_bytes()

members['START_HERE.md'] = b'''# One-Shot CC: Contribution-Focused Paper Revision

Start with the revised 13-page paper:

- [Revised paper PDF](output/pdf/OneShot_CC_Transformer_Paper_Quality_Focus_2026-11-24.pdf)
- [Revised TeX](paper/oneshot_cc_20261124/paper_quality_focus.tex)
- [Complete experiment report](output/pdf/OneShot_CC_Experiment_Report_2026-11-24.pdf)
- [Audited data and compact raw records](paper/oneshot_cc_20261124/data)
- [Original paper, preserved](output/pdf/OneShot_CC_Transformer_Paper_2026-11-24.pdf)

The revision foregrounds quality at matched static work, one-shot feasibility,
the observed scale association, and verified systolic compute reduction. It adds
a direct quality-comparison figure using existing audited exports. Historical
method screens and the detailed execution breakdown are in the appendix.
The main text retains both integrated-cycle comparisons and distinguishes
array-run savings from total execution. No experimental values were changed,
and no new GPU or EDA run is implied by this editorial revision.

To compile the revised paper, enter paper/oneshot_cc_20261124 and run:

    pdflatex paper_quality_focus.tex
    bibtex paper_quality_focus
    pdflatex paper_quality_focus.tex
    pdflatex paper_quality_focus.tex

The generated figures and tables are included. To regenerate the revised text
and its new figure, run revise_narrative.py with NumPy and Matplotlib installed.
The PowerShell build helper uses the original repository's Python environment.

To verify the compact numerical snapshot with standard-library Python:

    python paper/oneshot_cc_20261124/replay_snapshot.py

The original English paper, report, selected method/hardware code, and evidence
are preserved. The compact bundle omits full model tensors, source datasets,
external EDA binaries/netlists, the 72 MB Qwen group-map record, and some older
raw source records. Exact source paths and hashes remain available; this is not
a self-contained installation of the complete experimental environment.

PACKAGE_MANIFEST.json hashes all archive members except itself. The original
data/release_manifest.json continues to describe the original evidence snapshot.
The manuscript has not been peer reviewed.
'''

members.pop('PACKAGE_MANIFEST.json', None)
manifest = {
    name: {'bytes': len(data), 'sha256': hashlib.sha256(data).hexdigest()}
    for name, data in sorted(members.items())
}
members['PACKAGE_MANIFEST.json'] = (json.dumps(manifest, indent=2) + '\n').encode()
with ZipFile(destination, 'w', compression=ZIP_DEFLATED, compresslevel=9) as archive:
    for name, data in sorted(members.items()):
        archive.writestr(name, data)
with ZipFile(destination) as archive:
    assert archive.testzip() is None
    for name, expected in manifest.items():
        data = archive.read(name)
        assert len(data) == expected['bytes'], name
        assert hashlib.sha256(data).hexdigest() == expected['sha256'], name
print(json.dumps({
    'package': destination.as_posix(), 'members': len(members),
    'bytes': destination.stat().st_size,
    'sha256': hashlib.sha256(destination.read_bytes()).hexdigest(),
    'original_tex_and_pdf_preserved': True,
    'crc_and_manifest_verification': 'passed',
}))
