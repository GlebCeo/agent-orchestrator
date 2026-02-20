from app.tools.calculator import calculator
from app.tools.http_request import http_request
from app.tools.file_search import file_search

TOOLS = {
    "calculator": {
        "fn": calculator, "async": False,
        "openai_schema": {"type": "function", "function": {"name": "calculator", "description": "Evaluate a math expression", "parameters": {"type": "object", "properties": {"expression": {"type": "string"}}, "required": ["expression"]}}}
    },
    "http_request": {
        "fn": http_request, "async": True,
        "openai_schema": {"type": "function", "function": {"name": "http_request", "description": "Make an HTTP request", "parameters": {"type": "object", "properties": {"url": {"type": "string"}, "method": {"type": "string", "default": "GET"}, "params": {"type": "object"}, "body": {"type": "object"}}, "required": ["url"]}}}
    },
    "file_search": {
        "fn": file_search, "async": False,
        "openai_schema": {"type": "function", "function": {"name": "file_search", "description": "Search files by glob pattern", "parameters": {"type": "object", "properties": {"pattern": {"type": "string"}, "directory": {"type": "string", "default": "/tmp"}}, "required": ["pattern"]}}}
    },
}
