"""The math package uses the same plot and attachment structure on both platforms."""
from dataclasses import dataclass, field, replace

from .physics_core import Curve, Plot, Result

MATH_MIME = "application/vnd.yumestudy.math+json"


@dataclass
class Marker:
    label: str
    x: float
    y: float
    open: bool = False


@dataclass
class MathPlot(Plot):
    markers: list[Marker] = field(default_factory=list)
    vertical_lines: list[float] = field(default_factory=list)
    discrete: bool = False
    title: str = ""
    regions: list[Curve] = field(default_factory=list)
    arrows: list[Curve] = field(default_factory=list)
    stems: bool = False


Coordinates3D = tuple[float, float, float]


@dataclass
class SpatialPath:
    label: str
    points: list[Coordinates3D]
    arrow: bool = False


@dataclass
class SpatialFace:
    label: str
    points: list[Coordinates3D]
    translucent: bool = False


def project_3d(point):
    x, y, z = point
    return x + .48*y, z + .34*y


@dataclass
class SpatialFigure:
    paths: list[SpatialPath] = field(default_factory=list)
    faces: list[SpatialFace] = field(default_factory=list)
    points: list[tuple[str, Coordinates3D]] = field(default_factory=list)

    def plot(self):
        curves = [Curve(path.label, [project_3d(p) for p in path.points]) for path in self.paths]
        markers = [Marker(label, *project_3d(point)) for label, point in self.points]
        return MathPlot("投影横轴", "投影纵轴", curves, True, markers=markers)


@dataclass
class SpatialResult(Result):
    spatial_figure: SpatialFigure | None = None


def attachment(result, title):
    result = result.tool_result(title)
    return replace(result, artifact=replace(result.artifact, mime_type=MATH_MIME))
