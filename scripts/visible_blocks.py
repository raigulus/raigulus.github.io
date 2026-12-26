"""Keep script and style regions intact while processing surrounding markup."""
from html.parser import HTMLParser


class BlockParser(HTMLParser):
    def __init__(self, text):
        super().__init__(convert_charrefs=False)
        self.text = text
        self.parts = []
        self.lines = [0] + [i + 1 for i, char in enumerate(text) if char == "\n"]
        self.cursor = 0
        self.hidden = None

    def absolute_pos(self):
        line, col = self.getpos()
        return self.lines[line - 1] + col

    def handle_starttag(self, tag, attrs):
        if tag in ("script", "style") and self.hidden is None:
            start = self.absolute_pos()
            self.parts.append(self.text[self.cursor:start])
            self.cursor = start
            self.hidden = tag

    def handle_endtag(self, tag):
        if self.hidden == tag:
            end = self.text.index(">", self.absolute_pos()) + 1
            self.parts.append(self.text[self.cursor:end])
            self.cursor = end
            self.hidden = None


def split_blocks(text):
    """Even parts are visible markup, odd parts are unmodified raw blocks."""
    parser = BlockParser(text)
    parser.feed(text)
    parser.close()
    parser.parts.append(text[parser.cursor:])
    return parser.parts
