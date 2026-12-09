"""Common-denominator area profiles from eight matched physical controls."""
import hashlib,json

def measured_profiles(root):
    records=[]
    for family,dirname,expected in [('original','shared_selection_hw',6),('predecoded','predecode_control_hw',2)]:
        paths=list((root/'validation/results'/dirname).glob('*/record.json'))
        assert len(paths)==expected,(dirname,len(paths))
        for path in paths:
            r=json.loads(path.read_text());assert r['rows']==32
            log=path.parent/'openroad.log'
            if r['status']=='physical_failed':
                review_path=path.parent/'failure_review.json'
                review=json.loads(review_path.read_text())
                assert review['classification']=='routing_infeasible_in_declared_flow'
                assert review['record_sha256']==hashlib.sha256(path.read_bytes()).hexdigest()
                assert review['log_sha256']==hashlib.sha256(log.read_bytes()).hexdigest()
                assert '[ERROR GRT-0116]' in log.read_text()
                records.append({'family':family,'alpha':r['alpha'],'k':r['k'],
                    'area_um2':None,'slack_ns':None,'eligible':False,
                    'electrical_violations':[],'shape':review['shape'],
                    'failure':review['classification'],'record_path':str(path.relative_to(root)),
                    'record_sha256':review['record_sha256'],'physical_log_sha256':review['log_sha256'],
                    'failure_review_sha256':hashlib.sha256(review_path.read_bytes()).hexdigest()})
                continue
            assert r['status']=='completed' and r['physical']['clock_period_ns']==10
            violations=[s for s in log.read_text().splitlines() if '(VIOLATED)' in s and 'slack' not in s]
            records.append({'family':family,'alpha':r['alpha'],'k':r['k'],
                'area_um2':r['physical']['cell_area_um2'],
                'eligible':float(r['physical']['worst_slack_ns'])>=0 and not violations,
                'slack_ns':float(r['physical']['worst_slack_ns']),'electrical_violations':violations,
                'shape':[r['physical']['die_width_um'],r['physical']['die_height_um']],
                'record_path':str(path.relative_to(root)),
                'record_sha256':hashlib.sha256(path.read_bytes()).hexdigest(),
                'physical_log_sha256':hashlib.sha256(log.read_bytes()).hexdigest()})
    assert len({tuple(r['shape']) for r in records})==1
    direct=[r for r in records if r['alpha']==1 and r['eligible']]
    assert direct,'No valid direct-input control at the declared clock'
    baseline=min(direct,key=lambda r:(r['area_um2'],r['family']))
    selected={0:baseline}
    for r in records:
        if r['alpha']!=2 or not r['eligible']:continue
        k=r['k']
        if k not in selected or r['area_um2']<selected[k]['area_um2']:selected[k]=r
    return {'area_ratios':{k:r['area_um2']/baseline['area_um2'] for k,r in selected.items()},
            'selected_implementations':selected,'all_measurements':records,
            'baseline_rule':'Minimum eligible absolute direct-input area among both implementations on the exact same floorplan and clock.'}
