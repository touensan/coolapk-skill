# 功能范围与验证

验证日期：2026-10-11。以下为本版本验证结果，不保证酷安服务端以后仍接受所有契约。

## 已实现

- 可执行 CLI、独立 Python venv、Token V3 cost=4、稳定设备码、Cookie 校验导入与敏感字段脱敏。
- 179 个具名 API 操作：112 个读取、67 个写入。另有普通动态/长图文/回答/转发发布、编辑、图片 OSS 上传、头像上传、Markdown 阅读、JSON/JSONL 导出和断点续采。
- 写操作默认预览；发布要求实体 ID，文件锁与记录保护重复提交，写请求不自动重试，删除/编辑检查归属。

## 真实只读验证

使用维护者本人授权的会话进行有限读取验证；账号标识、Cookie、网络配置与原始账号数据不随本仓库发布。

| 项目 | 结果 |
| - | - |
| 当前会话 | checkLoginInfo 校验成功 |
| 首页 | indexV8 成功返回列表 |
| 搜索 | 动态搜索成功返回列表 |
| 用户页 | user/space 成功 |
| 话题详情 | topic/newTagDetail 成功 |
| 通知数量 | notification/checkCount 成功 |
| 用户动态分页 | 连续读取 2 页，共 40 项 |
| 评论列表 | feed/replyList 成功返回评论 |
| 长图文详情 | 两种授权出口均返回 code=403、err_request_captcha_v2，需要官方 NEC 滑块 |

文章详情的成功读取仍未现场验证。Markdown 解析和正文完整性已离线验证，搜索/个人列表的片段不能代替全文。可用 `read --post-token-file PATH` 或 `call feed --data-file PATH` 接收官方验证后的有效 `_v2_post_token`。

## 离线验证

`scripts/test_client.py` 的 14 项行为测试通过，覆盖 GET 写操作预览零网络请求、评论 query/form、multipart 私信、ddid 范围、停止重定向、写超时仅一次请求、HTTP 200 内错误与字符串 status、图文模型和上传预览、缺失 ID/不确定提交保护、成功发布去重、编辑字段保留及类型限制、OSS 不携带酷安凭据、分页去重续采、嵌套脱敏、全文/图片/链接保留和外部账号内容删除拦截。

从项目根目录运行：

```bash
"${COOLAPK_PYTHON:-${COOLAPK_STATE_DIR:-$HOME/.local/share/coolapk}/venv/bin/python}" scripts/test_client.py
```

图文草稿与发布预览命令已通过离线联调；技能格式校验通过。未实际上传图片、发帖、编辑、删帖、评论、私信、点赞、关注或修改账号；写入契约与离线模拟通过不等于真实账号实发通过。其余读取端点也未逐个现场验证。

## 当前未实现

腾讯 UGC 本地视频上传、实况照片的封面/视频配对上传、完整挂件商店、原生短信/密码登录和滑块自动完成。账号权限、发文审核、端点下线、设备及验证会话要求由酷安服务端决定。
