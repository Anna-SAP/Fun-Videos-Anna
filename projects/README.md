# 作品索引

目录命名：`YYYY-MM-DD-NN-slug`。按日期排序，`NN` 是当天的序号，`slug` 用小写英文。文档里互相引用时用短名：**贝叶斯**、**NEON**、**AI 意识**、**NEON ×3**、**NEON 双马尾**、**剑来 · 陈平安**、**The Moment**、**Hold Me Slowly**、**WinWin 混剪**、**Bring Jensen Back**、**Bring Jensen Back · LED 墙**、**Bring Jensen Back 2.0**、**门没开，灯没关 · melody1**、**Countdown 43**、**Jensen's Back**、**兜一圈**、**别回答 · Coldwave**、**天坑鹰猎**、**差一横**、**城市慢跑**、**上岸短评**、**Love Options**。

每个作品目录的结构都一样：

```
README.md      作品卡：概况、成片、步骤、复盘
prompt.md      提示词（原样）+ 后续交互 + 拆解 + 复用版
media/         成片（Git LFS）
materials/     自有素材：AI 生成的骨架视频等（Git LFS）+ 旁白文稿
variants/      同一题材的其他版本（可选）
thumbs/        海报帧 + 逐帧预览（普通 Git）
scripts/       这个作品用到的脚本（可选）
```

## 全部视频

| 作品 | 角色 | 文件 | 时长 | 规格 | 大小 | 工具 |
|---|---|---|---|---|---|---|
| [贝叶斯](2026-10-19-01-bayes-theory-x-interview/) | **成片** | `media/bayes_theory-x-interview.mp4` | 2:08.2 | 1080×1920 | 46.9 MB | Claude |
| | 对照版 | `variants/alt-64s/bayes_theory-x-interview_alt-64s.mp4` | 1:04.6 | 1080×1920 | 5.6 MB | 未记录 |
| | 骨架素材 | `materials/very-bayesian_theory.mp4` | 1:06.7 | 720×1280 | 8.6 MB | Gemini Notebook |
| [NEON](2026-10-21-01-neon-cartoon-vs-mv-split/) | **成片** | `media/neon_split_fit.mp4` | 0:23.1 | 1080×1920 | 12.0 MB | Claude |
| | **成片** | `media/neon_split_crop.mp4` | 0:23.1 | 1080×1920 | 14.7 MB | Claude |
| [AI 意识](2026-10-21-02-ai-consciousness-evidence-cut/) | **成片** | `media/ai-consciousness_evidence-cut.mp4` | 5:40.8 | 1080×1920 | 58.9 MB | Claude |
| | 骨架素材 | `materials/ai-consciousness_main.mp4` | 2:22.6 | 1080×1920 | 109 MB | Clipchamp 拼接 |
| | 骨架素材 | `materials/plan3_consciousness-and-vr.mp4` | 1:10.8 | 720×1280 | 8.7 MB | Gemini Notebook |
| | 骨架素材 | `materials/plan4_consciousness-and-vr.mp4` | 1:17.7 | 720×1280 | 9.4 MB | Gemini Notebook |
| [NEON ×3](2026-10-22-01-neon-three-universes/) | **成片** | `media/neon_three-universes.mp4` | 0:24.6 | 1080×1920 | 23.0 MB | Claude |
| [NEON 双马尾](2026-10-24-01-neon-twin-tails/) | **成片** | `media/neon_twin-tails.mp4` | 0:23.0 | 1920×1080 | 16.0 MB | Kling 4.0 Video Edit + Claude |
| | 生成素材 | `materials/kling/shot1_kling4_720p_run1.mp4` | 0:03.0 | 1280×720 | 1.7 MB | Kling 4.0 Video Edit |
| | 生成素材 | `materials/kling/clip1_kling4_720p_run1.mp4` | 0:05.0 | 1280×720 | 2.9 MB | Kling 4.0 Video Edit |
| | 生成素材（未用） | `materials/kling/clip2_kling4_720p_run1.mp4` | 0:09.0 | 1280×720 | 5.5 MB | Kling 4.0 Video Edit |
| | 生成素材 | `materials/kling/clip2_kling4_720p_run2.mp4` | 0:09.0 | 1280×720 | 5.9 MB | Kling 4.0 Video Edit |
| | 生成素材 | `materials/kling/clip3_kling4_720p_run1.mp4` | 0:06.0 | 1280×720 | 5.2 MB | Kling 4.0 Video Edit |
| [剑来 · 陈平安](2026-10-29-01-jianlai-wulei-highlight/) | **成片** | `media/jianlai_wulei-highlight.mp4` | 0:31.6 | 1080×1920 | 54.5 MB | Claude |
| | 加长版 | `variants/60s/jianlai_wulei-highlight_60s.mp4` | 1:00.0 | 1080×1920 | 73.3 MB | Claude |
| [The Moment](2026-11-10-01-the-moment-you-saw-me/) | **成片**（分享版） | `variants/share/the-moment-you-saw-me_share.mp4` | 3:03.0 | 1080×1920 | 39.6 MB | gpt-image-2 + Claude |
| | 歌词版（分享版） | `variants/lyrics/the-moment-you-saw-me_lyrics_share.mp4` | 3:03.0 | 1080×1920 | 39.6 MB | gpt-image-2 + Claude |
| | 光影版（分享版） | `variants/light/the-moment-you-saw-me_light_share.mp4` | 3:03.0 | 1080×1920 | 39.1 MB | gpt-image-2 + Claude |
| [Hold Me Slowly](2026-11-12-01-hold-me-slowly/) | **成片** | `media/hold-me-slowly.mp4` | 1:05.9 | 1080×1920 | 59.3 MB | Claude（程序生成画面） |
| [WinWin 混剪](2026-11-13-01-winwin-mix-transitions/) | **成片** | `media/winwin-mix_smooth.mp4` | 1:09.3 | 1920×1080 | 42.9 MB | Claude |
| [Bring Jensen Back](2026-11-14-01-bring-jensen-back/) | **成片**（第二版） | `media/bring-jensen-back.mp4` | 4:35.2 | 1080×1920 | 178.7 MB | Claude（程序渲染画面，女主为用户提供的抠像） |
| | 分享版（第二版） | `variants/share/bring-jensen-back_share.mp4` | 4:35.2 | 1080×1920 | 68.3 MB | Claude |
| | 第一版 | `variants/v1/bring-jensen-back_v1.mp4` | 4:35.2 | 1080×1920 | 178.8 MB | Claude |
| [Bring Jensen Back · LED 墙](2026-11-14-02-bring-jensen-back-led-wall/) | **成片** | `media/bring-jensen-back-led-wall.mp4` | 5:14.8 | 1080×1920 | 243.4 MB | Claude |
| [Bring Jensen Back 2.0](2026-11-17-01-bring-jensen-back-week-two/) | **成片** | `media/bring-jensen-back-week-two.mp4` | 5:03.2 | 1080×1920 | 215.6 MB | Claude |
| | 分享版 | `variants/share/bring-jensen-back-week-two_share.mp4` | 5:03.2 | 1080×1920 | 82.9 MB | Claude |
| [门没开，灯没关 · melody1](2026-11-17-02-bring-jensen-back-door-light/) | **成片** | `media/bring-jensen-back-door-light.mp4` | 5:01.2 | 1080×1920 | 214.4 MB | Claude |
| | 分享版 | `variants/share/bring-jensen-back-door-light_share.mp4` | 5:01.2 | 1080×1920 | 90.1 MB | Claude |
| [Countdown 43](2026-11-18-01-countdown-43/) | **成片** | `media/countdown-43.mp4` | 5:30.0 | 1080×1920 | 219.6 MB | Claude |
| | 分享版 | `variants/share/countdown-43_share.mp4` | 5:30.0 | 1080×1920 | 87.8 MB | Claude |
| [Jensen's Back](2026-11-23-01-jensens-back/) | **成片** | `media/jensens-back.mp4` | 4:26.4 | 1080×1920 | 177.4 MB | Claude |
| | 分享版 | `variants/share/jensens-back_share.mp4` | 4:26.4 | 1080×1920 | 71.1 MB | Claude |
| [兜一圈](2026-11-25-01-wanda-dou-yi-quan/) | **成片** | `media/dou-yi-quan.mp4` | 2:47.2 | 1080×1920 | 129.3 MB | Claude |
| | 分享版 | `variants/share/dou-yi-quan_share.mp4` | 2:47.2 | 1080×1920 | 49.6 MB | Claude |
| [别回答 · Coldwave](2026-11-25-02-bie-huida-coldwave/) | **成片** | `media/bie-huida-coldwave.mp4` | 4:24.4 | 1080×1920 | 236.1 MB | Claude |
| | 分享版 | `variants/share/bie-huida-coldwave_share.mp4` | 4:24.4 | 1080×1920 | 57.3 MB | Claude |
| [天坑鹰猎](2026-11-29-01-tiankeng-baiying-cat-raised-eagle/) | **成片** | `media/tiankeng_cat-raised-eagle.mp4` | 1:16.5 | 1080×1920 | 32.1 MB | Claude |
| [差一横](2026-11-30-01-cha-yi-heng/) | **成片** | `media/cha-yi-heng.mp4` | 4:05.3 | 1080×1920 | 220.5 MB | Claude |
| | 分享版 | `variants/share/cha-yi-heng_share.mp4` | 4:05.3 | 1080×1920 | 55.0 MB | Claude |
| [城市慢跑](2026-11-30-02-city-jog-infinite/) | **成品**（浏览器程序，不是视频） | `city-jog.html` | 无限 | 铺满窗口，实时渲染 | 0.24 MB | Claude（WebGL2 + WebAudio） |
| [上岸短评](2026-12-13-01-shang-an/) | **成片** | `media/shang-an.mp4` | 5:00.0 | 1280×720 | 55.9 MB | Codex |
| [Love Options](2026-12-27-01-love-options-two-stages/) | **成片**（分享版） | `variants/share/love-options_share.mp4` | 2:15.2 | 1920×1080 | 60.9 MB | Claude |

The Moment 的三条原画质版（7.0 Mbps，各约 163 MB）留在本机，没有入库；入库的是从分镜文件单独编码的 1.6 Mbps 分享版。

## 素材和成片的关系

```
贝叶斯   Gemini Notebook《非常贝叶斯》──────────────┐
         访谈录屏 clip_贝叶斯（第三方，不入库）──────┴─→ 理论解析 × 访谈实录（2:08）
                                                     （另有 64 秒对照版）

NEON     卡通版片段 + 官方 MV（第三方，不入库）────────→ 两版 9:16 分屏

NEON ×3  卡通版片段 + 官方 MV + 舞台版片段（第三方，不入库）→ 三版卡拍混剪（24.6 秒）

NEON 双马尾  卡通版片段（第三方，不入库）─ 有头发的镜头 ─ Kling 4.0 Video Edit ─→ 5 段生成素材 ─┐
             卡通版片段的手部、图形镜头 ───────────────────────────────────────────────────┤
             官方 MV 的音轨（第三方，不入库）─────────────────────────────────────────────┴─→ 双马尾版（23.0 秒）

剑来 · 陈平安  《剑来》最新预告（第三方，不入库）─ 只留吴磊的单人镜头、他本人的独白、高潮段配乐 ─→ 竖屏卡点混剪（31.6 秒）
                再加他的第二段独白、更长的高潮配乐 ──────────────────────────→ 60 秒加长版

The Moment  歌曲原曲（第三方，不入库）─ 量 BPM、段落、原样重复和静默 ─┐
            34 张 gpt-image-2 关键帧 + 本机算的景深图（在 work/，不入库）─┴─→ MV（3:03）
            再加歌词文件（第三方，不入库）─ 逐词对齐 ─ 起雾玻璃上的手写字 ──→ 歌词版（3:03）

WinWin 混剪  专人剪辑的混剪（三支 MV 首尾相接，第三方，不入库）─ 找出 3 个接口，重做画面和声音的衔接 ─→ 重剪版（1:09.3）
Bring Jensen Back · LED 墙  同一首歌的 girl-intro 版（用户的歌，不入库）─ 歌词取自 MP3 内嵌字段 + 多模型还原改写过的段落，逐字对时间 ─→ 歌词 MV（5:14.8，画面全部程序计算）
门没开，灯没关 · melody1  Bring Jensen Back 2.0 的 melody1 版（用户的歌，不入库）+ 提示词里的歌词 ─ 两个强制对齐器互相校验 + 频谱图手工修正 ─→ 歌词 MV（5:01.2，画面全部程序计算）
Countdown 43  用户的歌和歌词文件（不入库）─ 两个强制对齐器 + 转写词时间 + 起音手工修正 ─→ 歌词 MV（5:30.0，画面全部程序计算：一面机场翻牌屏）
Jensen's Back  用户的歌和歌词文件（不入库）─ CTC 强制对齐四种估计取中位数（主歌）+ 口号段手工定时（量到两处原样重复，只定一份）─→ 动态排版歌词 MV（4:26.4，画面全部程序计算：每个段落一种材质）

AI 意识  Gemini Notebook 方案三 ─┐
         Gemini Notebook 方案四 ─┴─ Clipchamp ─→《AI有意识吗》─┐
         JRE #2541 访谈整集（第三方，不入库）────────────────┴─→ 访谈实证版（5:41）

上岸短评  BBC News 中文《上岸》（第三方，原片不入库）+ 合成旁白、配乐 → 两毛钱与两张面具（5:00）

Love Options  两段翻唱舞台（第三方，原片不入库）─ 分轨、补帧、共用一条节拍线 ─→ 她列条件，他应答（2:15，原画质版留在本机）
```

## 按标签查找

- **证据插入式剪辑**：贝叶斯、AI 意识
- **纪录片短评** · 上岸短评（全片音轨转写、逐秒抽帧与片内字幕交叉核对，画面标注原片时间）
- **同一首歌的两个版本**：Love Options（女声版和男声版一问一答，一条光线负责所有换人，声音分四轨交接）
- **Gemini Notebook 骨架**：贝叶斯、AI 意识
- **对齐 / 同步**：NEON、NEON ×3（三路闭环 + 拍点网格）、AI 意识（素材拼接分析、分段校准）、NEON 双马尾（AI 编辑后的画面逐帧对齐原片）、The Moment（成片音轨对原曲互相关，查出 59.5 ms 的错位）
- **AI 视频生成 / 编辑**：NEON 双马尾（Kling 4.0 Video Edit 改发型，参考图，补回字样和签名）
- **AI 关键帧 + 景深视差**：The Moment（34 张 gpt-image-2 关键帧，一张参考像管人物一致，Depth Anything V2 分层运镜，雨和光由程序画）
- **从歌曲出发的 MV**：The Moment（先量 BPM、段落、原样重复和静默，再让结构决定叙事）、Hold Me Slowly（歌词 MV，画面全部程序生成）、Bring Jensen Back（嘻哈 MV：实测鼓型决定三个最大的切；第二版把女主从"摆进去的 MC"改成渗进画面的见证者）、门没开，灯没关 · melody1（歌名就是规则：字是门上透出来的光；歌词单上的编曲备注和实测不符时以实测为准）、Countdown 43（规则从歌词里取：机场 + 倒计时 + 一年 = 一面翻牌屏；字写进墙里留着，「一键清零」清空、「重写」写回）、Jensen's Back（规则来自歌的转折：实心 = 回来了的，空心 = 没回来的；量到尾段 Hook 原样重复、Drop 每小节重复）
- **拍点 / 卡点剪辑**：NEON ×3（130 BPM 网格，按小节编排）、剑来 · 陈平安（101.9 BPM 重拍网格，一拍一刀，最后四分之一拍快闪）、The Moment（72 BPM，24 fps 下每小节正好 80 帧，硬切都在小节线上）、WinWin 混剪（三首歌各自的速度和调性，转场卡在落拍和重拍上）、Bring Jensen Back（96 BPM，24 fps 下一拍 15 帧；点头和冲击缩放读分离伴奏里实测的底鼓、军鼓）、门没开，灯没关 · melody1（84.99 BPM；三连音 hi-hat 把自相关带到 70.8，用梳状拟合纠正；一句一小节，门缝的光跟底鼓）、Countdown 43（90 BPM，一句一小节；底鼓推镜，副歌第一拍计数器整组翻转）
- **竖屏构图**：NEON（分屏）、NEON ×3（三分屏 ↔ 全屏动态版式、主体跟随裁切）、贝叶斯 / AI 意识（相框嵌入）、剑来 · 陈平安（按脸取景，窗口避开硬字幕，甩镜）
- **特效与动态字幕**：NEON ×3（霓虹扫线、扫描线变身）、剑来 · 陈平安（闪白、冲击缩放、RGB 错位、径向模糊、火星粒子、逐字落下的字幕）、The Moment（挂在变速时钟上的雨粒子；歌词版的起雾玻璃和手写歌词）、Hold Me Slowly（2D 流体里的发光墨字、水面雨纹、光束、副歌的光环）、Bring Jensen Back（盖章式逐字歌词、两端对齐的海报字、划掉 / 涂黑 / 重力掉落 / 倒带消失、LED 点阵墙、波普网格）、门没开，灯没关 · melody1（字是门板上的切口：几何 / 发光 / 染色三张图合成，辉光、放射光柱、灰尘、砸门的波纹；地面透视的光字；Drop 极性翻转）、Countdown 43（翻牌：上下两半的折叠动画、先翻过几个别的字再落定、快门内运动模糊；45 × 51 格、每块翻牌各有寿命的整面墙，清空和重写的波）、Jensen's Back（海报式撑满排版 + 逐字入场；每个段落一种程序材质：唱片、剪贴报纸、行情屏、负片、放射光、暖光；推镜 / 震动 / 色散 / 撕裂读伴奏里量到的鼓）
- **人物混剪 / 选镜头**：剑来 · 陈平安（逐镜头认人，只用一个角色的镜头和台词）
- **剧集片段 → 推广短视频**：天坑鹰猎（钩子前置 + 倒带、结尾留悬念；人声分离后换配乐；硬字幕修补后重排；花字和合成音效）
- **转场 / 衔接设计**：WinWin 混剪（会呼吸的遮幅、甩镜推入、回声残影 + 低音交接、按亮度溶解，声音和画面一起转）、AI 意识（0.4 秒溶解）、NEON ×3（霓虹扫线、扫描线变身）
- **语音识别 / 字幕**：AI 意识（ASR）、贝叶斯（硬字幕像素差分）、剑来 · 陈平安（硬字幕读台词时间，声谱图确认人声起止）、The Moment（whisper-1 词级时间取中位数，句首对着频谱图手工改）、Hold Me Slowly（人声分离 + 5 个本机 Whisper 模型交叉听写、候选打分、强制对齐，校对一份识别出来的 SRT）、Bring Jensen Back（Demucs 分离人声，中英混唱按字 / 按词强制对齐，每个单位 12 个估计取中位数）、门没开，灯没关 · melody1（Whisper 强制对齐 + MMS 的 CTC 对齐互相校验，一致处作锚点，频谱图手工修正 32 句）、Countdown 43（同样两个对齐器；句首以 Whisper 为准并用自由转写的词时间核对，口号段和机器人报数逐字手工给定）、Jensen's Back（CTC 逐句 + 整段 + 转写词时间取中位数；口号段手工定时）
- **事实核对 / 纠错**：AI 意识（原话与骨架不符）、贝叶斯（先验 ≠ 偏见）
- **同题多版本对比**：Bring Jensen Back（第一版 MC vs 第二版见证者，同一时刻对照）、贝叶斯（2:08 vs 1:04）、NEON（fit vs crop）、NEON ×3（同一段音乐的三个版本）、NEON 双马尾（原版 vs 双马尾，逐镜头对照）、剑来 · 陈平安（31.6 秒 vs 60 秒加长版）、The Moment（原版 vs 歌词版，镜头和剪辑点相同）
