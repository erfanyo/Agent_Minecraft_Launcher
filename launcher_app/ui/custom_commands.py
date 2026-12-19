"""Bind an instance's existing command file to its Qt Quick editor."""
import json

from launcher_app.instances.instance_metadata import atomic_json


def connect_commands(root, directory, instance):
    path = directory / ".bridge" / "custom_commands.json"

    def read():
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
        except FileNotFoundError:
            return {"instance": instance, "commands": []}
        if not isinstance(data, dict) or not isinstance(data.get("commands"), list):
            raise ValueError(str(path))
        return data

    def update(add=None, remove=None):
        try:
            data = read()
            rows = data["commands"]
            if add:
                rows.append(add)
            if remove:
                index, name, command = remove
                if not (0 <= index < len(rows) and rows[index].get("name") == name and rows[index].get("command") == command):
                    root.setProperty("commands", rows)
                    return
                rows.pop(index)
            if add or remove:
                path.parent.mkdir(parents=True, exist_ok=True)
                atomic_json(str(path), data)
            root.setProperty("commands", rows)
            root.setProperty("message", "")
            if add:
                root.added.emit()
        except (OSError, ValueError) as error:
            root.setProperty("message", str(error))

    root.add.connect(lambda name, body: update(add={"name": name.strip(), "command": body.strip()}) if name.strip() and body.strip() else None)
    root.remove.connect(lambda index, name, body: update(remove=(index, name, body)))
    update()
