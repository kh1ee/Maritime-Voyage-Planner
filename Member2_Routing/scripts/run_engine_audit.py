"""Seeded exhaustive port pairs and non-benchmark model-level audit."""
from pathlib import Path
import csv, json, math, random, itertools, sys, hashlib
from collections import defaultdict, Counter
from concurrent.futures import ThreadPoolExecutor
ROOT=Path(__file__).resolve().parents[1]; sys.path.insert(0,str(ROOT))
import networkx as nx
from voyage_planner import VoyagePlanner
from voyage_planner.config import TAG_TO_PASSAGE
from voyage_planner.gates import gate_for
SEED=20261202
R=6371008.8*0.000539956803

def vec(p):
    l,t=map(math.radians,p); return (math.cos(t)*math.cos(l),math.cos(t)*math.sin(l),math.sin(t))
def dot(a,b): return sum(x*y for x,y in zip(a,b))
def cross(a,b): return (a[1]*b[2]-a[2]*b[1],a[2]*b[0]-a[0]*b[2],a[0]*b[1]-a[1]*b[0])
def norm(a): return math.sqrt(dot(a,a))
def angle(a,b): return math.atan2(norm(cross(a,b)),dot(a,b))
def dist(a,b): return R*angle(vec(a),vec(b))
def key(p): return (round((p[0]+180)%360-180,7),round(p[1],7))
def independent_gate(a,b,lon,lat):
    av,bv=vec(a),vec(b); ab=angle(av,bv)
    if ab<1e-11: return False
    m=math.radians(lon); normal=(-math.sin(m),math.cos(m),0.)
    line=cross(cross(av,bv),normal)
    def on(v): return dot(v,(math.cos(m),math.sin(m),0))>=-1e-10 and math.degrees(math.asin(max(-1,min(1,v[2]))))<=lat+1e-8
    if norm(line)<1e-12: return any(on(v) for v in (av,bv))
    v=tuple(x/norm(line) for x in line)
    return any(on(q) and abs(angle(av,q)+angle(q,bv)-ab)<1e-9 for q in (v,tuple(-x for x in v)))

class Audit:
    def __init__(self):
        self.p=VoyagePlanner(); self.g=self.p.backend._network(); self.rng=random.Random(SEED)
        self.gates={k:(v.longitude,v.latitude) for k,v in self.p.data.passages.items() if k.startswith('CAPE')}
        self.rows=[]; self.edges=defaultdict(list); self.labels={}; self.base=nx.Graph(); self.base.add_nodes_from(self.g)
        self.vectors={n:vec(n) for n in self.g}; self.snap_cache={}; self.base_dist={}
        for u,v,d in self.g.edges(data=True):
            ids={TAG_TO_PASSAGE[d['passage']]} if d.get('passage') in TAG_TO_PASSAGE else set()
            ids.update(k for k,(lon,lat) in self.gates.items() if independent_gate(u,v,lon,lat))
            self.labels[u,v]=self.labels[v,u]=ids
            self.edges[key(u),key(v)].append((d['weight'],ids,d.get('passage')))
            if u!=v: self.edges[key(v),key(u)].append((d['weight'],ids,d.get('passage')))
            if d.get('passage')!='northwest': self.base.add_edge(u,v,weight=d['weight'])
        for k in self.gates:
            gate=gate_for(self.p.data.passages[k]); bad=sum((k in self.labels[u,v])!=gate.blocks_segment(u,v) for u,v in self.g.edges())
            self.record('gate_edge_scan',k,not bad,details=f'{self.g.number_of_edges()} edges; {bad} disagreements')
        self.digest=self.graph_digest()
    def graph_digest(self): return hashlib.sha256(repr([(u,v,sorted(d.items())) for u,v,d in self.g.edges(data=True)]).encode()).hexdigest()
    def record(self,category,label,ok,**kw): self.rows.append(dict(category=category,case=label,passed=bool(ok),**kw))
    def check(self,category,label,fn):
        try: self.record(category,label,True,**(fn() or {}))
        except Exception as e: self.record(category,label,False,details=f'{type(e).__name__}: {e}')
    def nearest(self,q):
        q=tuple(q)
        if q not in self.snap_cache:
            a=vec(q); self.snap_cache[q]=min(angle(a,b) for b in self.vectors.values())*R
        return self.snap_cache[q]
    def oracle(self,source,target,req,exc):
        req=set(req); exc=set(exc)
        if not req and not exc:
            if source not in self.base_dist: self.base_dist[source]=nx.single_source_dijkstra_path_length(self.base,source)
            return self.base_dist[source].get(target,math.inf)
        bits={pid:1<<i for i,pid in enumerate(sorted(req))}; goal=(1<<len(bits))-1
        graph=nx.DiGraph(); graph.add_nodes_from((n,m) for n in self.g for m in range(goal+1))
        for u,v,d in self.g.edges(data=True):
            ids=self.labels[u,v]
            if d.get('passage')=='northwest' or ids&exc: continue
            flag=sum(bits.get(pid,0) for pid in ids)
            for m in range(goal+1):
                graph.add_edge((u,m),(v,m|flag),weight=d['weight']); graph.add_edge((v,m),(u,m|flag),weight=d['weight'])
        try: return nx.shortest_path_length(graph,(source,0),(target,goal),weight='weight',method='dijkstra')
        except nx.NetworkXNoPath: return math.inf
    @staticmethod
    def ids(x): return set(x if isinstance(x,list) else [x] if x else [])
    def verify(self,r,req=(),exc=()):
        assert r['status']=='success',r
        pts=r['route_geometry']['coordinates']; assert len(pts)>=2
        assert all(math.isfinite(lon) and -90<=lat<=90 for lon,lat in pts)
        assert all(abs(a[0]-b[0])<=180+1e-8 for a,b in zip(pts,pts[1:]))
        rp=r['routing_points']; assert len(rp)==2
        a,b=[(p['network_longitude'],p['network_latitude']) for p in rp]
        assert key(pts[0])==key(a) and key(pts[-1])==key(b)
        for p,node in zip(rp,(a,b)):
            q=(p['requested_longitude'],p['requested_latitude']); d=dist(q,node)
            assert d-self.nearest(q)<1e-5,('not nearest',q,node,d,self.nearest(q))
            assert abs(p['snap_distance_nm']-d)<0.11
        found=set(); cost=0.
        for u,v in zip(pts,pts[1:]):
            k=(key(u),key(v)); choices=self.edges.get(k,[])
            if k[0]==k[1] and not choices: continue
            choices=[x for x in choices if x[2]!='northwest' and not (x[1]&set(exc))]
            assert choices,('not permitted graph edge',u,v)
            w,ids,tag=min(choices,key=lambda x:x[0]); cost+=w; found.update(ids)
        assert set(r['passages_used'])==found,(r['passages_used'],found)
        assert set(req)<=found and not found&set(exc)
        assert [e['passage_id'] for e in r['passage_evidence']]==r['passages_used']
        for e in r['passage_evidence']:
            i=e['edge_index']; assert key(e['start_node'])==key(pts[i]) and key(e['end_node'])==key(pts[i+1]); assert e['passage_id'] in self.labels[tuple(e['start_node']),tuple(e['end_node'])]
        length=sum(dist(u,v) for u,v in zip(pts,pts[1:])); assert abs(length-r['distance_nm'])<=0.051,(length,r['distance_nm'])
        standard=r['route_geometry_geojson']; lines=[standard['coordinates']] if standard['type']=='LineString' else standard['coordinates']
        assert lines and all(len(line)>=2 and all(-180<=lon<=180 and -90<=lat<=90 for lon,lat in line) for line in lines)
        assert all(abs(u[0]-v[0])<=180+1e-8 for line in lines for u,v in zip(line,line[1:]))
        standard_length=sum(dist(u,v) for line in lines for u,v in zip(line,line[1:])); assert abs(standard_length-length)<1e-5,(standard_length,length)
        expected=self.oracle(a,b,req,exc); assert abs(cost-expected)<1e-5,(cost,expected)
        json.dumps(r,allow_nan=False)
        return dict(distance_nm=r['distance_nm'],graph_weight=round(cost,4),oracle_weight=round(expected,4),passages='|'.join(r['passages_used']),status='success')
    def route_case(self,body,allow_no_path=False):
        req=self.ids(body.get('required_passage')); exc=self.ids(body.get('excluded_passage')); r=self.p.handle_route(body)
        if r['status']=='error' and allow_no_path:
            assert r['error_code']=='ROUTE_NOT_FOUND',r
            p=self.p._parse_leg(body,None,True); a=self.p.backend._snap(p.origin.route_point); b=self.p.backend._snap(p.destination.route_point)
            assert math.isinf(self.oracle(a,b,req,exc)),('false no-path',body)
            return dict(status='verified_unreachable',details=r['message'])
        return self.verify(r,req,exc)
    def run(self):
        ids=list(self.p.data.ports); positions=list(self.p.data.positions); passes=list(self.p.data.passages)
        for a,b in itertools.permutations(ids,2):
            body=dict(origin_port_id=a,destination_port_id=b); self.check('all_directed_ports',f'{a}->{b}',lambda body=body:self.route_case(body))
        print('port pairs complete',flush=True)
        for a,b in itertools.product(positions,ids):
            for rev in (False,True):
                body=dict(origin_position_id=a,destination_port_id=b) if not rev else dict(origin_port_id=b,destination_position_id=a)
                self.check('all_synthetic_port_directions',str(body),lambda body=body:self.route_case(body))
        coords=[(180,0),(-180,0),(0,90),(180,90),(0,-90),(179.99,65),(-179.99,65),(179.9,-20),(-179.9,-20)]
        coords += [(self.rng.uniform(-180,180),self.rng.uniform(-80,80)) for _ in range(64)]
        for i,(lon,lat) in enumerate(coords):
            body=dict(origin_coordinates=dict(longitude=lon,latitude=lat),destination_port_id=self.rng.choice(ids)); self.check('arbitrary_coordinates',f'{i}: {lon:.5f},{lat:.5f}',lambda body=body:self.route_case(body))
        print('coordinates complete',flush=True)
        for i in range(48):
            a,b=self.rng.sample(ids,2); order=self.rng.sample(passes,len(passes)); nr=[0,1,1,2,0,3,4,0][i%8]; ne=[1,0,1,1,3,0,0,6][i%8]
            body=dict(origin_port_id=a,destination_port_id=b,required_passage=order[:nr],excluded_passage=order[nr:nr+ne]); self.check('random_constraints',f'{i}: {a}->{b} require {body["required_passage"]} exclude {body["excluded_passage"]}',lambda body=body:self.route_case(body,True))
        print('constraints complete',flush=True)
        for i in range(24):
            stops=self.rng.sample(ids,self.rng.randint(3,6)); body=dict(origin_port_id=stops[0],destination_port_id=stops[-1],waypoints=stops[1:-1]);
            def itinerary(stops=stops,body=body):
                r=self.p.multi_leg(stops); v=self.p.route(body); legs=[self.p.port_to_port(a,b)['distance_nm'] for a,b in zip(stops,stops[1:])]; total=round(sum(legs),1)
                assert r['total_distance_nm']==v['distance_nm']==total and r['distance_by_leg_nm']==v['distance_by_leg_nm']==legs
                for leg in r['legs']: self.verify(dict(leg,status='success'))
                assert abs(sum(dist(a,b) for a,b in zip(v['route_geometry']['coordinates'],v['route_geometry']['coordinates'][1:]))-total)<=len(legs)*0.051
                return dict(distance_nm=total,status='success')
            self.check('random_multi_leg','->'.join(stops),itinerary)
        for i in range(12):
            a,b=self.rng.sample(ids,2); pid=self.rng.choice(passes); body=dict(origin_port_id=a,destination_port_id=b)
            def comparison(body=body,pid=pid):
                x=self.p.handle_route(dict(body,excluded_passage=pid)); y=self.p.route(body); r=self.p.handle_compare(dict(body,options=[dict(route_name='base'),dict(route_name='excluded',excluded_passage=pid)]))
                if x['status']=='error': assert r['status']=='error'; return dict(status='verified_unreachable')
                assert r['status']=='success' and [o['distance_nm'] for o in r['options']]==[y['distance_nm'],x['distance_nm']]
                assert r['distance_difference_nm']==round(abs(x['distance_nm']-y['distance_nm']),1)
                return dict(distance_nm=r['distance_difference_nm'],status='success')
            self.check('random_comparison',str(body)+pid,comparison)
        routes={r['case']:r for r in self.rows if r['category']=='all_directed_ports' and r['passed']}
        for a,b in itertools.combinations(ids,2):
            def reverse(a=a,b=b):
                f=routes[f'{a}->{b}']; r=routes[f'{b}->{a}']; assert abs(f['graph_weight']-r['graph_weight'])<1e-5
                assert abs(f['distance_nm']-r['distance_nm'])<=0.2+1e-9
                return dict(distance_nm=round(abs(f['distance_nm']-r['distance_nm']),1))
            self.check('reverse_pair',f'{a}<->{b}',reverse)
        cases=[dict(origin_coordinates=dict(latitude=10**1000,longitude=0),destination_port_id=ids[0]),dict(origin_port_id=ids[0],destination_port_id=ids[1],waypoints=0),dict(origin_port_id=ids[0],destination_port_id=ids[1],intermediate_stops={}),dict(origin_port_id=ids[0],destination_port_id=ids[1],waypoints=['SGSIN'],intermediate_stops=['HKHKG']),dict(origin_port_id=ids[0],destination_port_id=ids[1],waypoints=['SGSIN']*100),dict(origin_port_id=ids[0],destination_port_id=ids[1],required_passage='PANAMA',excluded_passage='PANAMA'),dict(origin_coordinates=dict(latitude=float('nan'),longitude=0),destination_port_id=ids[0])]
        for i,body in enumerate(cases):
            def invalid(body=body): assert self.p.handle_route(body)['status']=='error'
            self.check('invalid_request',f'route {i}',invalid)
        def discontinuous(): assert self.p.handle_voyage(dict(legs=[dict(origin_port_id=ids[0],destination_port_id=ids[1]),dict(origin_port_id=ids[2],destination_port_id=ids[3])]))['status']=='error'
        self.check('invalid_request','disconnected itinerary',discontinuous)
        bodies=[dict(origin_port_id=a,destination_port_id=b,excluded_passage=self.rng.choice(passes)) for a,b in (self.rng.sample(ids,2) for _ in range(24))]; serial=[self.p.handle_route(b) for b in bodies]
        cold=VoyagePlanner();
        with ThreadPoolExecutor(max_workers=8) as pool: parallel=list(pool.map(cold.handle_route,bodies))
        for i,(a,b) in enumerate(zip(serial,parallel)): self.record('concurrency_repeatability',str(i),a==b)
        self.record('graph_immutability','graph edges + attributes unchanged',self.graph_digest()==self.digest)
        snap_rows=[]
        for lon,lat in coords:
            q=(lon,lat); old=self.g.kdtree.query(q); new=self.p.backend._snap(q)
            snap_rows.append(dict(longitude=lon,latitude=lat,old_node=list(old),new_node=list(new),old_snap_nm=round(dist(q,old),3),new_snap_nm=round(dist(q,new),3)))
        (ROOT/'results'/'engine_audit_snap_comparison.json').write_text(json.dumps(snap_rows,indent=2),encoding='utf-8')
        totals={k:{'passed':sum(r['passed'] for r in self.rows if r['category']==k),'total':sum(r['category']==k for r in self.rows)} for k in sorted({r['category'] for r in self.rows})}; folder=ROOT/'results'; fields=sorted(set().union(*(r.keys() for r in self.rows)))
        with (folder/'engine_audit_cases.csv').open('w',newline='',encoding='utf-8') as f:
            w=csv.DictWriter(f,fieldnames=fields);w.writeheader();w.writerows(self.rows)
        summary=dict(seed=SEED,engine=self.p.backend.engine_info(),categories=totals,total=len(self.rows),passed=sum(r['passed'] for r in self.rows),failures=[r for r in self.rows if not r['passed']],limitations=['Oracle uses a separately constructed graph but the same underlying Marnet data and rounded edge weights, not nautical charts or published distance references.','Canal/strait usage means tagged-edge traversal; cape usage means a team-defined gate encounter.','Coordinates may be on land; no navigable access is certified.'])
        (folder/'engine_audit_summary.json').write_text(json.dumps(summary,indent=2),encoding='utf-8'); print(json.dumps(summary,indent=2)); return 0 if summary['passed']==summary['total'] else 1
if __name__=='__main__': sys.exit(Audit().run())
