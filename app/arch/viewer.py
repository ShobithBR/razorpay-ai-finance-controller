"""Renders the interactive D3 explorer (one self-contained HTML component)."""
import json
from pathlib import Path

HERE = Path(__file__).parent


def _d3_tag():
    local = HERE / "static" / "d3.v7.min.js"
    if local.exists():
        return "<script>" + local.read_text(encoding="utf-8") + "</script>"
    return '<script src="https://cdn.jsdelivr.net/npm/d3@7/dist/d3.min.js"></script>'


def build_html(code_graph, workflow_graph, start_mode="workflow", height=720):
    payload = json.dumps({"code": code_graph, "workflow": workflow_graph}).replace("</", "<\\/")
    html = (HERE / "explorer.html").read_text(encoding="utf-8")
    return (html.replace("__D3__", _d3_tag()).replace("__DATA__", payload)
                .replace("__MODE__", start_mode).replace("__HEIGHT__", str(height)))