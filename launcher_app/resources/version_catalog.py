"""Minecraft manifest grouping shared by native Qt Quick version pickers."""
from bisect import bisect_right
from datetime import datetime


# 黄金版本:模组生态最活跃的经典版本(灵感 #1,静态列表版)。
# 经典版本几乎不再变动,没必要实时统计;以后想加版本直接往这里添一行。
GOLDEN_VERSIONS = {
    "1.7.10", "1.8.9", "1.12.2", "1.16.5",
    "1.18.2", "1.19.2", "1.20.1", "1.21.1",
}


# 大版本划分规则(配着例子看更好懂):
#   旧体系(第一段是 1):"1.21.4" → "1.21"(取前两段)
#   新体系(26 起,如 26.2):"26.2" → "26"(只取第一段,整个 26.x 算一个大版本)
#   "26.3-snapshot-9" → 去掉 "-snapshot-9" 后缀 → "26"
#   "25w14a"          → 不是数字版本号,返回 None,交给时间映射处理
def major_version(version_id: str) -> str | None:
    base = version_id.split("-")[0]
    parts = base.split(".")
    if len(parts) >= 2 and all(part.isdigit() for part in parts[:2]):
        if parts[0] == "1":
            return ".".join(parts[:2])
        return parts[0]
    return None


def version_groups(manifest):
    """Return major release/snapshot buckets, ancient versions and April Fools rows."""
    april_fools = [version for version in manifest["versions"]
                   if version.get("releaseTime", "")[5:10] == "04-01"
                   and version["type"] != "release"]

    # 周快照本身没有数字大版本,按时间归入它预览的下一个正式版。
    releases_sorted = sorted(
        (version for version in manifest["versions"] if version["type"] == "release"),
        key=lambda version: datetime.fromisoformat(version["releaseTime"]),
    )
    release_times = [datetime.fromisoformat(version["releaseTime"])
                     for version in releases_sorted]
    april_ids = {version["id"] for version in april_fools}
    majors = {}
    ancients = []
    for version in manifest["versions"]:
        if version["id"] in april_ids:
            continue
        version_type = version["type"]
        if version_type in ("release", "snapshot"):
            major = major_version(version["id"])
            if major is None:
                index = bisect_right(
                    release_times, datetime.fromisoformat(version["releaseTime"]))
                major = (major_version(
                    releases_sorted[min(index, len(releases_sorted) - 1)]["id"])
                    if releases_sorted else "预览版")
            bucket = majors.setdefault(major, {"release": [], "snapshot": []})
            bucket[version_type].append(version)
        else:
            ancients.append(version)
    return majors, ancients, april_fools


def recommended_version(major: str, release_list: list) -> str:
    """Prefer a golden release in this major bucket, otherwise its newest release."""
    for version in release_list:
        if version["id"] in GOLDEN_VERSIONS:
            return version["id"]
    return release_list[0]["id"] if release_list else ""
