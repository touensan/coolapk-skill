# 发布契约与草稿

示例使用技能目录下 `scripts/coolapk`；默认预览，明确要求执行时才加 `--execute`。

## 普通动态与长图文

普通配图动态：

```json
{
  "kind":"feed",
  "message":"正文，可带 #话题# 和 @用户名",
  "images":["/绝对路径/photo.jpg"],
  "options":{"targetType":"tag","targetId":"实际话题ID","publish_status":"0","original_type":"0"}
}
```

长图文：

```json
{
  "kind":"article",
  "title":"文章标题",
  "body":[
    {"type":"text","message":"第一段正文"},
    {"type":"image","path":"/绝对路径/photo.jpg"},
    {"type":"text","message":"第二段正文"}
  ],
  "cover":"/绝对路径/cover.jpg",
  "options":{"publish_status":"0"}
}
```

长图文最终 `message` 是模型数组的 JSON 字符串，`is_html_article=1`，标题/封面独立字段，`pic` 为空。已经上传的图可用 `{"type":"image","url":"https://image.coolapk.com/..."}`。直接调整草稿 JSON 控制图片顺序；`draft --kind article --image ...` 将配图放在正文末尾。

本地图片先校验格式与摘要，执行时 POST `/v6/upload/ossUploadPrepare` 获取临时凭证，独立会话 PUT 阿里云 OSS，最终图片地址使用 `uploadImagePrefix/uploadFileName`。酷安 Cookie/App token 不发送给 OSS。相同 MD5 已存在时复用服务端地址；不输出上传临时密钥。

`publish_status=0` 为正常公开发布，`1` 为仅自己可见。`original_type` 支持服务端码 0–3；不确定展示含义时保留 0，不自行代表用户声明原创。目标类型空、`tag`、`apk`、`product_phone`；目标 ID 来自搜索或详情，不能将名称猜成 ID。应用板块使用 `type=comment`。

产品子板块 `tsubid/tsubdata`、大封面 `is_html_article=2` 和视频 `media_url/media_info` 应先核对上游 `apply_publish_options`。客户端仅做通用字段校验，服务端可能额外要求配图、时长、价格、跑分或产品版本配置。不能静默删去用户要求的字段。

## 回答、转发与编辑

- 回答：`kind=answer`，提供 `question_id`；表单 `type=answer,fid=问题ID`。
- 转发：`kind=forward`，提供 `forward_id`，正文可为空；表单 `forwardid=原动态ID`，不要用 fid。
- 编辑：`draft --kind feed|article --edit-id ID ...` 获取 changeDetail 的 `original` 快照。执行 `/v6/feed/changeFeed`，先核实归属、enableModify 和快照，再保留板块、位置和可见范围。类型不能改变，复杂视频或未知正文模型停止。图文编辑不传 cover 时保留旧封面，`cover=""` 表示明确清空。

## 评论与私信

评论参数文件（0600）：

```json
{"message":"评论正文","pic":"https://image.coolapk.com/..."}
```

```bash
scripts/coolapk call comment --param id=动态ID --param type=feed --data-file /绝对路径/comment.json
scripts/coolapk call comment --param id=父评论ID --param type=reply --data-file /绝对路径/comment.json
```

POST 评论，id/type 在 query，message/pic/_v2_post_token 在 form。楼中楼读取 `call sub-replies --param id=父评论ID`，feedType=feed_reply。

私信参数文件（0600）：

```json
{"message":"私信正文","message_pic":"","message_extra":""}
```

POST multipart 私信，uid 与 quick_reply=1 在 query。读取 chat 不自动标记已读，标记已读要明确调用 chat-read。私信配图先 upload --dir message --to-uid UID，再将上传地址放 message_pic。

## 执行记录

记录在 `~/.local/share/coolapk/attempts/指纹.json`，只含状态、UID、ID、时间与错误类别，不含 Cookie 或完整正文。成功必须返回 ID；unknown 或中断的 submitting 不能自动重发。已失败的记录在排除原因后可用 --retry-failed，成功/不确定记录不能覆盖。

取得 ID 后读取详情或 user-feeds/user-articles 核对；受审核或验证码影响应据实报告。HTTP 200 错误信封不能当成功。删除动态/评论为 POST，id 在 query，先核实归属与授权。

上游：[client.rs](https://github.com/daimiaopeng/coolapk-desktop/blob/a2607fe7134a1b32e10e4ca0f597000faca7bb40/src-tauri/src/coolapk/client.rs)、[auth.rs](https://github.com/daimiaopeng/coolapk-desktop/blob/a2607fe7134a1b32e10e4ca0f597000faca7bb40/src-tauri/src/coolapk/auth.rs)。
