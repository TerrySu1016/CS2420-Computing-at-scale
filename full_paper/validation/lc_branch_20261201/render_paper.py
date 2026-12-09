"""Render every PDF page and prepare, but never auto-pass, visual review."""
import hashlib,json,re,subprocess
from pathlib import Path
from PIL import Image,ImageOps,ImageDraw
ROOT=Path(__file__).resolve().parents[2]
PDF=ROOT/'output/pdf/OneShot_LC_Transformer_Paper_Branch_2026-12-01.pdf'
OUT=ROOT/'tmp/pdfs/lc_branch_20261201/rendered'


def main():
    digest=hashlib.sha256(PDF.read_bytes()).hexdigest()
    rendered=OUT/digest[:12];rendered.mkdir(parents=True,exist_ok=True)
    info=subprocess.run(['pdfinfo',str(PDF)],capture_output=True,text=True,check=True).stdout
    pages=int(re.search(r'^Pages:\s+(\d+)',info,re.M).group(1))
    subprocess.run(['pdftoppm','-r','120','-png',str(PDF),str(rendered/'page')],check=True)
    subprocess.run(['pdftotext','-layout',str(PDF),str(rendered/'paper.txt')],check=True)
    content=(rendered/'paper.txt').read_text(encoding='utf-8')
    assert '\ufffd' not in content and '??' not in content
    files=sorted(rendered.glob('page-*.png'));assert len(files)==pages
    for offset in range(0,pages,8):
        selected=files[offset:offset+8];sheet=Image.new('RGB',(600,1630),'#d9dfe5')
        draw=ImageDraw.Draw(sheet)
        for i,p in enumerate(selected):
            page=Image.open(p).convert('RGB');page.thumbnail((280,380))
            x=10+(i%2)*300;y=25+(i//2)*405
            # The contact sheet is for pagination; full PNGs support text QA.
            sheet.paste(page,(x,y))
            draw.text((x,y-15),f'Page {offset+i+1}',fill='black')
        sheet.save(rendered/f'contact-{offset//8+1}.png')
    review=dict(status='pending_visual_review',pdf_sha256=digest,
                pages=pages,renderer='Poppler pdftoppm, 120 dpi',text_checks='No replacement characters or unresolved-reference markers',
                render_directory=rendered.relative_to(ROOT).as_posix(),
                page_images=[p.name for p in files])
    (ROOT/'validation/results/lc_branch_20261201/pdf_review.json').write_text(json.dumps(review,indent=2)+'\n')
    print(json.dumps(review))


if __name__=='__main__':main()
