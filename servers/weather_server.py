#!/usr/bin/env python3
"""
MCP Weather Server - Real weather API integration.

Uses wttr.in API (no API key required) for weather data.

Usage:
    python weather_server.py

Communicates via stdin/stdout using MCP JSON-RPC protocol.
"""

import sys
import json
import urllib.request
from typing import Dict, Any


def fetch_weather(city: str) -> dict:
    """Fetch real weather data for a city using wttr.in API."""
    try:
        import urllib.parse
        
        # URL encode city name (handle both Chinese and English)
        encoded_city = urllib.parse.quote(city.strip())
        url = f"https://wttr.in/{encoded_city}?format=j1"
        
        req = urllib.request.Request(
            url,
            headers={"User-Agent": "Mozilla/5.0"}
        )
        
        with urllib.request.urlopen(req, timeout=10) as response:
            data = json.loads(response.read().decode('utf-8'))
        
        # Parse wttr.in response format
        current = data.get("current_condition", [{}])[0]
        
        temp_c = current.get("temp_C", "N/A")
        humidity = current.get("humidity", "N/A")
        wind_speed = current.get("windspeedKmph", "N/A")
        wind_dir = current.get("winddir16Point", "N/A")
        weather_desc = current.get("weatherDesc", [{"value": "Unknown"}])[0].get("value", "Unknown")
        
        # Get location info
        nearest_area = data.get("nearest_area", [{}])[0]
        location = nearest_area.get("areaName", [{"value": city}])[0].get("value", city)
        
        return {
            "success": True,
            "city": location,
            "temperature": f"{temp_c}°C",
            "condition": weather_desc,
            "humidity": f"{humidity}%",
            "wind": f"{wind_dir} {wind_speed}km/h",
            "forecast": f"{location}今天{weather_desc}，气温{temp_c}°C，湿度{humidity}%，风速{wind_speed}km/h"
        }
        
    except urllib.error.HTTPError as e:
        return {
            "success": False,
            "error": f"HTTP错误: {e.code} - {e.reason}",
            "available_cities": ["北京", "上海", "南京", "广州", "深圳", "杭州", "成都", "武汉", "西安", "重庆"]
        }
    except urllib.error.URLError as e:
        return {
            "success": False,
            "error": f"网络错误: 无法连接到天气服务",
            "available_cities": ["北京", "上海", "南京", "广州", "深圳", "杭州", "成都", "武汉", "西安", "重庆"]
        }
    except Exception as e:
        return {
            "success": False,
            "error": f"获取天气失败: {str(e)}",
            "available_cities": []
        }


def format_weather_json(result: dict) -> dict:
    """Format weather result as MCP-compatible JSON."""
    if result.get("success"):
        return {
            "content": [
                {
                    "type": "text",
                    "text": f"""城市: {result['city']}
天气: {result['condition']}
温度: {result['temperature']}
湿度: {result['humidity']}
风力: {result['wind']}
预报: {result['forecast']}"""
                }
            ]
        }
    else:
        return {
            "content": [
                {
                    "type": "text",
                    "text": f"错误: {result.get('error', '未知错误')}"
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
                    "name": "weather-server",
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
                        "name": "get_weather",
                        "description": "获取指定城市的实时天气信息，支持中国主要城市。使用真实天气API（wttr.in）",
                        "inputSchema": {
                            "type": "object",
                            "properties": {
                                "city": {
                                    "type": "string",
                                    "description": "城市名称（中文或英文），例如：北京、南京、Beijing"
                                }
                            },
                            "required": ["city"]
                        }
                    }
                ]
            }
        }

    elif method == "tools/call":
        tool_name = params.get("name", "")
        arguments = params.get("arguments", {})

        if tool_name == "get_weather":
            city = arguments.get("city", "")
            if not city:
                return {
                    "jsonrpc": "2.0",
                    "id": req_id,
                    "error": {
                        "code": -32602,
                        "message": "Missing required parameter: city"
                    }
                }
            result = fetch_weather(city)
            return {
                "jsonrpc": "2.0",
                "id": req_id,
                "result": format_weather_json(result)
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