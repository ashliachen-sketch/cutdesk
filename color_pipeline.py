"""Explicit HDR→SDR conversion; never silently treat HLG/PQ as SDR."""
import math

def map_rgb(rgb, transfer):
    def linear(v):
        if transfer=='arib-std-b67':
            a=.17883277;b=.28466892;c=.55991073
            return v*v/3 if v<=.5 else (math.exp((v-c)/a)+b)/12
        m1=2610/16384;m2=2523/32;c1=3424/4096;c2=2413/128;c3=2392/128
        x=v**(1/m2)
        return (max(x-c1,0)/max(c2-c3*x,1e-9))**(1/m1)*100
    r,g,b=map(linear,rgb)
    if transfer=='arib-std-b67':
        gain=max(.2627*r+.678*g+.0593*b,1e-9)**.2*4
        r*=gain;g*=gain;b*=gain
    # BT2020 linear primaries to BT709 linear primaries.
    values=[1.660491*r-.587641*g-.072850*b,-.124550*r+1.132900*g-.008349*b,-.018151*r-.100579*g+1.118730*b]
    y=max(.2126*values[0]+.7152*values[1]+.0722*values[2],0)
    # One luminance shoulder preserves hue rather than per-channel clipping.
    values=[max(0,v)/(1+y) for v in values]
    return [min(1,12.92*v if v<=.0031308 else 1.055*v**(1/2.4)-.055) for v in values]

def input_color_filter(stream,folder):
    transfer=stream.get('color_transfer')
    if transfer not in ('arib-std-b67','smpte2084'):return ''
    if stream.get('color_primaries')!='bt2020':
        raise ValueError('HDR 素材缺少 BT2020 色域标记，请先生成经确认的 SDR 代理')
    path=folder/(transfer+'.cube')
    if not path.exists():
        size=33
        with path.open('w') as f:
            f.write('TITLE "CutDesk HDR to SDR"\nLUT_3D_SIZE 33\n')
            for b in range(size):
                for g in range(size):
                    for r in range(size):
                        f.write(' '.join(f'{v:.7f}' for v in map_rgb((r/32,g/32,b/32),transfer))+'\n')
    escaped=str(path).replace('\\','\\\\').replace(':','\\:').replace("'","'\\''")
    return f"format=gbrpf32le,lut3d=file='{escaped}',setparams=color_primaries=bt709:color_trc=iec61966-2-1:colorspace=bt709,"
