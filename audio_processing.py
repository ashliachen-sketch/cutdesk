"""Cached non-destructive narration cleanup with a reversible source map."""
import hashlib,json,os,re,subprocess as sp,tempfile
from pathlib import Path
from project_engine import write
from project_audit import probe

def prepare(data,file,cues=(),speed=1.04):
    root=(data/'画布素材').resolve();source=(root/file).resolve()
    if source.parent!=root or not source.is_file():raise ValueError('录音素材不存在')
    if not 1<=float(speed)<=1.2:raise ValueError('口播加速范围为 1.0–1.2 倍')
    model=Path(os.getenv('CUTDESK_RNNOISE_MODEL',str(data/'audio-models/sh.rnnn')))
    signature=hashlib.sha256(json.dumps([file,source.stat().st_size,source.stat().st_mtime_ns,speed,str(model),model.exists()]).encode()).hexdigest()[:24]
    output=root/f'voice-clean-{signature}.wav';manifest=root/f'voice-clean-{signature}.json'
    if manifest.exists() and output.exists():result=json.loads(manifest.read_text())
    else:
        length=float(probe(source)['format']['duration'])
        with tempfile.TemporaryDirectory(dir=data) as td:
            clean=Path(td)/'clean.wav';denoise=f"arnndn=m='{model}':mix=0.85" if model.exists() else 'afftdn=nr=10:nf=-48:tn=1'
            sp.run(['ffmpeg','-v','error','-i',str(source),'-af','highpass=f=75,'+denoise+',lowpass=f=11000','-ac','1','-ar','48000',str(clean)],check=True,timeout=900)
            detected=sp.run(['ffmpeg','-hide_banner','-i',str(clean),'-af','silencedetect=noise=-38dB:d=0.45','-f','null','-'],capture_output=True,text=True,timeout=300)
            if detected.returncode:raise ValueError('静音分析失败')
            silences=[];start=None
            for kind,value in re.findall(r'silence_(start|end): ([\d.]+)',detected.stderr):
                if kind=='start':start=float(value)
                elif start is not None:silences.append((start,float(value)));start=None
            if start is not None:silences.append((start,length))
            ranges=[];cursor=0
            for a,b in silences:
                end=min(length,a+.08)
                if end>cursor:ranges.append((cursor,end))
                cursor=max(cursor,b-.08)
            if length>cursor:ranges.append((cursor,length))
            if not ranges or sum(b-a for a,b in ranges)<.2:raise ValueError('没有检测到足够的口播内容')
            filters=[f'[0:a]atrim=start={a}:end={b},asetpts=PTS-STARTPTS,afade=t=in:d=0.005[a{i}]' for i,(a,b) in enumerate(ranges)]
            filters.append(''.join(f'[a{i}]' for i in range(len(ranges)))+f'concat=n={len(ranges)}:v=0:a=1,atempo={speed},loudnorm=I=-16:TP=-1.5:LRA=9[v]')
            dest=Path(td)/'result.wav';sp.run(['ffmpeg','-v','error','-i',str(clean),'-filter_complex',';'.join(filters),'-map','[v]','-ar','48000',str(dest)],check=True,timeout=900);dest.replace(output)
        clock=0;mapping=[]
        for a,b in ranges:
            duration=(b-a)/speed;mapping.append(dict(sourceStart=a,sourceEnd=b,start=clock,end=clock+duration));clock+=duration
        result=dict(file=output.name,originalFile=file,duration=float(probe(output)['format']['duration']),editMap=mapping,speed=speed,denoiser='RNNoise' if model.exists() else 'FFmpeg FFT')
        write(manifest,result)
    def mapped(time):
        for interval in result['editMap']:
            if time<interval['sourceStart']:return interval['start']
            if time<=interval['sourceEnd']:return interval['start']+(time-interval['sourceStart'])/speed
        return result['duration']
    result['cues']=[dict(c,start=mapped(float(c['start'])),end=mapped(float(c['end']))) for c in cues if c.get('keep',True) and mapped(float(c['end']))>mapped(float(c['start']))]
    return result
