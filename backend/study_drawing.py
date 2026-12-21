"""Declarative drawings shared by the desktop and mobile chat."""
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, StringConstraints

from .contracts import ToolArtifact, ToolResult

TOOL = "draw_diagram"
MIME = "application/vnd.yumestudy.drawing+json"
DESCRIPTION = (
    "绘制学习图解，可用于用户要求的类比，或说明概念对应、层级、结构和流程。按需使用。"
    "坐标从画布左上角起算。elements 按顺序绘制；文字的 x、y 是左侧基线。"
    "polyline 用 points 依次连接，可通过 closed 闭合，arrow=true 时在末端加箭头。"
    "先用文字讲清对应关系和类比边界，再把工具返回的图解标记原样独占一段。"
)

Coord = Annotated[float, Field(ge=-2000, le=3000, allow_inf_nan=False)]
Size = Annotated[float, Field(gt=0, le=1600, allow_inf_nan=False)]
Point = tuple[Coord, Coord]
Tone = Literal["neutral", "blue", "green", "orange", "purple", "red"]

class Element(BaseModel):
    model_config = ConfigDict(extra="forbid")
    tone: Tone = "neutral"

class Text(Element):
    kind: Literal["text"]
    x: Coord
    y: Coord
    text: Annotated[str, Field(min_length=1, max_length=240)]
    size: Annotated[float, Field(ge=12, le=64)] = 22
    align: Literal["start", "middle", "end"] = "start"

class Box(Element):
    kind: Literal["rect", "ellipse"]
    x: Coord
    y: Coord
    width: Size
    height: Size
    filled: bool = True

class Line(Element):
    kind: Literal["polyline"]
    points: Annotated[list[Point], Field(min_length=2, max_length=80)]
    arrow: bool = False
    closed: bool = False
    dashed: bool = False

class Drawing(BaseModel):
    model_config = ConfigDict(extra="forbid")
    title: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=80)]
    width: Annotated[int, Field(ge=200, le=1200)] = 640
    height: Annotated[int, Field(ge=120, le=1200)] = 360
    elements: Annotated[list[Annotated[Text | Box | Line, Field(discriminator="kind")]], Field(min_length=1, max_length=100)]

def definition():
    return {"type": "function", "function": {
        "name": TOOL, "description": DESCRIPTION, "parameters": Drawing.model_json_schema(),
    }}

def execute(body):
    return ToolResult({"title": body.title}, ToolArtifact(body.title, MIME, body.model_dump(mode="json")))
