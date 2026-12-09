import copy
import torch
from transformers import OPTConfig, OPTForCausalLM


def test_fc2_column_zeros_allow_exact_coupled_producer_compaction():
    torch.manual_seed(912)
    config=OPTConfig(vocab_size=43,hidden_size=16,word_embed_proj_dim=16,ffn_dim=32,
        num_hidden_layers=2,num_attention_heads=2,max_position_embeddings=32,dropout=0,attention_dropout=0)
    reference=OPTForCausalLM(config).eval()
    kept=torch.tensor([i for i in range(32) if i%8!=0])
    removed=torch.tensor([i for i in range(32) if i%8==0])
    with torch.no_grad():
        for block in reference.model.decoder.layers:
            block.fc2.weight[:,removed]=0
    compact=copy.deepcopy(reference)
    for block in compact.model.decoder.layers:
        fc1=torch.nn.Linear(16,len(kept),bias=True)
        fc2=torch.nn.Linear(len(kept),16,bias=True)
        with torch.no_grad():
            fc1.weight.copy_(block.fc1.weight[kept]); fc1.bias.copy_(block.fc1.bias[kept])
            fc2.weight.copy_(block.fc2.weight[:,kept]); fc2.bias.copy_(block.fc2.bias)
        block.fc1,block.fc2=fc1,fc2
    ids=torch.randint(0,43,(3,16))
    with torch.no_grad():
        torch.testing.assert_close(reference(ids).logits,compact(ids).logits,rtol=2e-6,atol=1e-6)
