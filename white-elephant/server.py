"""Local multiplayer White Elephant. Run: python3 white-elephant/server.py"""
import json, secrets, random, threading, os
from http.server import ThreadingHTTPServer, SimpleHTTPRequestHandler
from urllib.parse import urlparse, parse_qs
from pathlib import Path
rooms = {}
lock = threading.RLock()
ROOT = Path(__file__).resolve().parent.parent

def require(ok, message):
    if not ok: raise ValueError(message)

def player(r, pid): return next(p for p in r['players'] if p['id']==pid)
def gift(r, gid): return next(g for g in r['gifts'] if g['id']==gid)
def owned(r,pid): return next((g for g in r['gifts'] if g['owner']==pid),None)
def log(r,s): r['log'].insert(0,s)
def advance(r):
    r['pending']=None; r['blocked']=[]; r['force']=False; r['love']=None
    if r['queue']:
        r['active']=r['queue'].pop(0); r['phase']='turn'
    else:
        unused=[p for p in r['players'] if not owned(r,p['id'])]
        if unused:
            r['active']=unused[0]['id']; r['phase']='turn'
            unused[0]['replacement']=None
        else: r['phase']='finished'; r['active']=None

def action(r,p,d):
    a=d['action']; pid=p['id']; host=pid==r['host']
    if a=='start':
        require(host and r['phase']=='lobby','Only the host can start the lobby.')
        require(len(r['players'])>=2,'Add at least two players.')
        order=r['players'][:]; random.shuffle(order)
        specials=d.get('specials',True) and len(order)>=4
        for i,x in enumerate(order):
            x['number']=i+1; x['replacement']=None
            x['powers']=[random.choice(['X-Ray','Trade-In'])] if d.get('extras',True) else []
        if specials:
            order[-1]['replacement']='Opportunity'; order[-2]['replacement']='Love'
        r['queue']=[x['id'] for x in order if not x['replacement']]
        r['gifts']=[{'id':i+1,'name':'Wrapped gift '+str(i+1),'owner':None,'steals':0,'opened':False,'brought':x['id']} for i,x in enumerate(r['players'])]
        log(r,'The numbers are drawn. Let the exchange begin!'); advance(r); return
    require(r['phase'] not in ['lobby','finished'],'The game is not active.')
    if a=='xray':
        require('X-Ray' in p['powers'],'You do not have X-Ray.')
        g=gift(r,int(d['gift'])); require(not g['opened'],'Choose a wrapped gift.')
        p['powers'].remove('X-Ray'); log(r,p['name']+' used X-Ray on gift '+str(g['id'])+'. '+player(r,g['brought'])['name']+' should whisper its contents.'); return
    if a=='love':
        require(p['replacement']=='Love' and not owned(r,pid),'Love is unavailable.')
        require(r['phase']=='turn' and not r['blocked'] and not r['force'] and pid!=r['active'],'Use Love at the start of a numbered turn.')
        require(sum(not g['opened'] for g in r['gifts'])>=2,'Two wrapped gifts are needed.')
        p['replacement']=None; r['love']=pid; r['lovegifts']=[]; r['force']=True
        log(r,p['name']+' revealed Love. Open two gifts!'); return
    if a=='opportunity':
        require(p['replacement']=='Opportunity' and not owned(r,pid),'Opportunity is unavailable.')
        require(r['phase']=='reveal' and not r['love'],'Use Opportunity after a normal opening.')
        g=gift(r,r['pending']); g['owner']=pid; g['steals']+=1; p['replacement']=None
        r['phase']='turn'; r['pending']=None; r['force']=True
        log(r,p['name']+' took gift '+str(g['id'])+' with Opportunity. The opener must open again.'); return
    if a=='lovechoose':
        require(r['phase']=='lovechoose' and (pid==r['love'] or host),'Love’s holder chooses.')
        gid=int(d['gift']); require(gid in r['lovegifts'],'Choose one of the two gifts.')
        for x in r['lovegifts']: gift(r,x)['owner']=r['love'] if x==gid else r['active']
        log(r,'Love’s gifts have been chosen.'); advance(r); return
    require(pid==r['active'] or host,'Wait for your turn.')
    actor=player(r,r['active'])
    if a=='open':
        require(r['phase']=='turn','Finish the current opening first.')
        g=gift(r,int(d['gift'])); require(not g['opened'],'That gift is already open.')
        g['opened']=True; g['name']=str(d.get('name','')).strip()[:100] or 'Gift '+str(g['id'])
        log(r,actor['name']+' opened '+g['name']+'.')
        if r['love']:
            r['lovegifts'].append(g['id'])
            if len(r['lovegifts'])==2: r['phase']='lovechoose'
        else: g['owner']=actor['id']; r['pending']=g['id']; r['phase']='reveal'
    elif a=='steal':
        require(r['phase']=='turn' and not r['force'],'You must open a gift now.')
        g=gift(r,int(d['gift'])); require(g['owner'] and g['owner']!=actor['id'] and g['steals']<3 and g['id'] not in r['blocked'],'That gift cannot be stolen.')
        previous=g['owner']; g['owner']=actor['id']; g['steals']+=1; r['blocked'].append(g['id']); r['active']=previous
        log(r,actor['name']+' stole '+g['name']+(' — LOCKED!' if g['steals']==3 else '.'))
    elif a=='continue':
        require(r['phase']=='reveal','Nothing to confirm.'); advance(r)
    elif a=='trade':
        require(r['phase']=='reveal' and 'Trade-In' in actor['powers'],'Trade-In is unavailable.')
        mine=gift(r,r['pending']); other=gift(r,int(d['gift']))
        require(other['owner'] and other['owner']!=actor['id'] and other['steals']<3 and mine['steals']<3,'Choose another unlocked held gift.')
        mine['owner'],other['owner']=other['owner'],mine['owner']; mine['steals']+=1; other['steals']+=1
        actor['powers'].remove('Trade-In'); log(r,actor['name']+' used Trade-In to swap with '+other['name']+'.'); advance(r)
    else: raise ValueError('Unknown action.')

class Handler(SimpleHTTPRequestHandler):
    def __init__(self,*args,**kwargs): super().__init__(*args,directory=str(ROOT),**kwargs)
    def reply(self,data,status=200):
        raw=json.dumps(data).encode(); self.send_response(status); self.send_header('Content-Type','application/json'); self.send_header('Cache-Control','no-store'); self.end_headers(); self.wfile.write(raw)
    def do_GET(self):
        if urlparse(self.path).path!='/api/state':
            path=urlparse(self.path).path
            allowed=path in ['/', '/index.html', '/style.css', '/script.js', '/white-elephant/', '/white-elephant/index.html', '/white-elephant/game.css', '/white-elephant/game.js'] or (path.startswith('/assets/') and '..' not in path)
            if not allowed: return self.send_error(404)
            return super().do_GET()
        try:
            with lock:
                q=parse_qs(urlparse(self.path).query); r=rooms[q['room'][0]]; token=q['token'][0]
                p=next(x for x in r['players'] if x['token']==token)
                state=json.loads(json.dumps(r))
                for x in state['players']:
                    x.pop('token',None)
                    if x['id']!=p['id']: x['powers']=[]; x['replacement']='Mystery' if x.get('replacement') else None
                self.reply({'room':state,'me':p['id']})
        except Exception: self.reply({'error':'Room or player not found. Create or join a room.'},404)
    def do_POST(self):
        try:
            require(int(self.headers.get('Content-Length',0))<10000,'Request too large.')
            d=json.loads(self.rfile.read(int(self.headers.get('Content-Length',0))))
            with lock:
                if self.path=='/api/create':
                    code=''.join(secrets.choice('ABCDEFGHJKLMNPQRSTUVWXYZ') for _ in range(5))
                    p={'id':secrets.token_hex(5),'token':secrets.token_hex(24),'name':str(d.get('name','Host')).strip()[:30] or 'Host','powers':[],'replacement':None}
                    rooms[code]={'code':code,'host':p['id'],'players':[p],'phase':'lobby','gifts':[],'log':[],'active':None}
                    return self.reply({'code':code,'token':p['token']})
                r=rooms.get(str(d.get('room','')).upper()); require(r is not None,'Room not found.')
                if self.path=='/api/join':
                    require(r['phase']=='lobby','This game has already started.'); require(len(r['players'])<40,'Room is full.')
                    name=str(d.get('name','')).strip()[:30]; require(bool(name),'Enter your name.')
                    p={'id':secrets.token_hex(5),'token':secrets.token_hex(24),'name':name,'powers':[],'replacement':None}; r['players'].append(p)
                    return self.reply({'code':r['code'],'token':p['token']})
                p=next((p for p in r['players'] if p['token']==d.get('token')),None); require(p is not None,'Rejoin this room.')
                action(r,p,d); self.reply({'ok':True})
        except (ValueError,KeyError,StopIteration,TypeError) as e: self.reply({'error':str(e) or 'Invalid action.'},400)

if __name__=='__main__':
    print('White Elephant running at http://localhost:8000/white-elephant/',flush=True)
    ThreadingHTTPServer(('0.0.0.0',int(os.environ.get('PORT',8000))),Handler).serve_forever()
