"""After Lights-Out: two original, text-free night plates.

All shapes, profiles, weather, lighting and illustrative textures are authored
here. Nothing is downloaded. The final plates intentionally have low contrast.
The motion pass in render.py is independent of these composition functions.
"""
from pathlib import Path
import math
import argparse
import numpy as np
from PIL import Image, ImageDraw, ImageFilter
from scipy.ndimage import gaussian_filter, gaussian_filter1d
from scipy.interpolate import PchipInterpolator

W, H = 1920, 1080
Y, X = np.ogrid[:H, :W]
X = X.astype(np.float32)
Y = Y.astype(np.float32)
xx = np.arange(W)
yy = np.arange(H)


def grad(stops):
    r = np.stack([np.interp(yy, list(stops), c) for c in zip(*stops.values())], axis=-1)
    return np.broadcast_to(r[:,None], (H,W,3)).astype(np.float32).copy()


def gauss(x, y, sx, sy):
    return np.exp(-.5*(((X-x)/sx)**2+((Y-y)/sy)**2))


def mix(a, mask, color):
    """Alpha blend a solid color or an RGB array, in display RGB."""
    a += np.float32(mask)[...,None] * (np.float32(color) - a)


def glow(a, x, y, sx, sy, rgb):
    # Small ellipses should not allocate a whole frame.
    l = max(int(x-4*sx),0); r = min(int(x+4*sx)+1,W)
    t = max(int(y-4*sy),0); b = min(int(y+4*sy)+1,H)
    if r <= l or b <= t: return
    g = np.exp(-.5*(((X[:,l:r]-x)/sx)**2+((Y[t:b]-y)/sy)**2))
    a[t:b,l:r] += g[...,None]*np.float32(rgb)


def to_image(a):
    return Image.fromarray(np.uint8(np.clip(a + .5, 0, 255)))


def blur(a, radius):
    return np.asarray(to_image(a).filter(ImageFilter.GaussianBlur(radius)),np.float32)


def noise(rng, sx, sy=None):
    sy = sy or sx
    u = rng.standard_normal((H//sy+2, W//sx+2)).astype(np.float32)
    return np.float32(Image.fromarray(u).resize((W,H),Image.Resampling.BICUBIC))


def ridge(rng, anchors, roughness):
    h = PchipInterpolator(*zip(*anchors))(xx)
    for step, amount in roughness:
        v = np.arange(-step,W+step*2,step)
        h += np.interp(xx, v, rng.normal(0, amount, len(v)))
    return h.astype(np.float32)


def solid(a, edge, rgb, softness=1):
    mix(a, np.clip((Y-edge[None,:])/softness+.5,0,1),rgb)


def bez(pts,n=40):
    t = np.linspace(0,1,n)[:,None]
    a,b,c,d = np.float32(pts)
    return (1-t)**3*a + 3*(1-t)**2*t*b + 3*(1-t)*t**2*c + t**3*d


def path(*points):
    pts = []
    for i in range(0,len(points)-1,3):
        pts.extend(map(tuple, bez(points[i:i+4])))
    return pts


def glass(a, rng):
    # Rain in sharp focus; patches of the city are magnified and inverted
    # inside each lens. The lower arc catches the horizon, the upper the sky.
    field = blur(a, 4)
    for j in range(1680):
        x = int(rng.uniform(130,1860)); y = int(rng.uniform(5,930))
        rx = min(8.5, rng.lognormal(.88,.57))
        ry = rx * rng.uniform(1.02,1.75)
        if j<32: ry *= 1.75
        l = max(0,int(x-2*rx)); r = min(W,int(x+2*rx)+1)
        t = max(0,int(y-2*ry)); b = min(H,int(y+2*ry)+1)
        u = (X[:,l:r]-x)/rx; v = (Y[t:b]-y)/ry
        u = u + v*rng.uniform(-.18,.18) + .07*v*v
        rad = np.hypot(u*(1-.16*v),v)
        lens = np.clip((1-rad)*rx+.5,0,1)
        q = a[t:b,l:r]
        env = field[np.clip((y-v*110).astype(int),0,H-1),
                    np.clip((x-u*55).astype(int),0,W-1)]
        refr = (.43*q + .41*env)
        lower = np.exp(-.5*((rad-.69)/.20)**2) * np.clip(v,0,1)**1.6
        top = np.exp(-.5*(((u+.26)/.29)**2+((v+.57)/.2)**2))
        rim = .15*np.exp(-.5*((rad-.90)/.13)**2)
        refr *= 1-rim[...,None]
        refr += (lower + .73*top)[...,None] * np.array([31.,37.,47.]) * rng.uniform(.30,1.04)
        q += lens[...,None]*(refr-q)
        if j<150 and rx>2.4 and y>90:
            span = min(y-1, int(ry*rng.uniform(3,14)))
            u0 = X[:,l:r]-x + 1.1*np.sin((Y[y-span:y,:]-y)/15)
            q0 = a[y-span:y,l:r]
            streak = np.exp(-.5*(u0/(.58*rx))**2)
            streak *= np.linspace(0.,1.,span)[:,None]
            q0 += streak[...,None] * [1.8,2.4,3.3]


def cat(a):
    # A curled-up cat, asleep on a blanket in the bottom right. Coordinates
    # are on the final plate; supersample the silhouette and its rim light.
    sc = 3
    layer = Image.new("RGBA",(W*sc,H*sc))
    d = ImageDraw.Draw(layer)
    def pts(p): return [(round(x*sc),round(y*sc)) for x,y in p]
    def fill(p,*rgb): d.polygon(pts(p),fill=rgb)
    def stroke(p,w,*rgb): d.line(pts(p),fill=rgb,width=round(w*sc),joint="curve")
    def ellipse(box,rgb): d.ellipse(tuple(round(q*sc) for q in box),fill=rgb)
    # Back, flank, ears, tucked paws.
    back = path((1286,830),(1350,705),(1476,690),(1578,734),
                (1672,766),(1737,855),(1684,909),
                (1656,941),(1510,951),(1410,935),
                (1333,935),(1272,883),(1286,830))
    fill(back,6,8,15)
    stroke(back[:52],3,35,43,58)
    stroke(back[:30],1,55,65,78)
    shoulder = path((1306,820),(1350,759),(1400,720),(1480,725),
                    (1391,727),(1364,796),(1351,859),
                    (1324,863),(1301,855),(1306,820))
    fill(shoulder,10,14,24)
    for j in range(4):
        x,y = [(1432,719),(1477,719),(1526,727),(1575,745)][j]
        fill(path((x,y),(x+34,y+18),(x+39,y+32),(x+42,y+56),
                  (x+41,y+14),(x+29,y+7),(x+18,y+2)),15,19,29)
    # Silhouette and ear interiors.
    head = path((1117,784),(1098,732),(1111,684),(1116,681),
                (1122,676),(1186,718),(1205,742),
                (1232,735),(1258,742),(1271,746),
                (1306,716),(1341,695),(1356,697),
                (1360,705),(1361,763),(1346,808),
                (1374,855),(1353,914),(1308,925),
                (1262,939),(1152,935),(1118,901),
                (1087,875),(1091,828),(1117,784))
    fill(head,9,12,20)
    stroke(head[:157],3,39,47,65)
    stroke(head[280:],2,38,47,62)
    fill(path((1122,701),(1115,723),(1122,759),(1137,782),
              (1147,770),(1168,760),(1182,758),
              (1162,736),(1144,717),(1122,701)),25,22,31)
    fill(path((1346,713),(1320,723),(1293,743),(1283,757),
              (1303,763),(1319,774),(1333,789),
              (1340,767),(1349,739),(1346,713)),22,19,29)
    for x,y,dx in [(1192,749,12),(1220,745,3),(1246,746,-6)]:
        fill(path((x,y),(x+dx,y+12),(x+dx,y+36),(x+dx,y+47),
                  (x+dx+9,y+38),(x+13,y+24),(x+12,y)),5,8,14)
    # Folded eyes and muzzle.
    for x,y in [(1146,844),(1250,848)]:
        stroke(path((x,y),(x+9,y+10),(x+28,y+12),(x+41,y+1)),4,41,47,57)
        stroke(path((x,y+4),(x+5,y+11),(x+32,y+20),(x+41,y+4)),2,2,4,9)
    ellipse((1179,861,1223,891),(17,20,28))
    ellipse((1212,863,1256,893),(17,20,28))
    fill(path((1208,861),(1213,859),(1226,860),(1227,863),
              (1224,868),(1221,871),(1218,871),
              (1214,871),(1209,865),(1208,861)),57,42,48)
    for i in range(3):
        stroke(path((1173,870+i*5),(1140,869+i*4),(1104,861+i*13),(1079,853+i*21)),1.3,36,44,55)
        stroke(path((1266,875+i*4),(1295,873+i*8),(1327,865+i*14),(1340,867+i*15)),1,32,37,47)
    for x,y in [(1103,894),(1210,898)]:
        p = path((x,y+22),(x+4,y-20),(x+92,y-12),(x+105,y+12),
                 (x+116,y+37),(x+18,y+38),(x,y+22))
        fill(p,14,17,25); stroke(p[:21],1.6,32,40,52)
        for k in (0,1):
            stroke(path((x+20+k*19,y+12),(x+13+k*19,y+13),(x+13+k*19,y+24),(x+15+k*19,y+25)),2,6,8,14)
    # Tail is a single curling gesture, not a second animal.
    tail = path((1641,784),(1769,864),(1694,962),(1512,957),
                (1439,954),(1351,953),(1314,935),
                (1262,906),(1318,879),(1348,889),
                (1436,916),(1671,885),(1641,784))
    fill(tail,10,13,21); stroke(tail[-80:-30],2,23,29,40)
    for i in range(4):
        x=1382+i*52
        y=895-1.6*i-2.8*i*i
        fill(path((x,y),(x+9,y+15),(x+7,932),(x-12,948),
                  (x+16,936),(x+26,y+16),(x+21,y-1)),6,9,15)
    overlay = np.float32(layer.resize((W,H),Image.Resampling.LANCZOS))
    mix(a,overlay[...,3]/255,overlay[...,:3])


def rain():
    rng = np.random.default_rng(834060)
    a = grad({0:(7,12,25),315:(18,31,54),552:(35,49,69),
              748:(26,39,56),917:(11,18,28),1079:(7,11,18)})
    a += gauss(740,465,490,275)[...,None]*[7.2,7,7]
    clouds = 1.7*noise(rng,194,63) + noise(rng,76,24) + .34*noise(rng,42,11)
    a += clouds[...,None]*[.72,.83,1]
    for anchors, rgb in [
        ([(0,490),(410,355),(660,469),(1120,348),(1504,226),(1919,380)],(25,38,59)),
        ([(0,433),(538,525),(846,506),(1138,575),(1644,363),(1919,413)],(20,31,49)),
        ([(0,345),(382,479),(943,633),(1336,626),(1919,435)],(15,24,38))]:
        solid(a,ridge(rng,anchors,[(70,9),(18,4),(5,2)]),rgb,5)
    glow(a,773,588,485,102,(11,11,13))
    glow(a,1173,574,352,106,(9,7,10))
    # Hillside apartments, soft halos and quiet amber rectangles in the rain.
    def buildings(a, y, bw, color, n):
        im = to_image(a)
        d = ImageDraw.Draw(im)
        lights = []
        x=0
        for j in range(n):
            w = int(bw*rng.uniform(.54,1.7))
            center = x+w//2
            h = int(y - .00013*(center-960)**2 + rng.normal(0,bw*.51))
            shade = round(rng.uniform(-2,3))
            c = tuple(v+shade for v in color)
            d.rectangle((x,h,x+w,H),fill=c)
            if rng.random()<.72:
                d.rectangle((x+w//4,h-int(.13*w),x+3*w//4,h+4),fill=c)
            h0 = h
            for row in range(int(182/(bw*.28))):
                for col in range(1,max(2,int(w/(bw*.2)))):
                    if rng.random()<.73: continue
                    l = int(x+col*bw*.19)
                    t = int(h0+(row+1)*bw*.27)
                    c0 = rng.choice([(80,58,42),(118,84,55),(64,78,90),(78,58,38)])
                    d.rectangle((l,t,l+.08*bw,t+.105*bw),fill=tuple(c0))
                    lights.append((l,t,c0))
            x+=w
            if x>=W:break
        a[:] = np.float32(im)
        for x,y,c0 in lights:
            glow(a,x,y,bw*.16,bw*.18,c0*.15)
    for k, (cy,bw,c0) in enumerate([(568,42,(22,33,46)),(623,73,(17,25,38)),(734,137,(11,17,28))]):
        buildings(a,cy,bw,c0,100)
        a[:] = blur(a,2.2+k*1.6)
    # Wet amber bokeh on a road turning away from the window.
    glow(a,746,727,303,56,(13,9,8))
    for i in range(33):
        z = rng.uniform(0,1)
        x = 576 + 721*z
        y = 724+114*math.sin(z*2.8)+rng.uniform(-17,17)
        r = rng.uniform(2.7,13.5)
        tint = rng.choice([(53,32,12),(32,34,40),(60,28,13),(42,30,23)])
        glow(a,x,y,r,r,tint);glow(a,x,y,r*3,r*2,tint*.18)
        glow(a,x,y+68,.75*r,43,tint*.20)
    glow(a,663,346,23,460,(3.5,3.3,4.4))
    glow(a,1625,294,106,452,(5,4,4))
    glass(a,rng)
    # Window frame. Its light-facing bevel catches only the reflected sky.
    im=to_image(a); d=ImageDraw.Draw(im)
    d.polygon([(0,0),(205,0),(159,971),(0,1080)],fill=(7,9,16))
    d.polygon([(177,0),(205,0),(158,967),(137,967)],fill=(17,22,32))
    d.polygon([(429,0),(504,0),(483,981),(395,981)],fill=(6,9,16))
    d.polygon([(491,0),(504,0),(483,981),(470,981)],fill=(21,27,39))
    d.line([(426,0),(393,973)],fill=(32,38,50),width=4)
    d.line([(446,0),(412,973)],fill=(11,15,24),width=3)
    d.polygon([(1832,0),(1920,0),(1920,1080),(1851,1080)],fill=(5,7,13))
    d.polygon([(1810,0),(1836,0),(1854,1060),(1832,1060)],fill=(16,21,31))
    d.polygon([(0,0),(1920,0),(1920,35),(0,118)],fill=(5,8,15))
    d.line([(50,118),(1908,37)],fill=(15,20,30),width=6)
    d.polygon([(0,962),(1920,895),(1920,1080),(0,1080)],fill=(7,10,17))
    d.polygon([(0,966),(1920,898),(1920,951),(0,1072)],fill=(14,19,27))
    d.line([(0,968),(1920,899)],fill=(33,39,49),width=3)
    a[:]=np.float32(im)
    glow(a,851,962,425,27,(12,11,12))
    glow(a,779,978,93,42,(7,5,4))
    mix(a,gauss(1384,945,253,25)*.9,(3,5,10))
    cat(a)
    # Deliberate soft vignette with a cool centre and a very dark foreground.
    a *= (.47+.47*gauss(995,578,757,548))[...,None]
    return to_image(a)


def trees(a, rng, line, x0, x1, top, color, count):
    im=to_image(a)
    d=ImageDraw.Draw(im)
    for _ in range(count):
        cx = int(rng.uniform(x0,x1))
        base = int(line[cx])
        h = max(3,int(top*rng.uniform(.25,1.)))
        half = h*rng.uniform(.085,.14)
        d.rectangle((cx-max(1,int(h*.007)),base-h,cx+max(1,int(h*.007)),base+1),fill=color)
        for s in (-1,1):
            contour = [(cx,base-h)]
            for u in np.arange(.05,.98,max(.018,1.7/h)):
                x = half*u**.80*rng.uniform(.4,1.13)
                y = base-h+u*h
                contour.append((cx+s*x,y+u*.055*h))
                contour.append((cx+s*x*rng.uniform(.35,.68),y+u*.01*h))
            contour.extend([(cx,base-.04*h),(cx,base)])
            d.polygon(contour,fill=color)
    a[:]=np.float32(im)


def lake():
    rng = np.random.default_rng(4569710)
    mx,my = 1141,315
    water = 638
    a = grad({0:(3,4,12),286:(13,16,33),510:(31,30,48),638:(53,36,53),
              875:(7,10,19),1079:(2,4,10)})
    glow(a,mx,my,307,194,(9,7,16))
    glow(a,mx,558,536,108,(9,4,3))
    a += (noise(rng,182,47)*.80+noise(rng,72,26)*.4)[...,None]
    # Dust-sized distant stars. Never flash, never move.
    for i in range(446):
        x,y=rng.uniform(22,W-22),rng.uniform(22,494)
        if (x-mx)**2+(y-my)**2<72**2:continue
        amp=rng.uniform(7,38)
        r=rng.uniform(.45,1.05)
        glow(a,x,y,r,r,(amp,amp,amp*1.10))
    # A dim crescent over a deliberately open horizon.
    glow(a,mx,my,108,108,(6.5,5.5,9))
    glow(a,mx,my,44,44,(8,6,10))
    dd=np.hypot(X-mx,Y-my)
    e=np.hypot(X-mx-18,Y-my+19)
    mix(a,np.clip(50.5-dd,0,1)*np.clip(e-47.8,0,1),(111,105,122))
    mix(a,np.clip(50.5-dd,0,1)*np.clip(48.2-e,0,1),a*.81)
    # Folded mountains, each with a different rhythm and atmospheric depth.
    strata=[
        ([(0,437),(138,378),(309,443),(538,426),(701,511),(937,455),(1053,512),
          (1160,482),(1250,520),(1391,425),(1579,460),(1714,363),(1919,426)],
         (31,29,47),[(84,12),(18,3.8),(5,1.4)]),
        ([(0,381),(292,320),(614,505),(719,490),(884,545),(1081,563),
          (1210,551),(1339,522),(1469,509),(1628,407),(1714,445),(1919,386)],
         (22,23,40),[(72,7),(19,2.8),(5,1.3)]),
        ([(0,406),(180,429),(349,486),(504,500),(803,610),(1165,625),
          (1310,606),(1519,538),(1732,491),(1919,453)],
         (13,17,30),[(58,4),(11,1.6),(3,.8)])]
    for i,(anchors,c,roughness) in enumerate(strata):
        edge=ridge(rng,anchors,roughness)
        solid(a,edge,c)
        g = np.clip((Y-edge[None,:])/(water-edge[None,:]+1),0,1)
        a += (g**1.6)[...,None] * [8-i,6-i,8-i]
        if i==2:
            trees(a,rng,edge,0,W,14,(13,17,30),1650)
    # Reflect only distant landscape, with a slow falloff towards the foot.
    z = Y[water:]-water
    m = np.clip((water-1-z*.85+noise(rng,80,2)[water:]*(.8+z*.04)).astype(int),386,water-1)
    refl = a[m,xx[None,:]]
    strength = np.exp(-z/313)[...,None]
    a[water:]=refl*strength*.90 + np.float32([3,5,10])*(1-strength)
    glow(a,mx,661,121,135,(6,5,8))
    # The reflection's static penumbra. The moving core is drawn by render.py.
    for i in range(178):
        h = rng.uniform(5,328)
        u = h/328
        x = mx+rng.normal()*(10+52*u)
        amp = rng.uniform(.16,1)*13*(1-u)**.73
        glow(a,x,water+h,rng.uniform(2,11)+4*u,rng.uniform(.35,1.1),(amp,amp*.87,amp*1.13))
    for i in range(480):
        x = rng.uniform(0,W); y = rng.uniform(642,1016)
        amp=rng.uniform(1,5)
        glow(a,x,y,rng.uniform(6,54),rng.uniform(.3,.96),(amp*.8,amp*.83,amp))
    # Pine-covered spit and foreground shores. Their opposite diagonals frame
    # a large, quiet centre without creating a uniformly busy skyline.
    l1 = ridge(rng,[(0,536),(134,564),(263,622),(349,614),(508,656),
                    (692,675),(750,681),(838,752),(899,1110),(1919,1510)],[(21,2),(6,1)])
    l2 = ridge(rng,[(0,1540),(1310,1300),(1405,739),(1460,718),(1550,707),
                    (1613,678),(1671,685),(1812,628),(1919,610)],[(21,3),(5,1)])
    for idx,edge in enumerate((l1,l2)):
        limit=(686,738)[idx]
        mask0 = np.clip(Y-edge[None,:]+.5,0,1)*np.clip(limit-Y+.5,0,1)
        mix(a,mask0,(6,10,19))
        if idx==0:
            trees(a,rng,edge,0,300,154,(6,10,19),98)
            trees(a,rng,edge,250,440,103,(6,10,19),63)
            trees(a,rng,edge,430,674,61,(6,10,19),116)
        else:
            trees(a,rng,edge,1514,1710,47,(6,10,19),105)
            trees(a,rng,edge,1695,W,127,(6,10,19),142)
        # Wind-softened mirrored shoreline.
        if idx==0: xmask=np.clip((784-X)/26,0,1)
        else: xmask=np.clip((X-1438)/27,0,1)
        t=limit+1
        src=np.clip((limit-(Y[t:]-limit)*1.5+noise(rng,65,2)[t:]*(4+.19*(Y[t:]-t))).astype(int),0,limit)
        ref2=a[src,xx[None,:]]
        factor=xmask*np.exp(-(Y[t:]-t)/100)
        mix(a[t:],factor,ref2*.78)
    # Closest pines, almost black, sharply cut against the sky.
    n1 = ridge(rng,[(0,678),(155,769),(280,789),(425,936),(663,970),
                    (860,1090),(1030,1160),(1380,1100),(1515,1016),
                    (1769,942),(1919,845)],[(35,9),(8,3)])
    solid(a,n1,(2,4,10))
    trees(a,rng,n1,0,240,447,(2,4,10),13)
    trees(a,rng,n1,0,292,202,(2,4,10),52)
    trees(a,rng,n1,274,421,161,(2,4,10),48)
    trees(a,rng,n1,418,658,63,(2,4,10),78)
    trees(a,rng,n1,1566,1785,109,(2,4,10),67)
    trees(a,rng,n1,1780,1919,274,(2,4,10),41)
    a *= (.53+.36*gauss(1030,513,720,480))[...,None]
    return to_image(a)


def make(name, out=Path("work")):
    out.mkdir(parents=True,exist_ok=True)
    picture={"rain":rain,"lake":lake}[name]()
    picture.save(out/(name+".png"),optimize=True)
    return picture


if __name__ == '__main__':
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("scenes",nargs="*",default=["rain","lake"])
    ap.add_argument("--out",type=Path,default=Path("work"))
    q = ap.parse_args()
    for which in q.scenes:
        make(which,q.out)
