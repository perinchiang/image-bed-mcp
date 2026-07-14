#!/usr/bin/env python3
"""
Image Bed MCP Server for Kimi Code CLI.

将 Kimi Code 产物（~/.kimi-code/files/ 用户上传 + 会话 blobs/ AI 生成图片）
上传到 Cloudflare R2 图床，返回外链 URL，供 AI 在外网会话中引用图片。

依赖 Dashboard（http://127.0.0.1:8080）运行中，复用其 R2 配置与上传逻辑。
Dashboard 必须处于运行状态（开机自启）。

Tools:
- list_kimi_artifacts: 列出本地产物及其图床上传状态
- upload_artifact_to_image_bed: 上传指定产物到图床，返回外链
- get_artifact_upload_status: 查询单个产物的上传状态
"""

import os
from pathlib import Path

import requests
from mcp.server.fastmcp import FastMCP

# Dashboard API base
DASHBOARD_BASE = os.getenv("KIMI_DASHBOARD_BASE", "http://127.0.0.1:8080")
DASHBOARD_TIMEOUT = int(os.getenv("KIMI_DASHBOARD_TIMEOUT", "60"))

mcp = FastMCP("image-bed")


def _get(path: str, params: dict | None = None) -> dict:
    url = f"{DASHBOARD_BASE}{path}"
    try:
        resp = requests.get(url, params=params or {}, timeout=DASHBOARD_TIMEOUT)
        resp.raise_for_status()
        return resp.json()
    except requests.exceptions.ConnectionError as e:
        raise RuntimeError(
            f"无法连接 Dashboard ({DASHBOARD_BASE})。请确认 Dashboard 正在运行。"
        ) from e
    except requests.exceptions.HTTPError as e:
        body = ""
        try:
            body = e.response.text[:300]
        except Exception:
            pass
        raise RuntimeError(f"Dashboard API 错误: {e} | body: {body}") from e


def _post(path: str) -> dict:
    url = f"{DASHBOARD_BASE}{path}"
    try:
        resp = requests.post(url, timeout=DASHBOARD_TIMEOUT)
        resp.raise_for_status()
        return resp.json()
    except requests.exceptions.ConnectionError as e:
        raise RuntimeError(
            f"无法连接 Dashboard ({DASHBOARD_BASE})。请确认 Dashboard 正在运行。"
        ) from e
    except requests.exceptions.HTTPError as e:
        body = ""
        try:
            body = e.response.text[:300]
        except Exception:
            pass
        raise RuntimeError(f"Dashboard API 错误: {e} | body: {body}") from e


@mcp.tool()
def list_kimi_artifacts(file_type: str = "all", keyword: str = "") -> str:
    """
    列出 Kimi Code 本地产物及其图床上传状态。

    参数：
      file_type: all / image / other（默认 all）
      keyword: 文件名关键词（可选）

    返回每个文件的 id、name、media_type、size、created_at、uploaded_url。
    已上传图床的文件会有 uploaded_url 字段。
    """
    params = {"type": file_type, "limit": "200"}
    if keyword:
        params["q"] = keyword
    data = _get("/api/artifacts/all", params=params)
    items = data.get("items", [])
    total = data.get("total", 0)
    image_bed_enabled = data.get("image_bed_enabled", False)

    if not items:
        return f"[image-bed] 没有匹配的产物（total={total}）。"

    lines = [
        f"[image-bed] 共 {total} 个产物（当前列表 {len(items)} 个），"
        f"图床状态: {'已配置' if image_bed_enabled else '未配置'}",
        "",
    ]
    for f in items:
        uploaded = f.get("uploaded_url", "")
        status = f"✓ 已上传: {uploaded}" if uploaded else "✗ 未上传"
        size_kb = f.get("size", 0) / 1024
        source = f.get("source", "user")
        lines.append(
            f"- {f.get('id')} | {f.get('name', '?')} | "
            f"{f.get('media_type', '?')} | {size_kb:.1f}KB | 来源: {source} | {status}"
        )
    if image_bed_enabled:
        lines.append("")
        lines.append("提示：用 upload_artifact_to_image_bed(file_id) 上传未传图床的文件。")
    else:
        lines.append("")
        lines.append("提示：图床未配置，请在 Dashboard 设置页配置 R2 凭证。")
    return "\n".join(lines)


@mcp.tool()
def upload_artifact_to_image_bed(file_id: str) -> str:
    """
    上传指定 Kimi Code 产物到图床（Cloudflare R2），返回外链 URL。

    适用场景：
    - AI 截图后产物存放在本地 ~/.kimi-code/files/，外网无法访问
    - 上传到图床后获得外链，可在外网 Kimi Web 会话中引用图片

    参数：
      file_id: 产物 ID（形如 f_01KX...，可通过 list_kimi_artifacts 查询）

    返回外链 URL 或错误信息。已上传的文件会直接返回缓存的外链。
    """
    if not file_id:
        return "[image-bed] 错误: file_id 不能为空"
    result = _post(f"/api/artifacts/{file_id}/upload")
    if result.get("success"):
        url = result.get("url", "")
        cached = result.get("cached", False)
        name = result.get("name", "")
        prefix = "[image-bed] 上传成功（缓存命中）" if cached else "[image-bed] 上传成功"
        return f"{prefix}\n文件: {name or file_id}\n外链: {url}\n\nAI 可在回复中直接使用此 URL 引用图片。"
    else:
        error = result.get("error", "未知错误")
        return f"[image-bed] 上传失败: {error}\n\n常见原因：\n- 图床未配置（去 Dashboard 设置页配置 R2）\n- file_id 不存在\n- 网络或 R2 凭证问题"


@mcp.tool()
def get_artifact_upload_status(file_id: str) -> str:
    """
    查询单个产物的图床上传状态。

    参数：
      file_id: 产物 ID

    返回文件信息和上传状态（已上传则返回外链 URL）。
    """
    if not file_id:
        return "[image-bed] 错误: file_id 不能为空"
    data = _get("/api/artifacts/all", params={"limit": "500"})
    items = data.get("items", [])
    target = next((f for f in items if f.get("id") == file_id), None)
    if not target:
        return f"[image-bed] 找不到产物: {file_id}"
    uploaded_url = target.get("uploaded_url", "")
    uploaded_at = target.get("uploaded_at", "")
    size_kb = target.get("size", 0) / 1024
    lines = [
        f"[image-bed] 产物状态查询",
        f"ID: {target.get('id')}",
        f"名称: {target.get('name', '?')}",
        f"类型: {target.get('media_type', '?')}",
        f"来源: {target.get('source', 'user')}",
        f"大小: {size_kb:.1f} KB",
        f"创建时间: {target.get('created_at', '?')}",
    ]
    if uploaded_url:
        lines.append(f"图床状态: ✓ 已上传")
        lines.append(f"外链: {uploaded_url}")
        lines.append(f"上传时间: {uploaded_at}")
    else:
        lines.append("图床状态: ✗ 未上传")
        if data.get("image_bed_enabled"):
            lines.append(f"\n可调用 upload_artifact_to_image_bed('{file_id}') 上传。")
        else:
            lines.append("\n图床未配置，请先在 Dashboard 设置页配置 R2 凭证。")
    return "\n".join(lines)


def main():
    mcp.run()


if __name__ == "__main__":
    main()
