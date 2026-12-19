"""Collection and QML-row shaping for the embedded recent-screenshot picker."""
import os

from launcher_app.ai.assistant_ui import (
    collect_screenshots,
    recent_screenshot_entries,
    screenshot_hint,
)
from launcher_app.core.i18n import t


def write_file(path, mtime):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(b"image-bytes")
    os.utime(path, (mtime, mtime))
    return path


def test_collect_orders_base_and_version_screenshots_newest_first(tmp_path):
    game = tmp_path / "game"
    old = write_file(game / "screenshots" / "old.PNG", 1_700_000_000)
    versioned = write_file(game / "versions" / "demo" / "screenshots" / "mid.JPG", 1_700_000_100)
    newest = write_file(game / "screenshots" / "new.jpeg", 1_700_000_200)
    write_file(game / "screenshots" / "notes.txt", 1_700_000_300)
    (game / "versions" / "empty" / "screenshots").mkdir(parents=True)
    write_file(game / "versions" / "not-a-dir", 1_700_000_400)

    assert collect_screenshots(str(game)) == [str(newest), str(versioned), str(old)]


def test_collect_limits_after_sorting_across_directories(tmp_path):
    game = tmp_path / "game"
    paths = []
    for index in range(20):
        paths.append(write_file(game / "screenshots" / f"base-{index:02d}.png", 1_700_000_000 + index))
    for index in range(15):
        paths.append(write_file(game / "versions" / "demo" / "screenshots" / f"demo-{index:02d}.png",
                                1_700_001_000 + index))
    newest = sorted(paths, key=lambda path: path.stat().st_mtime, reverse=True)[:30]

    collected = collect_screenshots(str(game))
    assert len(collected) == 30
    assert collected == [str(path) for path in newest]
    assert collect_screenshots(str(tmp_path / "missing")) == []


def test_recent_entries_keep_paths_in_controller_and_align_rows(tmp_path):
    game = tmp_path / "game"
    first = write_file(game / "screenshots" / "newest.png", 1_700_000_200)
    second = write_file(game / "versions" / "demo" / "screenshots" / "older.png", 1_700_000_100)

    rows, paths = recent_screenshot_entries(str(game))
    assert paths == [str(first), str(second)]
    assert [row["name"] for row in rows] == ["newest.png", "older.png"]
    assert all(set(row) == {"url", "name", "date"} for row in rows)
    assert all("path" not in row for row in rows)
    assert rows[0]["url"].startswith("file:")
    assert rows[0]["date"] and rows[1]["date"]


def test_screenshot_hint_switches_between_found_and_empty():
    assert screenshot_hint(0) == t('还没有截图。游戏里按 F2 截图后会自动存到 .minecraft 里(启动器会自动找到)。')
    assert screenshot_hint(3) == t('共找到最近 {v0} 张截图:双击添加,或选中多张点[添加]').format(v0=3)
