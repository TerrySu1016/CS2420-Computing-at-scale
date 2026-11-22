"""Bit-exact packing audit of real learned masks; not a fast inference kernel."""
import argparse
import hashlib
import json
from pathlib import Path
import time
import torch


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def digest(tensor):
    value=tensor.contiguous()
    if value.dtype==torch.bfloat16:
        value=value.view(torch.uint16)
    return hashlib.sha256(value.numpy().tobytes()).hexdigest()


def audit(weight,keep,groups):
    if weight.dtype not in (torch.float16,torch.bfloat16) or weight.shape!=keep.shape:
        raise ValueError('Expected paired 16-bit endpoint weights and support')
    rows,columns=weight.shape
    if groups.shape!=(columns//4,4) or not torch.equal(groups.flatten().sort().values,torch.arange(columns)):
        raise ValueError('Not a complete four-column partition')
    support=keep[:,groups]
    if not torch.all(support.sum(-1)==3):
        raise ValueError('Every row/group must retain exactly three choices')
    deleted=(~support).to(torch.int64).argmax(-1)
    if deleted.numel()%4:
        raise ValueError('Audit fixture must have complete selector bytes')
    shifts=torch.tensor([0,2,4,6])
    metadata=(deleted.reshape(-1,4)<<shifts).sum(-1).to(torch.uint8)
    decoded=((metadata.to(torch.int64)[:,None]>>shifts)&3).reshape_as(deleted)
    if not torch.equal(decoded,deleted):
        raise RuntimeError('Two-bit metadata byte packing changed selectors')
    lane=torch.arange(3)
    selected=lane+(decoded[...,None]<=lane).to(torch.int64)
    gathered=weight[:,groups].gather(-1,selected)
    restored_group=torch.zeros((rows,columns//4,4),dtype=weight.dtype)
    restored_group.scatter_(-1,selected,gathered)
    restored=torch.zeros_like(weight)
    restored[:,groups.flatten()]=restored_group.reshape(rows,columns)
    if not torch.equal(restored.view(torch.int16),weight.contiguous().view(torch.int16)):
        raise RuntimeError('Decoded 16-bit endpoint differs bit for bit')
    support_roundtrip=torch.zeros_like(support).scatter_(-1,selected,True)
    if not torch.equal(support_roundtrip,support):
        raise RuntimeError('Decoded physical lane choices changed the mask')
    return dict(rows=rows,columns=columns,groups=columns//4,metadata_bytes=metadata.numel(),
        packed_weight_bytes=gathered.numel()*2,original_weight_bytes=weight.numel()*2,
        deletion_histogram=torch.bincount(deleted.flatten(),minlength=4).tolist(),
        roundtrip='bit-exact weights, masks and byte-packed 2-bit selectors',
        input_choices_per_packed_lane=2)


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('--endpoint',required=True)
    parser.add_argument('--output',required=True)
    args=parser.parse_args()
    torch.set_num_threads(2)
    output=Path(args.output)
    if output.exists():
        raise RuntimeError('Never overwrite an encoding audit')
    root=Path(args.endpoint)
    source=json.loads((root/'result.json').read_text())
    if source['status']!='completed':
        raise ValueError('Audit only completed endpoints')
    record=dict(status='running',model=source['model'],source_result_sha256=sha(root/'result.json'),
        audit_source_sha256=sha(__file__),layers=[],hardware_speedup_measured=False,
        scope='static format and two-choice lane identity; no full-array scheduling validation')
    started=time.monotonic()
    try:
        for method in ('nm_wanda_lsa_ls','nm_ria_lsa_ls'):
            for detail in source['methods'][method]['layers']:
                path=root/method/f'layer-{detail["index"]}.pt'
                if sha(path)!=detail['endpoint_sha256']:
                    raise RuntimeError('Endpoint file changed')
                endpoint=torch.load(path,map_location='cpu')
                w,keep=endpoint['weight'],endpoint['keep']
                if digest(w)!=detail['weight_sha256'] or digest(keep)!=detail['mask_sha256']:
                    raise RuntimeError('Endpoint tensor identity changed')
                result=audit(w,keep,torch.tensor(detail['candidate_blocks']))
                record['layers'].append(dict(method=method,index=detail['index'],**result))
        record['status']='completed'
    except BaseException as error:
        record.update(status='failed',error=repr(error))
        raise
    finally:
        record['seconds']=time.monotonic()-started
        output.write_text(json.dumps(record,indent=2)+'\n')
    print(json.dumps(dict(status=record['status'],audited_layers=len(record['layers']),seconds=record['seconds'])))


if __name__=='__main__':
    main()
