"""Bounded text and incremental keyword search for the Qt Quick server console."""
from PySide6.QtCore import QObject, QTimer, Slot
from PySide6.QtGui import QTextCursor, QTextCharFormat, QSyntaxHighlighter, QColor
from PySide6.QtQuick import QQuickTextDocument
from launcher_app.core.i18n import t


class _Highlights(QSyntaxHighlighter):
    query = ''

    def highlightBlock(self, text):
        if not self.query:
            return
        import re
        fmt = QTextCharFormat()
        fmt.setBackground(QColor('#ffe082'))
        fmt.setForeground(QColor('#202020'))
        # Qt indexes UTF-16 code units, including on non-Windows hosts.
        offset = previous = 0
        for match in re.finditer(re.escape(self.query), text, re.IGNORECASE):
            offset += len(text[previous:match.start()].encode('utf-16-le')) // 2
            length = len(match.group().encode('utf-16-le')) // 2
            self.setFormat(offset, length, fmt)
            offset += length
            previous = match.end()


class ServerLog(QObject):
    def __init__(self, form, *, body_name='serverLogText', maximum_lines=20000):
        super().__init__(form)
        self.form = form
        self.body = form.findChild(QObject, body_name)
        if self.body is None:
            raise ValueError(f'Quick log body not found: {body_name}')
        self.quick_document = self.body.property('textDocument')
        self.document = self.quick_document.textDocument()
        self.document.setMaximumBlockCount(maximum_lines)
        self.highlight = _Highlights(self.document)
        self.scan = QTimer(self, singleShot=True)
        self.scan.timeout.connect(self._batch)
        self.matches = []
        self.index = -1
        self.position = 0
        self.anchor = None
        self.form.queryChanged.connect(self._reset)
        self.form.step.connect(self._step)
        self._reset()

    def _reset(self):
        self.scan.stop()
        self.matches.clear()
        self.index = -1
        self.position = 0
        self.anchor = None
        self.highlight.query = self.form.property('query')
        self.highlight.rehighlight()
        self.form.setProperty('hasMatches', False)
        self.form.setProperty('counter', t('搜索中…') if self.highlight.query else t('输入关键词'))
        if self.highlight.query:
            self.scan.start(100)

    def _batch(self):
        query = self.highlight.query
        anchor = (self.anchor.selectionStart()
                  if self.anchor is not None and self.anchor.hasSelection() else None)
        for _ in range(300):
            cursor = self.document.find(query, self.position)
            if cursor.isNull():
                self.index = next((i for i, hit in enumerate(self.matches)
                                   if hit.selectionStart() == anchor), 0) if self.matches else -1
                self._display(anchor is None)
                return
            self.matches.append(cursor)
            self.position = cursor.selectionEnd()
        self.scan.start(0)

    def _display(self, reveal):
        self.form.setProperty('hasMatches', bool(self.matches))
        self.form.setProperty('counter', f'{self.index + 1} / {len(self.matches)}'
                              if self.matches else t('无匹配'))
        if reveal and self.index >= 0:
            hit = self.matches[self.index]
            self.form.reveal(hit.selectionStart(), hit.selectionEnd())

    def _step(self, direction):
        if self.matches and self.index >= 0:
            self.index = (self.index + direction) % len(self.matches)
            self._display(True)

    @Slot(str)
    @Slot(str, bool)
    def appendPlainText(self, text, follow=True):
        cursor = QTextCursor(self.document)
        cursor.movePosition(QTextCursor.MoveOperation.End)
        if not self.document.isEmpty():
            cursor.insertBlock()
        cursor.insertText(text)
        if self.highlight.query:
            anchor = self.matches[self.index] if self.index >= 0 else None
            self.anchor = QTextCursor(anchor) if anchor and anchor.hasSelection() else self.anchor
            self.index = -1
            self.matches.clear()
            self.position = 0
            self.form.setProperty('hasMatches', False)
            self.scan.start(0)
        else:
            self.form.follow(follow)

    def clear(self):
        self.document.clear()
        self._reset()

    def toPlainText(self):
        return self.document.toPlainText()
