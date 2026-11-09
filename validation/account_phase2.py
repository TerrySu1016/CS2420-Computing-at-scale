"""Conditional arithmetic/encoding bounds, derived from recorded matrix shapes."""
import json
import math
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
rows=[json.loads(l) for l in (ROOT/'validation/results/phase2_opt125m.jsonl').read_text().splitlines()]
r=next(r for r in rows if r['status']=='completed' and r['config']['name']=='fc2_ria')
config=json.loads((ROOT/'.cache/proposalc/opt-125m/config.json').read_text())
layers=r['layers'];packed=[q for q in layers if q['compressed']]
assert len(packed)==12 and all(q['matrix']=='fc2' and q['max_group_size']==2 for q in packed)
dense_tiles=sum(math.ceil(q['shape'][0]/128)*math.ceil(q['shape'][1]/128) for q in layers)
packed_tiles=sum(math.ceil(q['shape'][0]/128)*math.ceil(q['groups']/128) for q in layers)
head_shape=[config['vocab_size'],config['word_embed_proj_dim']]
head_tiles=math.ceil(head_shape[0]/128)*math.ceil(head_shape[1]/128)
dense_weight_bits=sum(math.prod(q['shape'])*16 for q in layers)
value_bits=sum(q['retained_count']*16 for q in layers)
selector_bits=sum(q['retained_count'] for q in packed)
map_bits=sum(q['shape'][1]*math.ceil(math.log2(q['shape'][1])) for q in packed)
assert (dense_tiles,packed_tiles,head_tiles)==(5184,4320,2358)
result={
    'scope':'Analytical lower-cost encoding / conditional equal-tile-work model; no measured speedup.',
    'source_name':r['config']['name'],'source_weight_sha256':r['weight_sha256'],
    'array_shape':[128,128],'weight_bits':16,'language_head_shape':head_shape,
    'block_dense_tiles':dense_tiles,'block_packed_tiles':packed_tiles,'head_tiles':head_tiles,
    'ideal_block_ratio':dense_tiles/packed_tiles,
    'ideal_decode_with_head_ratio':(dense_tiles+head_tiles)/(packed_tiles+head_tiles),
    'prefill_last_token_head':[
        {'prompt_tokens':t,'ideal_ratio':(t*dense_tiles+head_tiles)/(t*packed_tiles+head_tiles)}
        for t in [1,128,2048]
    ],
    'block_weight_encoding':{
        'dense_bits':dense_weight_bits,'value_bits':value_bits,
        'selector_bits':selector_bits,'permutation_map_bits':map_bits,
        'packed_to_dense_ratio':(value_bits+selector_bits+map_bits)/dense_weight_bits,
        'assumptions':'One selector bit per nonempty pair slot; all slots valid, no valid bit; 12-bit original-channel IDs; tight unaligned packing. Biases, normalization, embeddings, alignment and buffers excluded.'
    },
    'fc2_input_channels_dense_and_cc':3072,'fc2_input_channels_sliced_baseline':2304,
    'input_delivery_statement':'CC retains the original activation channels. It must not inherit the sliced baseline input-bandwidth reduction.',
    'unmodeled':['attention and KV cache','nonlinear and normalization operators','routing, mux and clock effects','weight/activation memory schedule','array fill/drain and mapping','end-to-end workload and technology'],
    'prefill_caveat':'Assumes only the final prompt position is projected through the vocabulary head. Full-logit perplexity evaluation projects every position and does not have this cost profile.'
}
path=ROOT/'validation/results/phase2_hardware_bounds.json'
path.write_text(json.dumps(result,indent=2),encoding='utf-8')
print(json.dumps(result,indent=2))
