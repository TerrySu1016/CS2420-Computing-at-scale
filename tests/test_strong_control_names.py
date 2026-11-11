from validation.run_strong_control_schedule_v2 import profile,canonical_key,tail_correction

def test_final_query_cost_is_invariant_to_decoder_key_format():
    short=[profile('23.fc1',1024,512),profile('23.self_attn.k_proj',512,512),profile('lm_head',1000,512)]
    full=[{**op,'key':'model.decoder.layers.'+op['key']+'.weight'} if op['key']!='lm_head'
        else {**op,'key':'lm_head.weight'} for op in short]
    assert [canonical_key(op['key']) for op in full]==[op['key'] for op in short]
    for cluster in [1,4,8]:
        for optimized in [False,True]:
            assert tail_correction(short,23,128,128,cluster,optimized)==tail_correction(full,23,128,128,cluster,optimized)
        assert tail_correction(full,23,128,128,cluster,True)<tail_correction(full,23,128,128,cluster,False)
