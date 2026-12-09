"""Add readable numerical appendices and compact sufficient-statistic evidence."""
import hashlib
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
DATA = HERE / 'data'


def load(path):
    return json.loads(path.read_text(encoding='utf-8'))


def save(path, value):
    path.write_text(json.dumps(value, indent=2, allow_nan=False)+'\n', encoding='utf-8')


def fmt(x):
    return f'{x:.4f}' if isinstance(x,float) else str(x)


def table(title, headers, rows):
    return '\n\n## '+title+'\n\n| '+' | '.join(headers)+' |\n| '+' | '.join('---' for _ in headers)+' |\n'+''.join('| '+' | '.join(fmt(x).replace('|','/') for x in r)+' |\n' for r in rows)


parts=[]
for family in ('opt','qwen2'):
    r=[x for x in load(DATA/'scale_quality.json') if x['family']==family]
    parts.append(table(('OPT' if family=='opt' else 'Qwen')+' scale: both controls',
        ['Model','Grouping','Corpus','Dense PPL','CC PPL','Change (%)'],
        [[x['model'].split('/')[-1], 'RIA' if 'ria' in x['method'] else 'Wanda',
          'WT' if 'wiki' in x['dataset'] else 'C4',x['dense_ppl'],x['ppl'],x['relative_ppl_percent']] for x in r]))
parts.append(table('Qwen-7B: all seven strategies', ['Method','Corpus','PPL','Change (%)'],
    [[r['method'].replace('_',' '),'WT' if 'wiki' in r['dataset'] else 'C4',r['ppl'],r['relative_ppl_percent']] for r in load(DATA/'qwen7b_ablations.json')]))
parts.append(table('OPT-1.3B confirmation: primary and secondary', ['Seed','Corpus','Dense','CC','Channel','Wider channel'],
    [[r['seed'],'C4' if 'c4' in r['dataset'] else 'WT',r['dense_ppl'],r['cc_ppl'],r['matched_channel_ppl'],r['wider_channel_ppl']] for r in load(DATA/'opt13b_confirmation.json')]))
parts.append(table('PIQA: both accuracy definitions', ['Method','Correct / 1838','Raw (%)','Normalized (%)'],
    [[r['method'].replace('_',' '),r['correct']['acc'],r['accuracy_percent']['acc'],r['accuracy_percent']['acc_norm']] for r in load(DATA/'piqa.json')]))
parts.append(table('Vision: all configurations', ['Model','MAC saved (%)','Method','Top-1 (%)','Loss (pp)'],
    [['ConvNeXt' if r['model'].startswith('convnext') else 'DeiT',100*r['actual_mac_saving'],r['method'].replace('_',' '),100*r['mean_accuracy'],r['drop_pp']] for r in load(DATA/'vision_quality.json')]))
for model in ('facebook/opt-125m','Qwen/Qwen2.5-0.5B'):
    parts.append(table('Negative sequential screen: '+model.split('/')[-1],['Method','Corpus','PPL'],
        [[r['method'].replace('_',' '),r['dataset'].replace('_',' '),r['ppl']] for r in load(DATA/'sequential_negative_screen.json') if r['model']==model]))
seen=set();rows=[]
for r in load(DATA/'rtl_pairs.json'):
    key=(r['tokens'],r['issue_interval'],r['source_stalls'])
    if key in seen:continue
    seen.add(key)
    rows.append([*key,r['dense_cycles'],r['cc_cycles'],r['cycle_speedup'],r['speedup_vs_dense_no_index_install']])
parts.append(table('All distinct integrated macro schedules',['Tokens','II','Stalls','Dense clocks','CC clocks','Ratio','Free-index ratio'],rows))
parts.append('\n\nAll six weight patches repeat each schedule exactly. They are functional coverage, not six independent timing estimates. The free-index ratio is a post-run counter sensitivity.\n')
report=ROOT/'reports/research_complete_20261124/Research_Report.md'
text=report.read_text(encoding='utf-8').split('<!-- GENERATED_TABLES -->')[0]
report.write_text(text+'<!-- GENERATED_TABLES -->'+''.join(parts),encoding='utf-8')

# Preserve every available LM per-window loss from the primary paper sources,
# excluding massive group maps. Each record names and hashes its source.
manifest=load(DATA/'source_manifest.json'); snapshots=[]
for name,identity in manifest.items():
    if not (name.endswith('.json') and any(tag in name for tag in ('gcp_grouping_','gcp_replication_','qwen-final-','gcp_sequential_'))):continue
    raw=load(ROOT/name)
    if 'methods' not in raw or 'model' not in raw:continue
    evaluations={}
    if 'dense' in raw:evaluations['dense']=raw['dense']
    for method,value in raw['methods'].items():
        ev=value.get('compressed',value.get('evaluation'))
        if ev:evaluations[method]=ev
    if not evaluations:continue
    snapshots.append(dict(source=name,source_sha256=identity['sha256'],model=raw['model'],
        config=raw.get('config',{}),gradient_updates=raw.get('gradient_updates'),evaluations=evaluations,
        data_identity={k:v for k,v in raw.get('data',{}).items() if 'sha256' in k and isinstance(v,(str,dict))}))
save(DATA/'language_window_losses.json',snapshots)

vision=[]
for name,ident in manifest.items():
    if '/vision_cc_20261122/' not in name or name.endswith('/summary.json'):continue
    raw=load(ROOT/name)
    if 'correct' not in raw:continue
    vision.append(dict(source=name,source_sha256=ident['sha256'],**{k:raw[k] for k in ['endpoint','model','seed','target_mac_saving','method','accuracy','labels','predictions','correct','images','gradient_steps']}))
save(DATA/'vision_paired_predictions.json',vision)
piqa=[]
for name,ident in manifest.items():
    if '/gcp_downstream_20261121m/piqa/' not in name or name.endswith('/result.json'):continue
    raw=load(ROOT/name)
    if 'samples' not in raw:continue
    samples=raw['samples']['piqa']
    piqa.append(dict(source=name,source_sha256=ident['sha256'],method=Path(name).stem,
        samples=[{k:v for k,v in sample.items() if k not in ['doc','arguments','resps','filtered_resps']} for sample in samples]))
save(DATA/'piqa_paired_correctness.json',piqa)

release={p.relative_to(HERE).as_posix():{'sha256':hashlib.sha256(p.read_bytes()).hexdigest(),'bytes':p.stat().st_size}
    for folder in (DATA,HERE/'tables',HERE/'figures') for p in sorted(folder.iterdir())
    if p.is_file() and p.name not in ('release_manifest.json','snapshot_replay.json')}
save(DATA/'release_manifest.json',release)
print(json.dumps({'report_appendix_sections':len(parts)-1,'language_records':len(snapshots),
                  'vision_endpoints':len(vision),'piqa_endpoints':len(piqa),'release_files':len(release)}))
