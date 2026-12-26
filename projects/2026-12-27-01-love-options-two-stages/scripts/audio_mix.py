"""混音：分轨交接。鼓连着走，和声在拍点换，人声各自唱完再退。用法: audio_mix.py 工作目录"""
import sys,os,numpy as np,soundfile as sf,scipy.signal as ss
sys.path.insert(0,os.path.dirname(os.path.abspath(__file__))); from timeline import *
os.chdir(sys.argv[1]); SR=48000; rng=np.random.default_rng(7); db=lambda x:10**(x/20)
N=int(DUR*SR)+SR
def rd(n): return sf.read(n,dtype='float64',always_2d=True)[0]
def lufs(x):
    b1,a1=[1.53512485958697,-2.69169618940638,1.19839281085285],[1,-1.69065929318241,.73248077421585]; b2,a2=[1,-2,1],[1,-1.99004745483398,.99007225036621]
    y=ss.lfilter(b2,a2,ss.lfilter(b1,a1,x,axis=0),axis=0); w=int(.4*SR);h=int(.1*SR); c=np.cumsum(np.vstack([np.zeros((1,2)),y**2]),0); e=((c[w::h]-c[:-w:h])/w).sum(1)
    g=e[e>10**((-70+.691)/10)]; r=10*np.log10(g.mean())-10; g=g[10*np.log10(g)>r]; return -.691+10*np.log10(g.mean())
S={}
for n in 'mf':
    full=rd(n+'.wav'); st={k:rd(f'{n}_{k}.wav')[:len(full)] for k in ('vocals','drums','bass','other')}
    st['other']=st['other']+(full-sum(st.values())); S[n]=st            # 分离残差归到伴奏，四轨相加等于原音轨
# ---- 女声版补低音：男声版同一条贝斯线升 6 个半音（186 拍里 149 拍与女声版实测最强低音相同）----
b=rd('m_bass_up6.wav'); d=int(round(F_OFF*SR)); b=np.roll(b,-d,0); b[-d:]=0; b=b[:len(S['f']['bass'])]; b=np.pad(b,((0,len(S['f']['bass'])-len(b)),(0,0)))
b=ss.sosfilt(ss.butter(2,[55,420],'band',fs=SR,output='sos'),b,axis=0); S['f']['bass']=S['f']['bass']+b*db(-9.5)
# ---- 音色靠拢：长时频谱差的一部分做成线性相位 FIR；人声只吃一半，保住各自的音色 ----
def spec(st,ks):
    x=sum(st[k] for k in ks); x=x*db(-14-lufs(x)); f,p=ss.welch(x.mean(1),SR,nperseg=16384); g=np.geomspace(30,16000,73); L=np.log(np.maximum(f,1))
    return g,np.array([10*np.log10((p*np.exp(-.5*((L-np.log(c))/.28)**2)*(f>0)).sum()/np.exp(-.5*((L-np.log(c))/.28)**2)[f>0].sum()+1e-15) for c in g])
g,Lm=spec(S['m'],S['m']); _,Lf=spec(S['f'],S['f']); D=Lm-Lf
def fir(curve,taps=4097):
    f=np.linspace(0,SR/2,2049); c=np.interp(np.log(np.maximum(f,1)),np.log(g),curve); c[f>12000]=np.interp(f[f>12000],[12000,16000],[c[f<=12000][-1],0]); return ss.firwin2(taps,f/(SR/2),db(c))
def eq(x,h): return np.stack([ss.fftconvolve(x[:,c],h)[len(h)//2:len(h)//2+len(x)] for c in (0,1)],1)
cf=np.clip(D*.55,-4.5,5.5); cm=np.clip(-D*.40,-4,3.5)
print('频谱差(男-女):',[(int(a),round(float(z),1)) for a,z in list(zip(g,D))[::6]])
for n,c in (('f',cf),('m',cm)):
    h,hv=fir(c),fir(c*.5)
    for k in S[n]: S[n][k]=eq(S[n][k],hv if k=='vocals' else h)
# ---- 声场：男声版几乎是单声道，给伴奏和镲片加一点去相关的宽度；女声版略收，两边靠近 ----
def decor(x,seed):
    r=np.random.default_rng(seed); n=int(.022*SR); ir=r.standard_normal(n)*np.exp(-np.arange(n)/(.006*SR)); ir/=np.sqrt((ir**2).sum()); return ss.fftconvolve(x,ir)[:len(x)]
for k,w,lo in (('other',.42,220),('drums',.26,900),('vocals',.10,600)):
    x=S['m'][k]; mid=x.mean(1); s=ss.sosfilt(ss.butter(2,lo,'high',fs=SR,output='sos'),decor(mid,len(k)))*w; S['m'][k]=np.stack([x[:,0]+s,x[:,1]-s],1)
for k in S['f']:
    x=S['f'][k]; m,s=x.mean(1),(x[:,0]-x[:,1])/2; q=.45 if k=='bass' else .82; S['f'][k]=np.stack([m+s*q,m-s*q],1)
G={n:db(-15-lufs(sum(S[n].values()))) for n in 'mf'}; print('固定增益 dB',{n:round(20*np.log10(G[n]),2) for n in G})
# ---- 拼接 ----
def env(t,a,la,e,le,shape):
    u=np.clip((t-(a-la/2))/la,0,1); d=np.clip(((e+le/2)-t)/le,0,1); f=(lambda z:np.sin(np.pi/2*z)) if shape=='pow' else (lambda z:z); return f(u)*f(d)
# 人声的起止逐处对过实测包络：下一句提前起唱的先收住，素材里上一句的尾音不带进来
VIN={104:.13,184:.03}                    # 段起始拍: 人声相对交接点晚多少秒进
VOUT={9:(.10,-.05),72:(.06,-.31),136:(.24,.10),168:(.10,-.05),184:(.08,-.045)}   # 段起始拍: (淡出长度, 相对交接点)
out={k:np.zeros((N,2)) for k in ('vocals','drums','bass','other','fx')}; t=np.arange(N)/SR
for i,(w,bt,sb,nb,adv) in enumerate(SEG):
    a,e=seg_bounds(i); last=i==len(SEG)-1; off=(tsrc(sb)-(F_OFF if w=='f' else 0))-tout(bt)   # 素材文件时间 = 成片时间 + off
    first=i==0; same_n=i+1<len(SEG) and SEG[i+1][0]==w; same_p=i>0 and SEG[i-1][0]==w
    for k in ('drums','bass','other','vocals'):
        if k=='drums': la=le=.060; sa=se=-.030; sh='lin'
        elif k=='vocals':
            la,sa=.05,VIN.get(bt,-.045); le,se=(.05,-.045) if same_n else VOUT.get(bt,(.22,.05)); sh='pow'
        else: la=le=.045; sa=se=-.030; sh='pow'
        if first: la,sa=.02,.0
        if last: le,se=.6,.25
        A,E=a+sa,e+se; i0=max(0,int((A-la)*SR)); i1=min(N,int((E+le)*SR)); src=S[w][k]*G[w]; j0=int(round(i0+off*SR)); 
        seg=np.zeros((i1-i0,2)); u0=max(0,-j0); u1=min(i1-i0,len(src)-j0); seg[u0:u1]=src[j0+u0:j0+u1]
        out[k][i0:i1]+=seg*env(t[i0:i1],A,la,E,le,sh)[:,None]
# ---- 引子：低通从 260 Hz 打开，像从门外走进来 ----
def sweep(x,a,b,f0,f1,kind='low'):
    B=512; zi=[None,None]; y=x.copy(); i0,i1=int(a*SR),int(b*SR); prev=None
    st=np.zeros((2,2,2)); 
    for p in range(i0,i1,B):
        r=(p-i0)/(i1-i0); fc=f0*(f1/f0)**(r**1.15); sos=ss.butter(4,min(fc,20000),kind,fs=SR,output='sos')
        for c in (0,1): y[p:p+B,c],st[c]=ss.sosfilt(sos,x[p:p+B,c],zi=st[c])
    return y
intro_e=tout(8)-.03
for k in ('drums','bass','other','vocals'): out[k]=sweep(out[k],0,intro_e,260,19000)
fi=np.interp(t,[tout(0)-.05,tout(4),intro_e],[.35,.8,1.0]); 
for k in ('drums','bass','other','vocals'): out[k]*=np.where(t<intro_e,fi,1)[:,None]
# ---- 交接处：唱完的那一句留一点混响尾巴 ----
def rev(x,T,pre,lo,hi,seed):
    n=int(T*1.6*SR); r=np.random.default_rng(seed); ir=r.standard_normal((n,2))*np.exp(-6.9*np.arange(n)/(T*SR))[:,None]; ir/=np.sqrt((ir**2).sum(0)); z=ss.sosfilt(ss.butter(2,[lo,hi],'band',fs=SR,output='sos'),x,axis=0)
    y=np.stack([ss.fftconvolve(z[:,c],ir[:,c]) for c in (0,1)],1); y=np.pad(y,((int(pre*SR),0),(0,0))); return y
vsend=np.zeros((N,2))
for i in range(2,len(SEG)-1):
    if SEG[i][0]==SEG[i+1][0]: continue
    e=seg_bounds(i)[1]+min(0,VOUT.get(SEG[i][1],(0,0))[1]+.03); vsend+=out['vocals']*(np.clip((t-(e-.75))/.35,0,1)*np.clip((e-.03-t)/.05,0,1))[:,None]
out['fx']+=rev(vsend,.75,.02,450,5200,3)[:N]*db(-15)
# ---- 分界线扫过时的一层很轻的气声 ----
def whoosh(tc,L,d,gain):
    n=int(L*SR); z=rng.standard_normal(n); w=np.sin(np.pi*np.arange(n)/n)**2; y=np.zeros(n); B=256; st=np.zeros((2,2))
    for p in range(0,n,B):
        r=p/n; fc=500*(9)**np.sin(np.pi*r*.9); y[p:p+B],st=ss.sosfilt(ss.butter(2,[fc*.7,min(fc*1.4,18000)],'band',fs=SR,output='sos'),z[p:p+B],zi=st)
    y*=w; y/=np.sqrt((y**2).mean()); pan=np.linspace(-.8,.8,n)*d; i0=int((tc-L/2)*SR); q=np.stack([y*np.cos((pan+1)*np.pi/4),y*np.sin((pan+1)*np.pi/4)],1)*db(gain); out['fx'][i0:i0+n]+=q[:max(0,N-i0)]
SWEEP={40:40.7,72:72.97}                   # 这两处画面的分界线比声音晚一点走
for i in range(3,len(SEG)): whoosh(tout(SWEEP[SEG[i][1]]) if SEG[i][1] in SWEEP else seg_bounds(i)[0]-.02,.80,-1 if SEG[i][0]=='m' else 1,-39)
whoosh(tout(6.55),.9,1,-38)
# ---- 结尾：最后一个和弦落下后，音乐收进混响里 ----
tl=tout(264+4); inst=sum(out[k] for k in ('drums','bass','other')); s=(np.clip((t-tl+.02)/.03,0,1)*np.clip((tl+.85-t)/.35,0,1))[:,None]
tail=rev((out['other']+out['vocals']*.8+out['bass']*.5)*s,4.8,.0,130,6500,11)[:N]; dry=sum(out.values()); rm=lambda x,a,b:np.sqrt((x[int(a*SR):int(b*SR)]**2).mean())
out['fx']+=tail*(rm(dry,tl-1.5,tl)*db(-7)/rm(tail,tl+.5,tl+.9))      # 尾巴起点比前面的音乐低 7 dB，之后自然衰减
mix=sum(out.values()); a,b=tl+1.4,DUR-.05; mix*=np.where(t<a,1,np.cos(np.pi/2*np.clip((t-a)/(b-a),0,1)))[:,None]
mix*=np.clip((t-LEAD+.28)/.2,0,1)[:,None]; mix=mix[:int(DUR*SR)]
g=db(-13.0-lufs(mix)); print('总响度增益 %.2f dB'%(20*np.log10(g))); sf.write('mix_raw.wav',(mix*g).astype(np.float32),SR,subtype='FLOAT')
for k in out: sf.write(f'bus_{k}.wav',(out[k][:len(mix)]*g).astype(np.float32),SR,subtype='FLOAT')
print('时长 %.3f'%DUR)
for i in range(len(SEG)):
    a,e=seg_bounds(i); x=mix[int(a*SR):int(e*SR)]*g; print(i,SEG[i][0],'%.2f-%.2f'%(a,e),'%.1f LUFS'%(lufs(x) if e-a>1 else -99),'侧/中 %.1f'%(10*np.log10((((x[:,0]-x[:,1])/2)**2).mean()/((x.mean(1))**2).mean())))
