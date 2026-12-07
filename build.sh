#!/bin/bash
# 一键重新生成：按键坐标 → 轮廓/预览/STL
set -e
cd "$(dirname "$0")"
npx ergogen ergogen/config.yaml -o ergogen/output --clean --debug --svg
.venv/bin/python case/build.py
