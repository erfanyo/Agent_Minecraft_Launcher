from PySide6.QtCore import Qt, QRect, QRectF, QPoint, QSizeF, Signal
from math import floor, ceil
from PySide6.QtGui import QColor, QPainter, QPen, QRegion
from .surface import SkinSurface
from .layout import template, mirror
from .regions import regions


class Overview(SkinSurface):
    """Full atlas navigator with a draggable viewport."""
    def __init__(self, canvas):
        super().__init__()
        self.canvas = canvas
        canvas.viewChanged.connect(self.update)
        canvas.changed.connect(self.update)

    def draw(self, p):
        p.fillRect(self.boundingRect(), QColor('#57636d'))
        p.scale(self.width()/64, self.height()/64)
        p.drawImage(0, 0, self.canvas.image)
        p.setPen(QPen(QColor('#65caff'), 1.3))
        p.drawRect(self.canvas.viewport)

    def mousePressEvent(self, event):
        self.navigate(event)

    def mouseMoveEvent(self, event):
        self.navigate(event)

    def navigate(self, event):
        if event.buttons() & Qt.LeftButton:
            self.canvas.center_view(QPoint(int(event.position().x()*64/self.width()),
                                           int(event.position().y()*64/self.height())))


class Canvas(SkinSurface):
    changed=Signal()
    viewChanged=Signal()
    picked=Signal(QColor)
    def __init__(self):
        super().__init__()
        self.image=template()
        self.color=QColor('#527e91')
        self.tool='brush'
        self.mirrored=self.slim=False
        self.visible_parts=set(range(6))
        self.grid=False
        self.guides=True
        self.numbered=False
        self.selected=set(range(1,73))
        self.viewport=QRectF(0,0,64,64)
        self.history=[]
        self.future=[]
        self.start=self.last=None
        self.setCursor(Qt.CrossCursor)
        self.rebuild_mask()

    def rebuild_mask(self):
        self.mask_region=QRegion()
        self.paint_region=QRegion()
        for r in regions(self.slim):
            if r.number in self.selected:
                self.mask_region |= QRegion(r.rect)
                if r.part in self.visible_parts:
                    self.paint_region |= QRegion(r.rect)

    def select(self, ids):
        self.selected=set(ids)
        self.rebuild_mask()
        if self.selected:
            self.center_view(self.mask_region.boundingRect().center())
        self.update()
        self.viewChanged.emit()

    def set_zoom(self, factor):
        center=self.viewport.center()
        side=64/factor
        self.viewport.setSize(QSizeF(side,side))
        self.center_view(center)

    def center_view(self, center):
        side=self.viewport.width()
        self.viewport.moveTo(max(0,min(64-side,center.x()-side/2)),
                             max(0,min(64-side,center.y()-side/2)))
        self.update()
        self.viewChanged.emit()

    def area(self):
        side=int(min(self.width(),self.height()))
        return QRect(int(self.width()-side)//2,int(self.height()-side)//2,side,side)

    def draw(self, p):
        area=self.area()
        p.setClipRect(area)
        cell=area.width()/self.viewport.width()
        p.translate(area.x()-self.viewport.x()*cell,area.y()-self.viewport.y()*cell)
        p.scale(cell,cell)
        for y in range(floor(self.viewport.top()/4),floor(self.viewport.bottom()/4)+1):
            for x in range(floor(self.viewport.left()/4),floor(self.viewport.right()/4)+1):
                p.fillRect(x*4,y*4,4,4,QColor('#75808a' if (x+y)%2 else '#89949c'))
        p.save()
        if len(self.visible_parts)<6:
            visible=QRegion()
            for region in regions(self.slim):
                if region.part in self.visible_parts:
                    visible |= QRegion(region.rect)
            p.setClipRegion(visible,Qt.IntersectClip)
        p.drawImage(0,0,self.image)
        p.restore()
        if len(self.selected)<72:
            p.save()
            p.setClipRegion(QRegion(self.viewport.toAlignedRect())-self.mask_region,Qt.IntersectClip)
            p.fillRect(self.viewport,QColor(15,18,23,155))
            p.restore()
        pen=QPen(QColor('#b4cad8'),1,Qt.DotLine)
        pen.setCosmetic(True)
        p.setPen(pen)
        font=p.font()
        font.setPixelSize(3)
        p.setFont(font)
        if self.grid and cell>=3:
            grid_pen=QPen(QColor(120,130,145,145),1)
            grid_pen.setCosmetic(True)
            p.setPen(grid_pen)
            for x in range(floor(self.viewport.left()),ceil(self.viewport.right())+1):
                p.drawLine(x,0,x,64)
            for y in range(floor(self.viewport.top()),ceil(self.viewport.bottom())+1):
                p.drawLine(0,y,64,y)
            p.setPen(pen)
        bounds={}
        for region in regions(self.slim):
            if region.part not in self.visible_parts:
                continue
            if region.number in self.selected:
                key=(region.part,region.layer)
                bounds[key]=bounds.get(key,QRect()).united(region.rect)
            if not self.viewport.intersects(QRectF(region.rect)):
                continue
            if self.numbered:
                p.fillRect(region.rect,QColor(0,0,0,145))
                p.drawText(region.rect,Qt.AlignCenter,str(region.number))
        if self.guides:
            for rect in bounds.values():
                p.drawRect(rect.toRectF())

    def record(self,old,previous_slim=None):
        if previous_slim is None:
            previous_slim=self.slim
        if old==self.image and previous_slim==self.slim:
            return
        self.history=(self.history+[(old,previous_slim)])[-64:]
        self.future.clear()
        self.notify()

    def replace(self,img,slim=None):
        previous_slim=self.slim
        if slim is not None:
            self.slim=slim
        old,self.image=self.image,img.copy()
        self.record(old,previous_slim)

    def notify(self):
        self.rebuild_mask()
        self.update()
        self.changed.emit()

    def undo(self):
        if self.history:
            self.future.append((self.image,self.slim))
            self.image,self.slim=self.history.pop()
            self.notify()

    def redo(self):
        if self.future:
            self.history.append((self.image,self.slim))
            self.image,self.slim=self.future.pop()
            self.notify()

    def pixel(self,event):
        area=self.area()
        pos=event.position().toPoint()
        if area.contains(pos):
            return QPoint(floor(self.viewport.x()+(pos.x()-area.x())*self.viewport.width()/area.width()),
                          floor(self.viewport.y()+(pos.y()-area.y())*self.viewport.height()/area.height()))

    def stroke(self,point):
        if point is None:
            self.last=None
            return
        previous=self.last or point
        dx,dy=point.x()-previous.x(),point.y()-previous.y()
        steps=max(1,abs(dx),abs(dy))
        value=0 if self.tool=='erase' else self.color.rgba()
        for i in range(steps+1):
            x,y=previous.x()+round(dx*i/steps),previous.y()+round(dy*i/steps)
            if not self.paint_region.contains(QPoint(x,y)):
                continue
            self.image.setPixel(x,y,value)
            if self.mirrored:
                partner=QPoint(*mirror(x,y,self.slim))
                if self.paint_region.contains(partner):
                    self.image.setPixel(partner,value)
        self.last=point
        self.notify()

    def mousePressEvent(self,event):
        pos=self.pixel(event)
        if event.button()!=Qt.LeftButton or pos is None:
            return
        if self.tool=='pick':
            self.picked.emit(self.image.pixelColor(pos))
        else:
            self.start=self.image.copy()
            self.last=None
            self.stroke(pos)

    def mouseMoveEvent(self,event):
        if self.start is not None:
            self.stroke(self.pixel(event))

    def mouseReleaseEvent(self,event):
        if self.start is not None:
            self.record(self.start)
            self.start=self.last=None
