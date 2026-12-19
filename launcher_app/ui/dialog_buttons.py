"""Qt Widgets-free replacements for QMessageBox.StandardButton flags.

The numeric values intentionally match Qt's QMessageBox.StandardButton so
callers and tests can still compare them with legacy enum values.
"""
from enum import IntFlag


class StandardButton(IntFlag):
    NoButton = 0x0
    Ok = 0x400
    Save = 0x800
    SaveAll = 0x1000
    Open = 0x2000
    Yes = 0x4000
    YesToAll = 0x8000
    No = 0x10000
    NoToAll = 0x20000
    Abort = 0x40000
    Retry = 0x80000
    Ignore = 0x100000
    Close = 0x200000
    Cancel = 0x400000
    Discard = 0x800000
    Help = 0x1000000
    Apply = 0x2000000
    Reset = 0x4000000
    RestoreDefaults = 0x8000000
