"""La voûte de l'aube • six stereo stems, 48 kHz, contact at sample 230400.
Source recordings: the existing Anneraud score, fire, falling key and stone, and
two wind takes. All other tones and ambience are made here. No network access.
"""
from pathlib import Path
import re
import subprocess as sp
import numpy as np
from scipy import signal
from scipy.io.wavfile import write
ROOT=Path(__file__).resolve().parents[1]
OUT=ROOT/'build'/'audio'
OUT.mkdir(exist_ok=True,parents=True)
SR=48000
T=8.5
HIT=144/30
N=int(SR*T)
time=np.arange(N)/SR
rng=np.random.default_rng(77403)
D=73.41619198              # the low D of the original music
PI=2*np.pi

def run(args,**kw):
    return sp.run(args,check=True,capture_output=True,**kw)
def recording(name):
    raw=run(['ffmpeg','-v','error','-i',ROOT/'sound_effects'/(name+'.mp3'),
             '-ar',str(SR),'-ac','2','-f','f32le','-']).stdout
    x=np.frombuffer(raw,'<f4').reshape(-1,2).astype('float64')
    return x/np.max(np.abs(x))
def zeros(): return np.zeros((N,2))
def smooth(t,a,b):
    v=np.clip((t-a)/(b-a),0,1)
    return v*v*(3-2*v)
def filt(a,f,kind='highpass',order=2):
    return signal.sosfilt(signal.butter(order,f,kind,fs=SR,output='sos'),a,axis=0)
def pan(a,right):
    b=.25*np.pi*(1+right)
    return np.column_stack((a*np.cos(b),a*np.sin(b)))
def cue(a,source,start,gain):
    i=round(start*SR); j=max(0,-i); i=max(0,i)
    n=min(len(a)-i,len(source)-j)
    if n>0: a[i:i+n]+=gain*source[j:j+n]
def note(freq,attack,length,pan_to,level,harmonics,drift=.0018,bend=0.):
    # A softly beating pair of pipes at one pitch. Varying the onset of the
    # harmonics avoids a synthetic chirp when the chord comes out of the hit.
    t=np.arange(round(SR*length))/SR
    a=np.zeros((len(t),2))
    for k in (-1,1):
        cents=k*drift
        vib=drift*.29*np.sin(PI*(.59+.08*k)*t+k*.91)
        phase=PI*freq*((1+cents)*t+vib+bend*(1-np.exp(-6*t))/6)
        mono=np.zeros_like(t)
        for h,weight in enumerate(harmonics,1):
            env=smooth(t,0,attack*(1+.035*h))*np.exp(-t*(.09+.055*h))
            mono+=weight*env*np.sin(h*phase+rng.uniform(-np.pi,np.pi))
        a+=pan(mono,pan_to+k*.29)
    return a*(level*smooth(t,length,length*.73))[:,None]
def bronze(freq,length,level,side):
    t=np.arange(round(SR*length))/SR
    a=np.zeros((len(t),2))
    for k,amp,dec in [(1,1,.84),(1.003,.43,.92),(2.002,.25,1.31),
                      (2.996,.16,2.1),(4.14,.067,3.8),(6.31,.048,5.5)]:
        mono=np.exp(-dec*t)*np.sin(PI*freq*k*t+.11*k)
        a+=pan(mono*amp,side+rng.uniform(-.14,.14))
    return a*(level*smooth(t,0,.013)*smooth(t,length,length-.35))[:,None]
def room(x,seconds,pre,level):
    # Stereo late field, independent left/right tails, high frequencies decay
    # faster. Early reflections are delayed copies of the opposite channel.
    t=np.arange(round(SR*seconds))/SR
    out=zeros()
    for channel in (0,1):
        z=rng.standard_normal(len(t))
        h=filt(z,[133,6100],'bandpass')*np.exp(-9*t/seconds)
        h+=1.2*filt(z,[158,1990],'bandpass')*np.exp(-5.6*t/seconds)
        h*=smooth(t,0,.02)
        h*=level/np.sqrt(h@h)
        i=round((pre+.003*channel)*SR)
        out[i:,channel]=signal.fftconvolve(x[:,channel]*.68+x[:,1-channel]*.32,h)[:N-i]
    for v,delay in ((.42,.033),(.22,.063),(.13,.086)):
        cue(out,x[:,::-1],delay,level*v)
    return out

score,foyer,fall,impact,tones=[zeros() for _ in range(5)]
# Its low crest happens later than the bow and brass attack. Align the latter,
# not the low-frequency maximum, so the build-up has a single destination.
cue(score,filt(recording('g_music'),42),HIT-7.128,1.04)
score*=((.41+.59*smooth(time,0,.68))*
        (1-.83*smooth(time,4.01,4.34)*smooth(time,4.817,4.741)))[:,None]
# The first fire catches the solar ring, then recedes under the archway.
cue(foyer,filt(recording('g_fire'),89),-.025,.255)
cue(foyer,filt(recording('whoosh2'),190),1.67,.132)
air=filt(rng.standard_normal((N,2)),[160,2360],'bandpass')
foyer+=air*(.032*smooth(time,.31,1.76)*smooth(time,2.88,2.08))[:,None]
for f,g,s in [(D,.032,0),(D*2,.021,-.08),(D*3,.013,.26),(D*4,.006,.12)]:
    cue(foyer,note(f,.61,4.55,s,g,[1,.27,.11,.08]),.0,1)
cue(foyer,bronze(D*8,2.95,.033,-.18),.289,1)
cue(foyer,bronze(D*12,2.7,.019,.34),.765,1)
# First entry of the inverted A at frame 101, pause around 4.35 s. The last
# 300 ms carry the descending gesture across stereo toward centre.
cue(fall,filt(recording('g_fall'),67),3.161,.33)
cue(fall,filt(recording('whoosh3'),110),4.47,.155)
noise=filt(rng.standard_normal((N,2)),[118,1650],'bandpass')
fall+=noise*(.12*smooth(time,4.38,4.76)*smooth(time,4.94,4.77))[:,None]
fall*=np.column_stack([.81+.19*smooth(time,3.38,4.8),1+.09*smooth(time,4.8,3.43)])
# Strike of the original stone sample measured at 150 ms. One transient and
# one pitched low tail, with a second harmonic audible on small speakers.
cue(impact,filt(recording('g_stone'),39),HIT-.15,.83)
t=np.maximum(0,time-HIT)
phase=PI*(D*.5*t+1.78*(1-np.exp(-26*t)))
boom=(.44*np.sin(phase)+.132*np.sin(2*phase+.3))*smooth(t,0,.011)*np.exp(-2.22*t)
impact+=pan(boom,0)
jet=filt(rng.standard_normal((N,2)),[2200,10600],'bandpass')
impact+=jet*(.057*smooth(t,0,.055)*np.exp(-5.6*t))[:,None]
# A metal edge travelling from low right to high left. The suspended fifth of
# the opening returns over a low D; the major third resolves with the name.
cue(tones,bronze(D*6,3.54,.056,.23),HIT+.024,1)
cue(tones,bronze(D*8,3.16,.038,-.18),HIT+.414,1)
for ratio,when,level,side in [(1,.0,.077,0),(2,.081,.052,-.07),(3,.091,.032,.24),
                                (4,.19,.021,-.26),(5,.41,.018,.12),(6,.51,.008,.21),
                                (8,.62,.007,-.20),(9,.81,.004,.19)]:
    cue(tones,note(D*ratio,.35+when*.24,3.76-when,side,level,[1,.42,.20,.071,.037,.021],drift=.00285),
        HIT+when,1)
# Keep the pressure centred. Stereo detail above 100 Hz and the hall survive
# a mono fold. Tail and exposure fade together to a genuinely silent end.
hall=room(foyer+fall+.62*impact+tones,2.68,.041,.32)
stems={'01-Partition':score, '02-Nef':foyer, '03-Descente':fall,
       '04-Contact':impact, '05-Resonance':tones, '06-Acoustique':hall}
all_audio=sum(stems.values())
side=(all_audio[:,0]-all_audio[:,1])*.5
low=filt(side,106,'lowpass')
all_audio[:,0]-=low;all_audio[:,1]+=low
mix=filt(all_audio,28,order=3)
mix*= (smooth(time,0,.145)*smooth(time,8.448,7.36))[:,None]
def save(path,a):write(path,SR,a.astype('float32'))
for name,stem in stems.items():save(OUT/(name+'.wav'),stem)
raw=OUT/'Premaster.wav'
save(raw,mix)
def measure(path):
    log=run(['ffmpeg','-hide_banner','-nostats','-i',path,'-vn','-af',
             'ebur128=peak=true','-f','null','-']).stderr.decode()
    summary=log[log.rindex('Summary:'):]
    integrated=float(re.search(r'I:\s+([-0-9.]+) LUFS',summary).group(1))
    peak=float(re.search(r'Peak:\s+([-0-9.]+) dBFS',summary).group(1))
    return integrated,peak
loudness,peak=measure(raw)
gain=min(-23.96-loudness,-2.0-peak)
save(OUT/'Aube.wav',mix*10**(gain/20))
print('Fixed gain:',round(gain,3),'dB. EBU R128, LUFS and dBTP:',measure(OUT/'Aube.wav'))
