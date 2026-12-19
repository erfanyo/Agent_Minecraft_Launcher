"""Minecraft UV layout shared by the editor, mirror brush and preview."""
from pathlib import Path
from PySide6.QtCore import QRect
from PySide6.QtGui import QImage, QPainter

def parts(slim=False):
    a = 3 if slim else 4
    # Name, width/height/depth, center (screen right/down/towards viewer), UV origins
    return [
        ("head", (8,8,8), (0,-12,0), (0,0), (32,0)),
        ("body", (8,12,4), (0,-2,0), (16,16), (16,32)),
        ("right_arm", (a,12,4), (-4-a/2,-2,0), (40,16), (40,32)),
        ("left_arm", (a,12,4), (4+a/2,-2,0), (32,48), (48,48)),
        ("right_leg", (4,12,4), (-2,10,0), (0,16), (0,32)),
        ("left_leg", (4,12,4), (2,10,0), (16,48), (0,48))]

def faces(size, origin):
    w,h,d = size
    x,y = origin
    return dict(side1=QRect(x,y+d,d,h), front=QRect(x+d,y+d,w,h),
                side2=QRect(x+d+w,y+d,d,h), back=QRect(x+d+w+d,y+d,w,h),
                top=QRect(x+d,y,w,d), bottom=QRect(x+d+w,y,w,d))

def mirror(x,y,slim=False):
    layout = parts(slim)
    for i, (_, size, _, base, outer) in enumerate(layout):
        for layer, origin in enumerate((base,outer)):
            for face,r in faces(size,origin).items():
                if r.contains(x,y):
                    partner = layout[(0,1,3,2,5,4)[i]]
                    target = faces(partner[1],partner[3+layer])[{'side1':'side2','side2':'side1'}.get(face,face)]
                    return target.right()-(x-r.x()), target.y()+y-r.y()
    return x,y

def template():
    """Start each document from the bundled classic-arm er_fan_yo skin."""
    return normalize(QImage(str(Path(__file__).with_name('er_fan_yo.png'))))

def normalize(img):
    if img.width()!=64 or img.height() not in (32,64):
        raise ValueError("请选择 64×64 或旧版 64×32 的 Java 皮肤 PNG")
    if img.height()==64:
        return img.convertToFormat(QImage.Format_ARGB32)
    result=QImage(64,64,QImage.Format_ARGB32)
    result.fill(0)
    p=QPainter(result)
    p.drawImage(0,0,img)
    p.end()
    for _,size,_,base,_ in (parts()[2],parts()[4]):
        for r in faces(size,base).values():
            for x in range(r.left(),r.right()+1):
                for y in range(r.top(),r.bottom()+1):
                    result.setPixel(*mirror(x,y), img.pixel(x,y))
    return result
