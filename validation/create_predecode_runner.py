"""Generate a separate immutable two-case flow from the current six-case flow."""
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
p=ROOT/'hardware/run_predecode_control.py';assert not p.exists()
s=(ROOT/'hardware/run_shared_selection.py').read_text()
s=s.replace('WSL: shared-selector measurement, common 32-receiver baseline.','WSL: activation-predecode control, matched 32-receiver floorplan.')
s=s.replace("BASE = ROOT / 'validation/results/shared_selection_hw'","BASE = ROOT / 'validation/results/predecode_control_hw'")
s=s.replace("RTL = ROOT / 'hardware/fp16_shared_selection.sv'","RTL = ROOT / 'hardware/fp16_predecoded_selection.sv'")
s=s.replace('CASES = [(1, 1), (2, 1), (2, 4), (2, 8), (2, 16), (2, 32)]','CASES = [(1, 1), (2, 1)]')
s=s.replace("ROOT / 'hardware/SHARED_SELECTION_PROTOCOL.md', *IP]","ROOT / 'hardware/SHARED_SELECTION_PROTOCOL.md', ROOT / 'hardware/PREDECODE_CONTROL_PROTOCOL.md', *IP]")
s=s.replace("'-j', '2'","'-j', '1'")
old='''    width = math.ceil(math.sqrt(max(r['synthesis']['area'] for r in records) / (ROWS * .25))) + 8
    height = ROWS * (width - 8) + 8'''
new='''    # Same rectangle as the original six measured cases, including their
    # largest design. The control cannot pick a favorable independent shape.
    reference_base = ROOT / 'validation/results/shared_selection_hw'
    while True:
        reference = [json.loads(p.read_text()) for p in reference_base.glob('*/record.json')]
        if any('failed' in r['status'] for r in reference):
            raise RuntimeError('Original hardware requires failure review')
        if len(reference) == 6 and all(r['status'] == 'completed' for r in reference):
            break
        time.sleep(15)
    shapes = {(r['physical']['die_width_um'], r['physical']['die_height_um']) for r in reference}
    assert len(shapes) == 1
    width, height = next(iter(shapes))'''
assert old in s;s=s.replace(old,new);p.write_text(s)
print('Created separate predecode-control flow.')
