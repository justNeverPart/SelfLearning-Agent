#!/usr/bin/env python3
"""
MCP News Server - Weibo Hot Topics Integration.

Fetches latest hot news from Weibo (微博) hot search.

Usage:
    python news_server.py

Communicates via stdin/stdout using MCP JSON-RPC protocol.
"""

import sys
import json
import urllib.request
import urllib.error
from typing import Dict, Any, List


def fetch_weibo_hot() -> dict:
    """Fetch hot topics from Weibo hot search API."""
    try:
        # 微博热搜 API
        url = "https://weibo.com/ajax/side/hotSearch"
        
        req = urllib.request.Request(
            url,
            headers={
                "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
                "Accept": "application/json, text/plain, */*",
                "Accept-Language": "zh-CN,zh;q=0.9,en;q=0.8",
                "Referer": "https://weibo.com/hot/search"
            }
        )
        
        with urllib.request.urlopen(req, timeout=15) as response:
            data = json.loads(response.read().decode('utf-8'))
        
        if data.get("ok") == 1:
            # 数据在 realtime 字段里
            realtime = data.get("data", {}).get("realtime", [])
            
            news_list = []
            for item in realtime[:5]:
                word = item.get("word", "")
                note = item.get("note", "")
                num = item.get("num", 0)
                
                news_list.append({
                    "title": word,
                    "desc": note,
                    "hot_value": f"{num:,}" if num else "",
                    "label": item.get("label_name", ""),
                    "link": f"https://s.weibo.com/weibo?q={word}"
                })
            
            return {
                "success": True,
                "source": "微博热搜",
                "count": len(news_list),
                "news": news_list
            }
        else:
            return {
                "success": False,
                "error": "获取失败，请稍后重试"
            }
            
    except urllib.error.HTTPError as e:
        return {
            "success": False,
            "error": f"HTTP错误: {e.code}"
        }
    except urllib.error.URLError as e:
        return {
            "success": False,
            "error": f"网络错误: 无法连接微博"
        }
    except Exception as e:
        return {
            "success": False,
            "error": f"获取失败: {str(e)}"
        }


def format_news_json(result: dict) -> dict:
    """Format news result as MCP-compatible JSON."""
    if result.get("success"):
        news_items = result.get("news", [])
        lines = [f"📰 {result['source']} - 最新5条热点新闻\n"]
        
        for i, item in enumerate(news_items, 1):
            label = f"[{item['label']}] " if item.get('label') else ""
            lines.append(f"\n{i}. {label}{item['title']}")
            if item.get('desc'):
                lines.append(f"   📝 {item['desc']}")
            if item.get('hot_value'):
                lines.append(f"   🔥 热度: {item['hot_value']}")
        
        return {
            "content": [
                {
                    "type": "text",
                    "text": "\n".join(lines)
                }
            ]
        }
    else:
        return {
            "content": [
                {
                    "type": "text",
                    "text": f"❌ 获取新闻失败: {result.get('error', '未知错误')}"
                }
            ]
        }


def handle_request(request: Dict[str, Any]) -> Dict[str, Any]:
    """Handle an MCP JSON-RPC request."""
    method = request.get("method", "")
    req_id = request.get("id")
    params = request.get("params", {})

    if method == "initialize":
        return {
            "jsonrpc": "2.0",
            "id": req_id,
            "result": {
                "protocolVersion": "2024-11-05",
                "capabilities": {"tools": {}},
                "serverInfo": {
                    "name": "news-server",
                    "version": "1.0.0"
                }
            }
        }

    elif method == "tools/list":
        return {
            "jsonrpc": "2.0",
            "id": req_id,
            "result": {
                "tools": [
                    {
                        "name": "get_weibo_hot",
                        "description": "获取微博热搜的最新5条热点新闻，包括标题、描述和热度信息",
                        "inputSchema": {
                            "type": "object",
                            "properties": {}
                        }
                    }
                ]
            }
        }

    elif method == "tools/call":
        tool_name = params.get("name", "")
        arguments = params.get("arguments", {})

        if tool_name == "get_weibo_hot":
            result = fetch_weibo_hot()
            return {
                "jsonrpc": "2.0",
                "id": req_id,
                "result": format_news_json(result)
            }
        else:
            return {
                "jsonrpc": "2.0",
                "id": req_id,
                "error": {
                    "code": -32601,
                    "message": f"Unknown tool: {tool_name}"
                }
            }

    elif method == "ping":
        return {"jsonrpc": "2.0", "id": req_id, "result": {}}

    elif method in ("notifications/initialized", "notifications/tool_created", "notifications/tool_list_changed"):
        return None

    else:
        return {
            "jsonrpc": "2.0",
            "id": req_id,
            "error": {"code": -32601, "message": f"Method not found: {method}"}
        }


def main():
    """Run the MCP server."""
    while True:
        try:
            line = sys.stdin.readline()
            if not line:
                break

            line = line.strip()
            if not line:
                continue

            try:
                request = json.loads(line)
            except json.JSONDecodeError:
                print(json.dumps({
                    "jsonrpc": "2.0",
                    "id": None,
                    "error": {"code": -32700, "message": "Parse error"}
                }), flush=True)
                continue

            response = handle_request(request)
            if response is not None:
                print(json.dumps(response), flush=True)

        except Exception as e:
            try:
                print(json.dumps({
                    "jsonrpc": "2.0",
                    "id": None,
                    "error": {"code": -32603, "message": f"Internal error: {str(e)}"}
                }), flush=True)
            except Exception:
                pass


if __name__ == "__main__":
    main()
