#!/usr/bin/env python3
"""Build the illustrated player's guide PDF from the game itself.

Screenshots are rendered headlessly from the current build, and catalog tables
(weapons, hulls, research, station prices) are read from the game data, so the
guide follows the code. Prose lives in ``guide_content.py``.

Usage (from the repository root, with the game's virtual environment):

    .venv/bin/python -m pip install -r requirements-docs.txt
    .venv/bin/python docs/guide/build_guide.py

Writes ``docs/Starfall_Frontier_v<VERSION>_Players_Guide.pdf``. The game runs
against a throwaway save directory; real saves and settings are never touched.
"""
import argparse
import datetime
import os
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
HERE = Path(__file__).resolve().parent
_SCRATCH = tempfile.TemporaryDirectory(prefix='starfall-guide-')
os.environ['SDL_VIDEODRIVER'] = 'dummy'
os.environ['SDL_AUDIODRIVER'] = 'dummy'
os.environ['PYGAME_HIDE_SUPPORT_PROMPT'] = '1'
os.environ['STARFALL_SAVE_DIR'] = _SCRATCH.name
sys.path[:0] = [str(ROOT), str(HERE)]
os.chdir(ROOT)

from reportlab.lib import colors
from reportlab.lib.enums import TA_LEFT
from reportlab.lib.pagesizes import letter
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import inch
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import (BaseDocTemplate, Frame, Image, NextPageTemplate, PageBreak, PageTemplate,
                                Paragraph, Spacer, Table, TableStyle)

import screens
import guide_content
from version import VERSION, SAVE_VERSION

NAVY = colors.HexColor('#13263a')
INK = colors.HexColor('#1d2733')
TEAL = colors.HexColor('#127c8f')
MUTED = colors.HexColor('#5b6672')
ROW = colors.HexColor('#eef3f7')
NOTE_BG = colors.HexColor('#e8f4f7')
NOTE_EDGE = colors.HexColor('#8fc3cf')
RULE = colors.HexColor('#c9d3dc')

PAGE_W, PAGE_H = letter
MARGIN = 0.75 * inch
BODY_W = PAGE_W - 2 * MARGIN


FONT_DIRS = ('/usr/share/fonts/truetype/dejavu', '/usr/share/fonts/TTF', '/usr/share/fonts/dejavu',
             '/usr/share/fonts/dejavu-sans-fonts', '/usr/share/fonts/dejavu-sans-mono-fonts')


def find_font(file):
    return next((Path(folder) / file for folder in FONT_DIRS if (Path(folder) / file).exists()), None)


def register_fonts():
    """DejaVu Sans (regular, bold, mono) is required; the oblique face falls back to regular."""
    from reportlab.lib.fonts import addMapping
    for name, file in (('Sans', 'DejaVuSans.ttf'), ('Sans-Bold', 'DejaVuSans-Bold.ttf'), ('Mono', 'DejaVuSansMono.ttf')):
        path = find_font(file)
        if path is None:
            raise SystemExit(f'DejaVu font {file} not found; install the DejaVu fonts package.')
        pdfmetrics.registerFont(TTFont(name, str(path)))
    oblique = find_font('DejaVuSans-Oblique.ttf')
    pdfmetrics.registerFont(TTFont('Sans-Oblique', str(oblique or find_font('DejaVuSans.ttf'))))
    addMapping('Sans', 0, 0, 'Sans'); addMapping('Sans', 1, 0, 'Sans-Bold')
    addMapping('Sans', 0, 1, 'Sans-Oblique'); addMapping('Sans', 1, 1, 'Sans-Bold')


def styles():
    base = dict(fontName='Sans', textColor=INK, alignment=TA_LEFT)
    return {
        'body': ParagraphStyle('body', fontSize=9.6, leading=13.4, spaceAfter=6.5, **base),
        'small': ParagraphStyle('small', fontSize=8.2, leading=11, spaceAfter=4, **{**base, 'textColor': MUTED}),
        'cell': ParagraphStyle('cell', fontSize=8.4, leading=10.8, **base),
        'head': ParagraphStyle('head', fontSize=8.4, leading=10.8, **{**base, 'fontName': 'Sans-Bold', 'textColor': colors.white}),
        'kicker': ParagraphStyle('kicker', fontSize=8, leading=10, spaceAfter=3, **{**base, 'textColor': TEAL}),
        'title': ParagraphStyle('title', fontSize=21, leading=25, spaceAfter=10, **{**base, 'fontName': 'Sans-Bold', 'textColor': NAVY}),
        'note': ParagraphStyle('note', fontSize=9.2, leading=12.8, **base),
        'code': ParagraphStyle('code', fontName='Mono', fontSize=8.6, leading=11.5, textColor=INK, backColor=ROW,
                               borderPadding=(4, 6, 4, 6), spaceBefore=3, spaceAfter=8, leftIndent=6),
        'caption': ParagraphStyle('caption', fontSize=7.8, leading=10, spaceBefore=3, spaceAfter=8, **{**base, 'textColor': MUTED}),
        'toc': ParagraphStyle('toc', fontSize=10, leading=13, **base),
        'cover_title': ParagraphStyle('ct', fontSize=34, leading=37, **{**base, 'fontName': 'Sans-Bold', 'textColor': NAVY}),
        'cover_sub': ParagraphStyle('cs', fontSize=20, leading=25, spaceBefore=12, spaceAfter=8, **{**base, 'fontName': 'Sans-Bold', 'textColor': NAVY}),
        'cover_edition': ParagraphStyle('ce', fontSize=9.5, leading=12, spaceAfter=12, **{**base, 'fontName': 'Sans-Bold', 'textColor': TEAL}),
    }


class Chapter(Paragraph):
    """A chapter title: records its page and adds a bookmark."""
    def __init__(self, number, title, style):
        self.number, self.chapter_title = number, title
        super().__init__(f'<a name="ch{number}"/>{title}', style)


class GuideDoc(BaseDocTemplate):
    def __init__(self, path, pages, **kw):
        super().__init__(str(path), pagesize=letter, leftMargin=MARGIN, rightMargin=MARGIN,
                         topMargin=0.85 * inch, bottomMargin=0.8 * inch,
                         title=f"Starfall Frontier v{VERSION} - Player's Guide",
                         author='Starfall Frontier player documentation',
                         subject='Controls, exploration, ship fitting, mining, combat, missions, settings and saves',
                         creator='docs/guide/build_guide.py', **kw)
        self.pages = pages
        frame = Frame(self.leftMargin, self.bottomMargin, self.width, self.height, id='body', leftPadding=0,
                      rightPadding=0, topPadding=0, bottomPadding=0)
        self.addPageTemplates([PageTemplate('cover', [frame], onPage=self.decorate_cover),
                               PageTemplate('page', [frame], onPage=self.decorate)])

    def afterFlowable(self, flowable):
        if isinstance(flowable, Chapter):
            self.pages[flowable.number] = self.page
            key = f'ch{flowable.number}'
            self.canv.bookmarkPage(key)
            self.canv.addOutlineEntry(f'{flowable.number:02d} {flowable.chapter_title}', key, level=0)

    def decorate_cover(self, canvas, doc):
        self.footer(canvas)

    def decorate(self, canvas, doc):
        canvas.saveState()
        canvas.setFont('Sans', 7)
        canvas.setFillColor(TEAL)
        canvas.drawString(MARGIN, PAGE_H - 0.5 * inch, 'FIELD MANUAL  |  LINUX AND WINDOWS')
        canvas.restoreState()
        self.footer(canvas)

    def footer(self, canvas):
        canvas.saveState()
        canvas.setStrokeColor(RULE); canvas.setLineWidth(0.6)
        canvas.line(MARGIN, 0.62 * inch, PAGE_W - MARGIN, 0.62 * inch)
        canvas.setFont('Sans', 7); canvas.setFillColor(MUTED)
        canvas.drawString(MARGIN, 0.45 * inch, f"STARFALL FRONTIER  |  PLAYER'S GUIDE  |  v{VERSION}")
        canvas.drawRightString(PAGE_W - MARGIN, 0.45 * inch, str(canvas.getPageNumber()))
        canvas.restoreState()


class Builder:
    def __init__(self, shots, data, pages):
        self.s = styles()
        self.shots, self.data, self.pages = shots, data, pages

    def para(self, text, style='body'):
        return Paragraph(text, self.s[style])

    def table(self, header, rows, widths, style='cell'):
        total = sum(widths)
        widths = [BODY_W * w / total for w in widths]
        body = [[self.para(h, 'head') for h in header]]
        body += [[self.para(str(c), style) for c in row] for row in rows]
        t = Table(body, colWidths=widths, repeatRows=1)
        commands = [('BACKGROUND', (0, 0), (-1, 0), NAVY), ('VALIGN', (0, 0), (-1, -1), 'TOP'),
                    ('TOPPADDING', (0, 0), (-1, -1), 4), ('BOTTOMPADDING', (0, 0), (-1, -1), 4),
                    ('LEFTPADDING', (0, 0), (-1, -1), 6), ('RIGHTPADDING', (0, 0), (-1, -1), 6),
                    ('LINEBELOW', (0, 1), (-1, -1), 0.4, RULE)]
        commands += [('BACKGROUND', (0, i), (-1, i), ROW) for i in range(2, len(body), 2)]
        t.setStyle(TableStyle(commands))
        return [t, Spacer(1, 8)]

    def note(self, text):
        t = Table([[self.para(text, 'note')]], colWidths=[BODY_W])
        t.setStyle(TableStyle([('BACKGROUND', (0, 0), (-1, -1), NOTE_BG), ('BOX', (0, 0), (-1, -1), 0.8, NOTE_EDGE),
                               ('LEFTPADDING', (0, 0), (-1, -1), 10), ('RIGHTPADDING', (0, 0), (-1, -1), 10),
                               ('TOPPADDING', (0, 0), (-1, -1), 8), ('BOTTOMPADDING', (0, 0), (-1, -1), 8)]))
        return [Spacer(1, 4), t, Spacer(1, 6)]

    def image(self, key, caption, width=BODY_W):
        from PIL import Image as PILImage
        path = Path(self.shots[key]).with_suffix('.jpg')   # screenshots as JPEG keep the PDF small
        with PILImage.open(self.shots[key]) as im:
            w, h = im.size
            if not path.exists():
                im.convert('RGB').save(path, quality=90, optimize=True)
        img = Image(str(path), width=width, height=width * h / w)
        return [img, self.para(caption, 'caption')]

    def thumbnail(self, source, size=192):
        """Hull sprites are up to 1254 px; 192 px with alpha is plenty at 0.62 inch."""
        from PIL import Image as PILImage
        path = Path(self.shots['cover']).parent / f'thumb_{source.name}'
        if not path.exists():
            with PILImage.open(source) as im:
                im = im.convert('RGBA'); im.thumbnail((size, size), PILImage.LANCZOS); im.save(path)
        return path

    def hull_gallery(self):
        rows = []
        for key, hull in self.data['hulls'].items():
            img = Image(str(self.thumbnail(ROOT / 'assets' / 'ships' / hull['sprite'])), width=0.5 * inch, height=0.5 * inch)
            rows.append([img, self.para(f"<b>{hull['name']}</b>", 'cell'), self.para(hull['role'], 'cell')])
        header = [[self.para(h, 'head') for h in ('Hull silhouette', 'Ship', 'Role')]]
        t = Table(header + rows, colWidths=[BODY_W * .22, BODY_W * .45, BODY_W * .33], repeatRows=1)
        t.setStyle(TableStyle([('BACKGROUND', (0, 0), (-1, 0), NAVY), ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'),
                               ('ALIGN', (0, 1), (0, -1), 'CENTER'), ('LINEBELOW', (0, 1), (-1, -1), 0.4, RULE),
                               ('TOPPADDING', (0, 0), (-1, -1), 2), ('BOTTOMPADDING', (0, 0), (-1, -1), 2)]
                              + [('BACKGROUND', (0, i), (-1, i), ROW) for i in range(2, len(rows) + 1, 2)]))
        return [t, Spacer(1, 8)]

    def render(self, block):
        kind, *args = block
        if kind == 'p':
            return [self.para(args[0])]
        if kind == 'small':
            return [self.para(args[0], 'small')]
        if kind == 'code':
            text = args[0].replace('&', '&amp;').replace('<', '&lt;').replace('>', '&gt;')
            return [self.para(text.replace('\n', '<br/>'), 'code')]
        if kind == 'steps':
            return [self.para(f'<b>{i}. {lead}</b> {text}') for i, (lead, text) in enumerate(args[0], 1)]
        if kind == 'table':
            return self.table(*args)
        if kind == 'note':
            return self.note(args[0])
        if kind == 'image':
            return self.image(*args)
        if kind == 'hulls':
            return self.hull_gallery()
        if kind == 'spacer':
            return [Spacer(1, args[0])]
        raise ValueError(kind)

    def cover(self, cover):
        story = [Spacer(1, 6), self.para('STARFALL<br/>FRONTIER', 'cover_title'),
                 self.para("The complete player's guide", 'cover_sub'),
                 self.para(f'LINUX AND WINDOWS / VERSION {VERSION}', 'cover_edition')]
        story += self.image('cover', cover['caption'])
        story += [Spacer(1, 6), self.para(f"<font color='#127c8f'><b>{cover['headline']}</b></font>"),
                  self.para(cover['intro'])]
        story += self.note(cover['how_to'])
        story += [self.para(f"Prepared {self.data['date']} | Save format {SAVE_VERSION}", 'small'), NextPageTemplate('page')]
        return story

    def contents(self, chapters):
        per_page = 21
        story = []
        for start in range(0, len(chapters), per_page):
            story += [PageBreak(), self.para('CONTENTS', 'kicker'),
                      self.para('Contents' if start == 0 else 'Contents / continued', 'title'),
                      self.para('Clickable chapters and PDF bookmarks make this manual easy to navigate. '
                                'Page numbers refer to this PDF.', 'small'), Spacer(1, 8)]
            rows = []
            for n, chapter in enumerate(chapters[start:start + per_page], start + 1):
                page = self.pages.get(n, '')
                rows.append([self.para(f'<a href="#ch{n}" color="#127c8f"><b>{n:02d}</b></a>', 'toc'),
                             self.para(f'<a href="#ch{n}">{chapter["title"]}</a>', 'toc'),
                             self.para(f'<a href="#ch{n}">{page}</a>', 'toc')])
            t = Table(rows, colWidths=[BODY_W * .08, BODY_W * .82, BODY_W * .10])
            t.setStyle(TableStyle([('LINEBELOW', (0, 0), (-1, -1), 0.4, RULE), ('ALIGN', (2, 0), (2, -1), 'RIGHT'),
                                   ('TOPPADDING', (0, 0), (-1, -1), 5), ('BOTTOMPADDING', (0, 0), (-1, -1), 5)]))
            story.append(t)
        return story

    def chapter(self, n, chapter):
        story = [PageBreak(), self.para(f"{n:02d} / {chapter['kicker'].upper()}", 'kicker'),
                 Chapter(n, chapter['title'], self.s['title'])]
        for block in chapter['blocks']:
            story += self.render(block)
        return story


def build(out, shots_dir=None):
    register_fonts()
    shot_dir = Path(shots_dir) if shots_dir else Path(_SCRATCH.name) / 'shots'
    shot_dir.mkdir(parents=True, exist_ok=True)
    print('Rendering screenshots...')
    shots, data = screens.capture(shot_dir, Path(_SCRATCH.name) / 'saves')
    data['date'] = datetime.date.today().strftime('%-d %B %Y')
    content = guide_content.content(data)
    pages = {}
    for attempt in range(3):   # page numbers settle once the contents have their final length
        before = dict(pages)
        builder = Builder(shots, data, pages)
        story = builder.cover(content['cover']) + builder.contents(content['chapters'])
        for n, chapter in enumerate(content['chapters'], 1):
            story += builder.chapter(n, chapter)
        doc = GuideDoc(out, pages)
        doc.build(story)
        if pages == before:
            break
    print(f'Wrote {out} ({len(content["chapters"])} chapters)')


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument('--out', default=str(ROOT / 'docs' / f'Starfall_Frontier_v{VERSION}_Players_Guide.pdf'))
    parser.add_argument('--keep-shots', help='also keep the rendered screenshots in this folder')
    args = parser.parse_args()
    build(Path(args.out), args.keep_shots)


if __name__ == '__main__':
    main()
