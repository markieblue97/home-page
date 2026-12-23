import unittest
from server import action, owned

def room(n=6):
    ps=[{'id':str(i),'name':'Player '+str(i),'powers':[],'replacement':None} for i in range(n)]
    return {'host':'0','players':ps,'phase':'lobby','gifts':[],'log':[],'active':None}

def call(r,p,a,**kw): action(r,r['players'][int(p)],{'action':a,**kw})

class GameTests(unittest.TestCase):
    def test_full_game(self):
        r=room(); call(r,'0','start',specials=False)
        while r['phase']!='finished':
            if r['phase']=='turn': call(r,r['active'],'open',gift=next(g['id'] for g in r['gifts'] if not g['opened']))
            else: call(r,r['active'],'continue')
        self.assertEqual(len({g['owner'] for g in r['gifts']}),6)
    def test_specials(self):
        r=room();call(r,'0','start')
        love=next(p for p in r['players'] if p['replacement']=='Love')
        opp=next(p for p in r['players'] if p['replacement']=='Opportunity')
        call(r,love['id'],'love');call(r,r['active'],'open',gift=1);call(r,r['active'],'open',gift=2)
        call(r,love['id'],'lovechoose',gift=1);self.assertEqual(owned(r,love['id'])['id'],1)
        call(r,r['active'],'open',gift=3);call(r,opp['id'],'opportunity')
        self.assertEqual(owned(r,opp['id'])['steals'],1)
        with self.assertRaises(ValueError):call(r,r['active'],'steal',gift=1)
        while r['phase']!='finished':
            if r['phase']=='turn':call(r,r['active'],'open',gift=next(g['id'] for g in r['gifts'] if not g['opened']))
            else:call(r,r['active'],'continue')
        self.assertEqual(len({g['owner'] for g in r['gifts']}),6)
    def test_lock_and_unauthorized(self):
        r=room();call(r,'0','start',specials=False)
        with self.assertRaises(ValueError):call(r,next(p['id'] for p in r['players'] if p['id'] not in [r['active'],'0']),'open',gift=1)
        call(r,r['active'],'open',gift=1);call(r,r['active'],'continue')
        for i in range(3):
            call(r,r['active'],'steal',gift=1)
            call(r,r['active'],'open',gift=i+2);call(r,r['active'],'continue')
        self.assertEqual(r['gifts'][0]['steals'],3)
        with self.assertRaises(ValueError):call(r,r['active'],'steal',gift=1)
    def test_trade_and_xray(self):
        r=room();call(r,'0','start',specials=False)
        a=r['active'];r['players'][int(a)]['powers']=['X-Ray'];call(r,a,'xray',gift=1)
        self.assertEqual(r['players'][int(a)]['powers'],[])
        call(r,a,'open',gift=1);call(r,a,'continue');b=r['active'];r['players'][int(b)]['powers']=['Trade-In']
        call(r,b,'open',gift=2);call(r,b,'trade',gift=1)
        self.assertEqual(owned(r,b)['id'],1);self.assertEqual([g['steals'] for g in r['gifts'][:2]],[1,1])

if __name__=='__main__':unittest.main()
