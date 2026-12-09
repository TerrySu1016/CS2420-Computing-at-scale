"""Read-only provenance checks for the common signal-route-only flow."""
import hashlib,json

def audit_physical(root,records):
    versions={r.get('physical_experiment_version','bank_aspect8' if r['status']=='physical_failed' and (out/'failure_review.json').exists() else 'signal_tall') for out,r in records}
    assert len(versions)==1
    bank=versions=={'bank_aspect8'}
    base=root/('validation/results/selection_physical_v3' if bank else 'validation/results/selection_physical_v2')
    protocol=root/('hardware/SELECTION_BANK_LAYOUT_PROTOCOL.md' if bank else 'hardware/SELECTION_PHYSICAL_V2_PROTOCOL.md')
    launch_path=base/'launch.json';launch=json.loads(launch_path.read_text())
    sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
    for name,h in launch['source_sha256'].items():assert sha(root/name)==h,name
    assert launch['clock_ns']==10 and (launch['width_um'],launch['height_um'])==((284,2216) if bank else (146,4424))
    for out,r in records:
        if r['status']=='physical_failed':
            review=json.loads((out/'failure_review.json').read_text())
            assert review['record_sha256']==sha(out/'record.json')
            assert review['log_sha256']==sha(out/'openroad.log')
            assert review['physical_launch_sha256']==sha(launch_path)
            assert review['classification']=='routing_infeasible_in_declared_flow'
            assert review['shape']==[launch['width_um'],launch['height_um']]
            assert '[ERROR GRT-0116]' in (out/'openroad.log').read_text()
            # Failure is at the first global_route; the post-repair assertion
            # and final metrics are never reached.
            assert 'Error: flow.tcl, 43 GRT-0116' in (out/'openroad.log').read_text()
            assert (out/'openroad.log').read_text().count('SIGNAL_ROUTE_AUDIT: only clk exceeds 2500 terminals')==1
            continue
        assert r['physical_launch_sha256']==sha(launch_path)
        assert r['physical_flow_sha256']==sha(base/'flow.tcl')
        assert r['physical_protocol_sha256']==sha(protocol)
        assert (r['physical']['die_width_um'],r['physical']['die_height_um'])==(launch['width_um'],launch['height_um'])
        assert r['physical_clock_route']=='excluded ideal clk only; CTS and physical clock costs unmeasured'
        assert (out/'openroad.log').read_text().count('SIGNAL_ROUTE_AUDIT: only clk exceeds 2500 terminals')==2
        if 'physical_executor_launch_sha256' in r:
            extra=base/'parallel_execution_launch.json';assert sha(extra)==r['physical_executor_launch_sha256']
            definition=json.loads(extra.read_text())['definition']
            assert definition['physical_launch_sha256']==sha(launch_path)
            assert definition['source_sha256']==sha(root/'hardware/run_selection_physical_parallel.py')
            assert definition['helper_sha256']==sha(root/'hardware/run_fp_mac.py')
            assert definition['max_concurrent_cases']==definition['openroad_threads_per_case']==2
    return {'launch_sha256':sha(launch_path),'flow_sha256':sha(base/'flow.tcl'),
            'clock_route':'excluded ideal clk only','verified_records':len(records),
            'physical_experiment_version':'bank_aspect8' if bank else 'signal_tall',
            'rectangle_um':[launch['width_um'],launch['height_um']]}
