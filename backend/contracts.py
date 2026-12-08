from pydantic import BaseModel, Field


class Named(BaseModel):
    title: str = Field(min_length=1)


class Partner(BaseModel):
    name: str = Field(min_length=1)
    personality: str = ""
    tone: str = ""
    speaking_style: str = ""


class PartnerPatch(BaseModel):
    name: str | None = Field(default=None, min_length=1)
    personality: str | None = None
    tone: str | None = None
    speaking_style: str | None = None


class TopicPatch(BaseModel):
    title: str | None = Field(default=None, min_length=1)
    active_route_id: str | None = None


class SendMessage(BaseModel):
    content: str = ""
    file_ids: list[str] = Field(default_factory=list)


class Item(BaseModel):
    id: str = Field(min_length=1)
    content: str = Field(min_length=1)
    covered: bool = False


class Node(Named):
    items: list[Item] = Field(default_factory=list)


class NodePatch(BaseModel):
    title: str | None = Field(default=None, min_length=1)
    items: list[Item] | None = None


class Edge(BaseModel):
    source_node_id: str
    target_node_id: str


class Merge(BaseModel):
    target_node_id: str


class Route(Named):
    color: str = Field(pattern=r"^#[0-9a-fA-F]{6}$")
    node_ids: list[str]


class RoutePatch(BaseModel):
    title: str | None = Field(default=None, min_length=1)
    color: str | None = Field(default=None, pattern=r"^#[0-9a-fA-F]{6}$")
    node_ids: list[str] | None = None


class Note(Named):
    body_md: str = ""
    node_id: str | None = None


class NotePatch(BaseModel):
    title: str | None = Field(default=None, min_length=1)
    body_md: str | None = None
    node_id: str | None = None
    is_favorite: bool | None = None
