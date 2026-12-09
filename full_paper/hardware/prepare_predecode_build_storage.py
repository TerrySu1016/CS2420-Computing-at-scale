"""Redirect only unstarted Verilator scratch builds to WSL's local filesystem."""
import json,time
from pathlib import Path
root=Path(__file__).resolve().parents[1]
alias=Path('/mnt/c/Users/86138/.cache/proposalc/connected_predecode')
target=Path('/tmp/proposalc_connected_predecode_builds_20261110')
out=root/'validation/results/predecode_build_storage.json'
assert not alias.exists() and not alias.is_symlink() and not target.exists() and not out.exists()
assert not (root/'validation/results/connected_predecode').exists(),'Do not relocate an active build'
target.mkdir()
alias.symlink_to(target,target_is_directory=True)
assert alias.is_symlink() and alias.resolve()==target.resolve()
# All original --Mdir command arguments remain valid. Only scratch storage changes.
probe=alias/'identity.txt';probe.write_text('proposalc connected predecode build storage\n')
assert (target/'identity.txt').read_bytes()==probe.read_bytes()
out.write_text(json.dumps({'created_unix':time.time(),'status':'prepared_before_implementation',
    'logical_build_root':str(alias),'physical_scratch_root':str(target),'wsl_virtual_disk_host_drive':'C',
    'original_build_arguments_unchanged':True,'rtl_sources_unchanged':True,
    'synthesis_physical_options_unchanged':True,'active_builds_moved':False,
    'probe_record':'validation/results/build_storage_probe.json'},indent=2)+'\n')
print('PREDECODE BUILD STORAGE',str(alias),'->',str(target),flush=True)
