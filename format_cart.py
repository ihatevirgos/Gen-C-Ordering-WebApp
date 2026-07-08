from pathlib import Path
from html.parser import HTMLParser

path = Path(r'C:\Users\salahadin\OneDrive\Documents\adii\vscode\GenC\Gen-C-Ordering-WebApp\templates\cart.html')
text = path.read_text(encoding='utf-8')

class Formatter(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=False)
        self.out = []
        self.stack = []
        self.indent = 0
        self.in_script = False
        self.in_style = False

    def handle_starttag(self, tag, attrs):
        if tag == 'script':
            self.in_script = True
            self.out.append(' ' * self.indent + f'<script{self._attrs(attrs)}>')
            self.stack.append(('script', self.indent))
            self.indent += 2
            return
        if tag == 'style':
            self.in_style = True
            self.out.append(' ' * self.indent + f'<style{self._attrs(attrs)}>')
            self.stack.append(('style', self.indent))
            self.indent += 2
            return

        self.out.append(' ' * self.indent + f'<{tag}{self._attrs(attrs)}>')
        if tag not in {'meta', 'link', 'img', 'input', 'br', 'hr', 'source', 'area', 'base', 'col', 'embed', 'param', 'track', 'wbr'}:
            self.stack.append(tag)
            self.indent += 2

    def handle_endtag(self, tag):
        if tag == 'script' and self.in_script:
            self.indent = max(0, self.indent - 2)
            self.out.append(' ' * self.indent + '</script>')
            self.in_script = False
            self.stack.pop()
            return
        if tag == 'style' and self.in_style:
            self.indent = max(0, self.indent - 2)
            self.out.append(' ' * self.indent + '</style>')
            self.in_style = False
            self.stack.pop()
            return

        if self.stack:
            self.stack.pop()
        self.indent = max(0, self.indent - 2)
        self.out.append(' ' * self.indent + f'</{tag}>')

    def handle_startendtag(self, tag, attrs):
        self.out.append(' ' * self.indent + f'<{tag}{self._attrs(attrs)} />')

    def handle_data(self, data):
        text = data.strip()
        if not text:
            return
        if self.in_script or self.in_style:
            self.out.append(text)
        else:
            self.out.append(' ' * self.indent + text)

    def handle_comment(self, data):
        self.out.append(' ' * self.indent + f'<!--{data}-->')

    def _attrs(self, attrs):
        if not attrs:
            return ''
        return ''.join(f' {name}="{value}"' for name, value in attrs)

parser = Formatter()
parser.feed(text)
parser.close()
result = '\n'.join(parser.out).strip() + '\n'
path.write_text(result, encoding='utf-8')
print('formatted', path)
