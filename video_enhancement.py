"""Non-destructive detail presets. Run denoise before resizing and sharpen before overlays."""
PROFILES = {
    'natural': ('hqdn3d=0.8:0.6:1.2:0.9', 'cas=strength=0.28'),
    'lowlight': ('hqdn3d=1.2:0.9:1.8:1.3', 'cas=strength=0.34'),
    'portrait': ('hqdn3d=0.6:0.4:0.9:0.6', 'cas=strength=0.12'),
}

def detail_filters(profile):
    if not profile or profile == 'off':
        return '', ''
    if profile not in PROFILES:
        raise ValueError('未知清晰度增强预设：'+str(profile))
    before, after = PROFILES[profile]
    return before+',', after+','


def real_esrgan_image(data, source, destination):
    """Optional offline photo/frame candidate; call after visual comparison, not blindly on film."""
    from pathlib import Path
    import subprocess
    folder=Path(data)/'增强工具'/'Real-ESRGAN'
    binary=folder/'realesrgan-ncnn-vulkan'
    if not binary.is_file() or not (folder/'models/realesrgan-x4plus.bin').is_file():
        raise ValueError('Real-ESRGAN 尚未安装完整的实拍模型')
    subprocess.run([str(binary),'-i',str(source),'-o',str(destination),'-m',str(folder/'models'),'-n','realesrgan-x4plus','-t','128','-j','1:1:1'],check=True)
    if not Path(destination).is_file():raise ValueError('增强工具未输出图像')
    return str(destination)
