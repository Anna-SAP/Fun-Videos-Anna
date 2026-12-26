"""成片验收：流信息、响度/真峰值、声画同步、每个分界线动作里的跳帧。用法: verify.py 成片 工作目录 pylibs"""
import sys,os,subprocess,re,numpy as np,soundfile as sf
sys.path.insert(0,os.path.dirname(os.path.abspath(__file__))); sys.path.append(os.path.abspath(sys.argv[3])); f=os.path.abspath(sys.argv[1]); os.chdir(sys.argv[2])
import cv2; from timeline import *
r=subprocess.run(['ffmpeg','-hide_banner','-i',f],capture_output=True,text=True,encoding='utf8',errors='ignore').stderr
print('\n'.join(l.strip() for l in r.splitlines() if 'Duration' in l or 'Stream' in l))
r=subprocess.run(['ffmpeg','-hide_banner','-nostats','-i',f,'-vn','-af','ebur128=peak=true','-f','null','-'],capture_output=True,text=True,encoding='utf8',errors='ignore').stderr
print(' '.join(l.strip() for l in r[r.rfind('Summary'):].splitlines() if re.search(r'I:|LRA:|Peak:',l)))
subprocess.run(['ffmpeg','-v','error','-y','-i',f,'-vn','-ac','2','-ar','48000','-c:a','pcm_f32le','_dec.wav']); x,sr=sf.read('_dec.wav'); y,_=sf.read('mix_final.wav'); n=min(len(x),len(y))
for t in (20,70,120):
    a=x[t*sr:t*sr+sr*2,0]; b=y[t*sr-2400:t*sr+sr*2+2400,0]; c=np.correlate(b,a,'valid') if 0 else np.fft.irfft(np.fft.rfft(b,1<<18)*np.conj(np.fft.rfft(a,1<<18)))[:4801]; print('AAC 与母带的时间差 @%ds: %.2f ms'%(t,(2400-c.argmax())/48))
# 解码所有帧：帧间差、是否有重复/黑帧
p=subprocess.Popen(['ffmpeg','-v','error','-i',f,'-an','-vf','scale=320:180:flags=area','-pix_fmt','gray','-f','rawvideo','-'],stdout=subprocess.PIPE); V=np.frombuffer(p.stdout.read(),np.uint8).reshape(-1,180,320).astype(np.float32)
print('帧数',len(V),'应为',int(DUR*FPS)); D=np.abs(np.diff(V,axis=0)).mean((1,2)); np.save('_d.npy',D)
dup=[i for i in range(len(D)) if D[i]<.12]; print('几乎不动的帧对',len(dup),[round(i/FPS,2) for i in dup][:40])
# 单帧闪烁：第 i 帧与前后都差很大，而前后两帧彼此接近
fl=[round(i/FPS,2) for i in range(1,len(V)-1) if D[i-1]>8 and D[i]>8 and np.abs(V[i+1]-V[i-1]).mean()<.45*min(D[i-1],D[i])]; print('单帧闪烁',fl)
big=[(round((i+1)/FPS,2),round(float(D[i]),1)) for i in range(len(D)) if D[i]>22 and D[i]>2.5*np.median(D[max(0,i-6):i+7])]; print('硬切',len(big),big)
short=[(a[0],b[0]) for a,b in zip(big,big[1:]) if b[0]-a[0]<.4]; print('间隔不到 0.4 秒的两次硬切',short)
