# 酷安 Cookie 助手

[在线入口](https://codeb.baiyun.si/tools/coolapk-cookie/) · [扩展下载](https://codeb.baiyun.si/tools/coolapk-cookie/downloads/coolapk-cookie-helper.zip)

面向电脑端 Chrome / Edge 的 Manifest V3 扩展，MIT 开源。下载并解压，在 `chrome://extensions/` 或 `edge://extensions/` 开启开发者模式，加载含 `manifest.json` 的文件夹。在同一浏览器配置的普通窗口登录酷安、访问主站，然后点击工具栏扩展图标读取。也可直接加载本仓库 `tools/cookie-helper/`。

## 功能与边界

- 通过浏览器原生 `chrome.cookies.getAll({url})` 读取匹配来源的 Cookie，包含 HttpOnly。按需选择主站、API 或账号中心，每次只读取单个来源；使用当前浏览器配置的 Cookie store，不混用来源和配置。
- 检查 SESSID、uid、username、token 是否齐全；阻止缺字段或值冲突的同名 Cookie 导出。仅做字段检查，不代表会话尚未过期。
- 默认隐藏值，支持主动显示、复制、下载 `coolapk-cookie.txt`，或清空临时结果。关闭弹窗即释放内存；不会清理用户已复制的剪贴板内容或下载文件。
- 不读取其他域名，不写入或删除浏览器 Cookie，不启用隐身窗口，不使用分区 Cookie，不读取手机 App 会话。手机浏览器、Firefox 和限制开发者模式的受管浏览器暂不支持。
- 网页仅为安装/使用入口，不接收 Cookie。扩展无后台任务、内容脚本、网页消息通道、服务器接口、存储或统计；CSP 禁止网络连接。

## 权限

`cookies` 配合 `https://*.coolapk.com/*` 用于读取酷安域名的 Cookie；`clipboardWrite` 仅用于用户点击复制。浏览器 API 本身也具备写入能力，但本工具只调用 `getAll`。域名匹配与 HttpOnly 行为见 [Chrome 官方 Cookie API 文档](https://developer.chrome.com/docs/extensions/reference/api/cookies)，网页限制见 [MDN document.cookie](https://developer.mozilla.org/en-US/docs/Web/API/Document/cookie)。

Cookie 具有账号会话权限，只导出自己的账号并交给可信的本地工具。下载后在 Linux / macOS / WSL 中执行 `chmod 600 /absolute/path/coolapk-cookie.txt`，再用 Skill 的 `auth-import --cookie-file` 与 `whoami` 校验。滑块要求仍需在酷安官方流程完成。

## 开发与验证

网页源码在 `docs/`，可由普通静态服务器承载，不依赖 GitHub Pages，也没有构建依赖。扩展无需编译；Python 标准库生成固定文件白名单、固定时间戳的可复现安装包，附带 MIT 许可证。修改源码后同步更新版本并重新打包：

```sh
node --test tools/test_cookie_helper.mjs
python3 tools/package_cookie_helper.py
```

浏览器检查使用 Playwright 的 Chromium（测试环境需要自行安装 Playwright 和对应浏览器）：

```sh
node tools/test_cookie_helper_browser.cjs
```

可用 `COOLAPK_PLAYWRIGHT_PATH` 指定已安装的 Playwright 包目录，`COOLAPK_CHROMIUM_PATH` 指定 Chromium 可执行文件。测试在临时浏览器配置写入明确的虚构 Cookie，验证 HttpOnly 读取、无登录/缺字段处理、隐藏/复制/下载、来源隔离及网页交互；不使用真实账号、不登录酷安、不上传或发帖。Edge 未单独运行自动化验证。
