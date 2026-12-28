"""Bound image/reference tasks. Only the explicit run command can post a paid job."""
import argparse, json, hashlib, time, sys, base64, struct, os
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from v2fun_client import Client,load_config,validate_balance
from task_budget import Budget,save
parser=argparse.ArgumentParser(description=__doc__)
parser.add_argument('command',choices=['balance','run','resume'])
parser.add_argument('--project',type=Path,required=True)
parser.add_argument('--region',choices=['cn','global'],required=True)
parser.add_argument('--plan',choices=['views-hd','views-gray','hd','standard','gray'],default='views-hd')
parser.add_argument('--limit',type=int,default=0,help='Approved credit ceiling for the selected plan')
parser.add_argument('--wait-review',type=int,default=1200)
args=parser.parse_args()
root=args.project.resolve()
if (root/'evidence/local-source.json').exists() or ((root/'evidence/inputs.json').exists() and
        json.loads((root/'evidence/inputs.json').read_text(encoding='utf-8-sig')).get('provenance')=='codex-import'):
    raise SystemExit('本地模型项目已禁用 V2Fun API。请运行 flow.py handoff。')
views=args.plan.startswith('views-')
surface=args.plan.split('-')[-1]
cost={'hd':47,'standard':42,'gray':20}[surface]
def sha(data):return hashlib.sha256(data).hexdigest()
def enc(data):
 tag='png' if data.startswith(b'\x89PNG') else 'jpeg' if data.startswith(b'\xff\xd8\xff') else None
 if not tag:raise ValueError('Use PNG or JPEG')
 return 'data:image/'+tag+';base64,'+base64.b64encode(data).decode('ascii')
def read(file):return json.loads(file.read_text(encoding='utf-8-sig'))
jobs=root/'api-jobs'
refs=root/'references'
server=root/'.v2fun/server.json'
if args.command=='balance':
 if (any((jobs/r).exists() for r in ('mesh.json','multiview/reference.json')) or (root/'.v2fun/plan.json').exists()) and not server.exists():
  sys.exit('Missing original service binding. No migration.')
 try:
  client=Client(load_config(root,region=args.region),binding=read(server) if server.exists() else None)
  print(client.region, 'verified balance',validate_balance(client.request('/balance')) if not hasattr(client,'balance') else client.balance)
 except Exception as ex:
  sys.exit('Balance check failed: '+type(ex).__name__+' '+str(getattr(ex,'code','')))
 sys.exit(0)
if sys.flags.optimize:sys.exit('Run without -O')
art=[p for p in (root/'original').glob('art.*') if p.suffix in {'.png','.jpg','.jpeg'}]
if len(art)!=1:sys.exit('Expected one original/art.png or art.jpg')
src=art[0].read_bytes()
if not server.exists():sys.exit('First verify the region and balance')
if args.command=='run' and args.limit < cost+10*int(views):sys.exit('Credit limit too low')
client=Client(load_config(root,region=args.region),binding=read(server))
def log(*args):print(*args,flush=True)
def step(mesh):
 stage='meshes' if mesh else 'images'
 record=jobs/('mesh.json' if mesh else 'multiview/reference.json')
 output=root/('source-models/mesh.glb' if mesh else 'references/multiview/views.png')
 endpoint='/3d_models/meshes' if mesh else '/images/edits'
 price=cost if mesh else 10
 if record.exists():
  st=read(record)
  assert st['server']==client.binding() and st.get('task_uuid')
  if output.is_file() and sha(output.read_bytes())==st.get('sha256'):return
  if st['status']=='FAILED':raise ValueError('Failed source task')
  task=client.request(endpoint+'/'+st['task_uuid'])
 else:
  if args.command!='run':raise RuntimeError('No paid creates on resume')
  budget=Budget(root)
  assert budget.counts()[0]==int(mesh and views) and budget.data['stage_limits']==dict(images=int(views),meshes=1)
  if mesh:
   use=read(refs/'verified.json')
   if use.get('single')==sha(src):
    hashes={'original':sha(src)};inputs=dict(input_image=enc(src))
   else:
    assert 'front' in use and set(use)<=set(('front','left','right','back'))
    content={k:(refs/(k+'.png')).read_bytes() for k in use}
    hashes={k:sha(v) for k,v in content.items()}
    assert hashes==use
    inputs=dict(input_images={k:enc(v) for k,v in content.items()})
   params=dict(model='pro',with_texture=surface!='gray',hd_texture=surface=='hd',pbr_texture=surface!='gray')
  else:
   prompt=(refs/'multiview/brief.txt').read_text(encoding='utf-8-sig')
   inputs=dict(input_images=[enc(src)],prompt=prompt)
   hashes={'original':sha(src),'prompt':sha(prompt.encode())}
   params=dict(model='v2fun-image-2',size='1280x720',background='opaque')
  bal=validate_balance(client.request('/balance'))
  if bal<price+(0 if mesh else cost):sys.exit('Insufficient credits before '+stage)
  plan=dict(part_id='mesh' if mesh else 'reference',server=client.binding(),endpoint=endpoint,parameters=params,reference_sha256=hashes,cost=price,pricing=client.binding()['docs_base_url']+'/zh/pricing')
  st=dict(plan,plan_sha256=sha(json.dumps(plan,sort_keys=True).encode()),status='SUBMITTING',started_at=time.time(),balance_before=bal,submission_outcome='uncertain')
  budget.reserve(record,stage);save(record,st)
  try:
   task=client.request(endpoint,dict(**params,**inputs,options={'block':False}))
   if not task.get('task_uuid'):raise ValueError('No confirmed UUID')
  except Exception as e:
   st.update(status='UNCONFIRMED',execution_phase='needs_attention',error_type=type(e).__name__,http_status=getattr(e,'code',None))
   save(record,st);budget.outcome(record,'uncertain');raise
  st.update(task_uuid=task['task_uuid'],status=task.get('status','QUEUED'),submission_outcome='created')
  save(record,st);budget.outcome(record,'created',st['task_uuid'])
 log('Task',stage,st['task_uuid'],record)
 prev=None;delay=15;start=time.time()
 while time.time()-start<3600:
  if task:
   s=task.get('status')
   if s not in ['QUEUED','PROCESSING','COMPLETED','FAILED']:raise ValueError('Unknown state')
   st.update(status=s,reported_model=task.get('model'),updated_at=time.time(),execution_phase='downloading' if s=='COMPLETED' else 'failed' if s=='FAILED' else 'remote_processing')
   save(record,st)
   if s!=prev:log(stage,s);prev=s
   if s=='FAILED':raise ValueError('Failed')
   if s=='COMPLETED':break
  time.sleep(delay)
  try:task=client.request(endpoint+'/'+st['task_uuid']);delay=15
  except (OSError,ValueError) as ex:task=None;delay=125;log('Pause GET',type(ex).__name__)
 else:raise TimeoutError('Resume from ID')
 meta=task.get('metadata') or []
 if isinstance(meta,dict):meta=[meta]
 res=task.get('result') or []
 if isinstance(res,str):res=[res]
 links=[d for m in meta if isinstance(m,dict) for d in m.get('downloads') or [] if isinstance(d,dict) and d.get('asset_path') in res and (not mesh or str(d.get('asset_path')).lower().endswith('.glb'))]
 if not links:sys.exit('No matching signed download, check the saved task ID. Do not resubmit.')
 for i in range(4):
  try:
   blob=client.download(links[0]['download_url'])
   if mesh:assert blob[:4]==b'glTF' and struct.unpack_from('<I',blob,8)[0]==len(blob)
   else:assert blob[:3] in (b'\x89PN',b'\xff\xd8\xff',b'RIF')
   break
  except Exception:
   if i==3:raise
   time.sleep(6)
 temp=output.with_suffix('.part');temp.write_bytes(blob);temp.replace(output)
 st.update(sha256=sha(blob),size=len(blob),execution_phase='downloaded',completed_at=time.time())
 st['local_model' if mesh else 'local_image']=str(output.relative_to(root));save(record,st)
 st['balance_after']=validate_balance(client.request('/balance'));save(record,st)
 log('Received',output,len(blob),'Remaining',st['balance_after'])
lock=jobs/'pipeline.lock'
with lock.open('x') as f:f.write(str(os.getpid()))
try:
 spec=dict(original=sha(src),plan=args.plan,server=client.binding(),credits=cost+int(views)*10)
 contract=root/'.v2fun/plan.json'
 if contract.exists():
  if read(contract)!=spec:raise ValueError('Plan mismatch')
 elif args.command=='run' and not Budget(root).counts()[0]:
  if views and (refs/'verified.json').exists():sys.exit('Review the generated sheet before selecting references')
  save(contract,spec)
 else:raise RuntimeError('Missing task plan')
 if views:step(False)
 if args.command=='resume' and not (jobs/'mesh.json').exists():sys.exit(0)
 log('Awaiting approved references')
 for i in range(args.wait_review+1):
  if (jobs/'mesh.json').exists() or (refs/'verified.json').exists():step(True);break
  time.sleep(1)
 else:sys.exit('Review pending. Run with the same ledger after inspection.')
 import flow
 flow.r=root
 flow.a=argparse.Namespace(notes='')
 payload=flow.handoff()
 write_path=root/'evidence/handoff.json'
 flow.write(write_path,dict(data=payload))
 log('HANDOFF_READY',payload['dispatch'])
except Exception as e:
 log('Paused',type(e).__name__,getattr(e,'code',None));sys.exit(2)
finally:lock.unlink(missing_ok=True)
