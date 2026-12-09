"""Check cited primary URLs and capture bibliographic metadata, not paper reviews."""
import concurrent.futures,hashlib,json,re,urllib.request
from datetime import datetime,timezone
from html.parser import HTMLParser
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2];PAPER=ROOT/'paper/lc_20261201'
class Meta(HTMLParser):
    def __init__(self):super().__init__();self.values={};self.in_title=False;self.title=''
    def handle_starttag(self,tag,attrs):
        d=dict(attrs)
        if tag=='meta' and d.get('name','').lower().startswith('citation_'):
            self.values.setdefault(d['name'].lower(),[]).append(d.get('content',''))
        if tag=='title':self.in_title=True
    def handle_endtag(self,tag):
        if tag=='title':self.in_title=False
    def handle_data(self,data):
        if self.in_title:self.title+=data
def main():
    cited={k.strip() for group in re.findall(r'\\cite\{([^}]+)\}',(PAPER/'paper.tex').read_text()) for k in group.split(',')}
    entries={}
    for part in re.split(r'(?=@\w+\{)',(PAPER/'references.bib').read_text()):
        m=re.match(r'@\w+\{([^,]+),',part);u=re.search(r'url=\{([^}]+)\}',part)
        if m and u and m[1] in cited:entries[m[1]]=u[1]
    assert set(entries)==cited
    def check(item):
        key,url=item;row={'key':key,'url':url}
        try:
            req=urllib.request.Request(url,headers={'User-Agent':'Mozilla/5.0 (bibliographic verification)'})
            with urllib.request.urlopen(req,timeout=30) as r:
                body=r.read();row.update(http_status=r.status,final_url=r.url,content_type=r.headers.get('Content-Type'),body_sha256=hashlib.sha256(body).hexdigest())
            if 'html' in (row['content_type'] or ''):
                parser=Meta();parser.feed(body.decode('utf-8',errors='replace'));row.update(metadata=parser.values,page_title=parser.title.strip())
            row['status']='reachable'
        except Exception as exc:row.update(status='unavailable_this_check',error=repr(exc))
        return row
    with concurrent.futures.ThreadPoolExecutor(max_workers=4) as pool:records=list(pool.map(check,sorted(entries.items())))
    result={'checked_utc':datetime.now(timezone.utc).isoformat(),'scope':'Primary URL reachability and supplied bibliographic metadata only. This does not assert that all methodological claims were independently replicated or establish novelty priority.','records':records}
    (ROOT/'validation/results/lc_20261201/reference_check.json').write_text(json.dumps(result,indent=2)+'\n')
    print(json.dumps([{'key':r['key'],'status':r['status'],'title':r.get('metadata',{}).get('citation_title',r.get('page_title'))} for r in records],indent=2))
if __name__=='__main__':main()
