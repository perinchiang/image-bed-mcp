# Image Bed MCP for Kimi Code

把 Kimi Code 本地产物上传到 Cloudflare R2（或兼容 S3 的图床），返回外链 URL，让 AI 在外网会话里也能引用图片。

配套使用：[kimi-code-dashboard](https://github.com/perinchiang/kimi-code-dashboard)

## 前提

1. 已安装并启动 Kimi Code Dashboard（默认 http://127.0.0.1:8080）。
2. 在 Dashboard 的「设置」页配置好 `[image_bed]` 图床凭证。
3. 建议把 Dashboard 设为开机自启，这样 AI 随时都能调用上传工具。

## 安装

把以下内容加进 `~/.kimi-code/mcp.json`：

```json
{
  "mcpServers": {
    "image-bed": {
      "command": "image-bed-mcp",
      "description": "上传 Kimi Code 产物到 R2 图床"
    }
  }
}
```

首次使用前安装：

```bash
pip install git+https://github.com/perinchiang/image-bed-mcp.git
```

或者本地开发：

```bash
cd ~/.kimi-code/mcp
git clone https://github.com/perinchiang/image-bed-mcp.git
cd image-bed-mcp
pip install -e .
image-bed-mcp
```

## 环境变量

| 变量 | 默认值 | 说明 |
|------|--------|------|
| `KIMI_DASHBOARD_BASE` | `http://127.0.0.1:8080` | Dashboard 地址 |
| `KIMI_DASHBOARD_TIMEOUT` | `60` | API 超时（秒） |

## Tools

- `list_kimi_artifacts(file_type="all", keyword="")`：列出本地产物及图床上传状态。支持搜索文件名，覆盖用户上传文件和 AI 生成的会话图片。
- `upload_artifact_to_image_bed(file_id)`：上传指定产物到图床，返回外链 URL。已上传过的会命中缓存。
- `get_artifact_upload_status(file_id)`：查询单个产物的上传状态。

## 常见问题

**AI 调用时报「无法连接 Dashboard」**

Dashboard 没有启动。可以运行 `~/.kimi-code/dashboard/start-kimi-web.vbs` 或手动启动 Dashboard。

**上传失败「图床未配置」**

去 Dashboard 设置页填写 R2 / S3 凭证并测试连接。
