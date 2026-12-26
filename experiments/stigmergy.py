"""Throwaway experiment: does stigmergy work for the haulers too, with a mark that keeps the others away?

python stigmergy.py --out FOLDER [--workers N] [--ticks 60000] JOB [JOB...]     JOB is variant:first-last, as in repel:1-16
python stigmergy.py --out FOLDER --summary

It changes the agents at run time, never the code of the simulator: PYTHONPATH says which copy of it to use.
Each simulation writes one JSON file, and is skipped if the file is there already.
"""
import argparse,collections,json,os,time
from pathlib import Path
from multiprocessing import Pool
import numpy as np
NB={"behaviour.news.beacons":False,"behaviour.news.reports":False}
OLD={"stations.last_level":1,"stations.founding":False}
V={ # name: settings, patches
 "all":({},()), "none":(NB,()),
 "beacons":({"behaviour.news.reports":False},()), "reports":({"behaviour.news.beacons":False},()),
 "minerdeaf":({},("minerdeaf",)), "haulerdeaf":({},("haulerdeaf",)),
 "all_L1":(OLD,()), "none_L1":({**OLD,**NB},()),
}
def hauler_learn(self,site):  # it passes the news on, but does not follow them
    a=self.environment.names.get(site.asteroid,-1)
    if a>=0 and (a not in self.sites or self.sites[a].tick<site.tick): self.sites[a]=site
def patch(names):
    ACTIVE.update(names)
    from hive_orbit.agents.ships import miner,hauler,ship
    if "minerdeaf" in names: miner.Miner.learn=lambda self,site:None
    if "haulerdeaf" in names: hauler.Hauler.learn=hauler_learn
    for n in names:
        if n in EXTRA: EXTRA[n]()
def _balance():
    from hive_orbit.agents.ships.miner import Miner
    def value(self,a):
        c,site=self.environment.spectral_class(a),self.sites.get(a)
        useful=0.05+0.95*(c.metal*self.need.metal+(1-c.metal)*self.need.silicate)
        if site is None: return self.settings.asteroids.expected_grade(c)*useful
        return site.grade*site.remaining*useful*float(np.exp(-(self.tick-site.tick)/self.behaviour.news.lifetime))
    Miner.value=value
def _poorown():  # the threshold to leave a site ignores what the others say
    from hive_orbit.agents.ships.miner import Miner
    mark=Miner._mark
    def m(self,w):
        mark(self,w); self.__dict__.setdefault("own",{})[self.body]=self.sites[self.body]
    Miner._mark=m
    def cmp(self):
        A,e=self.settings.asteroids,self.environment; own=self.__dict__.get("own",{})
        y=[o.grade*o.remaining if (o:=own.get(a)) else A.expected_grade(e.spectral_class(a)) for a in e.asteroids.tolist()]
        self.poor=max(self.behaviour.miner.poor*sum(y)/len(y),self.behaviour.miner.poorest)
    Miner._compare_sites=cmp
def _solo():  # a site is worth less for each miner already there or on its way
    from hive_orbit.agents.ships.miner import Miner
    v0=Miner.value
    def value(self,a):
        e=self.engine; n=sum(x is not self and x.hull=="miner" and ((x.body==a and x.state.value in("digging","full")) or (x.ship in e.trips and e.trips[x.ship].target==a)) for x in self.model.ships.values())
        return v0(self,a)/(1+2*n)
    Miner.value=value
TAU=[800.]
def _repel():
    """A hauler that waits at an asteroid leaves a repellent mark there, which evaporates. The others read it by radio,
    as they read the beacons, and hear of it at the station with the reports on the sites."""
    from hive_orbit.agents.ships.hauler import Hauler
    from hive_orbit.agents.ships.ship import ShipAgent, State
    def put(self):
        a=self.body; self.environment.__dict__.setdefault("marks",{})[a]=self.tick; self.__dict__.setdefault("marks",{})[a]=self.tick
    arr=Hauler.arrived
    def arrived(self): put(self); arr(self)
    Hauler.arrived=arrived
    work=Hauler.work
    def w(self):
        if self.state==State.LISTENING and (self.tick+self.ship)%100==0: put(self)
        work(self)
    Hauler.work=w
    per=ShipAgent.perceive
    def perceive(self):
        per(self)
        if self.hull in("miner","hauler") and (self.tick+self.ship)%10==0:
            M=self.environment.__dict__.setdefault("marks",{}); own=self.__dict__.setdefault("marks",{})
            near=self.distances()*self.engine.scenario.world_scale<=self.model.network.radius
            for a in self.environment.asteroids[near].tolist():
                if M.get(a,-1)>own.get(a,-1): own[a]=M[a]
    ShipAgent.perceive=perceive
    rep=ShipAgent._report
    def report(self):
        rep(self); own=self.__dict__.setdefault("marks",{})
        last=sorted(own.items(),key=lambda x:-x[1])[:self.behaviour.news.report_sites]
        for n in self.in_range("miner","hauler"):
            o=self.model.ships[self.model.ship_of(n)].__dict__.setdefault("marks",{})
            for a,t in last:
                if t>o.get(a,-1): o[a]=t
    ShipAgent._report=report
    leave=Hauler._leave_for
    def lf(self,weight):
        own=self.__dict__.setdefault("marks",{})
        f=np.array([1-np.exp(-(self.tick-own[a])/TAU[0]) if a in own else 1. for a in self.environment.asteroids.tolist()])
        return leave(self,weight*np.maximum(f,.02))
    Hauler._leave_for=lf
def _threshold():
    """The simulator follows the news of cargo whenever there is any. Here a hauler follows them with a probability that grows
    with the strongest sign, as a miner does (a response threshold, its own), and otherwise looks elsewhere."""
    from hive_orbit.agents.ships.hauler import Hauler
    from hive_orbit.agents.ships.ship import State
    def choose_zone(self):
        b,e=self.behaviour,self.environment; near=1/(1+self.distances()/b.trips.near); rocks=e.asteroids.tolist()
        if not hasattr(self,"threshold"): self.threshold=self.model.rng.uniform(.3,.7)
        cargo=np.zeros(len(rocks)); sign=0.; marks=self.__dict__.get("marks",{})
        for k,a in enumerate(rocks):
            amount,tick=self.waiting.get(a,(0.,0))
            if amount>0 and a!=self.body and self.tick-tick<b.news.waiting_expiry:
                trust=np.exp(-(self.tick-tick)/b.news.waiting_lifetime); cargo[k]=(amount+b.hauler.smallest_pickup)*trust*near[k]
                free=1-np.exp(-(self.tick-marks[a])/TAU[0]) if "repel" in ACTIVE and a in marks else 1.
                sign=max(sign,amount/2*trust*free)
        grades=np.array([self.settings.asteroids.expected_grade(e.spectral_class(a)) for a in rocks])
        guess=grades*near**2*(e.asteroids!=self.body)
        follow=self.model.rng.random()<sign**2/(sign**2+self.threshold**2)
        for weight in ((cargo,guess) if follow else (guess,cargo)):
            if weight.any() and self._leave_for(weight): self.enter(State.PATROLLING); return True
        return False
    Hauler.choose_zone=choose_zone
ACTIVE=set()
def _damp():
    """A miner leaves no sign of cargo while haulers are around, as ants leave less pheromone on crowded food."""
    from hive_orbit.agents.ships.miner import Miner
    mark=Miner._mark
    Miner._mark=lambda self,waiting: mark(self,0.0 if waiting>0 and self.in_range("hauler") else waiting)
def _slow(): TAU[0]=2000.
def _fast(): TAU[0]=300.
EXTRA={"repel":_repel,"damp":_damp,"threshold":_threshold,"slow":_slow,"fast":_fast,"balance":_balance,"poorown":_poorown,"solo":_solo}
V.update({"thr":({},("threshold",)),"thr_repel":({},("threshold","repel")),"thr_repel_slow":({},("threshold","repel","slow")),"thr_damp":({},("threshold","damp")),"thr_repel_L1":(OLD,("threshold","repel")),"repel_fast":({},("repel","fast")),"repel":({},("repel",)),"damp":({},("damp",)),"repel_damp":({},("repel","damp")),"repel_slow":({},("repel","slow")),"repel_L1":(OLD,("repel",)),"repel_solo":({},("repel","solo")),"haulerdeaf_L1":(OLD,("haulerdeaf",)),"haulerdeaf_solo":({},("haulerdeaf","solo")),"haulerdeaf_balance":({},("haulerdeaf","balance")),"none_solo":(NB,("solo",)),"all_balance":({},("balance",)),"none_balance":(NB,("balance",)),"all_poorown":({},("poorown",)),"all_solo":({},("solo",)),
 "all_poor7":({"behaviour.miner.poor":0.7},()),"none_poor7":({**NB,"behaviour.miner.poor":0.7},())})
def run(a):
    name,seed,T,out=a; t0=time.time()
    kw,pt=V[name]; patch(pt)
    from hive_orbit.settings import load_settings
    from hive_orbit.simulation.model import HiveOrbit
    from hive_orbit.agents.ships.miner import Miner
    from hive_orbit.agents.ships.hauler import Hauler
    m=HiveOrbit("base",seed,settings=load_settings("base",kw)); e=m.engine; env=m.environment
    C=collections.Counter(); snaps=[]; at={}; built=[]
    k=e.scenario.world_scale; home=env.stations[0]
    def dist(b1,b2):
        p=e.bodies.state(float(e.tick),[b1,b2])[0]; return float(np.linalg.norm(p[0]-p[1])/k)
    start0=e._orders.start
    def start(trip):
        r=start0(trip)
        if r is not None:
            h=e.ships.hull[r.ship]; kind="home" if r.target in env.stations else "meet" if r.partner>=0 else "go"
            if h!="collector":
                C[f"{h}.{kind}.n"]+=1; C[f"{h}.{kind}.e"]+=r.energy; C[f"{h}.{kind}.t"]+=r.duration
                if kind=="go": C[f"{h}.go.dist"]+=dist(home,r.target)
        return r
    e._orders.start=start
    arr0=Miner.arrived
    def arrived(self):
        a=self.body; g,rem=env.survey(a); s=self.state.value
        C[f"arr.{s}.n"]+=1; C[f"arr.{s}.grade"]+=g; C[f"arr.{s}.rem"]+=rem; C[f"arr.{s}.rate"]+=g*rem
        C[f"arr.{s}.dist"]+=dist(home,a)
        C[f"arr.{s}.others"]+=sum(x is not self and x.hull=="miner" and x.body==a and x.state.value in("digging","full") for x in m.ships.values())
        arr0(self)
        C[f"arr.{s}.poor"]+= g*rem<self.poor
        C["poor.sum"]+=self.poor; C["known.sum"]+=len(self.sites); C["poor.n"]+=1
    Miner.arrived=arrived
    cs0=Miner.choose_site
    def cs(self):
        ok=cs0(self); C["choose."+("ok" if ok else "fail")]+=1; return ok
    Miner.choose_site=cs
    rc0=env.recharge
    def rc(ship):
        b=e.ships.energy[ship]; r=rc0(ship); C["recharge."+e.ships.hull[ship]]+=e.ships.energy[ship]-b; return r
    env.recharge=rc
    ul0=env.unload
    def ul(ship):
        b=e.cargo(ship); r=ul0(ship); C["unload."+e.ships.hull[ship]]+=b-e.cargo(ship); return r
    env.unload=ul
    dg0=env.dig
    def dg(ship):
        o=dg0(ship); C["dug"]+=o; C["dig.ticks"]+=1; return o
    env.dig=dg
    from hive_orbit.agents.stations.production import Production
    lp0=Production._launch
    def lp(self,bay,work):
        lp0(self,bay,work)
        if bay not in self.works: built.append((e.tick,work.what))
    Production._launch=lp
    ex0=env.exchange
    def ex(ship,other,energy,cargo):
        r=ex0(ship,other,energy,cargo)
        if r: C["ex.n"]+=1; C["ex.cargo"]+=cargo; C["ex.energy"]+=energy
        return r
    env.exchange=ex
    cz0=Hauler.choose_zone
    def cz(self):
        ok=cz0(self); C["zone."+("ok" if ok else "fail")]+=1
        C["zone.heard"]+=any(am>0 and a!=self.body and self.tick-t<2500 for a,(am,t) in self.waiting.items())
        if ok:
            a=e.trips[self.ship].target; am,t=self.waiting.get(a,(0.,0)); self.told=am if am>0 and self.tick-t<2500 else 0.
        return ok
    Hauler.choose_zone=cz
    ha0=Hauler.arrived
    def ha(self):
        a=self.body; t="told" if getattr(self,"told",0)>0 else "guess"
        here=[x for x in m.ships.values() if x.hull=="miner" and x.body==a and x.state.value in("digging","full")]
        C[f"v.{t}.n"]+=1; C[f"v.{t}.miner"]+=bool(here); C[f"v.{t}.said"]+=getattr(self,"told",0); C[f"v.{t}.found"]+=sum(x.load for x in here if x.transport.contract is None)
        C[f"v.{t}.ready"]+=any(x.load>=.5*x.capacity and x.transport.contract is None for x in here)
        C[f"v.{t}.rival"]+=any(x is not self and x.hull=="hauler" and x.body==a and x.state.value in("listening","loading") for x in m.ships.values())
        ha0(self)
    Hauler.arrived=ha
    levels=[]
    n=len(e.ring.slots); marks=(30,60,90,120)
    while e.tick<T:
        m.step()
        lv=[x.upgrading.level for x in m.stations.values()]
        if not levels or levels[-1][1]!=lv: levels.append((e.tick,lv))
        if e.tick%10==0:
            for x in m.ships.values():
                if x.hull in("miner","hauler"): C[f"st.{x.hull}.{x.state.value}"]+=10
        if e.tick%50==0:
            P=e.ships.pos; R=m.network.radius
            H=[x for x in m.ships.values() if x.hull=="hauler"]; L=[x for x in H if x.state.value=="listening"]
            M=[x for x in m.ships.values() if x.hull=="miner" and x.state.value in("digging","full")]
            lp_=np.array([P[x.ship] for x in L]).reshape(-1,2); mp=np.array([P[x.ship] for x in M]).reshape(-1,2)
            dm=np.linalg.norm(lp_[:,None]-mp[None],axis=2)<=R; dh=np.linalg.norm(lp_[:,None]-lp_[None],axis=2)<=R
            free=np.array([x.job is None and x.capacity-x.load>=.5 for x in L],bool)
            need=np.array([x.transport.contract is None and x.load+.01*np.prod(env.survey(x.body))*250>=x.capacity for x in M],bool)
            C["cov.N"]+=int(need.sum()); C["cov.Nheard"]+=int(dm[:,need].any(0).sum()) if len(L) else 0
            C["cov.M"]+=len(M); C["cov.Mheard"]+=int(dm.any(0).sum()) if len(L) else 0; C["cov.Mfree"]+=int(dm[free].any(0).sum()) if len(L) else 0
            C["cov.L"]+=len(L); C["cov.Lalone"]+=int((~dm.any(1)).sum()) if len(M) else len(L); C["cov.Lmates"]+=int(dh.sum())-len(L)
            C["cov.Lsame"]+=len(L)-len({x.body for x in L}); C["cov.H"]+=len(H)
        if e.tick%1000==0:
            c=int((e.ships.status==6).sum()); st=next(iter(m.stations.values()))
            left=sum(env._left.values()); 
            best=sorted((env._grade[a]*env._left[a]/env._initial[a] for a in env._left),reverse=True)
            w=env.warehouses[home]
            snaps.append(dict(tick=e.tick,coll=c,deliv=float(sum(x.delivered.sum() for x in env.warehouses.values())),recv=sum(x.received for x in env.warehouses.values()),energy=float(w.energy),stock=w.stock.tolist(),dv=np.sum([x.delivered for x in env.warehouses.values()],axis=0).tolist(),mv=env.mined.tolist(),left=left,best10=float(np.mean(best[:10])),mean=float(np.mean(best)),level=st.upgrading.level,nst=len(m.stations),
              miners=sum(x.hull=="miner" for x in m.ships.values()),haulers=sum(x.hull=="hauler" for x in m.ships.values()),waited=st.terminals.waited,calls=dict(m.calls),C={k:round(float(v),3) for k,v in C.items()}))
        c=int((e.ships.status==6).sum())
        for x in marks:
            if c>=x and x not in at: at[x]=e.tick
        if n in at: break
    d=dict(name=name,seed=seed,at=at,end=e.tick,snaps=snaps,built=built,levels=levels,init=sum(env._initial.values()),s=round(time.time()-t0))
    tmp=Path(out)/f"{name}_{seed}.tmp"; tmp.write_text(json.dumps(d)); os.replace(tmp,tmp.with_suffix(".json")); print(name,seed,at,d["s"],flush=True)
def summary(out):
    D=collections.defaultdict(dict)
    for f in sorted(Path(out).glob("*.json")):
        d=json.loads(f.read_text()); D[d["name"]][d["seed"]]=d
    print("variant: per seed, tick at half ring / full ring. Then means at tick 20000: R arrivals where another hauler already is, T visits led by news, U unheard calls, S served calls, C collectors")
    for n,by in D.items():
        print(n," ".join(f"{s}:{d['at'].get('60')}/{d['at'].get('120')}" for s,d in sorted(by.items())))
        r=[]
        for d in by.values():
            x=next((y for y in d["snaps"] if y["tick"]==20000),d["snaps"][-1]); c=x["C"]; g=lambda k:c.get(k,0)
            v=g("v.told.n")+g("v.guess.n"); r.append([100*(g("v.told.rival")+g("v.guess.rival"))/max(v,1),100*g("v.told.n")/max(v,1),x["calls"].get("transport unheard",0),x["calls"].get("transport served",0),x["coll"]])
        m=np.mean(r,axis=0); print(f"    n={len(by)} R={m[0]:.1f}% T={m[1]:.1f}% U={m[2]:.0f} S={m[3]:.0f} C={m[4]:.1f}")
if __name__=="__main__":
    p=argparse.ArgumentParser(); p.add_argument("--out",required=True); p.add_argument("--workers",type=int,default=4)
    p.add_argument("--ticks",type=int,default=60000); p.add_argument("--summary",action="store_true"); p.add_argument("jobs",nargs="*"); a=p.parse_args()
    Path(a.out).mkdir(parents=True,exist_ok=True); todo=[]
    for k,j in enumerate(a.jobs):
        n,r=j.split(":"); lo,_,hi=r.partition("-")
        todo+=[(s,k,n) for s in range(int(lo),int(hi or lo)+1) if not (Path(a.out)/f"{n}_{s}.json").exists()]
    todo=[(n,s,a.ticks,a.out) for s,k,n in sorted(todo)]  # by seed, so that a partial result compares all the variants
    if todo:
        import hive_orbit; print("simulator:",hive_orbit.__file__,"simulations:",len(todo),flush=True)
        with Pool(a.workers,maxtasksperchild=1) as q:
            for _ in q.imap_unordered(run,todo): pass
    summary(a.out)
