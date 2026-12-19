"""Orthographic, nearest-neighbour textured skin preview using Qt's painter."""
import math
from PySide6.QtCore import QPoint, QPointF, QRectF, Qt, QTimer, Signal
from PySide6.QtGui import QGuiApplication, QColor, QPainter, QTransform, QPolygonF, QPen
from .surface import SkinSurface
from .layout import parts, faces
from .regions import regions
from launcher_app.core.i18n import t

QUADS = {
    'front': ((-1,-1,1),(1,-1,1),(-1,1,1)),
    'back': ((1,-1,-1),(-1,-1,-1),(1,1,-1)),
    'side1': ((-1,-1,-1),(-1,-1,1),(-1,1,-1)),
    'side2': ((1,-1,1),(1,-1,-1),(1,1,1)),
    'top': ((-1,-1,-1),(1,-1,-1),(-1,-1,1)),
    'bottom': ((-1,1,1),(1,1,1),(-1,1,-1))}

class Preview(SkinSurface):
    faceClicked = Signal(int)
    zoomChanged = Signal(float)
    def __init__(self, canvas):
        super().__init__()
        self.canvas=canvas
        self.hit_faces=[]
        self.caption=""
        self.pressed=None
        self.shaded = {}
        self.texture_key = None
        self.reference=None
        self.slim=False
        self.outer=False
        self.editable=False
        self.zoom=1.0
        self.visible_parts=set(range(6))
        self.previous_face=None
        self.painting=False
        self.reset_camera()
        self.three_views=False
        self.pose=self.frame=0
        self.timer=QTimer(self,interval=40)
        self.timer.timeout.connect(self.advance)
        self.visibleChanged.connect(lambda: self.set_pose(self.pose))
        self.setCursor(Qt.OpenHandCursor)

    def reset_camera(self):
        self.yaw,self.pitch=-0.18,0.08

    def advance(self):
        if self.painting:
            return
        self.frame+=0.15
        self.update()

    def set_pose(self,pose):
        self.pose=pose
        if pose and self.isVisible():
            self.timer.start()
        else:
            self.timer.stop()
        self.update()

    def face_at(self, pos):
        for polygon, number in reversed(self.hit_faces):
            if self.hit_clips[id(polygon)].contains(pos) and polygon.containsPoint(pos,Qt.OddEvenFill):
                return polygon, regions(self.slim)[number-1]
        return None

    def paint_at(self, pos):
        hit=self.face_at(pos)
        if hit is None:
            self.canvas.last=self.previous_face=None
            return
        polygon,region=hit
        # Orthographic projection is affine. Invert the two screen-space
        # edge vectors to recover the precise texel on this posed face.
        u=polygon[1]-polygon[0]
        v=polygon[3]-polygon[0]
        d=pos-polygon[0]
        det=u.x()*v.y()-u.y()*v.x()
        fx=(d.x()*v.y()-d.y()*v.x())/det
        fy=(u.x()*d.y()-u.y()*d.x())/det
        r=region.rect
        pixel=QPoint(r.x()+min(r.width()-1,max(0,int(fx*r.width()))),
                     r.y()+min(r.height()-1,max(0,int(fy*r.height()))))
        if self.previous_face!=region.number:
            self.canvas.last=None
        self.previous_face=region.number
        if self.canvas.tool=='pick':
            self.canvas.picked.emit(self.canvas.image.pixelColor(pixel))
        else:
            self.canvas.stroke(pixel)

    def mousePressEvent(self,event):
        self.last=event.position()
        self.pressed=event.position()
        if self.editable and event.button()==Qt.LeftButton:
            self.previous_face=self.canvas.last=None
            if self.canvas.tool!='pick':
                self.painting=True
                self.canvas.start=self.canvas.image.copy()
            self.paint_at(event.position())
        else:
            self.setCursor(Qt.ClosedHandCursor)

    def mouseReleaseEvent(self,event):
        if event.button()==Qt.LeftButton:
            if self.painting:
                self.canvas.record(self.canvas.start)
                self.canvas.start=self.canvas.last=None
                self.painting=False
            elif not self.editable and self.pressed is not None and (event.position()-self.pressed).manhattanLength()<4:
                hit=self.face_at(event.position())
                if hit:
                    self.faceClicked.emit(hit[1].number)
        self.pressed=None
        self.setCursor(Qt.CrossCursor if self.editable else Qt.OpenHandCursor)

    def mouseMoveEvent(self,event):
        if self.painting and event.buttons() & Qt.LeftButton:
            self.paint_at(event.position())
            return
        rotate=Qt.RightButton if self.editable else Qt.LeftButton|Qt.RightButton
        if not self.three_views and event.buttons() & rotate:
            delta=event.position()-self.last
            self.last=event.position()
            self.yaw+=delta.x()*0.015
            self.pitch=max(-1.57,min(1.57,self.pitch+delta.y()*0.015))
            self.update()

    def wheelEvent(self,event):
        if self.three_views:
            return super().wheelEvent(event)
        delta=event.pixelDelta().y() or event.angleDelta().y()
        self.zoom=max(0.4,min(6.0,self.zoom*1.18**max(-5,min(5,delta/120))))
        self.zoomChanged.emit(self.zoom)
        self.update()
        event.accept()

    def draw(self, painter):
        img=self.reference if self.reference is not None else self.canvas.image
        if self.texture_key != (img.cacheKey(),self.slim):
            self.texture_key = (img.cacheKey(),self.slim)
            self.shaded = {0: img.copy()}
            for darkness in (18, 38, 55):
                sheet = img.copy()
                tint = QPainter(sheet)
                tint.setCompositionMode(QPainter.CompositionMode_SourceAtop)
                tint.fillRect(sheet.rect(), QColor(0, 0, 0, darkness))
                tint.end()
                self.shaded[darkness] = sheet
        self.hit_faces.clear()
        self.hit_clips={}
        angles=(0,math.pi/2,math.pi) if self.three_views else (self.yaw,)
        width=self.width()/len(angles)
        for index,yaw in enumerate(angles):
            rect=QRectF(index*width,0,width,self.height())
            self.draw_model(painter,rect,yaw,0 if self.three_views else self.pitch)
            if self.three_views:
                painter.setPen(QGuiApplication.palette().windowText().color())
                painter.drawText(rect.adjusted(0,0,0,-4),Qt.AlignBottom|Qt.AlignHCenter,
                                 t(("正面","侧面","背面")[index]))
        if self.caption:
            painter.setPen(QGuiApplication.palette().windowText().color())
            painter.drawText(self.boundingRect(),Qt.AlignTop|Qt.AlignHCenter,self.caption)

    def draw_model(self,p,rect,yaw,pitch):
        layout=parts(self.slim)
        if not self.visible_parts:
            return
        visible=[layout[i] for i in self.visible_parts]
        low=[min(part[2][axis]-part[1][axis]/2 for part in visible) for axis in range(3)]
        high=[max(part[2][axis]+part[1][axis]/2 for part in visible) for axis in range(3)]
        pivot=[(a+b)/2 for a,b in zip(low,high)]
        span=max(high[0]-low[0],high[2]-low[2])
        scale=min(rect.width()/(span+6),rect.height()/(high[1]-low[1]+6))*self.zoom
        cy,sy=math.cos(yaw),math.sin(yaw)
        cp,sp=math.cos(pitch),math.sin(pitch)
        center_px=rect.center()
        numbers={(r.part,r.layer,r.face):r.number for r in regions(self.slim)}
        surfaces=[]
        for i,(_,size,center,base,overlay) in enumerate(layout):
            if i not in self.visible_parts:
                continue
            swing=0
            if self.pose==1 and i>=2:
                swing=math.sin(self.frame)*0.65*(1,-1,-1,1)[i-2]
            if self.pose==2 and i==2:
                swing=1.7+0.35*math.sin(self.frame)
            for layer,origin in enumerate((base,overlay) if self.outer else (base,)):
                inflate=(0.5 if i==0 else 0.25)*layer
                for name,uv in faces(size,origin).items():
                    points=[]
                    for signs in QUADS[name]:
                        x,y,z=[s*(length/2+inflate) for s,length in zip(signs,size)]
                        if swing:
                            y+=size[1]/2
                            y,z=y*math.cos(swing)-z*math.sin(swing)-size[1]/2,y*math.sin(swing)+z*math.cos(swing)
                        x,y,z=x+center[0]-pivot[0],y+center[1]-pivot[1],z+center[2]-pivot[2]
                        x,z=x*cy+z*sy,-x*sy+z*cy
                        y,z=y*cp+z*sp,-y*sp+z*cp
                        points.append((QPointF(center_px.x()+x*scale,center_px.y()+y*scale),z))
                    (a,_),(b,zb),(c,zc)=points
                    u,v=b-a,c-a
                    if u.x()*v.y()-v.x()*u.y()>0.001:
                        shade = {"top": 0, "front": 18, "side1": 38, "side2": 38, "back": 38, "bottom": 55}[name]
                        surfaces.append(((zb+zc)/2,uv,a,u,v,shade,numbers[i,layer,name]))
        if not surfaces:
            return
        # Center the posed, rotated silhouette in this view's logical coordinates.
        bounds = QRectF()
        for _, _, a, u, v, _, _ in surfaces:
            bounds = bounds.united(QPolygonF([a, a + u, a + u + v, a + v]).boundingRect())
        offset = rect.center() - bounds.center()
        p.save()
        p.setClipRect(rect,Qt.IntersectClip)
        # Qt Quick can supply a logical-to-texture transform on high-DPI screens.
        # Keep it for painting while hit polygons stay in local mouse coordinates.
        logical_to_texture = p.worldTransform()
        for _,uv,a,u,v,shade,number in sorted(surfaces,key=lambda s:s[0]):
            a = a + offset
            face_to_logical = QTransform(u.x()/uv.width(), u.y()/uv.width(),
                                         v.x()/uv.height(), v.y()/uv.height(), a.x(), a.y())
            p.setWorldTransform(face_to_logical * logical_to_texture)
            region=regions(self.slim)[number-1]
            p.drawImage(QRectF(0,0,uv.width(),uv.height()),self.shaded[shade],QRectF(uv))
            if self.canvas.grid and region.layer==int(self.outer) and min(u.manhattanLength()/uv.width(),v.manhattanLength()/uv.height())>=3:
                grid_pen=QPen(QColor(120,130,145,145),1)
                grid_pen.setCosmetic(True)
                p.setPen(grid_pen)
                for x in range(uv.width()+1):
                    p.drawLine(x,0,x,uv.height())
                for y in range(uv.height()+1):
                    p.drawLine(0,y,uv.width(),y)
            if region.layer == int(self.outer):
                polygon=QPolygonF([a,a+u,a+u+v,a+v])
                self.hit_faces.append((polygon,number))
                self.hit_clips[id(polygon)]=rect
            if self.canvas.guides and len(self.canvas.selected)<72 and number in self.canvas.selected:
                pen=QPen(QColor('#69ceff'),2)
                pen.setCosmetic(True)
                p.setPen(pen)
                p.drawRect(QRectF(0,0,uv.width(),uv.height()))
            # Base and outer faces occupy the same screen space. Label the
            # visible silhouette once, preferring the selected edit layer.
            if self.canvas.numbered and (region.layer or not self.outer):
                base=number-6 if region.layer else number
                label=str(number if region.layer and number in self.canvas.selected and base not in self.canvas.selected else base)
                target=QRectF(0,0,uv.width(),uv.height())
                p.fillRect(target,QColor(10,15,20,185))
                p.setPen(Qt.white)
                font=p.font()
                font.setPixelSize(2 if uv.width()<6 else 3)
                p.setFont(font)
                p.drawText(target,Qt.AlignCenter,label)
        p.restore()
