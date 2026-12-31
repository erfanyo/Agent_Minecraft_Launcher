"""Qt Quick Minecraft version picker with lazily expanded version groups."""
from PySide6.QtCore import QObject, Signal
from launcher_app.resources.version_catalog import GOLDEN_VERSIONS, recommended_version, version_groups


class InstallVersionPicker(QObject):
    selected = Signal(str)

    def __init__(self, form, host):
        super().__init__(host)
        self.host = host
        self.form = form
        self.groups = {}
        self.expanded = set()
        self.selected_version = ''
        self.rows = []
        self.form.toggle.connect(self.toggle)
        self.form.choose.connect(self.choose)

    def populate(self, manifest):
        majors, ancient, april = version_groups(manifest)
        self.groups = {}
        for major, bucket in majors.items():
            self.groups[(major,)] = (major + '.xx', bucket['release'],
                                     dict(__major__=major, recommended=recommended_version(major, bucket['release'])))
            if bucket['snapshot']:
                self.groups[(major, 'snapshot')] = ('预览版', bucket['snapshot'], {})
        self.groups[('ancient',)] = (f'远古版本(alpha/beta, {len(ancient)} 个)', ancient, {})
        if april:
            self.groups[('april',)] = (f'愚人节版本({len(april)} 个)', april, {})
        self.expanded.clear()
        self.refresh()

    def refresh(self):
        rows = []
        for path, (label, versions, data) in self.groups.items():
            if len(path) > 1 and path[:-1] not in self.expanded:
                continue
            opened = path in self.expanded
            in_selected = bool(self.selected_version and any(v.get('id') == self.selected_version for v in versions))
            rows.append(dict(label=label, depth=len(path)-1, group=True, open=opened,
                             month='', recommended=data.get('recommended', '') if isinstance(data, dict) else '',
                             chosenVersion=self.selected_version if in_selected else '',
                             selected=in_selected,
                             path=path, data=data))
            if opened:
                for version in versions:
                    name = version['id']
                    star = ' 🏅' if name in GOLDEN_VERSIONS else ''
                    rows.append(dict(label=f"{name}  ({version['type']}){star}", month=version.get('releaseTime', '')[:7],
                                     depth=len(path), group=False, open=False, selected=(name == self.selected_version), data=version))
        self.rows = rows
        self.form.setProperty('rows', [{k: v for k, v in row.items() if k not in ('path', 'data')} for row in rows])

    def toggle(self, index):
        if 0 <= index < len(self.rows) and self.rows[index]['group']:
            self.expanded.symmetric_difference_update([self.rows[index]['path']])
            self.refresh()

    def choose(self, index):
        if not 0 <= index < len(self.rows):
            return
        data = self.rows[index]['data']
        value = data.get('id') or data.get('recommended')
        if value:
            self.selected_version = value
            self.expanded.clear()
            self.refresh()
            self.selected.emit(value)
        else:
            self.toggle(index)

    def data_at(self, pos):
        pt = self.form.mapFromScene(self.host.mapFromGlobal(pos))
        i = self.form.hit(pt.x(), pt.y())
        return self.rows[i]['data'] if 0 <= i < len(self.rows) else None

    def guide_rect(self, name):
        for path, (label, versions, _) in self.groups.items():
            is_group = label == name
            if not is_group and not any(v['id'] == name for v in versions):
                continue
            self.expanded.update(path[:i] for i in range(1, len(path) + (0 if is_group else 1)))
            self.refresh()
            for i, row in enumerate(self.rows):
                if row.get('path') == path and is_group or row['data'].get('id') == name:
                    return self.form.mapRectToScene(self.form.bounds(i)).toAlignedRect()
        return self.form.mapRectToScene(self.form.boundingRect()).toAlignedRect()
