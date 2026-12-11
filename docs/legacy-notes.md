# 剪辑工作台

macOS 桌面版。浏览器访问本机服务，入口为桌面或程序坞中的「剪辑工作台」。项目草稿在当前浏览器保存，渲染完成的方案和反馈累积到用户资源库 Application Support/剪辑工作台/工作流.md。

## 一次剪辑

选择素材文件夹，勾选镜头，写想法，拖动构思节点并生成方案。会把所选图像或视频的一张低清代表帧、文件名、脑暴文字及最近的工作流记录交给当前登录的 Codex 服务分析。选择方案，输入反馈重新生成，最后选择调色和配乐并渲染。输出采用 720×1280、30 fps，保留画幅，空白区域填黑。当前支持硬切与通过镜头排列的交叉剪辑。输入音乐可以混音，Suno 提示词需要另行用于有权限的生成服务。

## 云端渲染

需要通过 SSH 密钥可登录的 Linux 或 macOS 主机，安装 Python 3.9+、FFmpeg 和 ffprobe，确认 SSH 主机密钥。页面填写 SSH 配置别名后，程序只上传成片用到的输入文件（每份文件每次上传一次），用 SCP 回传结果到原文件夹。临时任务目录在渲染结束后清理。机器离线或强制中断时可能残留远端临时目录。用于长期归档的对象存储需要单独配置。Git 仓库只放源码。

## 运行

需要 Python 3.9+、FFmpeg、已登录的 Codex CLI。macOS 上在此目录运行 python3 server.py，通过 http://127.0.0.1:18743/ 打开。桌面入口使用 launch.applescript 编译为 app，并将三个运行文件复制至其 Contents/Resources 目录（index.html、server.py、render.py）。独立窗口目前调用 Google Chrome。

## 开源组件参考

- 节点视频工具 https://github.com/Kosinkadink/ComfyUI-VideoHelperSuite
- ComfyUI 剪辑节点 https://github.com/AEmotionStudio/ComfyUI-FFMPEGA
- FFmpeg 调色与 LUT https://ffmpeg.org/ffmpeg-filters.html#lut3d

当前调色用 FFmpeg 的 colorbalance 和 hue，也可从素材文件夹加载自己的 .cube LUT。构思节点决定模型收到的编排顺序。渲染执行方案中的镜头清单。

## 节点画布

默认入口现在是可平移、缩放的节点画布。右键创建音乐、剪辑或参考节点。拖动标题栏移动窗口；依次点击两个端口连接窗口，双击曲线断开。音乐框单独保存提示词、音源和起始秒数。多个音乐框连到剪辑条时，画布导出混合各自选中的音轨。经典页面可从右上角进入。

拖入右上素材区会把文件流式复制到应用支持目录的“画布素材”下，同内容同扩展名重复导入会复用磁盘副本。内容标签来自 Codex 对代表帧的分析。将文件拖入左侧参考板，填写关注点后解读。参考分析按采样时间提供视觉观察，没有音频转写。链接能否解读取决于公开可访问内容。可拖动独立建议到镜头或整组。字幕示范文本使用本机中文字体，调色映射三个基础预设，其他建议作为编排输入。连线、镜头、意见和聊天记录在当前浏览器保存。经典页的草稿仍独立保存。建议在桌面应用的同一窗口使用。

画布导出在本机运行，输出位置由用户选择。经典页仍提供 SSH 后端。OpenFilm 后续可作为独立的 film.html 渲染进程调用。Suno 官方开发平台为 https://platform.suno.com ，供具备 API 访问权限的账号使用。当前音乐节点提供提示词及音频混音。连接账号前不会提交音乐生成任务。

## Music Engine

点击画布工具栏的「音乐引擎」定位到 Suno 下方的混音节点。批量上传音乐或录屏，在总输入框写需求。Auto DJ 分析并安排衔接；Mashup 将各首歌拆为四轨，默认启用第一首人声与第二首伴奏；AI Remix 提供参考生成、cover、repaint 和过渡尝试。Smart Mix 由已有 Codex 登录解析操作顺序和修剪意见。音乐后台默认两个任务并行，可用 CUTDESK_MUSIC_WORKERS 配置为 1–4。口播转写仍使用独立锁，其他画布操作可继续。

时间轴各轨的源入点、出点、进入时间、半音、速度、音量与淡入淡出可编辑。渲染会创建新 MP3 版本。通过「送入剪辑画布」把选中版本送入音乐节点；若混音引擎已连接剪辑条，生成的音乐节点会连向同一剪辑条。节拍和能量分析缓存在应用支持目录，乐句标记按估算拍网格每十六拍推断，剪辑规划可读取乐句与转场提示。

桌面服务器使用系统 Python，音乐分析与 Demucs 使用独立 Python 3.12 环境：
```sh
python3.12 -m venv "$HOME/Library/Application Support/剪辑工作台/music-venv"
"$HOME/Library/Application Support/剪辑工作台/music-venv/bin/pip" install -r music-requirements.txt
```
另需可用的 ffmpeg、ffprobe 命令。可用 CUTDESK_MUSIC_PYTHON 指向已有环境。首次分轨会获取 htdemucs 权重，后续复用。音轨使用无损 FLAC 缓存，空间随素材时长增加。任务状态在服务器进程内保存，已完成的媒体与已提交的时间轴编辑独立保存。

ACE-Step 1.5 采用官方 REST 协议。运行官方服务后默认连接 http://127.0.0.1:8001；远端服务在启动工作台服务前设置 CUTDESK_ACE_URL 和可选的 CUTDESK_ACE_KEY。调用 release_task 提交参考音频，query_result 跟踪状态，再下载候选音频。连接远端时会向该地址发送所选参考音频。服务缺失时生成节点报告错误，其余混音功能可照常使用。

将混音送入画布后，关联的剪辑条会出现“按音乐节拍对齐剪辑点”，它新建一套节拍版镜头方案。原方案可以继续选择。乐句点按十六拍网格估算；节奏游移和弱鼓点素材应结合预听手动修正。调性为整曲的估计值。

## 口播与字幕

画布提供独立口播节点，可上传录音，或在浏览器授权麦克风后开始录音，停止时自动转写。使用本机 Faster Whisper small，时间码和可修改文本保存在节点内。将节点连到有素材的剪辑条，点「按口播匹配画面」生成新方案。导出会混入口播并按进入时间叠字幕。模型视图卡片使用静帧参与剪辑，原 PLY 可通过卡片按钮在访达中定位。

口播解释器默认位于应用支持目录的 voice-venv/bin/python，可用 CUTDESK_VOICE_PYTHON 指定。需要 faster-whisper 1.x 和本机 Hugging Face 缓存中的 Systran/faster-whisper-small 模型。录音必须从 localhost 或 HTTPS 打开。


## 完整工程与时间点反馈

整片引擎在后台独立进程渲染，工程、源入点、使用时长、倍速、字幕和各组音轨保存到 Application Support/剪辑工作台。右侧播放器提供「标注当前播放位置」，注释会保存成片版本、成片秒数、源文件和源入点。可选择只替换画面并保留口播，或删除整个镜头及对应声音。删除会同步收紧音轨、字幕和音乐抬升点。字幕位置及参考调色提供直接操作，文字意见通过 Codex 修改实际工程。

右侧字段会保存草稿，刷新后可恢复。先点击「应用待处理注释」或「按意见修改工程」，再点击「重新渲染整片」。旧成片和原素材继续保存在本机。右侧草稿与当前成片分别显示，预览播放的是上次实际导出的版本。画布已有素材变化时，可点击「按当前画布重新规划」；规划会采样源视频内部多个时间点并读取参考图，生成可执行镜头和音轨方案。

`project_planner.py` 接收带真实画面和参考图的规划输入，`project_engine.py` 执行整片，`project_editing.py` 负责版本草稿和时间点反馈，`project_audit.py` 检查源出点、音轨范围、字幕范围、时长上限和项目中声明的流程要求。成片通过整段 FFmpeg 解码及音视频轨道检查后，任务才标记完成。自动检查不评价所有画面的审美质量，帧采样供 AI 与用户复核。

macOS 渲染进程默认持有 caffeinate 亮屏与防休眠断言，持续到渲染和解码检查完成。项目可设置 `keepAwake: false` 关闭。此设置不会绕过系统锁屏。

语音降噪可使用 FFmpeg `arnndn` 与 RNNoise 模型，搭配高通、轻微 `atempo` 和响度归一。模型保存在本机的 audio-models 目录，模型和用户素材均不提交 Git。模型来源与说明见 https://github.com/richardpl/arnndn-models 和 https://github.com/GregorR/rnnoise-models ，FFmpeg 参数见 https://ffmpeg.org/ffmpeg-filters.html 。核心剪辑、注释、调色和渲染不依赖商业音乐生成服务。

本地启动还需要 Pillow。安装方式为 `python3 -m pip install -r requirements.txt`。运行回归检查使用 `python3 -m unittest discover -s tests -v`。目前测试覆盖时间点边界、删镜头后的口播/字幕收紧、旧版本草稿冲突和画面不足以覆盖口播的拦截。

### 清晰度增强与音乐切点

工程镜头的 `enhancement` 可选 `natural`、`lowlight`、`portrait` 或 `off`。处理顺序是原片轻度 HQDN3D 降噪 → 缩放 → CAS 锐化 → 调色与字幕叠加。原片保持不变；App 录屏、胶片样片不自动锐化。需要 FFmpeg 的 `hqdn3d` 和 `cas` 滤镜。[FFmpeg 文档](https://ffmpeg.org/ffmpeg-filters.html)。

可选的 [Real-ESRGAN](https://github.com/xinntao/Real-ESRGAN) 实拍模型安装在数据目录 `增强工具/Real-ESRGAN`，包含 macOS 可执行文件、`models/realesrgan-x4plus.bin` 及 `.param`。`video_enhancement.real_esrgan_image()` 支持离线生成单帧候选；逐帧使用前需检查纹理与闪烁。模型和第三方可执行文件不写入仓库。

项目 `beatAlignment` 保存实际检测节拍及乐句循环映射，导出前审查全片切点偏差。静音镜头使用独立静音轨，PCM 中间轨避免 AAC 预滚和过短原音频截断慢放画面；各段拼接使用工程规定的时长。
