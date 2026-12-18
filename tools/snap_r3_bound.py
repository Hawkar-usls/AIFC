"""SNAP R3 conditional guessing-bound calculator; never grants admission."""
from fractions import Fraction
import argparse,json,re

def bound(bits,epsilon_n,epsilon_d):
    if type(bits) is not int or not 1<=bits<=4096:raise ValueError("invalid target bits")
    if type(epsilon_n) is not int or type(epsilon_d) is not int or epsilon_d<=0 or not 0<=epsilon_n<=epsilon_d:raise ValueError("invalid advantage")
    return min(Fraction(1),Fraction(1,2**bits)+Fraction(epsilon_n,epsilon_d))

def cap(p,k):
    if type(k) is not int or k<0:raise ValueError("invalid cardinality")
    return min(Fraction(1),p*k)

def rational(x):
    return {"numerator_dec":str(x.numerator),"denominator_dec":str(x.denominator),"canonical_reduced":True}

def report(bits,n,d,k):
    p=bound(bits,n,d)
    return {"conditional_point_cap":rational(p),"conditional_candidate_set_cap":rational(cap(p,k)),
            "unadmitted_default_cap":rational(Fraction(1)),"status":"HYPOTHETICAL_ONLY__NOT_ADMITTED",
            "premise":"For every admitted history, conditional target law is within the stated total variation of uniform, or an applicable computational distinguishing advantage for the exact bounded prediction game is independently established.",
            "premise_verified":False,"authority_delta":0}

if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("bits",type=int);p.add_argument("epsilon_n",type=int);p.add_argument("epsilon_d",type=int);p.add_argument("k",type=int)
    a=p.parse_args();print(json.dumps(report(a.bits,a.epsilon_n,a.epsilon_d,a.k),indent=2))
