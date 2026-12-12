"""Non-regression checks on camera registration and the decoded master."""
import re, json, subprocess, sys
from pathlib import Path
import numpy as np
root=Path(__file__).resolve().parents[1]
keys=np.fromfile(root/'build/H/mouvement.bin','<f4').reshape(-1,26)
assert len(keys)==4*255+1, f'{len(keys)} keys, expected 1021 at 120 Hz'
for i in range(128,146):
    k=keys[4*(i-1)]
    c=k[:3]; R=k[3:12].reshape(3,3)
    v=np.array([[-10.12,-1.56,33.12],[28.8,-1.56,33.12],[6.57,-1.56,0],[12.59,-1.56,0]])
    p=(k[14:17]+v@k[17:].reshape(3,3)-c)@R.T
    screen=p[:,:2]*[1,-1]/p[:,2:]*1920*k[12]/36+[960,540+k[13]*1920]
    assert (screen>[42,48]).all() and (screen<[1878,1032]).all(), (i,screen)
assert np.allclose(k[14:17],0) and np.allclose(k[17:].reshape(3,3),np.eye(3))
print('Camera: all four extremities visible throughout the hold, lock at 4.800 s.')
if len(sys.argv)==1: sys.exit()
film=Path(sys.argv[1])
assert film.stat().st_size<100_000_000
info=json.loads(subprocess.check_output(['ffprobe','-v','error','-show_format','-show_streams','-of','json',film]))
v,a=info['streams']
assert (v['width'],v['height'],v['codec_name'],v['pix_fmt'],v['avg_frame_rate'],v['nb_frames'])==(1920,1080,'h264','yuv420p','30/1','255')
assert (a['codec_name'],a['sample_rate'],a['channels'])==('aac','48000',2)
assert abs(float(info['format']['duration'])-8.5)<.004
measure=subprocess.run(['ffmpeg','-hide_banner','-xerror','-i',film,'-af','ebur128=peak=true','-f','null','-'],capture_output=True,check=True,text=True).stderr
summary=measure[measure.rindex('Summary:'):]
integrated=float(re.search(r'I:\s+([-0-9.]+) LUFS',summary).group(1))
peak=float(re.search(r'Peak:\s+([-0-9.]+) dBFS',summary).group(1))
assert abs(integrated+24)<=.2 and peak<=-1.5, (integrated,peak)
print('MP4: decoded 255 frames, 1080p30, H.264/AAC,',film.stat().st_size,'bytes,',integrated,'LUFS,',peak,'dBTP.')
