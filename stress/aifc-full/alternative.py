"""Alternative full-stress subgates: OpenSSL, ancestral moralization, exact Fractions."""
import json,sys,hashlib,subprocess,tempfile,pathlib,itertools
from fractions import Fraction
def sha(x):return hashlib.sha256(x).hexdigest()
def canon(x):return json.dumps(x,sort_keys=True,separators=(",",":"),ensure_ascii=True).encode()
def sig(x):
    if len(bytes.fromhex(x["key"]))!=32 or len(bytes.fromhex(x["signature"]))!=64:return False
    with tempfile.TemporaryDirectory() as d:
        p=pathlib.Path(d);(p/"key").write_bytes(bytes.fromhex("302a300506032b6570032100"+x["key"]));(p/"sig").write_bytes(bytes.fromhex(x["signature"]));(p/"msg").write_bytes(bytes.fromhex(x["message"]))
        return subprocess.run(["openssl","pkeyutl","-verify","-pubin","-keyform","DER","-inkey",str(p/"key"),"-rawin","-in",str(p/"msg"),"-sigfile",str(p/"sig")],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,timeout=5).returncode==0
def graph(x):
    v=x["nodes"];edges=x["edges"];z=set(x["z"]);a,b=x["a"],x["b"]
    if len(v)!=len(set(v)) or a==b or not {a,b}|z<=set(v) or {a,b}&z or z&set(x["forbidden"]):return {"ok":False}
    pa={n:set() for n in v}
    for u,w in edges:
        if u not in pa or w not in pa:return {"ok":False}
        pa[w].add(u)
    remain=set(v)
    while remain:
        free={n for n in remain if not pa[n]&remain}
        if not free:return {"ok":False}
        remain-=free
    anc={a,b}|z
    while True:
        t=anc|set().union(*(pa[n] for n in anc))
        if t==anc:break
        anc=t
    adj={n:set() for n in anc}
    for n in anc:
        for u in pa[n]:
            adj[u].add(n);adj[n].add(u)
        for u,w in itertools.combinations(pa[n],2):adj[u].add(w);adj[w].add(u)
    seen={a};q=[a]
    while q:
        for n in adj[q.pop()]-seen-z:seen.add(n);q.append(n)
    return {"ok":True,"separated":b not in seen}
def ledger(x):
    head="0"*64;seen=set()
    for i,e in enumerate(x["events"]):
        if e["index"]!=i or e["previous"]!=head or e["id"] in seen or e["payload_hash"]!=sha(bytes.fromhex(e["payload"])):return False
        seen.add(e["id"]);head=sha(b"AIFC-STRESS:EVENT:v1\0"+canon(e))
    c=x["checkpoint"]
    return bool(x["events"]) and head==x["trusted_head"]==c["head"] and c["count"]==len(x["events"]) and c["proof"]["message"]==canon({"count":c["count"],"head":head}).hex() and c["proof"]["key"]==x["trusted_key"] and sig(c["proof"])
def rational(s):
    if not isinstance(s,list) or len(s)!=2 or not all(isinstance(n,str) and n.isascii() and n.isdecimal() and (n=="0" or not n.startswith("0")) for n in s):raise ValueError("format")
    n,d=map(int,s);p=Fraction(n,d)
    if p.numerator!=n or p.denominator!=d or not 0<=p<=1:raise ValueError("range")
    return p
def asrat(p):return [str(p.numerator),str(p.denominator)]
def entropy(x):
    p=rational(x["p"]);k=x["k"]
    if type(k)is not int or k<1:raise ValueError("k")
    return {"ok":True,"cap":asrat(min(Fraction(1),k*p)),"admission":False}
def eprocess(x):
    E=Fraction(1);peak=E
    for a,l,h in x["steps"]:
        a,l=rational(a),rational(l)
        if type(h)is not int or h not in (0,1):raise ValueError("hit")
        if a==0 and h:return {"ok":False,"zero_cap_hit":True}
        E*=1-l+(l*h/a if a else 0);peak=max(peak,E)
    return {"ok":True,"e":asrat(E),"peak":asrat(peak)}
def solve(r):
    try:
        x=r["input"];k=r["kind"]
        if k=="ed25519":return {"ok":sig(x)}
        if k=="dag":return graph(x)
        if k=="ledger":return {"ok":ledger(x)}
        if k=="entropy":return entropy(x)
        if k=="eprocess":return eprocess(x)
        if k=="chain":
            return {"ok":ledger(x["ledger"]) and bytes.fromhex(x["ledger"]["events"][-1]["payload"])==canon({k:sha(canon(x[k])) for k in ("dag","entropy","eprocess")}) and graph(x["dag"])=={"ok":True,"separated":True} and entropy(x["entropy"])["ok"] and eprocess(x["eprocess"])["ok"],"admission":False}
        raise RuntimeError(k)
    except (ValueError,TypeError,KeyError,ZeroDivisionError,OverflowError):return {"ok":False}
if __name__=="__main__":
    for line in sys.stdin:
        r=json.loads(line);print(json.dumps({"id":r["id"],"result":solve(r)},separators=(",",":")))
