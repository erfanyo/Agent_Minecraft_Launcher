from pathlib import Path
from PySide6.QtCore import QStandardPaths, QUrl
from launcher_app.core.i18n import t
from settings import load_settings
from . import presets
from .regions import PART_NAMES


LABELS = {'tools': {'back': '返回',
           'atlas': '展开图绘制',
           'model': '模型绘制',
           'brush': '画笔',
           'erase': '橡皮擦',
           'mirror': '镜像画笔',
           'undo': '撤销',
           'redo': '重做',
           'classic': '经典手臂',
           'slim': '纤细手臂'},
 'regions': {'edit': '绘图区域',
             'show': '展示区域',
             'grid': '显示网格',
             'guides': '显示区域框',
             'identify': '标记各面',
             'atlas': '展开图缩放',
             'preview': '预览缩放'},
 'preview': {'lookup': '按玩家名预览',
             'javaName': 'Java 版玩家名',
             'mine': '我的皮肤',
             'compare': '并排对照',
             'model': '3D 模型',
             'views': '三视图',
             'outer': '外层',
             'stand': '站立',
             'walk': '走路',
             'wave': '挥手'},
 'guide': {'previous': '上一步', 'next': '下一步', 'finish': '完成', 'skip': '跳过'},
 'importLabels': {'open': '导入',
                  'png': '打开皮肤 PNG',
                  'accounts': '正版账号皮肤',
                  'presets': '角色预设',
                  'classic': '经典手臂',
                  'slim': '纤细手臂',
                  'empty': '尚未添加正版账号',
                  'references': '导入参考图（可依次选择正面、侧面、背面）',
                  'exportPng': '导出 PNG',
                  'upload': '上传皮肤'},
 'labels': {'swatch': '颜色',
            'dropper': '取色器',
            'screen': '屏幕取色',
            'lookup': '按玩家名预览',
            'copy': '复制到画布',
            'backPreview': '返回我的预览',
            'references': '导入参考图',
            'clearRefs': '清除参考',
            'replay': '新手引导',
            'exportPng': '导出 PNG',
            'publish': '导出并上传正版账号',
            'hint': '点击模型选择部位，拖动缩略图移动视口。'}}


def scene_config():
    directory = QStandardPaths.writableLocation(QStandardPaths.DownloadLocation)
    config = {group: {key: t(label) for key, label in items.items()} for group, items in LABELS.items()}
    config.update(parts=[t(part) for part in PART_NAMES], presets=list(presets.NAMES),
                  defaultExport=QUrl.fromLocalFile(str(Path(directory) / "skin.png")),
                  firstVisit="skin_studio_guide" not in load_settings().get("dismissed_notices", []))
    config["steps"] = [
            t("先试一笔：在左侧选颜色，然后在展开图上点击或拖动画笔。画错了可以撤销。", "Pick a color on the left, then click or drag on the unfolded skin. Undo will take back a stroke."),
            t("只画一个部位时，在「绘图区域」保留它；「展示区域」控制模型里能看到哪些部位。", "Leave a single part enabled in the drawing region to edit just that part. The display region controls which parts you see."),
            t("点顶部的立方体切到模型绘制。左键画，右键拖动转身，滚轮缩放。打开「外层」可以画帽子或外套。", "Choose the cube above to paint on the model. Left-click to paint, right-drag to rotate and scroll to zoom. Turn on the outer layer for hats or jackets."),
            t("在右侧切到三视图检查正面、侧面和背面。满意后点右下角「导出 PNG」，就能保存或分享皮肤。", "Use the three-view preview to check the front, side and back. Choose Export PNG at the bottom right to save or share your skin."),
        ]
    return config
