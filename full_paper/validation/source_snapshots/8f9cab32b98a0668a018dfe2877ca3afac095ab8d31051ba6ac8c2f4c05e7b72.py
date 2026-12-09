"""Closed form of the existing greedy/periodic choice for uniform arity."""
import math


def uniform_schedule(columns,arity,rows,tokens,bandwidth,metadata_port=128):
    if min(columns,arity,rows,tokens,bandwidth)<1 or arity>bandwidth:
        raise ValueError('Invalid uniform issue dimensions')
    slots=bandwidth//arity
    interval=1 if tokens<=slots else math.ceil(columns/slots)
    interval=max(interval,1)
    periodic_last=(tokens-1)*interval
    if slots>=columns:starts=list(range(tokens))
    else:starts=[(t//slots)*columns+t%slots for t in range(tokens)]
    irregular=len(starts)>2 and len(set(b-a for a,b in zip(starts,starts[1:])))>1
    bits=starts[-1]+1 if irregular else 0;words=math.ceil(bits/16);preload=math.ceil(words/metadata_port)
    use_greedy=starts[-1]+preload<periodic_last
    if not use_greedy:starts=[i*interval for i in range(tokens)];bits=words=preload=0
    return {'issue_cycles':starts,'issue_policy':'greedy' if use_greedy else 'periodic',
        'compute_cycles':starts[-1]+rows+columns-1,'calendar_bits':bits,'calendar_words':words,
        'calendar_preload_cycles':preload,'periodic_compute_cycles':periodic_last+rows+columns-1,
        'activation_words':tokens*columns*arity,'required_internal_candidate_lanes':columns*arity}
