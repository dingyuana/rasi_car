#!/bin/bash
# 激活虚拟环境的脚本

echo "正在激活虚拟环境..."
source .venv/bin/activate
echo "虚拟环境已激活!"
echo "Python版本: $(python --version)"
echo "Pip版本: $(pip --version)"

# 启动一个新的shell以保持环境激活状态
exec "$SHELL"