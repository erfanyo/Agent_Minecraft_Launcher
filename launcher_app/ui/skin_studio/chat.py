"""A small, non-executable drawing format for text-only chat models."""
import json
import re
from PySide6.QtGui import QColor, QPainter
from PySide6.QtCore import Qt
from .layout import parts

def grid(image,side):
    sample=image.scaled(side,side,Qt.KeepAspectRatio,Qt.SmoothTransformation)
    palette={}
    rows=[]
    for y in range(sample.height()):
        row=[]
        for x in range(sample.width()):
            c=sample.pixelColor(x,y)
            key=c.name() if c.alpha()>96 else '-'
            if key not in palette:
                palette[key]=len(palette)
            row.append(str(palette[key]))
        rows.append(','.join(row))
    return json.dumps({'palette':list(palette),'rows':rows},ensure_ascii=False,separators=(',',':'))

def prompt(question,canvas,refs):
    layout=[(name,size,base,overlay) for name,size,_,base,overlay in parts(canvas.slim)]
    return (f'玩家正在画 Java 版 Minecraft 皮肤。需求：{question}\n当前画笔：{canvas.color.name()}。'
            '如果只问配色，请给几个十六进制色值并解释。如果要求画皮肤，请用像素矩形拼出设计，'
            '输出一个 JSON 代码块 {"rects":[[x,y,width,height,"#RRGGBB"]]}，transparent 表示擦除。'
            '左上角是(0,0)，画布64×64。顺序覆盖，不动未指定区域。'
            f'各部位(名称,宽高深,基础层原点,外层原点)：{layout}。'
            '每个原点下方从左到右依次是右侧、前、左侧、背面，上方是顶和底。'
            f'当前贴图缩略色表和行：{grid(canvas.image,24)}。'
            + ''.join(f'\n参考图{i+1}（按导入顺序）：{grid(img,20)}' for i,img in enumerate(refs)))

def apply_reply(image,text):
    blocks=re.findall(r'```(?:json)?\s*(\{.*?\})\s*```',text,re.S|re.I)
    obj=json.loads(blocks[-1] if blocks else text.strip())
    ops=obj['rects']
    if not isinstance(ops,list) or not 0<len(ops)<=4096:
        raise ValueError('绘制指令数量无效')
    result=image.copy()
    p=QPainter(result)
    p.setCompositionMode(QPainter.CompositionMode_Source)
    try:
        for x,y,w,h,color in ops:
            if not all(type(v) is int for v in (x,y,w,h)) or min(x,y)<0 or min(w,h)<1 or x+w>64 or y+h>64:
                raise ValueError('绘制区域超出贴图')
            if not isinstance(color,str) or not re.fullmatch(r'#[0-9a-fA-F]{6}|transparent',color):
                raise ValueError('颜色格式无效')
            p.fillRect(x,y,w,h,QColor(color))
    finally:
        p.end()
    return result
