"""逐个交接点检查：咔哒（二阶差分）、音量突跳、空洞、低频连续性，并画声谱图。"""
import sys,os,numpy as np,soundfile as sf,scipy.signal as ss,matplotlib; matplotlib.use('Agg'); import matplotlib.pyplot as plt
sys.path.insert(0,os.path.dirname(os.path.abspath(__file__))); from timeline import *
os.chdir(sys.argv[1]); x,SR=sf.read(sys.argv[2]); m=x.mean(1); SR=int(SR)
d2=np.abs(np.diff(m,2)); r=lambda z:20*np.log10(np.sqrt((z**2).mean())+1e-9)
low=ss.sosfiltfilt(ss.butter(4,[40,160],'band',fs=SR,output='sos'),m)
B=[seg_bounds(i)[0] for i in range(1,len(SEG))]
print(' 交接点   前0.5s 后0.5s 差 | 最低20ms | 低频前/后1拍 | 咔哒比(交接附近二阶差分峰/前后2秒的99.99分位)')
fig,ax=plt.subplots(len(B),1,figsize=(20,3.1*len(B)))
for i,b in enumerate(B):
    s=lambda a,e:m[int((b+a)*SR):int((b+e)*SR)]; w=[r(m[int((b+u)*SR):int((b+u+.02)*SR)]) for u in np.arange(-.15,.2,.01)]
    ck=d2[int((b-.12)*SR):int((b+.08)*SR)].max()/np.quantile(np.r_[d2[int(max(0,b-2)*SR):int((b-.15)*SR)],d2[int((b+.15)*SR):int((b+2)*SR)]],.9999)
    lo=lambda a,e:r(low[int((b+a)*SR):int((b+e)*SR)])
    print('%2d %s->%s %7.2f %6.1f %6.1f %5.1f | %6.1f | %6.1f %6.1f | %.2f'%(i+1,SEG[i][0],SEG[i+1][0],b,r(s(-.5,0)),r(s(0,.5)),r(s(0,.5))-r(s(-.5,0)),min(w),lo(-P*2,0),lo(0,P*2),ck))
    f,t,S=ss.spectrogram(s(-2,2),SR,nperseg=2048,noverlap=1792); ax[i].pcolormesh(t-2,f,10*np.log10(S+1e-12),vmin=-95,vmax=-35,cmap='magma'); ax[i].set_yscale('symlog',linthresh=300); ax[i].set_ylim(40,12000); ax[i].axvline(0,color='w',lw=.8); ax[i].set_title(f'{i+1} {SEG[i][0]}->{SEG[i+1][0]} @ {b:.2f}',fontsize=8,loc='left')
plt.tight_layout(); plt.savefig('joints.png',dpi=55)
st=[r(m[int(a*SR):int((a+1.0)*SR)]) for a in np.arange(0,len(m)/SR-1,1)]; print('每秒电平',' '.join('%.0f'%v for v in st))
