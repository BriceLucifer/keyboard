#!/bin/bash
# Corne v4 外壳：提取官方几何 → 生成 STL → 渲染预览
set -e
cd "$(dirname "$0")"
.venv/bin/python tools/corne_geometry.py
.venv/bin/python case/corne_case.py
(cd case && ../.venv/bin/python render.py)
