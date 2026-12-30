import unittest
from adaptive_wave import prepare
from energy_wave import EnergyWeb, _transport
from thought_layer import Web, Node, Link
from wave_fixtures import fixture


def graph(*edges):
    nodes = sorted({d for a,b,c in edges for d in (a,b)})
    return Web([Node(k,k,None,(0,0,0)) for k in nodes],
               [Link(a,b,str(i),c) for i,(a,b,c) in enumerate(edges)])


def allow(path):
    return True


class EnergyTests(unittest.TestCase):
    def test_chain(self):
        for strength in (0., .01, .25, .9, 1.):
            g = EnergyWeb(graph(("a","b",strength),("b","c",0.),("c","d",1.)))
            r = g.pulse(["a"],allow)
            self.assertAlmostEqual(r.accounted,1.)
            self.assertGreater(r.activation["d"],0)
            self.assertEqual(len(r.fronts),3)
            self.assertTrue(all(a>b for a,b in zip(r.fronts,r.fronts[1:])))
            self.assertNotIn("a",r.activation)
            self.assertEqual(g.probabilities(["a"],allow),{"b":1.})

    def test_attenuation(self):
        for rows in ([(1.,d,1.,1.) for d in range(11)],
                     [(1.,1.,1.,i/10) for i in reversed(range(11))]):
            values = [r for _,_,r in _transport(rows)]
            self.assertTrue(all(a>b>0 for a,b in zip(values,values[1:])))

    def test_diamond(self):
        g = EnergyWeb(graph(("a","b",1.),("a","c",1.),("c","d",1.),("b","d",1.)))
        both = g.pulse(["a"],allow,depth=2)
        left,right = [g.pulse(["a"],lambda p: len(p)<3 or p[1]==k,depth=2)
                      for k in ("b","c")]
        self.assertAlmostEqual(both.activation["d"],left.activation["d"]+right.activation["d"])
        self.assertAlmostEqual(sum(both.credit.values()),sum(both.activation.values()))
        self.assertEqual(set(g.wave([("b",),("c",)],allow)),
                         {((k,),d) for k in "bc" for d in "ad"})
        self.assertAlmostEqual(g.pulse(["b","c","c"],allow).accounted,1.)

    def test_scope(self):
        web = graph(("a","b",1.),("b","c",1.))
        g = prepare(web,lambda p: "c" not in p,"energy")
        self.assertNotIn("c",g.nodes)
        g = EnergyWeb(web)
        self.assertFalse(g.pulse(["a"],lambda p: 1).activation)
        self.assertNotIn("c",g.pulse(["a"],lambda p: len(p)<3).activation)
        self.assertFalse(g.wave([("a","b")],lambda p:p!=("a",)))

    def test_parallel_bounded(self):
        base,_ = fixture("hubs",5004,large=True)
        g = prepare(base,allow,"energy-parallel")
        r = g.pulse([("m000",)],allow)
        self.assertGreater(r.checks,1024)
        self.assertEqual(r, EnergyWeb(base,parallel=False).pulse([("m000",)],allow))
        for kwargs in (dict(width=1),dict(limit=1),dict(limit=50,width=3)):
            r = g.pulse([("m000",)],allow,**kwargs)
            self.assertAlmostEqual(r.accounted,1.)
            self.assertGreater(r.pruned,0.)
            self.assertLessEqual(r.checks,kwargs.get("limit",8192))
        for bad in (True,-1,0,13):
            with self.assertRaises(ValueError):
                g.pulse([("m000",)],allow,depth=bad)

