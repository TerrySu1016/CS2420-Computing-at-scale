"""Public ImageNet-V2 and two pinned ImageNet-pretrained vision checkpoints."""
from concurrent.futures import ThreadPoolExecutor
import json
from pathlib import Path
import tarfile

from prepare_assets import CACHE, ROOT, download

MODELS = {
    'convnext_base.fb_in1k': '28a94f6353acecb8a5ce70491f9bc29a21d93e2e',
    'deit_base_patch16_224.fb_in1k': 'b78cc5532a69df6bcad9c3a8d76653fd20b31ac6',
}
DATA_REV = 'd626240be2538720e83103a0e1178d24aca8b12c'


def main():
    jobs = []
    for name, rev in MODELS.items():
        for filename in ['model.safetensors','config.json','README.md']:
            jobs.append((f'https://huggingface.co/timm/{name}/resolve/{rev}/{filename}',
                         CACHE/'vision_models'/name/filename))
    archive = CACHE/'imagenetv2'/'matched-frequency.tar.gz'
    jobs.append((f'https://huggingface.co/datasets/vaishaal/ImageNetV2/resolve/{DATA_REV}/imagenetv2-matched-frequency.tar.gz',archive))
    with ThreadPoolExecutor(max_workers=3) as pool:
        records = list(pool.map(lambda args: download(*args), jobs))
    destination = (CACHE/'imagenetv2'/'images').resolve()
    destination.relative_to(ROOT.resolve())
    destination.mkdir(parents=True, exist_ok=True)
    marker = destination/'complete.json'
    if not marker.exists():
        # The author-linked .tar.gz object is currently an uncompressed tar.
        # Detect the actual container instead of trusting its suffix.
        with tarfile.open(archive, 'r:*') as tar:
            members = tar.getmembers()
            for member in members:
                (destination/member.name).resolve().relative_to(destination)
                if not (member.isfile() or member.isdir()):
                    raise ValueError('Unexpected non-file archive member')
            tar.extractall(destination, members=members, filter='data')
        images = sorted(str(p.relative_to(destination)) for p in destination.rglob('*')
                        if p.suffix.lower() in {'.jpg','.jpeg','.png'})
        if len(images) != 10000: raise ValueError(f'Expected 10000 images, found {len(images)}')
        marker.write_text(json.dumps({'images':images}),encoding='utf-8')
    result = {'source':'https://github.com/modestyachts/ImageNetV2',
              'dataset_revision':DATA_REV,'models':MODELS,'files':records,
              'scope':'Public MatchedFrequency ImageNet-V2; exploratory stratified calibration/evaluation split, not original ImageNet validation'}
    (ROOT/'validation/vision_assets_manifest.json').write_text(json.dumps(result,indent=2),encoding='utf-8')
    print('Vision assets ready',flush=True)


if __name__ == '__main__': main()
