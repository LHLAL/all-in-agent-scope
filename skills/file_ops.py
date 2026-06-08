# -*- coding: utf-8 -*-
"""File operations skill"""
import os
from pathlib import Path
from agentscope.tool import ToolResponse
from agentscope.message import TextBlock


def list_directory(path: str = ".") -> ToolResponse:
    """List contents of a directory

    Args:
        path: Directory path to list

    Returns:
        ToolResponse with directory contents
    """
    try:
        dir_path = Path(path)
        if not dir_path.exists():
            return ToolResponse(
                content=[TextBlock(type="text", text=f"Directory not found: {path}")]
            )

        items = []
        for item in sorted(dir_path.iterdir()):
            item_type = "📁" if item.is_dir() else "📄"
            items.append(f"{item_type} {item.name}")

        result = "\n".join(items) if items else "Empty directory"
        return ToolResponse(content=[TextBlock(type="text", text=result)])

    except Exception as e:
        return ToolResponse(
            content=[TextBlock(type="text", text=f"Error: {str(e)}")]
        )


def get_file_info(path: str) -> ToolResponse:
    """Get file information

    Args:
        path: File path

    Returns:
        ToolResponse with file info
    """
    try:
        file_path = Path(path)
        if not file_path.exists():
            return ToolResponse(
                content=[TextBlock(type="text", text=f"File not found: {path}")]
            )

        stat = file_path.stat()
        info = f"""File: {file_path.name}
Path: {file_path.absolute()}
Size: {stat.st_size} bytes
Modified: {stat.st_mtime}"""

        return ToolResponse(content=[TextBlock(type="text", text=info)])

    except Exception as e:
        return ToolResponse(
            content=[TextBlock(type="text", text=f"Error: {str(e)}")]
        )