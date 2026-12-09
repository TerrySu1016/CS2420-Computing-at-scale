"""Load pinned official lm-eval tasks and freeze their local data fingerprints."""
import hashlib,json,sys,zipfile
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
import lm_eval
from lm_eval.api.task import ConfigurableTask
from lm_eval.utils import load_yaml_config
TASKS={
 'piqa':('piqa/piqa.yaml','ybisk/piqa','2e8ac2dffd59bac8c3c6714948f4c551a0848bb0',1838),
 'hellaswag':('hellaswag/hellaswag.yaml','Rowan/hellaswag','218ec52e09a7e7462a5400043bb9a69a41d06b76',10042),
 'arc_easy':('arc/arc_easy.yaml','allenai/ai2_arc','210d026faf9955653af8916fad021475a3f00453',2376)}

def get_tasks():
    directory=Path(lm_eval.__file__).parent/'tasks';result=[]
    z=zipfile.ZipFile(ROOT/'.cache/proposalc/lm-eval-v0.4.4.zip');prefix=z.namelist()[0]
    for name,(path,repo,revision,count) in TASKS.items():
        p=directory/path;assert p.read_bytes()==z.read(prefix+'lm_eval/tasks/'+path)
        if name=='hellaswag':assert (directory/'hellaswag/utils.py').read_bytes()==z.read(prefix+'lm_eval/tasks/hellaswag/utils.py')
        config=load_yaml_config(yaml_path=str(p));config['dataset_path']=repo
        config['dataset_kwargs']={'revision':revision,'trust_remote_code':name=='piqa','cache_dir':str(ROOT/'.cache/proposalc/lmeval_datasets')}
        config['num_fewshot']=0
        task=ConfigurableTask(config=config)
        docs=task.test_docs() if task.has_test_docs() else task.validation_docs()
        assert len(docs)==count,(name,len(docs),count)
        assert all(int(task.doc_to_target(doc))>=0 for doc in docs),name
        result.append(task)
    return result

def main():
    records=[]
    for task in get_tasks():
        name=task.config.task;docs=task.test_docs() if task.has_test_docs() else task.validation_docs()
        h=hashlib.sha256()
        for doc in docs:h.update((json.dumps(doc,sort_keys=True,ensure_ascii=False)+'\n').encode('utf8'))
        records.append({'task':name,'documents':len(docs),'evaluation_document_sha256':h.hexdigest(),
                        'dataset_repo':TASKS[name][1],'dataset_revision':TASKS[name][2],
                        'task_version':task.config.metadata,'fingerprints':{k:v._fingerprint for k,v in task.dataset.items()},
                        'download_checksums':{k:v.info.download_checksums for k,v in task.dataset.items()}})
        print(name,len(docs),h.hexdigest(),flush=True)
    out={'lm_eval_version':'0.4.4','lm_eval_revision':'543617fef9ba885e87f8db8930fbbff1d4e2ca49','num_fewshot':0,'records':records,
         'adaptation':'Canonical pinned dataset repository/revision/cache only; exact upstream task prompts, processing and metrics verified byte-for-byte.'}
    (ROOT/'validation/lmeval_task_manifest.json').write_text(json.dumps(out,indent=2))

if __name__=='__main__':main()
