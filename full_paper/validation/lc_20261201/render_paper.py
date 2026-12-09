"""Render the final manuscript for visual review; never mark it reviewed automatically."""
import argparse, hashlib, json, shutil, subprocess, tempfile
from pathlib import Path
from PIL import Image, ImageOps
from pypdf import PdfReader

ROOT = Path(__file__).resolve().parents[2]
PDF = ROOT / 'output/pdf/OneShot_LC_Transformer_Paper_2026-12-01.pdf'
OUT = ROOT / 'validation/results/lc_20261201'


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--output', type=Path)
    args = parser.parse_args()
    target = args.output or Path(tempfile.mkdtemp(prefix='lc-final-pdf-review-'))
    target.mkdir(parents=True, exist_ok=True)
    renderer = shutil.which('pdftoppm') or str(Path.home() / 'AppData/Local/Programs/MiKTeX/miktex/bin/x64/pdftoppm.exe')
    pdf = PdfReader(PDF)
    subprocess.run([renderer, '-png', '-r', '110', str(PDF), str(target / 'page')], check=True, timeout=180)
    pages = sorted(target.glob('page-*.png'))
    assert len(pages) == len(pdf.pages)
    contacts = []
    for start in range(0, len(pages), 4):
        selected = [Image.open(p).convert('RGB') for p in pages[start:start + 4]]
        width = max(im.width for im in selected)
        height = max(im.height for im in selected)
        canvas = Image.new('RGB', (2 * (width + 20), 2 * (height + 20)), '#dddddd')
        for index, im in enumerate(selected):
            canvas.paste(ImageOps.expand(im, border=2, fill='#aaaaaa'),
                         ((index % 2) * (width + 20) + 8, (index // 2) * (height + 20) + 8))
        path = target / f'contact-{start // 4}.png'
        canvas.save(path)
        contacts.append(str(path))
    record = dict(status='rendered_pending_visual_review', pdf=PDF.relative_to(ROOT).as_posix(),
                  pdf_sha256=hashlib.sha256(PDF.read_bytes()).hexdigest(), pages=len(pages),
                  dpi=110, rendered_pages=[str(p) for p in pages], contact_sheets=contacts)
    (OUT / 'pdf_review.json').write_text(json.dumps(record, indent=2) + '\n')
    print(json.dumps(record))


if __name__ == '__main__':
    main()
