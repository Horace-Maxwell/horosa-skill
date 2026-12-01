#!/bin/sh
# 重渲 README 用的位图（macOS + Google Chrome）。用法：sh docs/assets/src/render.sh
# - social-preview.png：GitHub 社交预览图（1280×640），源文件 social.html；上传在 Settings → General → Social preview。
# - shot-chart.png / shot-ziwei.png：真实排盘截图，取自 `horosa_report_render {style: "chart", format: "pdf"}` 用项目自带的
#   样例载荷（testing_payloads.build_sample_payloads，虚构的「匿名」命主）生成的报告第 3 页盘图。
#   传入两份 PDF 才重截：sh render.sh <星盘报告.pdf> <紫微报告.pdf>
# README 里的 SVG 图不在这里：它们由 horosa-skill/scripts/gen_readme_diagrams.py 生成。
set -e
[ $# -eq 2 ] && set -- "$(cd "$(dirname "$1")" && pwd)/$(basename "$1")" "$(cd "$(dirname "$2")" && pwd)/$(basename "$2")"
cd "$(dirname "$0")"
CHROME="${CHROME:-/Applications/Google Chrome.app/Contents/MacOS/Google Chrome}"
"$CHROME" --headless=new --disable-gpu --hide-scrollbars --force-device-scale-factor=1 --window-size=1280,640 \
  --allow-file-access-from-files --virtual-time-budget=2000 --screenshot=../social-preview.png "file://$PWD/social.html" >/dev/null 2>&1
echo "rendered social-preview.png"
if [ $# -eq 2 ]; then
  tmp=$(mktemp -d)
  pdftoppm -r 200 -f 3 -l 3 -png "$1" "$tmp/chart"
  pdftoppm -r 200 -f 3 -l 3 -png "$2" "$tmp/ziwei"
  uv run --quiet --with pillow python - "$tmp" <<'PY'
import glob, sys
from PIL import Image
tmp = sys.argv[1]
for name, box in (("chart", (360, 410, 1300, 1400)), ("ziwei", (200, 420, 1460, 1700))):
    src = glob.glob(f"{tmp}/{name}-*.png")[0]
    im = Image.open(src).convert("RGB").crop(box)
    im.quantize(colors=128, method=Image.Quantize.MEDIANCUT).save(f"../shot-{name}.png", optimize=True)
    print(f"rendered shot-{name}.png")
PY
  rm -rf "$tmp"
fi
