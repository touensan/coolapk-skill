# 登录会话与可选代理

Cookie 和动态 `X-App-Token` 是不同的认证字段。Token V3 按时间与设备码生成，bcrypt cost=4；`X-Requested-With=XMLHttpRequest` 保持 JSON 响应。账号设备码默认稳定派生；账号若绑定实际设备/会话，应导入相应设备码，不反复随机指纹试探。

`ddid` 是写接口 DDI 会话，与 `DID` 和设备码不同。Cookie 没有 ddid 时保持缺省，不能用 UID、设备码或随机值代替。滑块验证 token 只临时读取，不放入草稿或提交记录。

## 可选代理

仅使用用户已授权的代理或 SSH 服务器。本仓库不附带服务器账号、SSH 密钥、固定出口或代理凭据。

如果需要临时 SSH SOCKS 出口，先检查本地 `~/.ssh/config` 中的授权别名，并遵守所在环境的服务器及磁盘检查要求。下面的 `your-authorized-host` 必须替换为真实、已授权的 SSH 别名：

```bash
ssh -G your-authorized-host
ssh -N -o BatchMode=yes -o ExitOnForwardFailure=yes \
  -o ServerAliveInterval=30 -D 127.0.0.1:17891 your-authorized-host
```

保持 SSH 进程运行，在另一终端调用：

```bash
scripts/coolapk --proxy socks5h://127.0.0.1:17891 whoami
scripts/coolapk --proxy socks5h://127.0.0.1:17891 read 12345678 --output /absolute/path/article.md
```

使用结束关闭该 SSH 进程。不将 Cookie 复制到远端、不关闭 TLS/SSH 主机校验、不永久修改系统代理。`socks5h` 让 DNS 也使用代理出口。

切换出口可能改善连通性，但不能保证解决账号、设备或滑块验证。一轮有依据的出口复测仍要求验证时，报告验证要求并使用酷安官方流程，不重复轮换 IP。

公开读取可按来源证据使用 `--guest` 或固定的 `--origin https://api2.coolapk.com`。写请求不自动更换主机或重试。
