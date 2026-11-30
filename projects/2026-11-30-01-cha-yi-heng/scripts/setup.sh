#!/bin/bash
# What this project needs besides the song and the lyric file (put them at work/src/song.mp3, work/src/lyrics.txt).
# Run from the project folder.
set -e
pip install numpy scipy opencv-python-headless skia-python pillow fonttools brotli pypinyin onnxruntime
pip install torch torchaudio --index-url https://download.pytorch.org/whl/cpu      # only for the CTC alignment
mkdir -p work/hz work/fonts work/models work/audio work/qc work/preview work/segments work/keyframes
# stroke-order data (Arphic PL KaitiM outlines + medians, via the hanzi-writer-data package)
(cd work/hz && npm pack hanzi-writer-data >/dev/null && tar xzf hanzi-writer-data-*.tgz && rm -rf data && mv package data)
# fonts for the printed props (ID card); the dot-matrix text needs GNU Unifont (apt: fonts-unifont)
cat work/src/lyrics.txt > work/fontchars.txt; echo '工作证姓名职务编号调查员0123456789' >> work/fontchars.txt
python3 scripts/fetch_fonts.py work/fontchars.txt work/fonts
# vocal separation model (UVR Kim_Vocal_2), used only to read onsets
curl -sL -o work/models/Kim_Vocal_2.onnx https://github.com/TRvlvr/model_repo/releases/download/all_public_uvr_models/Kim_Vocal_2.onnx
