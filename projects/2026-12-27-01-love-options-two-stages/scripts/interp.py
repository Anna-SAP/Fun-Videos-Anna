"""把两段变帧率素材统一成同一主时钟下的 24 fps。真实帧优先原样使用，缺的格子用双向光流补。
用法: interp.py m|f pylibs [i0 i1]  -> <n>24/%05d.jpg"""
import sys,os,re,subprocess,numpy as np
sys.path.append(sys.argv[2]); import cv2
from concurrent.futures import ProcessPoolExecutor
FPS=24.0; W,H=1920,1080
CFG={'m':dict(file='m.mp4',crop='crop=1920:1080:90:0,',shift=0.0),
     'f':dict(file='f.webm',crop='',shift=0.0425-0.006)}   # f 的音频起点比画面晚 6 ms；主时钟 = f + 42.5 ms
# ---- 静止的字幕层（女生版：左上台标 + 左下歌词）----
CAP=(130,820,520,1000); LOGO=(66,66,490,190)
def overlay_masks(n):
    if n!='f': return None
    p='f_logo.png'
    if not os.path.exists(p):
        fr=np.memmap('f_raw.bin',np.uint8,'r').reshape(-1,H,W,3); x0,y0,x1,y1=LOGO
        z=np.stack([fr[i,y0:y1,x0:x1] for i in range(5,len(fr),9)]).astype(np.float32); sd=z.std(0).max(2)
        m=(cv2.GaussianBlur(sd,(0,0),1)<16).astype(np.uint8); m=cv2.morphologyEx(m,cv2.MORPH_CLOSE,np.ones((9,9),np.uint8)); m=cv2.morphologyEx(m,cv2.MORPH_OPEN,np.ones((5,5),np.uint8))
        full=np.zeros((H,W),np.uint8); full[y0:y1,x0:x1]=m*255; cv2.imwrite(p,full)
    return cv2.imread(p,0)>127
def cap_white(im):
    x0,y0,x1,y1=CAP; r=im[y0:y1,x0:x1].astype(np.int16); mn,mx=r.min(2),r.max(2)
    return (mn>150)&(mx-mn<60),cv2.dilate((mx<110).astype(np.uint8),np.ones((9,9),np.uint8))>0
def caps_all(n):
    """每帧的字幕笔画：白色、旁边有黑描边，并且在前后 3 帧里至少 4 帧位置不变（排除会动的白衬衫）。"""
    if n!='f' or os.path.exists('f_caps.npy'): return
    fr=np.memmap('f_raw.bin',np.uint8,'r').reshape(-1,H,W,3); Z=[cap_white(np.array(fr[i])) for i in range(len(fr))]
    wh=np.stack([z[0] for z in Z]); nd=np.stack([z[1] for z in Z]); P=np.zeros_like(wh)
    for i in range(len(wh)):
        q=wh[max(0,i-3):i+4]; m=(wh[i]&(q.sum(0)>=4)&nd[i]).astype(np.uint8)
        k,lab,st,_=cv2.connectedComponentsWithStats(m,8); keep=np.array([False]+[st[j,4]>=5 and st[j,2]<=46 and st[j,3]<=52 for j in range(1,k)]); P[i]=keep[lab]
    np.save('f_caps.npy',P)
def layer(caps,p,q,logo):
    out=[]; x0,y0,x1,y1=CAP
    for i in (p,q):
        f=np.zeros((H,W),np.uint8); f[y0:y1,x0:x1]=cv2.dilate(np.array(caps[i]).astype(np.uint8),np.ones((9,9),np.uint8)); f[logo]=1; out.append(f)
    return out
def patch_bg(im,m):
    o=im.copy()
    for x0,y0,x1,y1 in (CAP,LOGO):
        x0-=20;y0-=20;x1+=20;y1+=20; o[y0:y1,x0:x1]=cv2.inpaint(im[y0:y1,x0:x1],cv2.dilate(m[y0:y1,x0:x1],np.ones((3,3),np.uint8)),5,cv2.INPAINT_TELEA)
    return o
def between_ov(a,b,t,logo,caps,p,q):
    if logo is None: return between(a,b,t)
    ma,mb=layer(caps,p,q,logo); o,e=between(patch_bg(a,ma),patch_bg(b,mb),t)
    src,m=(a,ma) if t<.5 else (b,mb); al=cv2.GaussianBlur(m.astype(np.float32),(0,0),.8)[...,None]; al=np.maximum(al,m[...,None]*.9)
    return np.clip(o*(1-al)+src*al,0,255).astype(np.uint8),e
def grid(sh):
    y,x=np.mgrid[0:sh[0],0:sh[1]].astype(np.float32); return x,y
def flows(a,b):
    s=.5; ga,gb=[cv2.resize(cv2.cvtColor(z,cv2.COLOR_BGR2GRAY),None,fx=s,fy=s,interpolation=cv2.INTER_AREA) for z in (a,b)]
    d=cv2.DISOpticalFlow_create(cv2.DISOPTICAL_FLOW_PRESET_MEDIUM); d.setFinestScale(1); d.setPatchSize(12); d.setPatchStride(4)
    d.setGradientDescentIterations(40); d.setVariationalRefinementIterations(8)
    f=d.calc(ga,gb,None); r=d.calc(gb,ga,None); return f,r,ga,gb
def splat(F,t,cost,sh):
    x,y=grid(sh); X=np.rint(x+t*F[...,0]).astype(int); Y=np.rint(y+t*F[...,1]).astype(int)
    ok=(X>=0)&(X<sh[1])&(Y>=0)&(Y<sh[0]); o=np.argsort(-cost[ok],kind='stable'); out=np.zeros(sh+(2,),np.float32); hit=np.zeros(sh,bool)
    yy,xx=Y[ok][o],X[ok][o]; out[yy,xx]=F[ok][o]; hit[yy,xx]=True; return out,hit
def between(a,b,t):
    F,R,ga,gb=flows(a,b); sh=ga.shape; x,y=grid(sh)
    rem=lambda im,f:cv2.remap(im,x+f[...,0],y+f[...,1],cv2.INTER_LINEAR,borderMode=cv2.BORDER_REPLICATE)
    c0=np.abs(ga.astype(np.float32)-rem(gb,F).astype(np.float32))+2*np.linalg.norm(F+rem(R,F),axis=2)
    c1=np.abs(gb.astype(np.float32)-rem(ga,R).astype(np.float32))+2*np.linalg.norm(R+rem(F,R),axis=2)
    A,ha=splat(F,t,c0,sh); B,hb=splat(R,1-t,c1,sh)
    ft=np.where(ha[...,None],A,np.where(hb[...,None],-B,0)); hole=~(ha|hb)
    if hole.any():
        k=cv2.blur((~hole).astype(np.float32),(15,15)); g=cv2.blur(ft,(15,15))/np.maximum(k,1e-3)[...,None]; ft[hole]=g[hole]
    ft=cv2.medianBlur(ft[...,0].astype(np.float32),5),cv2.medianBlur(ft[...,1].astype(np.float32),5); ft=np.stack(ft,2)
    ft=cv2.GaussianBlur(ft,(0,0),1.2)
    ce0=cv2.GaussianBlur(rem(c0,-t*ft),(0,0),2); ce1=cv2.GaussianBlur(rem(c1,(1-t)*ft),(0,0),2)
    w0=(1-t)/(1+ce0**1.5); w1=t/(1+ce1**1.5); w=w1/(w0+w1)
    bad=cv2.GaussianBlur(np.minimum(ce0,ce1),(0,0),6); bad=np.clip((bad-14)/16,0,1); bad=bad*bad*(3-2*bad)   # 两边光流都不可信：退回普通淡化
    up=lambda z:cv2.resize(z,(a.shape[1],a.shape[0]),interpolation=cv2.INTER_LINEAR)
    ftu=up(ft)*2; w=up(w.astype(np.float32))[...,None]; X,Y=grid(a.shape[:2])
    i0=cv2.remap(a,X-t*ftu[...,0],Y-t*ftu[...,1],cv2.INTER_CUBIC,borderMode=cv2.BORDER_REPLICATE).astype(np.float32)
    i1=cv2.remap(b,X+(1-t)*ftu[...,0],Y+(1-t)*ftu[...,1],cv2.INTER_CUBIC,borderMode=cv2.BORDER_REPLICATE).astype(np.float32)
    o=i0*(1-w)+i1*w; bd=up(bad.astype(np.float32))[...,None]; o=o*(1-bd)+(a.astype(np.float32)*(1-t)+b.astype(np.float32)*t)*bd
    err=float(np.abs(i0-i1).mean()); return np.clip(o,0,255).astype(np.uint8),err
def job(a):
    n,items=a; cv2.setNumThreads(1); fr=np.memmap(n+'_raw.bin',np.uint8,'r').reshape(-1,H,W,3); out=[]; logo=overlay_masks(n); caps=np.load('f_caps.npy',mmap_mode='r') if n=='f' else None
    for i,kind,p,q,t in items:
        if kind=='real': im=np.array(fr[p]); e=0
        else: im,e=between_ov(np.array(fr[p]),np.array(fr[q]),t,logo,caps,p,q)
        cv2.imwrite(f'{n}24/{i:05d}.jpg',im,[cv2.IMWRITE_JPEG_QUALITY,97,cv2.IMWRITE_JPEG_SAMPLING_FACTOR,cv2.IMWRITE_JPEG_SAMPLING_FACTOR_444]); out.append((i,kind,p,q,t,e))
    return out
def main():
    n=sys.argv[1]; c=CFG[n]; os.makedirs(n+'24',exist_ok=True)
    t=np.array([float(x) for x in re.findall(r'pts_time:([\d.]+)',open(n+'_vinfo.txt',encoding='utf8',errors='ignore').read())])+c['shift']
    if not os.path.exists(n+'_raw.bin'):
        subprocess.run(['ffmpeg','-v','error','-y','-i',c['file'],'-fps_mode','passthrough','-vf',c['crop']+'scale=1920:1080:in_color_matrix=bt709:out_range=pc,format=bgr24','-f','rawvideo',n+'_raw.bin'],check=True)
    N=os.path.getsize(n+'_raw.bin')//(W*H*3); assert N==len(t),(N,len(t))
    cuts=set(np.load(n+'_cuts.npy').tolist()) if os.path.exists(n+'_cuts.npy') else set(np.load(n+'_shots.npz')['cuts'].tolist())
    slots=int(t[-1]*FPS); plan=[]; used=-1; tol=.0165
    for i in range(slots+1):
        T=i/FPS; q=int(np.searchsorted(t,T)); p=max(0,q-1); q=min(q,N-1); k=p if abs(t[p]-T)<=abs(t[q]-T) else q
        if (abs(t[k]-T)<=tol and k!=used) or p==q: plan.append((i,'real',k,k,0.)); used=k
        elif q in cuts: k=p if T<(t[p]+t[q])/2 else q; plan.append((i,'real',k,k,0.)); used=k
        else: plan.append((i,'mid',p,q,float((T-t[p])/(t[q]-t[p]))))
    if len(sys.argv)>3: plan=[x for x in plan if int(sys.argv[3])<=x[0]<int(sys.argv[4])]
    overlay_masks(n); caps_all(n)
    ch=[(n,plan[i:i+12]) for i in range(0,len(plan),12)]; res=[]
    with ProcessPoolExecutor(12) as ex:
        for r in ex.map(job,ch): res+=r
    import json; json.dump(res,open(n+'24_plan.json','w')); e=np.array([r[5] for r in res if r[1]=='mid'])
    print(n,'slots',len(res),'real',sum(r[1]=='real' for r in res),'interp',len(e),'err median/p90/max',np.round([np.median(e),np.percentile(e,90),e.max()],1) if len(e) else '')
    print('worst',sorted([(round(r[5],1),round(r[0]/24,2)) for r in res if r[1]=='mid'],reverse=True)[:40])
if __name__=='__main__': main()
