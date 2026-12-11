# CutDesk · 剪辑工作台

**给有创作想法、但不想先整理一堆文件夹的人用的 AI 剪辑画布。**

把素材、想法、ref 和音乐需求放在同一张画布：先按内容归类，再基于实际素材给出参考方向和剪辑建议；选定方向后建立连线工作流；看完成片，在右侧写意见继续生成下一版。

GitHub 展示的重点是这条工作流及其可执行源码，不是某一条私人影片。示例使用可再生成的合成素材。

**状态：Experimental / macOS-first。** 适合与 AI 协作、同时保留自己判断的创作者。音乐工作流是重点建设方向，完整的选曲、混音、卡重拍及与画面联动还没有闭环；不要把音乐节点误认为已经接通了自动配乐服务。

## 核心工作流

| 阶段 | 操作与结果 | 当前边界 |
|---|---|---|
| 素材归类 | 拖入媒体，AI 读取抽样帧并在画布中分类、标记 | 不移动原文件；分类需登录 Codex，可继续人工复核 |
| 素材 → ref / 建议 | 填创作想法，基于已有分类与真实画面给方向 | ref 是视觉/节奏检索方向，不是已经找到的作品链接 |
| 采用方向 | 建立对应素材的剪辑条、ref 方向和音乐需求节点 | 音乐节点仍需导入音源或接入服务 |
| 初剪与预览 | 规划镜头、生成可执行工程并渲染 | 仍需人判断叙事、选景和节奏 |
| 右侧反馈 → 新版 | 填意见，点「按意见重新剪辑」，自动修改工程并导出 | 语义理解可能失败；无实际变化则明确报错，不假装完成 |
| 对比与回退 | 新版预览，历史版本可恢复 | 不自动清除旧媒体 |

## 当前可以做什么

- 导入本地照片、视频、音乐录屏；同内容文件去重存储。
- 读取代表帧进行 AI 归类，结合参考与批注规划镜头。
- 用 JSON 保存镜头源入点、输出时长、变速、口播、字幕与音乐。
- 生成整组预览及 720×1280 / 30 fps MP4，支持时间点批注、删镜头后的时间轴收紧。
- 修改意见自动保存在当前项目和成片版本对应的浏览器存储中；生成的工程记录本次请求。历史成片可恢复，原始媒体不覆盖。
- 检查源出点、字幕与音轨范围、项目约束、完整解码及导出时长。
- 识别标记完整的 BT2020 HLG/PQ 输入，转 SDR，并在最终 H.264 码流与容器标记 BT709 primaries / sRGB transfer。

默认不降噪、不加速、不自动统一口播响度。需要这些处理时，在口播节点明确执行。主配乐默认不循环；不足时补充音源，或在工程中显式设置 `loopMusic: true`。

## macOS 复制安装

发布后可在「终端」复制执行：

```sh
curl -fsSL https://raw.githubusercontent.com/ashliachen-sketch/cutdesk/main/install.sh | bash
```

脚本安装到 `~/Applications/CutDesk`，建立独立 Python 环境和桌面启动入口。不覆盖已有安装或作品。缺少 Git / Python 3.11+ / FFmpeg 时，会使用已安装的 Homebrew 补齐；没有 Homebrew 时会给出需要先执行的命令。

**运行条件：** macOS；首次安装需要联网。AI 归类、ref 建议和语义剪辑另需用户自己的 Codex CLI 与授权登录；本命令不包含 AI 账号或音乐模型。音乐完整工作流仍在建设中。

## 快速启动

需要 Python 3.11+（本机同时验证过 3.14）、FFmpeg 和 ffprobe。AI 操作另需已登录的 Codex CLI；基础手工编排和渲染不需要 AI 账号。

```sh
python3 -m venv .venv
. .venv/bin/activate
python -m pip install -r requirements.txt
python scripts/doctor.py
python server.py
```

打开 http://127.0.0.1:18743/ 。服务只绑定回环地址，不应直接暴露到公网。

默认私有数据存放在 `~/Library/Application Support/剪辑工作台`，与仓库分离。运行隔离示例或测试时：

```sh
CUTDESK_PORT=19843 CUTDESK_DATA_DIR="$PWD/private/demo" python server.py
```

环境配置见 [.env.example](.env.example)，需在 shell 设置；不会自动读取 `.env`。字幕默认使用本机字体；Linux 可安装 Noto CJK，或设置 `CUTDESK_FONT`。

## 合成示例

```sh
python scripts/demo.py --data private/demo --render
CUTDESK_DATA_DIR="$PWD/private/demo" CUTDESK_PORT=19843 python server.py
```

它会生成三张可公开使用的合成图片和一个三秒工程。后台渲染完成后，网页可预览、标注、下载与恢复版本。示例不使用私人素材或 AI 账号。再次运行示例生成器会覆盖同目录的示例画布，请使用独立目录。

## 验证

```sh
python -m unittest discover -s tests -v
node --check canvas.js
node --check studio_ui.js
node tests/test_voice_ui.js
node tests/test_feedback_ui.js
```

测试含真实 HTTP 服务、合成素材上传、FFmpeg 渲染、时间点删镜头、重渲染、历史恢复、默认口播音量及 HDR 导出标记。测试不使用私人素材或外部 AI 账号。GitHub Actions 配置已加入，远端结果需首次 push 后确认。

## 可选功能与当前边界

- Faster Whisper 转写、Demucs 分轨、音乐节拍分析分别需要独立环境；配置详见 [历史功能说明](docs/legacy-notes.md)。不自动安装或下载大型模型。
- ACE-Step 生成需要另启官方服务。Suno 节点仅写提示词，未集成官方音乐生成调用。
- OpenFilm / givemotion 尚未成为画布的统一渲染后端。
- SSH 渲染入口仅在经典页；已修正依赖上传，但本次没有远端主机可做实机验证。
- 没有完整的多轨可视化时间线、逐步撤销、素材离线重链接、跨项目管理及后台任务取消/断点续跑。
- AI 看的是采样帧；自动审查不会证明画面好看、所有气口自然或每个剪辑点都踩重拍。
- HDR 默认映射是固定、可重复的转换，不是逐镜头人工匹配，也不保证所有播放器显示完全一致。

## 数据与授权

AI 操作会把所选素材的抽样帧、文件名、用户意见及相关上下文交给用户登录的 Codex 服务。参考链接读取结果、音乐生成及模型下载均依赖相应服务或模型许可。私有素材、录音、配乐、模型和账号凭证不随源码发布。

项目代码使用 [MIT](LICENSE)。依赖及未来可借鉴组件见 [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md)。本轮没有直接复制其他编辑器代码。

[审查与路线图](docs/AUDIT.md) · [贡献说明](CONTRIBUTING.md)

## 新建作品与演示保留

顶部「新建作品」创建独立数据目录和本机服务，初始没有素材、镜头或旧成片。通过「我的作品」切换；不会用清空现有项目来模拟新建。默认作品根目录是 `~/Library/Application Support/剪辑画布作品`，可用 `CUTDESK_WORKSPACES` 配置。每个已打开作品有独立进程，当前版本适用于单用户 macOS。

`python scripts/start_home.py` 启动固定作品首页。已有使用者可通过作品选择中的「土地庙原桌面演示」打开原应用；该兼容入口不复制、不搬动原项目数据。素材卡片的「修改分组」允许用户覆盖自动分类，后续 AI 归类不会覆盖已指定的手动分组。
