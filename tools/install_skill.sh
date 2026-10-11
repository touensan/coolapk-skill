#!/usr/bin/env bash
# Keep installation inside a complete function so a truncated download cannot run it.
coolapk_install_main() (
  set -euo pipefail
  umask 077
  task_version='1.0.0'
  task_base='https://codeb.baiyun.si/tools/coolapk-skill'
  task_target="${CODEX_HOME:-$HOME/.codex}/skills/coolapk"
  task_skip_setup=0
  while [ "$#" -gt 0 ]; do
    case "$1" in
      --dir)
        [ "$#" -ge 2 ] && [ -n "$2" ] || { printf '%s\n' '--dir 需要目录参数。' >&2; exit 2; }
        task_target="$2"; shift 2 ;;
      --skip-setup) task_skip_setup=1; shift ;;
      --help|-h)
        printf '%s\n' '用法：bash install.sh [--dir 目标目录] [--skip-setup]' \
          '从 Codeb 下载固定版 Skill，校验 SHA-256，不覆盖已有目录。' \
          '默认准备 Python 环境；--skip-setup 仅安装文件。pip 源保持当前设置。'
        exit 0 ;;
      *) printf '未知参数：%s\n' "$1" >&2; exit 2 ;;
    esac
  done
  command -v curl >/dev/null || { printf '%s\n' '请先安装 curl。' >&2; exit 2; }
  command -v python3 >/dev/null || { printf '%s\n' '请先安装 Python 3.8–3.12。' >&2; exit 2; }
  python3 -c 'import sys; sys.exit(0 if (3,8) <= sys.version_info[:2] <= (3,12) else "需要 Python 3.8–3.12。")'
  task_target="$(python3 -c 'import os,sys; print(os.path.abspath(os.path.expanduser(sys.argv[1])))' "$task_target")"
  if [ -e "$task_target" ] || [ -L "$task_target" ]; then
    printf '目标目录已存在，未覆盖：%s\n' "$task_target" >&2
    exit 2
  fi
  task_temp_dir="$(mktemp -d "${TMPDIR:-/tmp}/coolapk-install.XXXXXXXX")"
  trap 'rm -rf -- "$task_temp_dir"' EXIT
  task_filename="coolapk-skill-v${task_version}.zip"
  task_url="${task_base}/releases/v${task_version}/${task_filename}"
  printf '正在从 Codeb 下载 CoolAPK Skill v%s…\n' "$task_version"
  curl --proto '=https' --proto-redir '=https' --tlsv1.2 --fail --show-error --silent --location \
    --connect-timeout 15 --max-time 180 --retry 2 "$task_url" -o "$task_temp_dir/package.zip"
  curl --proto '=https' --proto-redir '=https' --tlsv1.2 --fail --show-error --silent --location \
    --connect-timeout 15 --max-time 60 --retry 2 "${task_url}.sha256" -o "$task_temp_dir/package.sha256"
  python3 - "$task_temp_dir" "$task_target" "$task_filename" "$task_version" <<'PY'
import hashlib, json, os, re, shutil, stat, sys, zipfile
from pathlib import Path, PurePosixPath
temp, target = Path(sys.argv[1]), Path(sys.argv[2])
expected_name, version = sys.argv[3:5]
checksum = (temp / 'package.sha256').read_text(encoding='ascii').strip()
match = re.fullmatch(r'([a-fA-F0-9]{64})  ' + re.escape(expected_name), checksum)
if not match or hashlib.sha256((temp / 'package.zip').read_bytes()).hexdigest() != match[1].lower():
    raise SystemExit('SHA-256 校验失败，未安装。')
with zipfile.ZipFile(temp / 'package.zip') as archive:
    items = archive.infolist()
    if not items or len(items) > 1000 or sum(item.file_size for item in items) > 32 * 1024 * 1024:
        raise SystemExit('安装包大小或文件数异常，未安装。')
    seen = set()
    for item in items:
        name = item.filename
        parts = PurePosixPath(name).parts
        mode = item.external_attr >> 16
        if (not parts or parts[0] != 'coolapk' or len(parts) < 2 or '..' in parts
                or '\\' in name or ':' in name or name.startswith('/') or name in seen
                or name.rstrip('/') != '/'.join(parts) or item.flag_bits & 1
                or stat.S_IFMT(mode) not in (0, stat.S_IFREG, stat.S_IFDIR)):
            raise SystemExit('安装包路径或文件类型不安全，未安装。')
        seen.add(name)
    if not {'coolapk/SKILL.md', 'coolapk/scripts/setup.sh', 'coolapk/scripts/coolapk', 'coolapk/RELEASE.json'}.issubset(seen):
        raise SystemExit('安装包缺少 Skill 文件，未安装。')
    release = json.loads(archive.read('coolapk/RELEASE.json'))
    if release.get('version') != version or release.get('repository') != 'https://github.com/touensan/coolapk-skill':
        raise SystemExit('安装包版本或来源标记不匹配，未安装。')
    unpacked = temp / 'unpacked'
    for item in items:
        dest = unpacked / item.filename
        if item.is_dir():
            dest.mkdir(parents=True, exist_ok=True)
        else:
            dest.parent.mkdir(parents=True, exist_ok=True)
            with dest.open('xb') as stream:
                stream.write(archive.read(item))
            dest.chmod(0o755 if (item.external_attr >> 16) & 0o111 else 0o644)
    target.parent.mkdir(parents=True, exist_ok=True)
    # copytree uses exclusive mkdir: even an existing empty dir or symlink is refused.
    try:
        shutil.copytree(unpacked / 'coolapk', target)
    except FileExistsError:
        raise SystemExit('目标目录已存在，未覆盖。')
print('校验通过，已安装到：' + str(target))
PY
  if [ "$task_skip_setup" -eq 0 ]; then
    if ! bash "$task_target/scripts/setup.sh"; then
      printf 'Skill 文件已安装，但依赖安装失败。请检查 pip 网络/配置后重新执行：\nbash "%s/scripts/setup.sh"\n' "$task_target" >&2
      exit 1
    fi
    "$task_target/scripts/coolapk" operations >/dev/null
    printf '%s\n' '安装完成，CLI 检查通过。请导入自己的酷安 Cookie 后使用。'
  else
    printf 'Skill 文件安装完成。使用前请执行：\nbash "%s/scripts/setup.sh"\n' "$task_target"
  fi
)
coolapk_install_main "$@"
