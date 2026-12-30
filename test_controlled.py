import unittest
from test_energy_wave import graph, allow
from adaptive_wave import prepare
from energy_wave import ControlledWeb
from wave_fixtures import fixture


class ControllerTest(unittest.TestCase):
    def test_corridor(self):
        web = ControlledWeb(graph(*[(str(i),str(i+1),1.) for i in range(8)]))
        p = web.pulse([("0",)],allow)
        self.assertGreater(len(p.fronts),2)
        self.assertLessEqual(len(p.fronts),6)
        self.assertAlmostEqual(p.accounted,1.)
        self.assertEqual(len(web.pulse([("0",)],allow,depth=1).fronts),1)
        denied = web.pulse([("0",)],lambda path:"3" not in path)
        self.assertEqual(set(denied.activation),{"1","2"})

    def test_low_energy(self):
        web = ControlledWeb(graph(("a","b",0.),("b","c",0.),("c","d",0.)))
        p = web.pulse([("a",)],allow)
        self.assertEqual(p.stop_reason,"low_energy")
        self.assertGreater(p.activation["c"],0.)
        self.assertAlmostEqual(p.accounted,1.)

    def test_stability_and_limits(self):
        base,_ = fixture("hubs",5004,large=True)
        web = prepare(base,allow,"controlled")
        p = web.pulse([("m000",)],allow)
        self.assertEqual(p.stop_reason,"stable")
        self.assertAlmostEqual(p.accounted,1.)
        self.assertEqual(p,ControlledWeb(base,parallel=True).pulse([("m000",)],allow))
        capped = web.pulse([("m000",)],allow,limit=1)
        self.assertEqual(capped.stop_reason,"limit")
        self.assertEqual(capped.accounted,1.)
        self.assertEqual(web.wave([("m000",)],lambda path:False),{})

