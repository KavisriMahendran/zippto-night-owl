from experiment import lift, bootstrap

def test_lift(): assert round(lift([2,2],[1,1]),6)==100
def test_bootstrap_reproducible_and_brackets():
    a, b = [0,1,2,3]*50, [0,1,1,2]*50
    r = bootstrap(a,b,b=300)
    assert r == bootstrap(a,b,b=300) and r["diff_lo"] < r["diff"] < r["diff_hi"]
