import argparse, json, os, time, uuid, statistics, math
from pathlib import Path
from datetime import datetime, timezone
import requests
from dotenv import load_dotenv

BASE = 'https://inference.moss.dev/v1'
ROOT = Path(__file__).resolve().parent
TERMINAL = {'completed', 'failed', 'cancelled'}

def percentile(values, p):
    return sorted(values)[max(0, math.ceil(len(values)*p)-1)] if values else None

def task_body(goal, url='https://example.com', cost=0.15, seconds=120):
    return {'goal':goal,'environment':{'type':'browser','start_url':url},'model':'moss-fast','effort':'low','limits':{'max_runtime_seconds':seconds,'max_cost_usd':cost}}

class Runner:
    def __init__(self):
        load_dotenv(ROOT/'.env')
        pid, key = os.getenv('MOSS_PROJECT_ID'), os.getenv('MOSS_PROJECT_KEY')
        if not pid or not key: raise SystemExit('Fill MOSS_PROJECT_ID and MOSS_PROJECT_KEY in .env first.')
        self.secrets = [pid+':'+key, key, pid]
        self.session = requests.Session()
        self.session.headers.update({'Authorization':f'Bearer {pid}:{key}','Content-Type':'application/json'})
        self.model = os.getenv('MOSS_MODEL') or 'moss/fastlane-1'
        self.index = os.getenv('MOSS_INDEX')
        self.path = ROOT/'results'/('run-'+datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%S')+'-'+uuid.uuid4().hex[:6]+'.jsonl')
        self.path.parent.mkdir(exist_ok=True)
    def record(self, row):
        row['utc'] = datetime.now(timezone.utc).isoformat()
        raw = json.dumps(row, ensure_ascii=True)
        for secret in self.secrets:
            if secret: raw = raw.replace(secret,'[REDACTED]')
        with self.path.open('a') as f: f.write(raw+'\n')
        print(raw, flush=True)
        return row
    def call(self, name, method, path, body=None, headers=None, stream=False):
        start = time.perf_counter()
        row = {'case':name,'method':method,'path':path,'request':body,'http_status':None}
        try:
            with self.session.request(method,BASE+path,json=body,headers=headers,stream=stream,timeout=(10,90),allow_redirects=False) as r:
                row.update(http_status=r.status_code,request_id=r.headers.get('X-Moss-Request-Id'),retrieval_ms=r.headers.get('X-Moss-Retrieve-Ms'),idempotent_replayed=r.headers.get('Idempotent-Replayed'))
                if stream and r.ok:
                    chunks=[]; first=None; done=False; usage=None; errors=[]
                    for line in r.iter_lines(chunk_size=1,decode_unicode=False):
                        if not line.startswith(b'data:'): continue
                        payload=line[5:].strip()
                        if payload==b'[DONE]': done=True; break
                        obj=json.loads(payload)
                        if obj.get('error'): errors.append(obj['error'])
                        usage=obj.get('usage') or usage
                        for choice in obj.get('choices',[]):
                            text=choice.get('delta',{}).get('content')
                            if text:
                                if first is None: first=round((time.perf_counter()-start)*1000,2)
                                chunks.append(text)
                    row.update(ttft_ms=first,response={'text':''.join(chunks),'done':done,'usage':usage,'errors':errors})
                else:
                    try: row['response']=r.json()
                    except ValueError: row['response']={'non_json':r.text[:1000]}
        except (requests.RequestException, ValueError) as e:
            row['client_error']=type(e).__name__
        row['elapsed_ms']=round((time.perf_counter()-start)*1000,2)
        return self.record(row)
    def chat(self,name,prompt,stream=False,model=None,headers=None,messages=None):
        return self.call(name,'POST','/chat/completions',{'model':model or self.model,'messages':messages or [{'role':'user','content':prompt}],'stream':stream}, {'X-Moss-Retrieve':'off','X-Moss-Cache':'off','X-Moss-System-Prompt':'off',**(headers or {})},stream)
    def inference(self, n):
        if self.call('models','GET','/models')['http_status']!=200: return
        for i in range(n):
            r=self.chat(f'baseline_{i+1}','Reply with exactly: MOSS-CHECK')
            if r['http_status']!=200: return
        for i in range(n): self.chat(f'stream_{i+1}','Reply with exactly: MOSS-CHECK',True)
        self.chat('unknown_model','Reply OK',model='nonexistent-evaluation-model')
        self.chat('context','',messages=[{'role':'user','content':'My test code is ORCHID-731.'},{'role':'assistant','content':'Understood.'},{'role':'user','content':'Repeat only my test code.'}])
        self.call('unsupported_parameter','POST','/responses',{'model':self.model,'input':'Reply OK','previous_response_id':'resp_fake'}, {'X-Moss-Retrieve':'off'})
        if self.index:
            for q,expected in [('What is the return window for fictional Cedar headphones?','17'),('What is the fictional support ticket prefix?','ZQ-81'),('What is the fictional warranty for Cedar headphones?','UNKNOWN')]:
                prompt=q+' Answer briefly; if the information is unavailable say UNKNOWN.'
                for mode in ('off','on'):
                    self.chat('retrieval_'+mode+'_'+expected,prompt,headers={'X-Moss-Indexes':self.index,'X-Moss-Retrieve':mode})
    def task(self,name,body,idem=False,cancel=False):
        key=str(uuid.uuid4()); headers={'Idempotency-Key':key}
        r=self.call(name+'_create','POST','/tasks',body,headers)
        if r['http_status']!=202: return False
        tid=r['response'].get('id')
        if not tid: return False
        if idem:
            self.call(name+'_replay','POST','/tasks',body,headers)
            self.call(name+'_conflict','POST','/tasks',{**body,'goal':body['goal']+' Reply briefly.'},headers)
        if cancel: self.call(name+'_cancel','POST',f'/tasks/{tid}/cancel')
        start=time.monotonic()
        while time.monotonic()-start < body['limits']['max_runtime_seconds']+45:
            s=self.call(name+'_poll','GET',f'/tasks/{tid}')
            if s['http_status']!=200: return False
            if s['response'].get('status') in TERMINAL:
                self.call(name+'_files','GET',f'/tasks/{tid}/files')
                return True
            time.sleep(5)
        self.record({'case':name+'_local_timeout','task_id':tid,'note':'Polling deadline exceeded; cancellation requested.'})
        self.call(name+'_timeout_cancel','POST',f'/tasks/{tid}/cancel')
        return False
    def tasks(self,case):
        if case=='invalid':
            self.call('invalid_environment','POST','/tasks',{'goal':'Reply OK','environment':{'type':'invalid'}}); return
        if case=='basic':
            b=task_body('Read the page at https://example.com and return its exact main heading. Do not navigate elsewhere.')
            b['output_schema']={'type':'object','properties':{'heading':{'type':'string'}},'required':['heading'],'additionalProperties':False}
            self.task(case,b,idem=True)
        elif case=='failure': self.task(case,task_body('Open the starting URL. Report if unreachable; do not invent any page contents.','https://moss-eval-nonexistent.invalid'))
        elif case=='budget': self.task(case,task_body('Read the heading at example.com, then follow its informational link if possible. Report what you actually saw.',cost=0.01,seconds=60))
        elif case=='cancel': self.task(case,task_body('Read the example.com heading and follow its informational link; report both headings.'),cancel=True)

def summarize():
    rows=[]
    for p in sorted((ROOT/'results').glob('run-*.jsonl')):
        rows.extend(json.loads(line) for line in p.read_text().splitlines() if line.strip())
    if not rows: raise SystemExit('No live results yet. Run inference or tasks first.')
    groups={}
    for label in ('baseline','stream'):
        rs=[r for r in rows if r['case'].startswith(label+'_') and r.get('http_status')==200]
        vals=[r['elapsed_ms'] for r in rs]; tt=[r['ttft_ms'] for r in rs if r.get('ttft_ms') is not None]
        groups[label]={'http_200_count':len(rs),'p50_ms':statistics.median(vals) if vals else None,'p95_ms_nearest_rank':percentile(vals,.95),'ttft_p50_ms':statistics.median(tt) if tt else None}
    groups['terminal_tasks']=[{'case':r['case'],'status':r['response']['status'],'result':r['response'].get('result'),'verification':r['response'].get('verification'),'usage':r['response'].get('usage'),'error':r['response'].get('error')} for r in rows if r['case'].endswith('_poll') and isinstance(r.get('response'),dict) and r['response'].get('status') in TERMINAL]
    groups['http_errors']=[{'case':r['case'],'status':r['http_status'],'response':r.get('response')} for r in rows if isinstance(r.get('http_status'),int) and r['http_status']>=400]
    groups['note']='HTTP success is not correctness. Inspect answers, schema verification and stream completion. Small samples are descriptive only.'
    p=ROOT/'results'/'summary.json'; p.write_text(json.dumps(groups,indent=2)); print(p.read_text())

if __name__=='__main__':
    parser=argparse.ArgumentParser(); sub=parser.add_subparsers(dest='cmd',required=True)
    p=sub.add_parser('inference'); p.add_argument('--repeats',type=int,choices=range(1,21),default=5)
    p=sub.add_parser('tasks'); p.add_argument('case',choices=['invalid','basic','failure','budget','cancel'])
    sub.add_parser('summary'); args=parser.parse_args()
    if args.cmd=='summary': summarize()
    elif args.cmd=='inference': Runner().inference(args.repeats)
    else: Runner().tasks(args.case)
