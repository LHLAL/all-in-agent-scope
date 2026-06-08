# -*- coding: utf-8 -*-
"""Calculator skill - 计算器工具"""
from agentscope.message import TextBlock
from agentscope.message import Msg


def calculate(
    expression: str,
    precision: int = 10,
) -> ToolResponse:
    """Perform mathematical calculations

    Args:
        expression: Mathematical expression to evaluate
        precision: Decimal precision for result

    Returns:
        ToolResponse with calculation result
    """
    try:
        # Secure evaluation using eval with restricted globals
        allowed_names = {
            "__builtins__": {},
            "abs": abs,
            "round": round,
            "min": min,
            "max": max,
            "sum": sum,
            "pow": pow,
        }

        # Add math functions
        import math
        for name in dir(math):
            if not name.startswith("_"):
                allowed_names[name] = getattr(math, name)

        result = eval(expression, allowed_names, {})

        if isinstance(result, float):
            result = round(result, precision)

        return ToolResponse(
            content=[
                TextBlock(
                    type="text",
                    text=f"Result: {result}",
                )
            ],
        )
    except Exception as e:
        return ToolResponse(
            content=[
                TextBlock(
                    type="text",
                    text=f"Calculation error: {str(e)}",
                )
            ],
        )


def calculate_async(expression: str, precision: int = 10):
    """Async version of calculate"""
    yield calculate(expression, precision)