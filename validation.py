"""Input and acceptance checks; no Blender dependency."""
import math
import re

def number(v, name, low, high):
    if isinstance(v, bool) or not isinstance(v, (int, float)) or not math.isfinite(v) or not low <= v <= high:
        raise ValueError(f'{name} must be a finite number in [{low}, {high}]')
    return v

def validate_config(c, shape):
    h,w=shape
    number(c.get('px_m'), 'px_m', 1e-6, 10)
    k=number(c.get('mask_k',2),'mask_k',1,4)
    if not isinstance(k,int): raise ValueError('mask_k must be an integer')
    number(c.get('elev_deg',0),'elev_deg',-45,45)
    number(c.get('threshold',.06),'threshold',.001,1)
    number(c.get('min_component_px',0),'min_component_px',0,1000000)
    views=c.get('views')
    if not isinstance(views,dict) or not views: raise ValueError('At least one registered view is required')
    def box(b):
        if not isinstance(b,list) or len(b)!=4 or any(type(x)!=int for x in b): raise ValueError('Crop box must contain four integers')
        x,y,X,Y=b
        if not (0<=x<X<=w and 0<=y<Y<=h and X-x>=8 and Y-y>=8): raise ValueError(f'Invalid crop {b} for sheet {w}x{h}')
        if (X-x)*(Y-y)*k*k>4_000_000: raise ValueError('Registered crop exceeds 4 million pixels; reduce mask_k or crop size')
    for name,v in views.items():
        if not re.fullmatch(r'[A-Za-z0-9_-]+',name): raise ValueError('Invalid view name')
        if v.get('camera',name) not in ('front','back','side','side_r'): raise ValueError(f'Invalid camera for {name}')
        box(v.get('box')); x,y,X,Y=v['box']
        number(v.get('floor'),f'{name}.floor',y,Y)
        number(v.get('centre'),f'{name}.centre',x,X)
    if c.get('hero') is not None: box(c['hero'])

def validate_groups(groups,limits,objs):
    seen=set()
    for g,names in groups.items():
        if not names: raise ValueError(f'Empty group: {g}')
        for n in names:
            if n not in objs or n in seen: raise ValueError(f'Unknown or duplicate group part: {n}')
            seen.add(n)
        ms,mt=limits.get(g,(.05,.02)); number(ms,'scale limit',0,.5); number(mt,'shift limit',0,10)

def acceptable(before,after,views,tol=.01):
    return all(before[v]-after[v] <= tol+1e-9 for v in views)
