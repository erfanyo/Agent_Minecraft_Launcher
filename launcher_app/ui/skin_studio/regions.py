"""Named atlas regions. IDs stay stable between classic and slim arm widths."""
from dataclasses import dataclass
from functools import lru_cache
from PySide6.QtCore import QRect
from .layout import faces, parts

PART_NAMES = ('头部','躯干','右臂','左臂','右腿','左腿')
LAYER_NAMES = ('基础层','外层')
FACE_NAMES = {'front':'正面','side1':'右侧','back':'背面','side2':'左侧','top':'顶部','bottom':'底部'}

@dataclass(frozen=True)
class Region:
    number: int
    part: int
    layer: int
    face: str
    rect: QRect

@lru_cache(maxsize=2)
def regions(slim):
    result = []
    for part, (_, size, _, base, outer) in enumerate(parts(slim)):
        for layer, origin in enumerate((base, outer)):
            rects = faces(size, origin)
            for face in FACE_NAMES:
                result.append(Region(len(result)+1, part, layer, face, rects[face]))
    return tuple(result)
