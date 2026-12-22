from dataclasses import dataclass
from typing import Annotated

from pydantic import BaseModel, Field, StringConstraints


@dataclass
class ToolArtifact:
    name: str
    mime_type: str
    data: dict


@dataclass
class ToolResult:
    summary: dict
    artifact: ToolArtifact | None = None


class Named(BaseModel):
    title: str = Field(min_length=1)


class LibraryLocation(BaseModel):
    folder: str = ""


class LibraryFolder(LibraryLocation):
    name: str = Field(min_length=1, max_length=120)


class Partner(BaseModel):
    name: str = Field(min_length=1)
    personality: str = ""
    tone: str = ""
    speaking_style: str = ""
    avatar_url: str | None = Field(default=None, max_length=1_500_000,
                                   pattern=r"^data:image/(png|jpeg|webp|gif);base64,")


class PartnerPatch(BaseModel):
    name: str | None = Field(default=None, min_length=1)
    personality: str | None = None
    tone: str | None = None
    speaking_style: str | None = None
    avatar_url: str | None = Field(default=None, max_length=1_500_000,
                                   pattern=r"^data:image/(png|jpeg|webp|gif);base64,")


class TopicPatch(BaseModel):
    title: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1)] | None = None
    active_route_id: str | None = None
    pack_ids: list[str] | None = None


ConversationTitle = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=100)]


class ConversationCreate(BaseModel):
    title: ConversationTitle | None = None


class ConversationRename(BaseModel):
    title: ConversationTitle


class SendMessage(BaseModel):
    content: str = ""
    file_ids: list[str] = Field(default_factory=list)


class Item(BaseModel):
    id: str = Field(min_length=1)
    content: str = Field(min_length=1)
    mastery: float = Field(default=0, ge=0, le=1)


class Node(Named):
    parent_node_id: str | None = None
    difficulty: int | None = Field(default=None, ge=1, le=5)
    items: list[Item] = Field(default_factory=list)


class NodePatch(BaseModel):
    parent_node_id: str | None = None
    difficulty: int | None = Field(default=None, ge=1, le=5)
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
