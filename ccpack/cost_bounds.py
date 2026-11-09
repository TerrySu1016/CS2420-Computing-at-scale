"""Conditional break-even bounds; tile counts are not measured GPU latency."""
def routing_allowance(reference_tiles,cc_tiles,unchanged_tiles=0.,clock_ratio=1.,target_speedup=1.):
    if min(reference_tiles,cc_tiles)<=0 or unchanged_tiles<0 or clock_ratio<=0 or target_speedup<=0:
        raise ValueError('Invalid cost inputs')
    # Clock ratio is f_CC / f_reference and affects the complete schedule.
    return clock_ratio*(reference_tiles+unchanged_tiles)/target_speedup-cc_tiles-unchanged_tiles

def equal_area_mac_threshold(reference_tiles,cc_tiles,baseline_frontend_per_pe,extra_frontend_per_pe):
    """Continuous PE-count bound, before integer array/schedule constraints.

    At equal frequency, q=A_cc/A_ref must be < reference_work/cc_work.
    A_ref=MAC+baseline frontend; shared/constant chip area cancels only under
    the explicitly uniform, infinitely divisible throughput approximation.
    """
    gain=reference_tiles/cc_tiles-1.
    if gain<=0:return None
    return max(0.,extra_frontend_per_pe/gain-baseline_frontend_per_pe)
