import unittest
import numpy as np
from phipropulsion.geometry import AREA, COUNT, REGISTRY, dispositions, generate, rasterize


class GeometryTest(unittest.TestCase):
    def test_full_registry_and_no_fake_optimization(self):
        result=dispositions()
        self.assertEqual(list(REGISTRY),[f"{c}{i}" for c in "ABCDEFGHI" for i in (1,2,3)])
        self.assertEqual(len(result),27)
        self.assertEqual([r["variant"] for r in result if r["status"]=="DEFERRED"],["E1","E2","E3"])
        self.assertTrue(generate("I3")["proxy"])
        self.assertIsNone(rasterize(generate("E1"),64)[0])

    def test_geometry_identity_and_repeatability(self):
        for key in REGISTRY:
            m=generate(key)
            self.assertEqual(m,generate(key))
            if m["continuous"] is not None:
                self.assertAlmostEqual(m["continuous"]["continuous_area_m2"],AREA,places=11)
        d1,d3=generate("D1"),generate("D3")
        self.assertEqual(d1["geometry_sha256"],d3["geometry_sha256"])
        self.assertNotEqual(d1["manifest_sha256"],d3["manifest_sha256"])
        self.assertEqual((d3["status"],d3["alias_of"]),("ALIAS","D1"))
        self.assertIsNone(rasterize(d3,64)[0])
        f1,f2=generate("F1",7,0),generate("F1",7,1)
        self.assertEqual(len(f1["primitives"]),COUNT)
        self.assertNotEqual(f1["geometry_sha256"],f2["geometry_sha256"])

    def test_raster_receipts_and_resolution_policy(self):
        source=generate("A1")
        a,first=rasterize(source,256,shortest_wavelength=0.2)
        b,repeat=rasterize(source,256,shortest_wavelength=0.2)
        self.assertTrue(np.array_equal(a,b))
        self.assertEqual(first,repeat)
        self.assertEqual(first["status"],"RESOLUTION_CANDIDATE")
        self.assertLess(first["relative_area_error"],0.01)
        self.assertTrue(np.all((a>=0)&(a<=1)))
        self.assertGreater(len(np.unique(a)),2)
        _,missing=rasterize(source,256)
        self.assertEqual(missing["status"],"UNRESOLVED_RESOLUTION")
        _,coarse=rasterize(source,32,shortest_wavelength=0.2)
        self.assertEqual(coarse["status"],"UNRESOLVED_RESOLUTION")

    def test_invalid_manifest_and_request(self):
        m=generate("A1")
        m["primitives"][0]["r"]=0.5
        with self.assertRaises(ValueError): rasterize(m,32)
        for n in (0,4096,True):
            with self.assertRaises(ValueError): rasterize(generate("I2"),n)
        with self.assertRaises(ValueError): rasterize(generate("A2"),64,shortest_wavelength=float("nan"))
        with self.assertRaises(ValueError): generate("A1",replicate=-1)
