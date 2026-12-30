# CoolAPK Skill · 酷安

面向 Codex 的酷安技能，附带可独立使用的 Python CLI。支持搜索与阅读、分页导出、普通动态和长图文发布，以及评论、收藏、关注、通知、私信、应用和数码相关操作。

基于 [daimiaopeng/coolapk-desktop](https://github.com/daimiaopeng/coolapk-desktop/) 的 API 实现，采用 [MIT License](LICENSE)。这是非官方客户端工具。

## 功能

- **179 个具名 API 操作**：112 个读取、67 个写入，使用 `operations` 查看完整列表。
- 阅读动态/长图文，输出 Markdown 或 JSON；搜索动态、用户、话题、应用和数码。
- 分页采集、游标、去重和 JSONL 断点续采。
- 普通配图动态、长图文、回答、转发和本人内容编辑。
- 图片 OSS 上传、头像更新、评论和图片私信。
- 写操作默认预览，发布文件锁与提交记录防止同一草稿重复提交。
- 独立凭据文件、敏感字段脱敏、可选 HTTP/SOCKS 代理。

接口契约已实现不代表全部接口均已实测可用。当前文章详情可能要求酷安官方滑块验证；本版本真实读取测试遇到了该限制。写入与上传通过离线测试，尚未进行真实发帖验证。详细范围见 [验证说明](references/verification.md)。

## 安装

需要 Linux 或 macOS、Bash、Python 3.8–3.12 和 pip 22.3+。当前验证环境为 Linux / Python 3.8；Windows 可在 WSL 中使用。脚本使用独立 venv，不修改系统 Python 包。

```bash
git clone https://github.com/touensan/coolapk-skill.git "${CODEX_HOME:-$HOME/.codex}/skills/coolapk"
cd "${CODEX_HOME:-$HOME/.codex}/skills/coolapk"
bash scripts/setup.sh
scripts/coolapk operations
```

如果在中国大陆访问 GitHub 时下载缓慢或连接不稳定，可改用[夸克网盘备用下载](https://pan.quark.cn/s/a332e6160770)。解压到对应目录后，跳过 `git clone` 这一步。

如果目标目录已有技能，请先检查并保留自己的修改，不要覆盖现有文件。

### 中国大陆下载加速（可选）

上面的 GitHub 安装方式保持不变。访问 GitHub 不畅时，可选择 Codeb 提供的固定版本安装包；无需 Git，也不会修改系统代理或 Git 配置：

```bash
coolapk_installer="$(mktemp)"
curl -fL https://codeb.baiyun.si/tools/coolapk-skill/install.sh -o "$coolapk_installer" && \
  bash "$coolapk_installer"
rm -f "$coolapk_installer"
```

安装器下载 **v1.0.0** 压缩包、核对 SHA-256，再安装到 `${CODEX_HOME:-$HOME/.codex}/skills/coolapk` 并准备独立 Python 环境。已有目标目录时停止，不覆盖文件。可用 `--dir /absolute/path/coolapk` 指定目录，或用 `--skip-setup` 仅解压安装；依赖安装失败后可在技能目录重新运行 `bash scripts/setup.sh`。

Codeb 加速仅针对 Skill 和安装器下载；Python 依赖继续使用当前 pip 源（默认 PyPI），不自动更换镜像。默认 GitHub 安装及 API 请求路径不受影响。

### 压缩包下载

| 来源 | v1.0.0 压缩包 | SHA-256 |
| --- | --- | --- |
| GitHub Release | [下载 ZIP](https://github.com/touensan/coolapk-skill/releases/download/v1.0.0/coolapk-skill-v1.0.0.zip) | [校验文件](https://github.com/touensan/coolapk-skill/releases/download/v1.0.0/coolapk-skill-v1.0.0.zip.sha256) |
| Codeb（可选加速） | [下载 ZIP](https://codeb.baiyun.si/tools/coolapk-skill/releases/v1.0.0/coolapk-skill-v1.0.0.zip) | [校验文件](https://codeb.baiyun.si/tools/coolapk-skill/releases/v1.0.0/coolapk-skill-v1.0.0.zip.sha256) |

两个来源提供相同文件。解压得到 `coolapk/`，放到你的 skills 目录后运行 `bash scripts/setup.sh` 即可。包内包含 `SKILL.md`、CLI、参考资料、Cookie 助手源码和 MIT 许可证，不含账号凭据、运行环境或用户数据。`RELEASE.json` 记录固定版本与来源提交；压缩包不会随 `main` 自动变化。

## 导入自己的登录凭据

**[打开酷安 Cookie 助手](https://codeb.baiyun.si/tools/coolapk-cookie/)** · [下载 Chrome / Edge 扩展](https://codeb.baiyun.si/tools/coolapk-cookie/downloads/coolapk-cookie-helper.zip)

在电脑浏览器安装一次扩展，登录酷安后点击「读取 Cookie」，即可复制或下载完整 Cookie（包括 HttpOnly 字段）。在线页提供安装指引，实际读取在本地扩展中完成，不向网页或其他服务器上传。普通网页受浏览器隔离限制，不能直接读取酷安登录态；手机浏览器与 Firefox 暂不支持此安装包。源码、权限与测试见 [Cookie 助手说明](tools/cookie-helper/README.md)。

本仓库不提供账号或 Cookie。把从本人酷安登录会话取得的完整 Cookie 保存到权限为 `0600` 的本地文件，再导入：

```bash
scripts/coolapk auth-import --cookie-file /absolute/path/cookie.txt
scripts/coolapk whoami
```

导入会先校验当前账号，再保存到 `~/.local/share/coolapk/credentials.json`。凭据文件不在技能目录内；请勿提交到 Git。可用 `COOLAPK_STATE_DIR` 指定状态与运行环境目录，用 `COOLAPK_PYTHON` 指定已有 Python 环境。

## 使用

在 Codex 中可以说：

- “用 $coolapk 搜索关于某款手机的讨论，整理来源链接。”
- “用 $coolapk 阅读这篇文章，并总结评论中的观点。”
- “用 $coolapk 为这篇文字和图片准备长图文草稿。”
- “用 $coolapk 发布这份已经确定的草稿。”

CLI 示例中的 ID 和路径应替换为实际值：

```bash
scripts/coolapk search '关键词' --type feed --output /absolute/path/search.json
scripts/coolapk read 12345678 --output /absolute/path/article.md
scripts/coolapk call replies --param id=12345678 --param page=1
scripts/coolapk collect user-feeds --param uid=123456 --pages 3 --output /absolute/path/feeds.jsonl
scripts/coolapk collect user-feeds --param uid=123456 --pages 3 --output /absolute/path/feeds.jsonl --resume
```

准备长图文草稿并预览：

```bash
scripts/coolapk draft --kind article --title '文章标题' \
  --text-file /absolute/path/body.txt \
  --image /absolute/path/photo.jpg \
  --output /absolute/path/draft.json
scripts/coolapk publish --draft /absolute/path/draft.json
```

明确要发布时执行：

```bash
scripts/coolapk publish --draft /absolute/path/draft.json --execute
```

其他写操作同样默认预览，执行时加 `--execute`。`GET` 方法也可能是写操作，客户端按具体操作分类。网络中断或发布结果不确定时先核实账号动态，不能直接重发。

参数、正文模型及代理用法：

- [技能入口](SKILL.md)
- [API 操作索引](references/api-operations.md)
- [发布、编辑、评论和私信](references/publishing.md)
- [登录会话与代理](references/network-auth.md)
- [验证范围与限制](references/verification.md)

## 测试

测试使用模拟响应，不会向真实酷安账号发帖、上传或发送私信。

```bash
"${COOLAPK_PYTHON:-${COOLAPK_STATE_DIR:-$HOME/.local/share/coolapk}/venv/bin/python}" scripts/test_client.py
```

当前包含 14 项行为测试，覆盖预览零写入、请求格式、认证字段隔离、重复提交保护、编辑保留字段、分页续采与敏感信息脱敏。

## 上游与许可证

签名算法、认证数据和请求契约参考 [coolapk-desktop](https://github.com/daimiaopeng/coolapk-desktop/)，固定提交为 `a2607fe7134a1b32e10e4ca0f597000faca7bb40`。上游文档与源码存在差异时，本项目采用该提交的源码契约。

项目代码以 [MIT](LICENSE) 开源。上游版权声明与 MIT 授权保留在 [assets/LICENSE.upstream](assets/LICENSE.upstream)，具体来源见 [第三方说明](THIRD_PARTY_NOTICES.md)。酷安的品牌与服务端内容不由本仓库授予权利。

问题反馈：[wsygxb@qq.com](mailto:wsygxb@qq.com)

<details>
<summary>微信</summary>

<img src="docs/contact/wechat-feedback.jpg" width="240" alt="微信二维码">

</details>
