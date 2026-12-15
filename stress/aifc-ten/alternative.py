"""Spec-derived alternative AIFC subgate checker. No reference verifier imports."""
import json,sys,unicodedata,hashlib,math,re,itertools
def require(b):
    if not b:raise ValueError("reject")
def string(s):
    require(s==unicodedata.normalize("NFC",s));s.encode("utf8");return s
def pairs(p):
    d={}
    for k,v in p:
        require(k not in d);d[string(k)]=v
    return d
def number(s):
    n=int(s);require(abs(n)<=9007199254740991);return n
def deny(s):raise ValueError("number")
def encode(x):
    if isinstance(x,str):return json.dumps(string(x),ensure_ascii=False,separators=(",",":"))
    if x is None or type(x) in (bool,int):return json.dumps(x,separators=(",",":"))
    if isinstance(x,list):return "["+",".join(map(encode,x))+"]"
    return "{"+",".join(encode(k)+":"+encode(x[k]) for k in sorted(x,key=lambda s:s.encode("utf-16-be")))+"}"
def rational(x):
    n,d=x.get("numerator_dec"),x.get("denominator_dec")
    require(type(n) is str and type(d) is str and re.fullmatch(r"0|[1-9][0-9]*",n) and re.fullmatch(r"[1-9][0-9]*",d) and x.get("canonical_reduced") is True)
    a,b=int(n),int(d);require(a<=b)
    while b:a,b=b,a%b
    return a==1
def quorum(x):
    n,f,q=(x[k] for k in ("n","f","q"))
    if not all(type(v) is int for v in (n,f,q)) or not (1<=n<=8 and 0<=f<n and 1<=q<=n):return False
    ss=list(map(set,itertools.combinations(range(n),q)))
    return all(len(a&b)>f for a in ss for b in ss)
def transition(x):
    states=("CREATED","PRE_RETURN_FROZEN","QUORUM_CERTIFIED","TARGET_ARMED","TARGET_OBSERVED","VERIFIED","TERMINAL")
    a,b,t=x["from"],x["to"],x["terminal"]
    if b!="TERMINAL":return t is None and ((a is None and b==states[0]) or a in states[:-1] and states[states.index(a)+1]==b)
    if a not in states[:-1]:return False
    allowed={"INVALIDATED_EVIDENCE","ABORTED_RECOVERY_FAILURE"}
    i=states.index(a)
    allowed.update(["ABORTED_PRE_FREEZE"] if i==0 else ["ABORTED_POST_FREEZE_PRE_TARGET"] if i<=3 else ["ABORTED_POST_TARGET_PRE_VERIFY"] if i==4 else ["COMPLETED_HIT","COMPLETED_MISS"])
    return t in allowed
def solve(r):
    k,x=r["kind"],r["input"]
    try:
        if k=="json":
            v=json.loads(x,object_pairs_hook=pairs,parse_int=number,parse_float=deny,parse_constant=deny)
            b=encode(v).encode("utf8")
            return {"ok":True,"canonical_hex":b.hex(),"stored":b==x.encode("utf8"),"hash":hashlib.sha256(b"AIFC:RAW_EVIDENCE:v1\x00"+b).hexdigest()}
        if k=="rational":return {"ok":bool(rational(x))}
        if k=="quorum":return {"ok":quorum(x)}
        if k=="transition":return {"ok":transition(x)}
        raise RuntimeError("unknown")
    except (ValueError,TypeError,KeyError,UnicodeError,OverflowError):return {"ok":False}
if __name__=="__main__":
    for l in sys.stdin:
        r=json.loads(l);print(json.dumps({"id":r["id"],"result":solve(r)},separators=(",",":")),flush=False)
