"""Build a portable paper/data bundle, excluding model weights and credentials."""
from pathlib import Path
import hashlib
import json
import zipfile

HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[1]
destination=ROOT/'output/OneShot_CC_Research_Package_2026-11-24.zip'
paths=set()
for p in HERE.rglob('*'):
    if p.is_file() and '__pycache__' not in p.parts and p.suffix in ('.py','.ps1','.tex','.bib','.md','.json','.csv','.pdf','.png'):
        paths.add(p)
paths.add(ROOT/'reports/research_complete_20261124/Research_Report.md')
for name in ('OneShot_CC_Transformer_Paper_2026-11-24.pdf','OneShot_CC_Experiment_Report_2026-11-24.pdf'):
    paths.add(ROOT/'output/pdf'/name)
paths.add(ROOT/'requirements-validation.txt')
for folder in ('ccpack','hardware','validation/cluster_scale'):
    for p in (ROOT/folder).glob('*'):
        if p.is_file() and p.suffix in ('.py','.sv','.md','.json'):
            paths.add(p)
for name in ('scale_matrix.py','scale_matrix_methods.py','collect_scale_matrix.py'):
    paths.add(ROOT/'cluster/gcp'/name)
for folder in ('gcp_scale_20261121','gcp_matched_20261121g','gcp_frontier_20261121h','gcp_replication_20261121k',
               'gcp_downstream_20261121m','vision_cc_20261122','gcp_sequential_20261122a','shared_feeder_20261123',
               'buffered_systolic_final_20261124'):
    for p in (ROOT/'validation/results'/folder).glob('*'):
        if p.is_file() and p.name in ('REPORT.md','PROTOCOL.md','summary.json','summary_audit.json','cycles.json','backup_receipt.json','collection.json'):
            paths.add(p)
for name in ('ProposalC_Literature_and_Evidence_Audit.md','validation/MAIN_CONFIRMATION_REPORT.md',
             'validation/routing_graph/STRATEGY_SCREEN_REPORT.md','validation/vision_cc_20261122/PROTOCOL.md',
             'validation/novelty_reopen/PRIOR_ART_UPDATE.md','validation/literature/sequential_pairing_boundary_20261122.md'):
    paths.add(ROOT/name)
manifest={p.relative_to(ROOT).as_posix():dict(bytes=p.stat().st_size,sha256=hashlib.sha256(p.read_bytes()).hexdigest()) for p in sorted(paths)}
index='''# One-Shot CC Research Package - 2026-11-24

Start with:

- [17-page experiment report](output/pdf/OneShot_CC_Experiment_Report_2026-11-24.pdf)
- [13-page research paper](output/pdf/OneShot_CC_Transformer_Paper_2026-11-24.pdf)
- [Paper TeX, references and build instructions](paper/oneshot_cc_20261124/README.md)
- [Audited CSV/JSON data and compact raw predictions/losses](paper/oneshot_cc_20261124/data)

The paper includes six vector figures, seven numerical tables, complete methods,
related work, limitations and an evidence appendix. All documents are English.

The package preserves the repository's directory layout. To verify the compact
data snapshot with standard-library Python:

    python paper/oneshot_cc_20261124/replay_snapshot.py

To compile the paper, enter paper/oneshot_cc_20261124 and run pdflatex, bibtex,
then two more pdflatex passes. Generated tables and figures are already included.

The full evidence/figure builder refers to original records in the full repository.
This compact bundle does not include the 72 MB Qwen group-map result, all earlier
raw source records, model tensor payloads, original text/image datasets or external
EDA binaries/netlists. Exact source paths and hashes are preserved. Selected
method/hardware code and stage reports are included for inspection; they are not
a self-contained installation of the complete experimental environment.

PACKAGE_MANIFEST.json hashes every included repository file. The numerical replay
checks 126 saved PPL values, 208,000 image predictions, four PIQA endpoints, and
144 circuit component sums. No new GPU or EDA run is implied by that replay.

The supported conclusion is a replicated quality/static-work advantage and
verified small-macro systolic execution. New algorithmic novelty and full-model
hardware acceleration remain unestablished. This manuscript is not peer reviewed.
'''
with zipfile.ZipFile(destination,'w',compression=zipfile.ZIP_DEFLATED,compresslevel=9) as z:
    z.writestr('START_HERE.md',index)
    z.writestr('PACKAGE_MANIFEST.json',json.dumps(manifest,indent=2)+'\n')
    for name in manifest:z.write(ROOT/name,name)
with zipfile.ZipFile(destination) as z:
    assert z.testzip() is None
    for name,rec in manifest.items():
        raw=z.read(name);assert len(raw)==rec['bytes'] and hashlib.sha256(raw).hexdigest()==rec['sha256']
print(json.dumps(dict(path=str(destination),bytes=destination.stat().st_size,files=len(manifest)+2,
    sha256=hashlib.sha256(destination.read_bytes()).hexdigest(),archive_member_verification='passed')))
