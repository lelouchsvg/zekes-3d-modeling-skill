"""Run with ordinary Python + NumPy: python -m unittest discover -s tests -v"""
import sys, unittest, json
from pathlib import Path
import numpy as np
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'scripts'))
import sdf, silhouette, fit, validation
class Core(unittest.TestCase):
    def test_ellipsoid_center(self):
        e=sdf.ell((0,0,0),(1,2,3)); self.assertLess(e.fn(np.zeros((1,3)))[0],0)
    def test_surface_closed(self):
        v,f=sdf.Field().add(sdf.ell((0,0,0),(.1,.12,.15))).mesh(.015)
        self.assertGreater(len(f),0); self.assertTrue(np.isfinite(v).all())
        edges=np.sort(np.concatenate([f[:,[i,(i+1)%4]] for i in range(4)]),axis=1)
        self.assertTrue((np.unique(edges,axis=0,return_counts=True)[1]==2).all())
    def test_bad_fields(self):
        for fun in [lambda:sdf.unit([0,0,0]),lambda:sdf.ell((0,0,0),(0,1,1)),lambda:sdf.cone((0,0,0),(0,0,0),1,1),lambda:sdf.Field().mesh(.1),lambda:sdf.Field().add(sdf.ell((0,0,0),(1,1,1))).mesh(1e-5)]:
            with self.assertRaises(ValueError): fun()
    def test_iou_and_alignment(self):
        a=np.zeros((120,120),bool); a[30:90,40:80]=True
        b=np.zeros_like(a); b[20:50,10:30]=True
        self.assertEqual(silhouette.iou(a,a),1); self.assertEqual(silhouette.iou(a,b),0); self.assertGreater(silhouette.align(a,b)[0],.9)
    def test_group_bounds(self):
        with self.assertRaises(ValueError): validation.validate_groups({'a':['x'],'b':['x']},{},{'x':1})
        with self.assertRaises(ValueError): validation.validate_groups({'a':['x']},{'a':(1,0)},{'x':1})
        validation.validate_groups({'a':['x']},{},{'x':1,'y':2})
    def test_score_gate(self):
        self.assertTrue(validation.acceptable({'front':.9},{'front':.89},['front']))
        self.assertFalse(validation.acceptable({'front':.9,'side':.8},{'front':.889,'side':.99},['front','side']))
    def test_config(self):
        c=json.loads((ROOT/'examples/sample-sprout/views.json').read_text()); validation.validate_config(c,(350,760))
        c['mask_k']=0
        with self.assertRaises(ValueError): validation.validate_config(c,(350,760))
    def test_parameter_descent(self):
        state={}; rebuild=lambda p:state.update(p); score=lambda:(1-abs(state['x']-.5),{})
        p,_,_=fit.descend({'x':0.0},{'x':.25},rebuild,score,lambda p:0<=p['x']<=1,3,lambda _:None)
        self.assertEqual(p['x'],.5); self.assertEqual(state['x'],.5)
        with self.assertRaises(ValueError): fit.descend({'x':-1},{'x':.25},rebuild,score,lambda p:p['x']>=0)
if __name__=='__main__': unittest.main()
