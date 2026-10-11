#!/usr/bin/env bash
set -euo pipefail
umask 077
task_state_dir="${COOLAPK_STATE_DIR:-$HOME/.local/share/coolapk}"
mkdir -p "$task_state_dir"
chmod 700 "$task_state_dir"
python3 -m venv --without-pip "$task_state_dir/venv"
python3 -m pip --python "$task_state_dir/venv/bin/python" install --only-binary=:all: 'bcrypt==4.2.1' 'requests[socks]==2.32.4' 'Pillow==10.4.0'
printf '%s\n' '运行环境已就绪；凭据仍需通过 auth-import 导入。'
