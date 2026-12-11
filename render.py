import json, subprocess as sp, sys, tempfile
from pathlib import Path

def run(*args):
    sp.run(['ffmpeg','-nostdin','-loglevel','error','-y',*map(str,args)],check=True)

def caption_image(text,size,position,dest,bounds=None):
    from PIL import Image, ImageDraw, ImageFont
    size=max(16,min(110,int(size or 42)))
    from diagnostics import caption_font
    font=ImageFont.truetype(caption_font(),size)
    image=Image.new('RGBA',(720,1280));draw=ImageDraw.Draw(image)
    lines=['']
    for char in str(text)[:360]:
        if char=='\n' or draw.textlength(lines[-1]+char,font=font)>660:lines.append('')
        if char!='\n':lines[-1]+=char
    y={'top':130,'middle':640,'bottom':1130,'lowerQuarter':960,'topRight':130}.get(position,1130)
    if position in ('topRight','headerRight'):
        left,top,width,height=(0,48,688,1184) if position=='headerRight' else bounds or (0,0,720,1280)
        padding=12;tw=draw.textlength(str(text),font=font);right=left+width-16;box_top=top+16
        draw.rounded_rectangle((right-tw-padding*2,box_top,right,box_top+size+padding*2),radius=6,fill=(225,225,222,240))
        draw.text((right-padding,box_top+padding),str(text),font=font,anchor='rt',fill='#202020')
        image.save(dest);return
    draw.multiline_text((670 if position=='topRight' else 360,y),'\n'.join(lines),font=font,anchor='rm' if position=='topRight' else 'mm',align='center',fill='#F7F3EA',stroke_width=1,stroke_fill='#303030')
    image.save(dest)

def render(root,plan,grade,out,music=None,tracks=(),progress=None):
    looks={'原色':'null','暖调':'colorbalance=rs=.035:bs=-.035','黑白':'hue=s=0','参考柔和暖调':"eq=contrast=0.96:brightness=-0.008:saturation=0.80,colorbalance=rs=0.018:gs=0.006:bs=-0.018:rm=0.010:bm=-0.010,curves=all='0/0.025 0.18/0.16 0.7/0.70 1/0.96'"}
    with tempfile.TemporaryDirectory() as tmp:
        tmp=Path(tmp)
        if grade.startswith('LUT:'):
            import shutil
            lut=tmp/'grade.cube'
            shutil.copyfile(root/grade[4:],lut)
            looks[grade]="lut3d=filename='"+str(lut)+"'"
        entries=[]
        voices=[t for t in tracks if t.get('role')=='voice']
        clock=0
        cues=[]
        for voice in voices:
            offset=max(0,float(voice.get('offset',0)))
            cues.extend((offset+float(c['start']),offset+float(c['end']),c['text']) for c in voice.get('cues',[]) if c.get('text'))
        total=sum(max(1/30,float(s['seconds'])) for s in plan)
        if any(max(0,float(v.get('offset',0)))+float(v['duration'])>total+.05 for v in voices):
            raise ValueError('画面时长不足以覆盖整段口播，请先按口播匹配画面，或增加镜头。')
        for i,shot in enumerate(plan):
            if progress:progress(f'正在处理镜头 {i+1}/{len(plan)}')
            path=(root/shot['file']).resolve()
            if not path.is_relative_to(root.resolve()): raise ValueError('素材路径无效')
            photo=path.suffix.lower() in ['.png','.jpg','.jpeg','.webp']
            duration=max(1/30,float(shot['seconds']))
            clip=tmp/f'{i}.mov'
            opts=['-loop','1'] if photo else ['-ss',str(max(0,float(shot.get('start',0))))]
            meta=json.loads(sp.check_output(['ffprobe','-v','error','-show_streams','-of','json',path]))
            has_audio=any(s['codec_type']=='audio' for s in meta['streams']) and not shot.get('mute')
            sources=[*opts,'-i',path]
            if not has_audio:sources+=['-f','lavfi','-i','anullsrc=r=48000:cl=stereo']
            stream=next(v for v in meta['streams'] if v['codec_type']=='video')
            sw,sh=int(stream['width']),int(stream['height'])
            rotation=next((abs(int(v.get('rotation',0))) for v in stream.get('side_data_list',[]) if 'rotation' in v),0)
            if rotation%180:sw,sh=sh,sw
            crop=shot.get('crop',{});ct=int(crop.get('top',0));cb=int(crop.get('bottom',0))
            if ct+cb>=sh:raise ValueError('裁切超出画面高度')
            sh-=ct+cb
            layout=shot.get('layout')
            area_height,area_top={'appWithCaption':(760,150),'galleryWithHeader':(1040,160)}.get(layout,(1280,0))
            ratio=min(720/sw,area_height/sh);mw=int(sw*ratio)//2*2;mh=int(sh*ratio)//2*2
            label_bounds=((720-mw)//2,area_top+(area_height-mh)//2,mw,mh)
            crop_filter=f'crop=iw:ih-{ct+cb}:0:{ct},' if ct or cb else ''
            from video_enhancement import detail_filters
            denoise,sharpen=detail_filters(shot.get('enhancement'))
            from color_pipeline import input_color_filter
            color_filter=input_color_filter(stream,tmp)
            vf=color_filter+crop_filter+denoise+f"scale=out_color_matrix=bt709:w=720:h={area_height}:force_original_aspect_ratio=decrease,"+sharpen+f"pad=720:1280:(ow-iw)/2:{area_top}+( {area_height}-ih)/2:color={shot.get('background','0x171513')},setsar=1,fps=30,"+looks.get(shot.get('grade'),looks[grade])
            speed=float(shot.get('speed',1))
            if not 0.25<=speed<=4:raise ValueError('镜头倍速应在 0.25–4 之间')
            vf=f'setpts=(PTS-STARTPTS)/{speed},'+vf
            if shot.get('grain'):vf+=',noise=alls=3:allf=t+u'
            video=['-map','0:v:0','-vf',vf]
            active=[(a-clock,b-clock,text) for a,b,text in cues if b>clock and a<clock+duration]
            if shot.get('caption') and not voices:active.append((0,duration,shot['caption']))
            if shot.get('label'):active.append((0,duration,shot['label']))
            if active:
                filters=[f'[0:v]{vf}[v0]']
                for j,(a,b,text) in enumerate(active):
                    card=tmp/f'voice-{j}.png'
                    caption_image(text,24 if text==shot.get('label') else shot.get('size') or 30,shot.get('labelPosition','topRight') if text==shot.get('label') else shot.get('position'),card,label_bounds if text==shot.get('label') else None)
                    idx=(1 if has_audio else 2)+j
                    sources+=['-i',card]
                    filters.append(f"[v{j}][{idx}:v]overlay=enable='gte(t,{max(0,a):.6f})*lt(t,{b:.6f})'[v{j+1}]")
                video=['-filter_complex',';'.join(filters),'-map',f'[v{len(active)}]']
            clock+=duration
            run(*sources,*video,'-map','0:a:0' if has_audio else '1:a:0','-t',duration,'-af',(('atempo=0.5,atempo=0.5' if speed==0.25 else f'atempo={max(.5,min(2,speed))}'+(f',atempo={speed/max(.5,min(2,speed))}' if speed<.5 or speed>2 else ''))+',apad') if has_audio else 'anull','-c:v','libx264','-preset','veryfast','-pix_fmt','yuv420p','-color_primaries','bt709','-color_trc','iec61966-2-1','-colorspace','bt709','-c:a','pcm_s16le','-ar','48000','-ac','2',clip)
            entries.append(f"file '{clip}'\nduration {duration}")
        manifest=tmp/'list'
        manifest.write_text('\n'.join(entries))
        opts=['-i',music,'-filter_complex','[1:a]volume=0.22[m];[0:a][m]amix=duration=first[a]','-map','0:v','-map','[a]','-c:v','copy','-c:a','aac'] if music else ['-c:v','copy','-c:a','aac']
        if tracks:
            inputs=[]; filters=[]; labels='[0:a]'
            if voices:
                filters.append('[0:a]volume=0.25[ambient]');labels='[ambient]'
            for j,track in enumerate(tracks,1):
                inputs+=['-i',root/track['file']]
                delay=int(max(0,float(track.get('offset',0)))*1000)
                gain=float(track.get('gain',1 if track.get('role')=='voice' else .22))
                start=max(0,float(track.get('start',0)));seconds=track.get('seconds')
                trim=f'atrim=start={start}'+(f':duration={float(seconds)}' if seconds is not None else '')
                normalize=',loudnorm=I=-16:TP=-1.5:LRA=9' if track.get('normalize') is True else ''
                fade=f',afade=t=out:st={max(0,total-2)}:d=2' if track.get('fadeOut') else ''
                envelope=track.get('volumeExpression')
                volume=f"volume='{envelope}':eval=frame" if envelope else f'volume={gain}'
                audio_meta=json.loads(sp.check_output(['ffprobe','-v','error','-select_streams','a:0','-show_entries','stream=channels','-of','json',str(root/track['file'])]))
                stereo='pan=stereo|c0=c0|c1=c0,' if audio_meta['streams'][0].get('channels')==1 else ''
                filters.append(f'[{j}:a]{stereo}{trim},asetpts=PTS-STARTPTS{normalize},{volume},adelay={delay}:all=1{fade}[m{j}]')
                labels+=f'[m{j}]'
            filters.append(labels+f'amix=inputs={len(tracks)+1}:duration=first'+':normalize=0'+'[a]')
            opts=inputs+['-filter_complex',';'.join(filters),'-map','0:v','-map','[a]','-c:v','copy','-c:a','aac']
        if progress:progress('正在合并画面和音轨…')
        run('-f','concat','-safe','0','-i',manifest,*opts,'-t',total,'-color_primaries','bt709','-color_trc','iec61966-2-1','-colorspace','bt709','-bsf:v','h264_metadata=colour_primaries=1:transfer_characteristics=13:matrix_coefficients=1:video_full_range_flag=0','-movflags','+faststart',out)

if __name__=='__main__':
    job=json.loads(Path(sys.argv[1]).read_text())
    render(Path.cwd(),job['shots'],job['grade'],Path('result.mp4'),job.get('music'))
