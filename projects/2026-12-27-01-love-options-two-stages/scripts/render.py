"""成片渲染。用法: render.py 工作目录 pylibs 输出.mp4 [起帧 止帧]   或  render.py 工作目录 pylibs --still 秒 秒 ... """
import sys,os,subprocess,numpy as np
HERE=os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0,HERE); sys.path.append(os.path.abspath(sys.argv[2])); os.chdir(sys.argv[1])
import cv2
from PIL import Image,ImageDraw,ImageFont
from concurrent.futures import ProcessPoolExecutor
from timeline import *
import importlib; interp=importlib.import_module('interp')
W,H=1920,1080; NF=int(DUR*FPS)
PINK=np.array([200,92,255],np.float32); BLUE=np.array([255,176,110],np.float32)      # BGR
# ---------------------------------------------------------------- 分界线：1 = 全是她，0 = 全是他，0.5 = 同屏
KEY=[(6.55,.5,1,1.05),(25.4,1,.5,1.05),(40.7,.5,0,.95),(56,0,.5,1.05),(72.97,.5,1,.95),(103.7,1,0,1.05),(135.2,0,1,1.05),(151.2,1,0,1.05),(167.7,0,1,1.05),(183.7,1,0,1.05),
     (199.9,0,.5,.95),(216,.5,0,1.05),(231.7,0,1,1.05),(248,1,.5,1.05),(257.6,.5,1,1.05),(263.2,1,0,1.05),(268.92,0,.5,1.1)]
def ease(u): u=np.clip(u,0,1); return u*u*u*(u*(6*u-15)+10)
def divider(t):
    d=.5
    for b,a,c,L in KEY:
        t0=tout(b)-L/2
        if t>=t0: d=a+(c-a)*ease((t-t0)/L)
    return float(d)
# ---------------------------------------------------------------- 两条画面轨：成片时间 -> 主时钟时间
def tr(b_minus): return lambda t:tsrc((t-LEAD)/P-b_minus)
def end_slow(Ta,Tb): return lambda t:Tb-(Tb-Ta)*np.exp(-max(0,t-tout(268.1))/(Tb-Ta))      # 起步是原速（她那边是快速拉远，趁分界线在动时走完），然后慢慢停住
FT=[(-9,tr(-39)),(tout(9),tr(9)),(tout(120),tr(41)),(tout(160),tr(57)),(tout(190),tr(73)),(tout(266.2),end_slow(93.21,94.0))]
MT=[(-9,tr(-7)),(tout(9),tr(9)),(tout(90),tr(41)),(tout(144),tr(57)),(tout(176),tr(73)),(tout(260.5),tr(77)),(tout(268),lambda t:93.37+.95*(1-(1-np.clip((t-tout(268))/(DUR-tout(268)),0,1))**1.6))]
# 软限位：转场里不让素材自己的镜头切换闯进来（在限位附近把速度缓下来）
LIM=[('f',tout(151),tout(154),'max',54.13),('f',tout(166),tout(169.5),'min',54.19),('f',tout(181.5),tout(186),'max',62.00),('f',tout(197),tout(202),'min',62.06),
     ('f',tout(229),tout(233.5),'min',77.64),('f',tout(262),tout(265.5),'max',93.15),('m',tout(101),tout(105.5),'min',30.96),('m',tout(261),tout(266),'min',90.89),
     ('m',tout(23.5),tout(28),'min',8.255),('f',tout(54),tout(58.5),'min',22.985),('f',tout(214),tout(217.2),'max',69.66),('m',tout(229),tout(233.2),'max',77.39),('m',tout(246),tout(250.5),'min',85.335)]
def srcT(n,t):
    for a,f in (FT if n=='f' else MT):
        if t>=a: fn=f
    T=float(fn(t)); s=.13; slow=(n=='f' and t>=tout(266.2)) or (n=='m' and t>=tout(268))
    for k,a,b,kind,L in LIM:
        if k==n and a<=t<b:
            sp=lambda z:s*np.log1p(np.exp(np.clip(z/s,-40,40))); T2=L+sp(T-L) if kind=='min' else L-sp(L-T)
            slow|=abs(T2-T)>.012; T=float(T2)
    return T,slow
CUT={n:[] for n in 'mf'}
def load_cuts():
    import re
    for n,sh in (('m',0.),('f',.0365)):
        t=np.array([float(x) for x in re.findall(r'pts_time:([\d.]+)',open(n+'_vinfo.txt',encoding='utf8',errors='ignore').read())]); CUT[n]=[float(t[c]+sh) for c in np.load(n+'_cuts.npy')]
load_cuts()
def rdj(n,i): return cv2.imread(f'{n}24/{min(max(i,0),(2257 if n=="f" else 2275)):05d}.jpg')
def frame(n,t):
    T,slow=srcT(n,t); x=T*FPS; i=int(np.floor(x)); u=x-i
    if slow and .08<u<.92 and not any(i/FPS-.001<c<=(i+1)/FPS+.03 for c in CUT[n]):
        a,b=rdj(n,i),rdj(n,i+1)
        if n=='f':
            lo=cv2.imread('f_logo.png',0)>127; ma,mb=[np.zeros((H,W),np.uint8) for _ in 'ab']
            for im,m in ((a,ma),(b,mb)):
                wh,nd=interp.cap_white(im); x0,y0,x1,y1=interp.CAP; m[y0:y1,x0:x1]=cv2.dilate((wh&nd).astype(np.uint8),np.ones((9,9),np.uint8)); m[lo]=1
            o,_=interp.between(interp.patch_bg(a,ma),interp.patch_bg(b,mb),u); s,m=(a,ma) if u<.5 else (b,mb); m=cv2.GaussianBlur(m.astype(np.float32),(0,0),.8)[...,None]; im=np.clip(o*(1-m)+s*m,0,255).astype(np.uint8)
        else: im,_=interp.between(a,b,u)
    else: im=rdj(n,int(round(x)))
    return im,T
# ---------------------------------------------------------------- 同屏时的取景（取 960 宽窗口的左边界），按素材镜头给
FX=[(0,505),(65.96,600),(69.75,505),(87.3,505),(88.2,700),(89.36,520),(93.19,560)]
MX=[(0,548),(4.03,560),(5.74,552),(7.33,470),(8.24,560),(9.16,552),(11.61,560),(12.23,552),(12.82,552),(15.03,552),(22.7,552),(24.57,360),(25.49,520),(27.24,552),(28.16,552),(29.94,552),(30.94,480),(61.74,480),
    (62.82,330),(65.19,480),(65.66,480),(67.53,390),(69.24,480),(70.33,480),(85.32,480),(86.9,552),(88.49,560),(89.62,620),(90.86,480),(93.24,440)]
def winx(n,T):
    tab=FX if n=='f' else MX; v=[x for a,x in tab if T>=a-1e-6][-1]
    if n=='f' and 87.3<=T<88.2: v=505+195*ease((T-87.3)/.9)
    return v
# ---------------------------------------------------------------- 文字
F={'b':'C:/Windows/Fonts/NotoSansSC-VF.ttf','k':'C:/Windows/Fonts/NotoSansKR-VF.ttf'}
def font(k,s,w):
    f=ImageFont.truetype(F[k],s)
    try: f.set_variation_by_axes([w])
    except Exception: pass
    return f
def text(items,pad=40):
    """items: [(文字, 字体, 颜色RGB, x, y, 字距)] 左上为 0,0。返回预乘 BGRA float"""
    d=ImageDraw.Draw(Image.new('L',(8,8))); w=h=0
    for s,f,c,x,y,ls in items: w=max(w,x+sum(d.textlength(ch,font=f)+ls for ch in s) if ls else x+d.textlength(s,font=f)); h=max(h,y+f.size*1.4)
    im=Image.new('L',(int(w)+2*pad,int(h)+2*pad),0); rgb=np.zeros((im.size[1],im.size[0],3),np.float32); A=np.zeros(rgb.shape[:2],np.float32)
    for s,f,c,x,y,ls in items:
        l=Image.new('L',im.size,0); q=ImageDraw.Draw(l); X=x+pad
        if ls:
            for ch in s: q.text((X,y+pad),ch,font=f,fill=255); X+=d.textlength(ch,font=f)+ls
        else: q.text((X,y+pad),s,font=f,fill=255)
        a=np.asarray(l,np.float32)/255; rgb=rgb*(1-a[...,None])+np.array(c[::-1],np.float32)*a[...,None]; A=np.maximum(A,a)
    sh=np.clip(cv2.GaussianBlur(A,(0,0),9)*.9+cv2.GaussianBlur(A,(0,0),2.5)*.55,0,.8); al=A+sh*(1-A)     # 柔和阴影，亮背景上也清楚
    return np.dstack([rgb,al]),(int(w),int(h),pad)
def put(img,spr,x,y,o=1.,sc=1.):
    if o<=.003: return
    z,(w,h,pad)=spr; 
    if sc!=1: z=cv2.resize(z,None,fx=sc,fy=sc,interpolation=cv2.INTER_LINEAR); pad=pad*sc
    x0,y0=x-pad,y-pad; ix,iy=int(np.floor(x0)),int(np.floor(y0)); fx,fy=x0-ix,y0-iy
    if fx or fy: z=cv2.warpAffine(z,np.float32([[1,0,fx],[0,1,fy]]),(z.shape[1]+1,z.shape[0]+1))
    a0,b0=max(0,ix),max(0,iy); a1,b1=min(W,ix+z.shape[1]),min(H,iy+z.shape[0])
    if a1<=a0 or b1<=b0: return
    q=z[b0-iy:b1-iy,a0-ix:a1-ix]; img[b0:b1,a0:a1]=img[b0:b1,a0:a1]*(1-q[...,3:]*o)+q[...,:3]*o
WHT=(255,255,255); PK=(255,150,218); BL=(150,200,255); S={}
def center(s,f,c,ls=0):
    spr=text([(s,f,c,0,0,ls)]); return spr
def build():
    S['t1']=center('연애의 조건',font('k',128,800),WHT); S['t2']=center('LOVE OPTIONS',font('b',38,600),WHT,14); S['t3']=center('恋爱的条件',font('b',44,500),WHT,10)
    S['n_f']=center('女声版',font('b',62,800),WHT,4); S['s_f']=center('BESTie',font('b',38,600),PK,3); S['n_m']=center('男声版',font('b',62,800),WHT,4); S['s_m']=center('TWS',font('b',38,600),BL,3)
    for w,n,g,c in (('f','女声版','BESTie',PK),('m','男声版','TWS',BL)):
        S['tag_'+w]=text([(n,font('b',46,800),WHT,0,0,2),(g,font('b',34,600),c,164,12,1)])
        S['lab_'+w]=text([(g,font('b',32,700),c,0,0,1)])
    S['sub_f']=text([('原版歌词：她列出理想型的条件',font('b',30,500),WHT,0,0,1)]); S['sub_m']=text([('改编歌词：“这样的人，就在这儿”',font('b',30,500),WHT,0,0,1)])
    S['sync']=text([('同一拍  同一支舞',font('b',34,600),WHT,0,0,4)])
    S['e1']=center('同一首歌，两种心动',font('b',58,700),WHT,6)
    S['e2']=center('女声版  BESTie  ·  MBC《Show! 音乐中心》      男声版  TWS  ·  KBS《Music Bank 全球庆典 in Japan》',font('b',28,500),(230,230,240),1)
TAGS=[('f',8.7,3.6,None),('m',41.6,3.2,None),('f',74.0,4.4,'sub_f'),('m',104.8,4.4,'sub_m'),('f',136.6,2.6,None),('m',152.6,2.6,None),('f',168.8,2.6,None),('m',184.8,2.8,None),('m',217.0,2.6,None),('f',232.8,2.8,None)]
VB=None
def vbars():
    import soundfile as sf
    v,sr=sf.read('bus_vocals.wav'); v=v.mean(1); n=2048; out=np.zeros((NF+2,5),np.float32); fr=np.fft.rfftfreq(n,1/sr); ed=[(150,400),(400,800),(800,1600),(1600,3200),(3200,7000)]
    for i in range(NF+2):
        a=int(i/FPS*sr); z=v[max(0,a-n//2):a+n//2]; z=np.pad(z,(0,n-len(z))); m=np.abs(np.fft.rfft(z*np.hanning(n)))**2; out[i]=[10*np.log10(m[(fr>=l)&(fr<h)].sum()+1e-9) for l,h in ed]
    q=np.quantile(out,.95,axis=0); out=np.clip((out-(q-26))/26,0,1)
    for i in range(1,len(out)): out[i]=np.maximum(out[i],out[i-1]*.72)
    return out
def fade(t,a,b,i=.35,o=.4): return float(ease((t-a)/i)*(1-ease((t-(b-o))/o)))
def grade(im,n):
    x=im.astype(np.float32)
    return x if n=='f' else x+(255-x)*x/255*.13          # 男声版画面暗，中间调轻抬一点；黑位和高光不动
YY,XX=np.mgrid[0:H,0:W].astype(np.float32); SK=-.105
def shift(im,dx,x0,x1):
    """水平平移（亚像素），只算 [x0,x1) 这一条"""
    M=np.float32([[1,0,x0+dx],[0,1,0]]); return cv2.warpAffine(im,M,(x1-x0,H),flags=cv2.INTER_LINEAR|cv2.WARP_INVERSE_MAP,borderMode=cv2.BORDER_REPLICATE)
def render(j):
    t=j/FPS; d=divider(t); v=abs(divider(t+.5/FPS)-divider(t-.5/FPS))*W; edge=-130+d*(W+260); hs=abs(SK)*H/2
    needF=d>0; needM=d<1; canvas=np.zeros((H,W,3),np.float32); who=SEG[seg_at(t+.06)][0]
    split=1-abs(d-.5)*2                                    # 1 = 同屏静止
    # 谁在唱谁亮：没开口的一侧压暗一点
    i=seg_at(t); a,_=seg_bounds(i); k=ease((t-a+.35)/.5) if i>0 else 1.; act=lambda n:(k if SEG[i][0]==n else 1-k) if i>0 and SEG[i-1][0]!=SEG[i][0] else (1. if SEG[i][0]==n else 0.)
    L={}
    for n,need in (('f',needF),('m',needM)):
        if not need: continue
        im,T=frame(n,t); im=grade(im,n); x0=winx(n,T); intro=t<tout(7)
        if n=='f': s=(1-d)/.5; dx=x0*min(s,1) if d>=.5 else x0+(960-x0)*0+ (0.5-d)*W*.0; z0,z1=0,int(min(W,edge+hs+40+v)); 
        else: s=d/.5; dx=-(960-x0)*min(s,1); z0,z1=int(max(0,edge-hs-40-v)),W
        if z1<=z0: continue
        dim=1-.24*split*(1-act(n)); 
        if t>tout(268): dim=1.                          # 片尾两边一样亮
        L[n]=(z0,z1,shift(im,dx,z0,z1)*dim)
    if 'f' in L: z0,z1,q=L['f']; canvas[:,z0:z1]=q
    if 'm' in L:
        z0,z1,q=L['m']
        if 'f' in L:
            e=edge+SK*(YY[:,z0:z1]-H/2); soft=1.2+v*.45; m=np.clip((XX[:,z0:z1]-e)/soft+.5,0,1)[...,None]; canvas[:,z0:z1]=canvas[:,z0:z1]*(1-m)+q*m
        else: canvas[:,z0:z1]=q
    # 引子：先有一条光，再从光里向两边打开
    if t<tout(3):
        ap=ease((t-.32)/1.15)*(W/2+160); dist=np.abs(XX-(edge+SK*(YY-H/2))); canvas*=np.clip((ap-dist)/60+.5,0,1)[...,None]*float(ease((t-.25)/.6))
    ti=fade(t,tout(.9),tout(6.45),.55,.6)
    if ti>0: canvas*=1-.42*ti
    # 分界线
    if -.02<d-0 and d>0 and d<1:
        la=min(1,min(d,1-d)/.05); 
        if t<tout(1): la*=ease((t-.02)/.35)
        z0,z1=int(max(0,edge-hs-260)),int(min(W,edge+hs+260))
        if z1>z0:
            q=XX[:,z0:z1]-(edge+SK*(YY[:,z0:z1]-H/2)); core=np.exp(-(q/(1.6+v*.05))**2); gl=np.exp(-np.abs(q)/(16+v*.35))*(.34+min(v/160,.40)); col=np.where((q<0)[...,None],PINK,BLUE)
            draw=1.
            if t<tout(1): draw=np.clip((ease((t-.02)/.5)*H*.62-np.abs(YY[:,z0:z1]-H/2))/80,0,1)[...,None]
            add=(core[...,None]*255*.95+gl[...,None]*col)*la*draw; r=canvas[:,z0:z1]; canvas[:,z0:z1]=r+add*(1-r/255*.75)
    # ---- 文字 ----
    if ti>0:
        up=(1-ease((t-tout(.9))/.6))*22
        for kk,y in (('t2',372),('t1',418),('t3',606)): z=S[kk]; put(canvas,z,W/2-z[1][0]/2,y+up,ti)
        for kk,nn,cx,b in (('n_f','s_f',W*.25-10,1.5),('n_m','s_m',W*.75+10,2)):
            o=fade(t,tout(b)-.08,tout(6.45),.35,.6); u=(1-ease((t-tout(b)+.08)/.4))*18
            put(canvas,S[kk],cx-S[kk][1][0]/2,786+u,o); put(canvas,S[nn],cx-S[nn][1][0]/2,872+u,o)
    for n,b,L_,sub in TAGS:
        t0=tout(b); o=fade(t,t0,t0+L_,.4,.45)
        if o<=0: continue
        sl=(1-ease((t-t0)/.5))*34; z=S['tag_'+n]; y=842; wd=max(z[1][0],S[sub][1][0] if sub else 0)
        x=W-96-wd+sl if n=='f' else 96-sl
        put(canvas,z,x+18,y,o); 
        if sub: put(canvas,S[sub],x+18,y+66,o)
        h=66+(48 if sub else 0); bh=int(h*ease((t-t0)/.45)); c=PINK if n=='f' else BLUE
        r=canvas[y+2:y+2+bh,int(x):int(x)+6]; canvas[y+2:y+2+bh,int(x):int(x)+6]=r*(1-o)+c*o
    so=ease((split-.86)/.14)
    if so>0 and tout(9)<t<tout(267):                          # 同屏时贴着分界线的小标签 + 跟着人声跳的小音柱
        for n in 'fm':
            z=S['lab_'+n]; A=act(n); o=so*(.55+.45*A); y=1002; e=edge+SK*(y+20-H/2); w=z[1][0]; x=e-44-w if n=='f' else e+44; put(canvas,z,x,y,o)
            if A>.05:
                x=x-58 if n=='f' else x+w+20; c=PINK if n=='f' else BLUE
                for q in range(5):
                    hh=int(5+27*VB[j][q]); X=int(x+q*9); r=canvas[y+37-hh:y+37,X:X+5]; canvas[y+37-hh:y+37,X:X+5]=r*(1-o*A)+(c*.6+102)*o*A
    o=fade(t,tout(27),tout(33),.5,.5)
    if o>0: z=S['sync']; put(canvas,z,edge+SK*(110-H/2)-z[1][0]/2,86,o)
    # 结尾
    ed=ease((t-tout(269.5))/.9); 
    if ed>0: canvas*=1-.45*ed
    for kk,y,b in (('e1',470,269.5),('e2',578,269.9)):
        o=float(ease((t-tout(b))/.7)); z=S[kk]
        if o>0: put(canvas,z,W/2-z[1][0]/2,y+(1-o)*16,o)
    canvas*=float(1-ease((t-(DUR-.62))/.55))
    n=np.random.default_rng(j).random((H,W,1),np.float32)-.5   # 抖动，避免暗部断层
    return np.clip(canvas+n+.5,0,255).astype(np.uint8)
def init(): 
    global VB; cv2.setNumThreads(1); build(); VB=np.load('vbars.npy')
def job(j): return render(j).tobytes()
if __name__=='__main__':
    np.save('vbars.npy',vbars())
    if sys.argv[3]=='--still':
        init(); 
        for s in sys.argv[4:]: cv2.imwrite(f'still_{float(s):07.2f}.jpg',render(int(round(float(s)*FPS))),[1,92])
        sys.exit()
    a,b=(int(sys.argv[4]),int(sys.argv[5])) if len(sys.argv)>5 else (0,NF)
    ff=subprocess.Popen(['ffmpeg','-v','error','-y','-f','rawvideo','-pix_fmt','bgr24','-s',f'{W}x{H}','-r',str(FPS),'-i','-','-ss',str(a/FPS),'-t',str((b-a)/FPS),'-i','mix_final.wav','-map','0:v','-map','1:a',
        '-vf','scale=out_color_matrix=bt709:out_range=tv,format=yuv420p,setparams=color_primaries=bt709:color_trc=bt709:colorspace=bt709:range=tv','-c:v','libx264','-preset','slow','-crf','19','-profile:v','high','-g','48','-color_primaries','bt709','-color_trc','bt709','-colorspace','bt709','-color_range','tv',
        '-c:a','aac','-b:a','320k','-ar','48000','-movflags','+faststart',sys.argv[3]],stdin=subprocess.PIPE)
    with ProcessPoolExecutor(11,initializer=init) as ex:
        for k,fr in enumerate(ex.map(job,range(a,b),chunksize=4)):
            ff.stdin.write(fr)
            if k%480==0: print(k,flush=True)
    ff.stdin.close(); ff.wait(); print('ok',ff.returncode)
