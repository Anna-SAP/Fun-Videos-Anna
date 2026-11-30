# 2026-11-30 · 差一横：她写一遍，屏幕就删不掉一遍

> **状态：检查点（整片渲染之前）。** 歌已复核、分镜已定、关键帧已出、渲染器已能出任意一帧；等作者看过[单帧拼图](thumbs/cha-yi-heng_preview.jpg)再渲染整片。

《差一横》（Dark synthwave ballad，4:05，92 BPM）的 9:16 MV。设计由作者写定（见 prompt.md，成片时补），画面全部从这一条音频的实测里取切点。

- 歌曲分析、四处待确认的结论、句首复核、镜头表：[storyboard.md](storyboard.md)
- 单帧拼图（12 个指定时间点 + 12 帧补充）：[thumbs/cha-yi-heng_preview.jpg](thumbs/cha-yi-heng_preview.jpg)
- 代码：`scripts/film.py`（镜头表和每一段的画面）、`world.py`（终端、网格、门里的山河、钟、算盘、工作证）、`page.py`（册页和写字的手）、`hz.py`（按笔顺写字）、`dot.py`（点阵字）、`look.py`（磨砂、辉光、扫描线、颗粒）、`grid.py`（拍点网格）
- 素材：`materials/keyframes/`（20 张关键帧和抠像，WebP；提示词在 `scripts/keyframes.py`）。原曲 mp3 和歌词 txt 不入库。
