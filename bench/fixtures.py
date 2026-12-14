"""Author the entire corpus from literal text and original OOXML.

No input documents, templates, images or generation helpers are imported.
"""
from __future__ import annotations

import hashlib
import re
import json
import math
import struct
import zlib
from collections import Counter
from pathlib import Path
from xml.sax.saxutils import escape
from zipfile import ZipFile, ZipInfo, ZIP_DEFLATED

ROOT = Path(__file__).resolve().parents[1]
W = 'http://schemas.openxmlformats.org/wordprocessingml/2006/main'
R = 'http://schemas.openxmlformats.org/officeDocument/2006/relationships'
FONT = 'Liberation Serif'


def png(width, height, rgb, alpha=False):
    def chunk(kind, value):
        return struct.pack('>I', len(value)) + kind + value + struct.pack('>I', zlib.crc32(kind + value) & 0xffffffff)
    rows = b''.join(b'\0' + b''.join(bytes(rgb(x, y)) for x in range(width)) for y in range(height))
    return b'\x89PNG\r\n\x1a\n' + chunk(b'IHDR', struct.pack('>IIBBBBB', width, height, 8, 6 if alpha else 2, 0, 0, 0)) + chunk(b'IDAT', zlib.compress(rows, 9)) + chunk(b'IEND', b'')


def static_image_assets():
    """Original Poplar outlines; only these exact TIFF/WMF bytes are admitted by the audit."""
    def pixel(x, y):
        x, y = x + 0.5, y + 0.5
        rectangle = 8 <= x <= 56 and 10 <= y <= 86 and not (12 < x < 52 and 14 < y < 82)
        radius = ((x - 95) ** 2 + (y - 43) ** 2) ** 0.5
        return (48, 96, 160) if rectangle else (160, 64, 96) if 21 <= radius <= 25 else (255, 255, 255)
    pixels = b''.join(bytes(pixel(x, y)) for y in range(96) for x in range(128))
    fields = [(256, 4, 1, 128), (257, 4, 1, 96), (258, 3, 3, 134), (259, 3, 1, 1),
              (262, 3, 1, 2), (273, 4, 1, 140), (277, 3, 1, 3), (278, 4, 1, 96),
              (279, 4, 1, len(pixels)), (284, 3, 1, 1)]
    tiff = b'II' + struct.pack('<HIH', 42, 8, len(fields))
    tiff += b''.join(struct.pack('<HHII', *field) for field in fields) + struct.pack('<IHHH', 0, 8, 8, 8) + pixels
    def wmf(window_width):
        def record(function, *words):
            return struct.pack('<IH' + 'h' * len(words), 3 + len(words), function, *words)
        records = [record(0x0103, 8), record(0x020b, 0, 0), record(0x020c, 96, window_width),
                   record(0x02fa, 0, 4, 0, 0x6030, 0x00a0), record(0x012d, 0),
                   record(0x02fc, 1, 0, 0, 0), record(0x012d, 1), record(0x041b, 84, 54, 12, 10),
                   record(0x02fa, 0, 4, 0, 0x40a0, 0x0060), record(0x012d, 2), record(0x0418, 66, 118, 20, 72), record(0)]
        placeable = struct.pack('<IHhhhhHI', 0x9ac6cdd7, 0, 0, 0, 128, 96, 96, 0)
        checksum = 0
        for word in struct.unpack('<10H', placeable): checksum ^= word
        return placeable + struct.pack('<HHHHIHIH', checksum, 1, 9, 0x300,
            9 + sum(len(r) // 2 for r in records), 3, max(len(r) // 2 for r in records), 0) + b''.join(records)
    return {'png': png(128, 96, pixel), 'tiff': tiff, 'wmf': wmf(128), 'anisotropic-wmf': wmf(256)}



def emf_image_assets():
    """Original Iris rectangles and ellipse, authored directly from MS-EMF records."""
    def record(kind, *values):
        return struct.pack('<II' + 'I' * len(values), kind, 8 + 4 * len(values), *values)
    assets = {}
    for kind in ('stock', 'consistent', 'geometric', 'ellipse'):
        geometric = kind in ('geometric', 'ellipse')
        records = ([record(38, 1, 0x10000, 2, 0, 0x00a06428), record(37, 1)] if geometric else [])
        records += [record(39, 2, 1 if geometric else 0, 0x00a06428, 0), record(37, 2),
                    record(42 if kind == 'ellipse' else 43, 12, 9, 92, 68), record(14, 0, 20, 20)]
        header = struct.pack('<14IHH7I', 1, 88, 0, 0, 120, 90, 0, 0, 2400, 1800,
            0x464d4520, 0x10000, 88 + sum(map(len, records)), len(records) + 1, 3, 0,
            0, 0, 0, 1200, 900, 360 if kind == 'stock' else 240, 270 if kind == 'stock' else 180)
        assets[kind] = header + b''.join(records)
    assets['expanded-stock'] = assets['stock'][:32] + struct.pack('<II', 3000, 2250) + assets['stock'][40:]
    assets['png-control'] = png(400, 300, lambda x, y: (40, 100, 160))
    return assets


def emf_image_cases(add):
    assets = emf_image_assets()
    for kind in ('stock', 'wide-stock', 'expanded-stock', 'expanded-wide-stock', 'consistent', 'geometric', 'ellipse', 'png-control'):
        extension = 'png' if kind == 'png-control' else 'emf'
        expanded = kind.startswith('expanded-')
        width = (144 if 'wide' in kind else 96) * (5 if expanded else 4) // 4
        height = 90 if expanded else 72
        asset = 'expanded-stock' if expanded else 'stock' if kind == 'wide-stock' else kind
        image = (f'<w:pict xmlns:v="urn:schemas-microsoft-com:vml" xmlns:r="{R}">'
            f'<v:shape id="IrisVector" style="position:absolute;margin-left:72pt;margin-top:90pt;width:{width}pt;height:{height}pt;'
            'mso-position-horizontal-relative:page;mso-position-vertical-relative:page;">'
            '<v:imagedata r:id="rIris"/><w10:wrap xmlns:w10="urn:schemas-microsoft-com:office:word" type="none"/></v:shape></w:pict>')
        carrier = para(runs='<w:r>' + image + '</w:r>')
        add('images-emf-' + kind, 'images', 'Iris artwork preserves physical EMF mapping and paint: ' + kind + ' (Docxodus #1554)',
            ['IrisVectorReceipt'], carrier + para('IrisVectorReceipt', '<w:spacing w:before="2880"/>'), section(),
            extra_parts={'word/media/iris.' + extension: assets[asset]},
            relations_extra=[('rIris', 'image', 'media/iris.' + extension)],
            content_types_extra='' if extension == 'png' else '<Default Extension="emf" ContentType="image/x-emf"/>',
            assertions=[{'type': 'color-reference-geometry', 'version': 1, 'page': 1, 'rgb': [40, 100, 160],
                'tolerancePt': 1.5, 'coverageTolerance': 0.08},
                {'type': 'marker-reference-position', 'version': 1, 'marker': 'IrisVectorReceipt', 'tolerancePt': 1.5}])


def run(text, props=''):
    return f'<w:r><w:rPr>{props}</w:rPr><w:t xml:space="preserve">{escape(text)}</w:t></w:r>'


def adjacent_text_span_cases(add):
    """Collateral PDF preservation for flow-HTML span joining; DOM shape is tested upstream."""
    labels = ['CelandineHarbor', 'CelandineLedger', 'CelandineBold CelandineItalic']
    for fragmented in (True, False):
        bold = (run('Celandine', '<w:b/>') + run('Harbor', '<w:b/>') if fragmented
                else run(labels[0], '<w:b/>'))
        inert = (run('Celandine', '<w:bCs/>') + run('Ledger') if fragmented else run(labels[1]))
        distinct = run('CelandineBold ', '<w:b/>') + run('CelandineItalic', '<w:i/>')
        add('text-span-' + ('fragmented' if fragmented else 'whole-control'), 'paragraphs',
            'Preserved text and formatting across ' + ('split' if fragmented else 'whole')
            + ' source runs (Docxodus #1624; PDF does not assert DOM coalescing)', labels,
            para(runs=bold) + para(runs=inert) + para(runs=distinct),
            assertions=[{'type': 'marker-reference-position', 'version': 1, 'marker': marker,
                         'tolerancePt': 0.5} for marker in ' '.join(labels).split()])


def fractional_measure_cases(add):
    """Bare fractional whole-number measures; controls hold the value Word 2024 truncates to."""
    color = '205080'

    def edges(tag, size, inside=False):
        sides = ['top', 'left', 'bottom', 'right'] + (['insideH', 'insideV'] if inside else [])
        return f'<w:{tag}>' + ''.join(f'<w:{side} w:val="single" w:sz="{size}" w:color="{color}"/>'
                                     for side in sides) + f'</w:{tag}>'

    def table(first='4000', table_borders='', cell_borders=''):
        cells = ''.join('<w:tc><w:tcPr>' + cell_borders + '</w:tcPr>' + para(label) + '</w:tc>'
                        for label in ('QuillwortWest', 'QuillwortEast'))
        return ('<w:tbl><w:tblPr>' + table_borders + '<w:tblLayout w:type="fixed"/></w:tblPr>'
                f'<w:tblGrid><w:gridCol w:w="{first}"/><w:gridCol w:w="3000"/></w:tblGrid>'
                '<w:tr>' + cells + '</w:tr></w:tbl>' + para('QuillwortClose'))

    carriers = {
        'paragraph-border': lambda v: para('QuillwortLedger', edges('pBdr', v)) + para('QuillwortClose'),
        'table-border': lambda v: table(table_borders=edges('tblBorders', v, inside=True)),
        'cell-border': lambda v: table(cell_borders=edges('tcBorders', v)),
        'grid-column': lambda v: table(first=v, cell_borders=edges('tcBorders', '8')),
    }
    values = {'paragraph-border': ('4.5', '4'), 'table-border': ('4.5', '4'),
              'cell-border': ('4.5', '4'), 'grid-column': ('4000.5', '4000')}
    for kind, body in carriers.items():
        labels = (['QuillwortLedger'] if kind == 'paragraph-border' else ['QuillwortWest', 'QuillwortEast']) + ['QuillwortClose']
        width = 1 if kind == 'grid-column' else .5
        for control in (False, True):
            value = values[kind][control]
            add('fractional-measure-' + kind + ('-control' if control else ''), 'tables' if kind != 'paragraph-border' else 'paragraphs',
                f'Bare fractional {kind.replace("-", " ")} measure {value}; Word 2024 truncates it (Docxodus #1622)',
                labels, body(value),
                assertions=[{'type': 'marker-reference-position', 'version': 1, 'marker': label, 'tolerancePt': 0.5}
                            for label in labels]
                + [{'type': 'colored-rule-widths', 'version': 1, 'page': 1, 'rgb': [32, 80, 128],
                    'widthsPt': [width], 'tolerancePt': .01}])


EMBEDDED_FONT_FAMILY = 'Liatris Packaged'
# An invented key; the part is the original Liatris program obfuscated with it as Word stores fonts.
EMBEDDED_FONT_KEY = '{3A7C5E21-9B4D-4F60-8E12-6D5C4B3A2F19}'


def embedded_font_parts():
    """The authored embedded-font part: the GUID's bytes, reversed, XOR the program's first 32 bytes."""
    from .collection_fonts import font
    key = bytes.fromhex(EMBEDDED_FONT_KEY.strip('{}').replace('-', ''))[::-1]
    program = bytearray(font(EMBEDDED_FONT_FAMILY))
    for index in range(32):
        program[index] ^= key[index % 16]
    return {'word/fonts/font1.odttf': bytes(program)}


def embedded_font_cases(add, cases):
    """A face only the package supplies, through w:embedRegular; the control's runs leave it unused (Docxodus #1575)."""
    family, wml = EMBEDDED_FONT_FAMILY, 'application/vnd.openxmlformats-officedocument.'
    parts = {'word/fontTable.xml': (f'<w:fonts xmlns:w="{W}" xmlns:r="{R}"><w:font w:name="{family}">'
                                    f'<w:embedRegular r:id="rFont1" w:fontKey="{EMBEDDED_FONT_KEY}"/></w:font></w:fonts>'),
             'word/_rels/fontTable.xml.rels': ('<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
                                               f'<Relationship Id="rFont1" Type="{R}/font" Target="fonts/font1.odttf"/></Relationships>'),
             **embedded_font_parts()}
    types = (f'<Override PartName="/word/fontTable.xml" ContentType="{wml}wordprocessingml.fontTable+xml"/>'
             f'<Default Extension="odttf" ContentType="{wml}obfuscatedFont"/>')
    labels = ['LIATRISSTART', 'EAST WEST NORTH SOUTH', 'MAPLE OAK ASH', 'LIATRISEND']
    for control in (False, True):
        props = '' if control else f'<w:rFonts w:ascii="{family}" w:hAnsi="{family}"/>'
        body = ''.join(para(props='<w:spacing w:before="0" w:after="120" w:line="360" w:lineRule="exact"/>',
                            runs=run(label, props)) for label in labels)
        add('embedded-font-' + ('unused-control' if control else 'regular'), 'paragraphs',
            'Original face embedded through w:embedRegular with its w:fontKey; '
            + ('the runs use the provisioned default' if control else 'the runs request it') + ' (Docxodus #1575)',
            labels, body, extra_parts=dict(parts), relations_extra=[('rFonts', 'fontTable', 'fontTable.xml')],
            content_types_extra=types,
            assertions=([] if control else [{'type': 'required-font-family', 'version': 1, 'family': family}])
            + [{'type': 'marker-reference-position', 'version': 1, 'marker': marker, 'tolerancePt': 0.5}
               for marker in ' '.join(labels).split()])
        cases[-1]['embeddedFonts'] = [family]
        cases[-1]['rights']['assets'] = 'One original bench/collection_fonts.py program, obfuscated as Word embeds fonts'


def flow_story_inheritance_cases(add):
    """Native collateral for final-section flow selection; PDF retains all three sections."""
    parts, relations, overrides = {}, [], ''
    for label in ('Opening', 'Body', 'Unused'):
        for kind, tag in (('header', 'hdr'), ('footer', 'ftr')):
            name = 'gentian' + label + kind
            parts['word/' + name + '.xml'] = f'<w:{tag} xmlns:w="{W}">' + para('Gentian' + label + kind.title()) + f'</w:{tag}>'
            relations.append(('r' + name, kind, name + '.xml'))
            overrides += f'<Override PartName="/word/{name}.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.{kind}+xml"/>'
    def refs(label, kind='default'):
        return ''.join(f'<w:{story}Reference w:type="{kind}" r:id="rgentian{label}{story}"/>' for story in ('header', 'footer'))
    def sect(references):
        return section().replace('<w:sectPr>', '<w:sectPr>' + references)
    body = para('GentianOpening', sect(refs('Opening'))) + para('GentianMiddle', sect(refs('Body'))) + para('GentianFinal')
    text = ['GentianOpening GentianMiddle GentianFinal', 'GentianOpeningHeader GentianOpeningFooter',
            'GentianBodyHeader GentianBodyFooter'] + ['GentianBodyHeader GentianBodyFooter']
    for explicit in (False, True):
        add('stories-final-default-' + ('explicit-control' if explicit else 'inherited'), 'paragraphs',
            'Three sections with an unused first-page story and a final default ' + ('explicitly repeated' if explicit else 'inherited')
            + ' (Docxodus #1619; flow selection is tested upstream)', text, body,
            sect(refs('Unused', 'first') + (refs('Body') if explicit else '')),
            extra_parts=parts, relations_extra=relations, content_types_extra=overrides,
            assertions=[{'type': 'marker-region', 'version': 2, 'marker': marker, 'occurrence': occurrence,
                         'page': page, 'rect': [0, 0, 612, 792]} for marker, occurrence, page in
                        [('GentianOpening', 1, 1), ('GentianMiddle', 1, 2), ('GentianFinal', 1, 3),
                         ('GentianOpeningHeader', 1, 1), ('GentianOpeningFooter', 1, 1)]])
    styles = (f'<w:styles xmlns:w="{W}"><w:docDefaults><w:rPrDefault><w:rPr>'
              f'<w:rFonts w:ascii="{FONT}" w:hAnsi="{FONT}" w:eastAsia="{FONT}" w:cs="{FONT}"/>'
              '<w:color w:val="000000"/><w:sz w:val="22"/></w:rPr></w:rPrDefault>'
              '<w:pPrDefault><w:pPr><w:widowControl/><w:spacing w:after="120" w:line="276" w:lineRule="auto"/>'
              '</w:pPr></w:pPrDefault></w:docDefaults>'
              '<w:style w:type="paragraph" w:default="1" w:styleId="Normal"><w:name w:val="Normal"/></w:style></w:styles>')
    for paragraph in (False, True):
        add('stories-empty-final' + ('-paragraph-control' if paragraph else ''), 'paragraphs',
            'Final section selects new default stories ' + ('with an empty paragraph' if paragraph else 'without a body paragraph')
            + ' (Docxodus #1619; source-section preservation)',
            ['GentianOpening GentianMiddle', 'GentianOpeningHeader GentianOpeningFooter',
             'GentianBodyHeader GentianBodyFooter', 'GentianUnusedHeader GentianUnusedFooter'],
            para('GentianOpening', sect(refs('Opening'))) + para('GentianMiddle', sect(refs('Body')))
            + (para() if paragraph else ''), sect(refs('Unused')),
            extra_parts=parts, relations_extra=relations, content_types_extra=overrides, styles_xml=styles,
            assertions=[{'type': 'marker-region', 'version': 2, 'marker': marker, 'occurrence': 1,
                         'page': page, 'rect': [0, 0, 612, 792]} for marker, page in
                        [('GentianOpening', 1), ('GentianMiddle', 2),
                         ('GentianOpeningHeader', 1), ('GentianOpeningFooter', 1),
                         ('GentianBodyHeader', 2), ('GentianBodyFooter', 2),
                         ('GentianUnusedHeader', 3), ('GentianUnusedFooter', 3)]])


def font_table_class_cases(add):
    """Missing-font descriptors paired with an explicitly installed family of the same class."""
    descriptors = [
        ('sans', 'Maranta One', '<w:family w:val="swiss"/>', 'Liberation Sans'),
        ('serif', 'Maranta Two', '<w:family w:val="roman"/>', 'Liberation Serif'),
        ('mono', 'Maranta Three', '<w:family w:val="modern"/><w:pitch w:val="fixed"/>', 'Liberation Mono'),
        ('panose-mono', 'Maranta Four', '<w:panose1 w:val="02070309020205020404"/>', 'Liberation Mono'),
    ]
    for kind, alias, properties, installed in descriptors:
        for control in (False, True):
            family = installed if control else alias
            styles = (f'<w:styles xmlns:w="{W}"><w:docDefaults><w:rPrDefault><w:rPr>'
                      f'<w:rFonts w:ascii="{family}" w:hAnsi="{family}"/><w:sz w:val="22"/>'
                      '</w:rPr></w:rPrDefault><w:pPrDefault><w:pPr><w:spacing w:after="120"/>'
                      '</w:pPr></w:pPrDefault></w:docDefaults>'
                      '<w:style w:type="paragraph" w:default="1" w:styleId="Normal"><w:name w:val="Normal"/></w:style></w:styles>')
            labels = ['MarantaHeading', 'MarantaLedger narrow letters keep their declared spacing', 'iiii After', 'MarantaFooter']
            tabs = '<w:tabs><w:tab w:val="left" w:pos="360"/><w:tab w:val="left" w:pos="720"/></w:tabs>'
            body = para(labels[1]) + para(props=tabs, runs=run('iiii') + '<w:r><w:tab/></w:r>' + run('After'))
            sect = section().replace('<w:sectPr>', '<w:sectPr><w:headerReference w:type="default" r:id="rStory"/>'
                                     '<w:footerReference w:type="default" r:id="rStory1"/>')
            add('font-table-' + kind + ('-named-control' if control else '-declared'), 'paragraphs',
                'Missing font uses ' + kind + ' metadata; ' + ('explicit installed-family control' if control else 'declared class')
                + ' (Docxodus #1574)', labels, body, sect, styles_xml=styles, font=installed,
                stories=[('header', para(labels[0])), ('footer', para(labels[3]))],
                extra_parts={'word/fontTable.xml': f'<w:fonts xmlns:w="{W}"><w:font w:name="{alias}">{properties}</w:font></w:fonts>'},
                relations_extra=[('rFonts', 'fontTable', 'fontTable.xml')],
                content_types_extra='<Override PartName="/word/fontTable.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.fontTable+xml"/>',
                assertions=[{'type': 'required-font-family', 'version': 1, 'family': installed}]
                    + [{'type': 'marker-reference-position', 'version': 1, 'marker': marker, 'tolerancePt': 0.5}
                       for marker in ' '.join(labels).split()])


def semantic_bullet_cases(add, cases):
    """Original familiar glyphs, Unicode controls, and an unchanged checkbox in each input."""
    styles = (f'<w:styles xmlns:w="{W}"><w:docDefaults><w:rPrDefault><w:rPr>'
              f'<w:rFonts w:ascii="{FONT}" w:hAnsi="{FONT}"/><w:sz w:val="22"/>'
              '</w:rPr></w:rPrDefault></w:docDefaults><w:style w:type="paragraph" '
              'w:default="1" w:styleId="Normal"><w:name w:val="Normal"/></w:style></w:styles>')
    def definition(number, glyph, font):
        return (f'<w:abstractNum w:abstractNumId="{number}"><w:lvl w:ilvl="0"><w:start w:val="1"/>'
                f'<w:numFmt w:val="bullet"/><w:suff w:val="tab"/><w:lvlText w:val="{glyph}"/>'
                '<w:lvlJc w:val="left"/><w:pPr><w:ind w:left="720" w:hanging="360"/></w:pPr>'
                f'<w:rPr><w:rFonts w:ascii="{font}" w:hAnsi="{font}"/></w:rPr></w:lvl></w:abstractNum>')
    for kind, glyph, font, unicode_glyph, control_font, native_font in (
            ('symbol', '\uf0b7', 'Symbol', '•', FONT, 'Standard Symbols PS'),
            ('courier', 'o', 'Courier New', '◦', 'OpenSymbol', 'Courier New')):
        for control in (False, True):
            marker, marker_font = (unicode_glyph, control_font) if control else (glyph, font)
            numbering = (f'<w:numbering xmlns:w="{W}">' + definition(0, marker, marker_font)
                         + definition(1, '☐', 'DejaVu Sans')
                         + '<w:num w:numId="1"><w:abstractNumId w:val="0"/></w:num>'
                         + '<w:num w:numId="2"><w:abstractNumId w:val="1"/></w:num></w:numbering>')
            labels = ['CamassiaHarbor', 'CamassiaLedger', 'CamassiaConfirm']
            body = ''.join(para(label, '<w:numPr><w:ilvl w:val="0"/>'
                               f'<w:numId w:val="{1 if i < 2 else 2}"/></w:numPr>') for i, label in enumerate(labels))
            visible = unicode_glyph if control or kind == 'symbol' else glyph
            add('semantic-bullet-' + kind + ('-unicode-control' if control else '-font-glyph'),
                'paragraphs', 'Familiar ' + kind + ' bullet and Unicode control retain a separate checkbox (Docxodus #1623)',
                [visible, labels[0], visible, labels[1], '☐', labels[2]], body,
                styles_xml=styles, numbering_xml=numbering,
                assertions=[{'type': 'marker-reference-position', 'version': 1, 'marker': label, 'tolerancePt': 0.5}
                            for label in labels])
            # These independently provisioned physical faces define the native font policy.
            physical = control_font if control else native_font
            if physical != FONT:
                cases[-1]['fonts'].append(physical)
            cases[-1]['fonts'].append('DejaVu Sans')


# Word 2024 marker boxes (PDF points, top and bottom) for the Docxodus #1553 cases.
MARRAM_REGIONS = {
    'automatic-spacing-first-paragraph': {'MarramFirst': (74.2, 87.5), 'MarramSecond': (104.2, 117.5), 'MarramClose': (134.2, 147.5)},
    'automatic-spacing-first-paragraph-control': {'MarramFirst': (79.2, 92.5), 'MarramSecond': (100.2, 113.5), 'MarramClose': (121.2, 134.5)},
    'automatic-spacing-table-cell': {'MarramOpen': (74.2, 87.5), 'MarramFirst': (90.1, 103.4), 'MarramSecond': (120.1, 133.4), 'MarramThird': (150.1, 163.4), 'MarramClose': (166.2, 179.5)},
    'automatic-spacing-table-cell-control': {'MarramOpen': (74.2, 87.5), 'MarramFirst': (95.2, 108.5), 'MarramSecond': (116.2, 129.5), 'MarramThird': (137.2, 150.5), 'MarramClose': (158.2, 171.5)},
    'automatic-spacing-beside-table': {'MarramOpen': (74.2, 87.5), 'MarramFirst': (104.2, 117.5), 'MarramCell': (134.2, 147.5), 'MarramSecond': (164.2, 177.5), 'MarramClose': (194.2, 207.5)},
    'automatic-spacing-beside-table-control': {'MarramOpen': (74.2, 87.5), 'MarramFirst': (95.2, 108.5), 'MarramCell': (116.2, 129.5), 'MarramSecond': (137.2, 150.5), 'MarramClose': (158.2, 171.5)},
    'contextual-spacing-absorbs-before': {'MarramOpen': (74.2, 87.5), 'MarramFirst': (90.1, 103.4), 'MarramSecond': (115.1, 128.4), 'MarramClose': (131.2, 144.5)},
    'contextual-spacing-absorbs-before-control': {'MarramOpen': (74.2, 87.5), 'MarramFirst': (90.1, 103.4), 'MarramSecond': (111.1, 124.4), 'MarramClose': (127.2, 140.5)},
}


def automatic_spacing_cases(add):
    """Automatic and contextual paragraph spacing at the edges Word 2024 was printed at (Docxodus #1553)."""
    styles = (f'<w:styles xmlns:w="{W}"><w:docDefaults><w:rPrDefault><w:rPr>'
              f'<w:rFonts w:ascii="{FONT}" w:hAnsi="{FONT}" w:eastAsia="{FONT}" w:cs="{FONT}"/>'
              '<w:color w:val="000000"/><w:sz w:val="24"/></w:rPr></w:rPrDefault></w:docDefaults>'
              '<w:style w:type="paragraph" w:default="1" w:styleId="Normal"><w:name w:val="Normal"/></w:style></w:styles>')
    line = 'w:line="320" w:lineRule="exact"'

    def plain(text, before=0, after=0, contextual=False):
        return para(text, f'<w:spacing w:before="{before}" w:after="{after}" {line}/>'
                    + ('<w:contextualSpacing/>' if contextual else ''))

    def automatic(text, on):
        flags = ' w:beforeAutospacing="1" w:afterAutospacing="1"' if on else ''
        return para(text, f'<w:spacing w:before="100" w:after="100"{flags} {line}/>')

    def table(content):
        return ('<w:tbl><w:tblPr><w:tblW w:w="5000" w:type="dxa"/><w:tblLayout w:type="fixed"/></w:tblPr>'
                '<w:tblGrid><w:gridCol w:w="5000"/></w:tblGrid><w:tr><w:tc><w:tcPr><w:tcW w:w="5000" w:type="dxa"/>'
                '</w:tcPr>' + content + '</w:tc></w:tr></w:tbl>')

    bodies = {
        'first-paragraph': lambda on: automatic('MarramFirst', on) + automatic('MarramSecond', on) + plain('MarramClose'),
        'table-cell': lambda on: plain('MarramOpen') + table(automatic('MarramFirst', on) + automatic('MarramSecond', on)
                                                              + automatic('MarramThird', on)) + plain('MarramClose'),
        'beside-table': lambda on: plain('MarramOpen') + automatic('MarramFirst', on) + table(plain('MarramCell'))
        + automatic('MarramSecond', on) + plain('MarramClose'),
    }
    for kind, body in bodies.items():
        for control in (False, True):
            case_id = 'automatic-spacing-' + kind + ('-control' if control else '')
            markers = MARRAM_REGIONS[case_id]
            add(case_id, 'paragraphs',
                f'Automatic paragraph spacing {"off" if control else "on"} at a {kind.replace("-", " ")} '
                '(Word 2024 measured, Docxodus #1553)', [' '.join(markers)], body(not control), styles_xml=styles,
                assertions=[{'type': 'marker-region', 'version': 2, 'marker': marker, 'occurrence': 1, 'page': 1,
                             'rect': [0, top, 612, bottom], 'tolerancePt': 1} for marker, (top, bottom) in markers.items()])
    for second in (False, True):
        case_id = 'contextual-spacing-absorbs-before' + ('-control' if second else '')
        markers = MARRAM_REGIONS[case_id]
        add(case_id, 'paragraphs',
            'Contextual spacing on the ' + ('second' if second else 'first') + ' of two same-style paragraphs, 5pt after '
            'then 14pt before (Word 2024 measured, Docxodus #1553)', [' '.join(markers)],
            plain('MarramOpen') + plain('MarramFirst', after=100, contextual=not second)
            + plain('MarramSecond', before=280, contextual=second) + plain('MarramClose'), styles_xml=styles,
            assertions=[{'type': 'marker-region', 'version': 2, 'marker': marker, 'occurrence': 1, 'page': 1,
                         'rect': [0, top, 612, bottom], 'tolerancePt': 1} for marker, (top, bottom) in markers.items()])


# Word 2024 marker boxes (PDF points, top and bottom) for the second set of Docxodus #1553 cases.
MARRAM_STORY_REGIONS = {
    'compat-spacing-adds': {'MarramOpen': (74.2, 87.5), 'MarramFirst': (104.2, 117.5), 'MarramSecond': (148.2, 161.5), 'MarramClose': (178.2, 191.5)},
    'compat-spacing-adds-control': {'MarramOpen': (74.2, 87.5), 'MarramFirst': (104.2, 117.5), 'MarramSecond': (134.2, 147.5), 'MarramClose': (164.2, 177.5)},
    'header-automatic-spacing': {'MarramHeadFirst': (38.1, 51.4), 'MarramHeadLast': (68.2, 81.5), 'MarramBody': (98.2, 111.5)},
    'header-automatic-spacing-control': {'MarramHeadFirst': (43.2, 56.5), 'MarramHeadLast': (64.2, 77.5), 'MarramBody': (85.2, 98.5)},
}


def compat_and_header_spacing_cases(add):
    """Word 2024 adds space after to space before under doNotUseHTMLParagraphAutoSpacing, and applies
    automatic spacing in a header, 14pt after its last paragraph included (Docxodus #1553)."""
    styles = (f'<w:styles xmlns:w="{W}"><w:docDefaults><w:rPrDefault><w:rPr>'
              f'<w:rFonts w:ascii="{FONT}" w:hAnsi="{FONT}" w:eastAsia="{FONT}" w:cs="{FONT}"/>'
              '<w:color w:val="000000"/><w:sz w:val="24"/></w:rPr></w:rPrDefault></w:docDefaults>'
              '<w:style w:type="paragraph" w:default="1" w:styleId="Normal"><w:name w:val="Normal"/></w:style></w:styles>')
    line = 'w:line="320" w:lineRule="exact"'

    def spaced(text, value, flags=''):
        return para(text, f'<w:spacing w:before="{value}" w:after="{value}"{flags} {line}/>')

    def regions(case_id):
        return [{'type': 'marker-region', 'version': 2, 'marker': marker, 'occurrence': 1, 'page': 1,
                 'rect': [0, top, 612, bottom], 'tolerancePt': 1}
                for marker, (top, bottom) in MARRAM_STORY_REGIONS[case_id].items()]

    for control in (False, True):
        case_id = 'compat-spacing-adds' + ('-control' if control else '')
        compat = '' if control else '<w:doNotUseHTMLParagraphAutoSpacing/>'
        settings = f'<w:settings xmlns:w="{W}">' + SETTINGS_BODY.replace('<w:compat>', '<w:compat>' + compat) + '</w:settings>'
        add(case_id, 'paragraphs',
            ('Without' if control else 'With') + ' doNotUseHTMLParagraphAutoSpacing, 14pt after then 14pt before '
            '(Word 2024 measured, Docxodus #1553)', [' '.join(MARRAM_STORY_REGIONS[case_id])],
            spaced('MarramOpen', 0) + spaced('MarramFirst', 280) + spaced('MarramSecond', 280) + spaced('MarramClose', 0),
            styles_xml=styles, extra_parts={'word/settings.xml': settings}, assertions=regions(case_id))
    for control in (False, True):
        case_id = 'header-automatic-spacing' + ('-control' if control else '')
        flags = '' if control else ' w:beforeAutospacing="1" w:afterAutospacing="1"'
        add(case_id, 'paragraphs',
            'Automatic paragraph spacing ' + ('off' if control else 'on') + ' in a two-paragraph header '
            '(Word 2024 measured, Docxodus #1553)', [' '.join(MARRAM_STORY_REGIONS[case_id])], spaced('MarramBody', 0),
            section().replace('<w:sectPr>', '<w:sectPr><w:headerReference w:type="default" r:id="rStory"/>'),
            styles_xml=styles, stories=[('header', spaced('MarramHeadFirst', 100, flags) + spaced('MarramHeadLast', 100, flags))],
            assertions=regions(case_id))


# Word 2024 marker boxes (PDF points, top and bottom) for the Docxodus #1652 cases, widened by 1pt:
# Word printed the labels at 72.5, 96.5 and 120.5 without the default and at 72.5, 86.3 and 100.1 with it.
TEASEL_SPACED = {'TeaselOpen': (71.5, 86.8), 'TeaselMiddle': (95.5, 110.8), 'TeaselClose': (119.5, 134.8)}
TEASEL_SINGLE = {'TeaselOpen': (71.5, 86.8), 'TeaselMiddle': (85.3, 100.6), 'TeaselClose': (99.1, 114.4)}
TEASEL_REGIONS = {
    'paragraph-default-missing': TEASEL_SPACED, 'paragraph-default-no-defaults': TEASEL_SPACED,
    'paragraph-default-empty-control': TEASEL_SINGLE, 'paragraph-default-explicit-control': TEASEL_SINGLE,
}


def missing_paragraph_default_cases(add):
    """Word 2024 lays out a styles part without w:pPrDefault at 8pt after and 1.16 lines, and takes a
    w:pPrDefault that is present, even empty, as written (Docxodus #1652)."""
    text = (f'<w:rPr><w:rFonts w:ascii="{FONT}" w:hAnsi="{FONT}" w:eastAsia="{FONT}" w:cs="{FONT}"/>'
            '<w:color w:val="000000"/><w:sz w:val="24"/></w:rPr>')
    single = '<w:pPrDefault><w:pPr><w:spacing w:after="0" w:line="240" w:lineRule="auto"/></w:pPr></w:pPrDefault>'
    normal = '<w:style w:type="paragraph" w:default="1" w:styleId="Normal"><w:name w:val="Normal"/>{}</w:style>'
    shapes = {'missing': (f'<w:docDefaults><w:rPrDefault>{text}</w:rPrDefault></w:docDefaults>' + normal.format(''),
                          'w:docDefaults holds only w:rPrDefault'),
              'no-defaults': (normal.format(text), 'the styles part has no w:docDefaults'),
              'empty-control': (f'<w:docDefaults><w:rPrDefault>{text}</w:rPrDefault><w:pPrDefault/></w:docDefaults>'
                                + normal.format(''), 'w:pPrDefault is present and empty'),
              'explicit-control': (f'<w:docDefaults><w:rPrDefault>{text}</w:rPrDefault>{single}</w:docDefaults>'
                                   + normal.format(''), 'w:pPrDefault states single spacing and no space after')}
    for shape, (styles, description) in shapes.items():
        case_id = 'paragraph-default-' + shape
        markers = TEASEL_REGIONS[case_id]
        add(case_id, 'paragraphs',
            'Three one-line paragraphs with no spacing of their own; ' + description
            + ' (Word 2024 measured, Docxodus #1652)', [' '.join(markers)],
            ''.join('<w:p>' + run(marker) + '</w:p>' for marker in markers),
            styles_xml=f'<w:styles xmlns:w="{W}">{styles}</w:styles>',
            assertions=[{'type': 'marker-region', 'version': 2, 'marker': marker, 'occurrence': 1, 'page': 1,
                         'rect': [0, top, 612, bottom]} for marker, (top, bottom) in markers.items()])


def at_least_and_tracked_grid_cases(add, cases):
    """Word 2024 gives an at-least line max(whole 18pt grid lines, minimum): one grid line below
    the pitch, and the two its text needs for 24pt text at least 30pt. It keeps a document with
    tracked changes on its grid in markup, a line of beforeLines being the pitch, and lays out a
    paragraph that shows a tracked deletion like one without it (Docxodus #1551). Each control drops
    only the grid. Regions are each label's line slot and page: Word's word boxes lie inside them,
    within 0.3pt for the controls' natural lines, and Word drops the space before at the top of a
    later page. The first four kinds don't test baseline placement. A line whose runs differ in weight
    or size takes the grid lines its tallest text needs, and Word centres a grid line's text in its
    grid lines, where a multiple off the grid puts its surplus below the text: the last three kinds'
    regions are the band each line's text occupies. So are the regions of the lines `w:br` splits,
    which Word puts on the grid as it does wrapped ones, with an at-least minimum's surplus above the
    grid lines (and above the text off the grid), and of a 24pt word at 0.8 lines, which Word lays out
    on the grid as at single spacing: that kind's control keeps the grid and drops the multiple."""
    natural = 2355 / 2048 * 12
    # kind: (line, space before, lines per page[, text band offset and height]) with the grid, then without it.
    slots = {'grid-at-least-below-pitch': ((18, 0, 36), (15, 0, 43)),
             'grid-tracked-lines-before': ((18, 18, 18), (natural, 12, 25)),
             'grid-at-least-above-pitch': ((36, 0, 18), (30, 0, 21)),
             'grid-revised-paragraphs': ((18, 0, 36), (natural, 0, 46)),
             'grid-bold-word': ((18, 0, 36, (18 - natural) / 2, natural), (natural, 0, 46)),
             'grid-larger-word': ((36, 0, 18, 18 - natural, 2 * natural), (2 * natural, 0, 23)),
             'grid-text-centred': ((27, 0, 24, (27 - natural) / 2, natural), (1.5 * natural, 0, 31, 0, natural)),
             # Word keeps each three-line paragraph on one page: 45 lines of 46 fit page 1 off the grid.
             'grid-broken-lines': ((18, 0, 36, (18 - natural) / 2, natural), (natural, 0, 45, 0, natural)),
             'grid-broken-at-least': ((20, 0, 30, 2 + (18 - natural) / 2, natural), (20, 0, 30, 20 - natural, natural)),
             'grid-larger-word-reduced': ((36, 0, 18, 18 - natural, 2 * natural), (36, 0, 18, 18 - natural, 2 * natural))}
    # Labels a paragraph, split by `w:br`.
    split = {'grid-broken-lines': 3, 'grid-broken-at-least': 3}

    def regions(labels, line, before, per_page, offset=0, band=None):
        rows = [divmod(index, per_page) for index in range(len(labels))]
        return [{'type': 'marker-region', 'version': 2, 'marker': labels[index], 'occurrence': 1, 'page': page + 1,
                 'rect': [0, 72 + row * (line + before) + (before if page == 0 else 0) + offset,
                          612, 72 + row * (line + before) + (before if page == 0 else 0) + offset
                          + (line if band is None else band)]}
                for index, (page, row) in enumerate(rows) if index in (0, 1, len(labels) - 1) or row == 0 or row == per_page - 1]
    styles = (f'<w:styles xmlns:w="{W}"><w:docDefaults><w:rPrDefault><w:rPr>'
              f'<w:rFonts w:ascii="{FONT}" w:hAnsi="{FONT}" w:eastAsia="{FONT}" w:cs="{FONT}"/>'
              '<w:color w:val="000000"/><w:sz w:val="24"/></w:rPr></w:rPrDefault><w:pPrDefault><w:pPr>'
              '<w:spacing w:before="0" w:after="0" w:line="240" w:lineRule="auto"/></w:pPr></w:pPrDefault></w:docDefaults>'
              '<w:style w:type="paragraph" w:default="1" w:styleId="Normal"><w:name w:val="Normal"/></w:style></w:styles>')
    grid = '<w:docGrid w:type="lines" w:linePitch="360"/></w:sectPr>'
    revision = '<w:ins w:id="1" w:author="Tamarack Reviewer" w:date="2026-11-10T12:00:00Z">'
    deletion = ('<w:del w:id="{}" w:author="Tamarack Reviewer" w:date="2026-11-10T12:00:00Z"><w:r>'
                '<w:delText xml:space="preserve"> Juniper</w:delText></w:r></w:del>')
    large = '<w:sz w:val="48"/>'
    # kind, label count, paragraph properties, markup, description, each label's runs (n counts from 1),
    # and the words shown after each label.
    for kind, count, props, markup, description, runs, *shown in [
        ('grid-at-least-below-pitch', 40, '<w:spacing w:line="300" w:lineRule="atLeast"/>', False, 'At least 15pt',
         lambda n, label: run(label)),
        ('grid-tracked-lines-before', 20, '<w:spacing w:beforeLines="100"/>', True,
         'One line before, a tracked insertion, in markup,',
         lambda n, label: revision + run(label) + '</w:ins>' if n == 20 else run(label)),
        ('grid-at-least-above-pitch', 24, f'<w:spacing w:line="600" w:lineRule="atLeast"/><w:rPr>{large}</w:rPr>', False,
         '24pt text at least 30pt', lambda n, label: run(label, large)),
        ('grid-revised-paragraphs', 50, '', True, 'A tracked deletion shown in each paragraph, in markup,',
         lambda n, label: run(label) + deletion.format(n + 1), ' Juniper'),
        ('grid-bold-word', 50, '', False, 'A bold word after each label',
         lambda n, label: run(label) + run(' Sedge', '<w:b/>'), ' Sedge'),
        ('grid-larger-word', 24, '', False, 'A 24pt word after each 12pt label',
         lambda n, label: run(label) + run(' Sedge', large), ' Sedge'),
        ('grid-text-centred', 30, '<w:spacing w:line="360" w:lineRule="auto"/>', False, '1.5 lines',
         lambda n, label: run(label)),
        ('grid-broken-lines', 48, '', False, 'Three labels a paragraph split by line breaks', lambda n, label: run(label)),
        ('grid-broken-at-least', 36, '<w:spacing w:line="400" w:lineRule="atLeast"/>', False,
         'Three labels a paragraph split by line breaks, at least 20pt,', lambda n, label: run(label)),
        ('grid-larger-word-reduced', 30, '<w:spacing w:line="192" w:lineRule="auto"/>', False,
         'A 24pt word after each 12pt label, 0.8 lines,', lambda n, label: run(label) + run(' Sedge', large), ' Sedge'),
    ]:
        labels = [f'Tamarack{n:02d}' for n in range(1, count + 1)]
        size, numbered = split.get(kind, 1), list(enumerate(labels, 1))
        # Markup shows the deleted words after each label, as the other kinds show their styled words.
        words = [label + ''.join(shown) for label in labels]
        for control in (False, True):
            case_id = kind + ('-control' if control else '')
            # This control drops the multiple, which is what Word ignores on the grid.
            single = control and kind == 'grid-larger-word-reduced'
            body = ''.join(para(props='' if single else props, runs='<w:r><w:br/></w:r>'.join(
                runs(n, label) for n, label in numbered[start:start + size])) for start in range(0, count, size))
            where = (' without a line grid (control)' if control and not single else ' on an 18pt line grid'
                     + (' (control)' if single else ''))
            add(case_id, 'paragraphs', (description.replace('0.8 lines', 'single spacing') if single else description)
                + where + ' (Word 2024 measured, Docxodus #1551)', words, body,
                section().replace('</w:sectPr>', grid) if single or not control else section(), styles_xml=styles,
                assertions=regions(labels, *slots[kind][control]))
            for assertion in cases[-1]['assertions']:
                assertion['tolerancePt'] = 0.5
            if markup:
                cases[-1]['profile'] = {'review': 'markup', 'comments': 'hidden'}


def break_indent_cases(add):
    """Lines after `w:br` in a paragraph that also holds a tab (Docxodus #1654). Word 2024 starts the
    text after a line break at the paragraph's left indent, whatever tab its first line holds: a list
    number's own, a tab that reaches the hanging indent, or one after a first-line indent. Each
    control drops only the tab: the list number goes with it, and a space takes its place after a
    lead label. A region is the horizontal span Word gives a label, the height of the page: 1in
    margins put the text edge at 72pt, the hanging indent's first line at 90pt, the left indent at
    108pt, a 1417-twip first line at 142.85pt and the default tab stop after it at 144pt."""
    styles = (f'<w:styles xmlns:w="{W}"><w:docDefaults><w:rPrDefault><w:rPr>'
              f'<w:rFonts w:ascii="{FONT}" w:hAnsi="{FONT}" w:eastAsia="{FONT}" w:cs="{FONT}"/>'
              '<w:color w:val="000000"/><w:sz w:val="24"/></w:rPr></w:rPrDefault><w:pPrDefault><w:pPr>'
              '<w:spacing w:before="0" w:after="0" w:line="240" w:lineRule="auto"/></w:pPr></w:pPrDefault></w:docDefaults>'
              '<w:style w:type="paragraph" w:default="1" w:styleId="Normal"><w:name w:val="Normal"/></w:style></w:styles>')
    numbering = (f'<w:numbering xmlns:w="{W}"><w:abstractNum w:abstractNumId="0"><w:lvl w:ilvl="0"><w:start w:val="1"/>'
                 '<w:numFmt w:val="decimal"/><w:lvlText w:val="%1."/><w:lvlJc w:val="left"/>'
                 '<w:pPr><w:ind w:left="720" w:hanging="360"/></w:pPr></w:lvl></w:abstractNum>'
                 '<w:num w:numId="1"><w:abstractNumId w:val="0"/></w:num></w:numbering>')
    hanging = '<w:ind w:left="720" w:hanging="360"/>'
    first_line = '<w:ind w:firstLine="1417"/>'
    tab, brk = '<w:r><w:tab/></w:r>', '<w:r><w:br/></w:r>'
    # Each kind of label's 12pt advance (69.2pt, 70.6pt, 13.3pt and 9pt) and under 3pt more: a label
    # one 18pt first-line start off leaves its region.
    widths = {'Open': 72, 'Close': 73, 'Lead': 16, 'number': 12}
    # A lead label and a space, by the font's advances (T 1251, a digit 1024, a space 512 of 2048).
    spaced = 90 + (1251 + 1024 + 512) / 2048 * 12

    def region(marker, left, kind):
        return {'type': 'marker-region', 'version': 2, 'marker': marker, 'occurrence': 1, 'page': 1,
                'rect': [left, 0, left + widths[kind], 792]}

    # kind, description, then for the input and its control: paragraph properties, what precedes the
    # first label, the words shown there, and the left edge of the lead, first-line and later labels.
    for kind, description, shapes in [
        ('numbered', 'in a numbered item',
         (('<w:numPr><w:ilvl w:val="0"/><w:numId w:val="1"/></w:numPr>', lambda n: '', lambda n: f'{n}. ', (90, 108, 108)),
          (hanging, lambda n: '', lambda n: '', (None, 90, 108)))),
        ('hanging-tab', 'after a tab to a hanging indent',
         ((hanging, lambda n: run(f'T{n}') + tab, lambda n: f'T{n} ', (90, 108, 108)),
          (hanging, lambda n: run(f'T{n} '), lambda n: f'T{n} ', (90, spaced, 108)))),
        ('first-line-tab', 'after a tab on an indented first line',
         ((first_line, lambda n: tab, lambda n: '', (None, 144, 72)),
          (first_line, lambda n: '', lambda n: '', (None, 1417 / 20 + 72, 72)))),
    ]:
        for control, (props, before, shown, (lead, first, later)) in enumerate(shapes):
            texts, body, assertions = [], '', []
            for n in range(1, 4):
                opening, closing = f'Teasel{n:02d}Open', f'Teasel{n:02d}Close'
                texts.append(shown(n) + opening + ' ' + closing)
                body += para(props=props, runs=before(n) + run(opening) + brk + run(closing))
                if lead is not None:
                    assertions.append(region(shown(n).strip(), lead, 'number' if kind == 'numbered' else 'Lead'))
                assertions += [region(opening, first, 'Open'), region(closing, later, 'Close')]
            add('break-indent-' + kind + ('-control' if control else ''), 'paragraphs',
                'Text after a line break ' + description + (' with no tab (control)' if control else '')
                + ' starts at the left indent (Word 2024 measured, Docxodus #1654)', texts, body, section(),
                styles_xml=styles, numbering_xml=numbering if kind == 'numbered' and not control else None,
                assertions=assertions)
            for assertion in assertions:
                assertion['tolerancePt'] = 0.5


def collection_font_cases(add):
    """Requested collection-only families beside equivalent standalone-font controls."""
    from .collection_fonts import generate as generate_fonts
    generate_fonts(ROOT)
    for kind in ('ttc', 'otc'):
        labels = ['LIATRIS' + kind.upper(), 'EAST WEST NORTH SOUTH', 'MAPLE OAK ASH', 'LIATRISEND']
        for control in (False, True):
            family = 'Liatris Plain' if control else 'Liatris ' + kind.upper()
            styles = (f'<w:styles xmlns:w="{W}"><w:docDefaults><w:rPrDefault><w:rPr>'
                      f'<w:rFonts w:ascii="{family}" w:hAnsi="{family}"/><w:sz w:val="24"/>'
                      '</w:rPr></w:rPrDefault></w:docDefaults></w:styles>')
            body = ''.join(para(label, '<w:spacing w:before="0" w:after="120" w:line="360" w:lineRule="exact"/>') for label in labels)
            add('font-collection-' + kind + ('-standalone-control' if control else '-requested'),
                'paragraphs', 'Original collection-only face and standalone geometric-font control (Docxodus #1573)',
                labels, body, styles_xml=styles, font=family,
                assertions=[{'type': 'required-font-family', 'version': 1, 'family': family}]
                    + [{'type': 'marker-reference-position', 'version': 1, 'marker': label, 'tolerancePt': 0.5}
                       for label in (labels[0], labels[-1])])


def bordered_spacing_cases(add):
    """Word 2024 draws a paragraph border around the text and w:space only: the 14pt before and after
    lie outside the box and meet the neighbours' spacing as an unbordered paragraph's do, collapsing
    to 14pt, adding to 28pt under doNotUseHTMLParagraphAutoSpacing, and dropping at the top of a later
    page. Paragraphs sharing a box keep the spacing between them (Docxodus #1677). Each control drops
    only the border. Regions are each label's 16pt line slot and page, which hold Word's word boxes."""
    styles = (f'<w:styles xmlns:w="{W}"><w:docDefaults><w:rPrDefault><w:rPr>'
              f'<w:rFonts w:ascii="{FONT}" w:hAnsi="{FONT}" w:eastAsia="{FONT}" w:cs="{FONT}"/>'
              '<w:color w:val="000000"/><w:sz w:val="24"/></w:rPr></w:rPrDefault></w:docDefaults>'
              '<w:style w:type="paragraph" w:default="1" w:styleId="Normal"><w:name w:val="Normal"/></w:style></w:styles>')
    box = '<w:pBdr>' + ''.join(f'<w:{side} w:val="single" w:sz="4" w:space="1" w:color="000000"/>'
                               for side in ('top', 'left', 'bottom', 'right')) + '</w:pBdr>'
    line, space, edge = 16, 14, 1.5  # edge: the 0.5pt border and its 1pt w:space

    def spaced(text, boxed=None):
        value = 0 if boxed is None else space * 20
        return para(text, (box if boxed else '') + f'<w:spacing w:before="{value}" w:after="{value}" w:line="320" w:lineRule="exact"/>')

    fill = [f'Hornbeam{n:02d}' for n in range(1, 41)]
    # kind: description, settings, plain lead labels, spaced labels in the box, spaced labels after it,
    # and the space between a box and the spaced paragraph after it.
    for kind, description, compat, lead, boxed, after, gap in [
            ('outside', '14pt before and after a bordered paragraph', '', ['HornbeamOpen'], ['HornbeamBoxed'], ['HornbeamNext'], space),
            ('group', '14pt before and after each of three paragraphs sharing one border', '', ['HornbeamOpen'],
             ['HornbeamOne', 'HornbeamTwo', 'HornbeamThree'], ['HornbeamNext'], space),
            ('compat', '14pt before and after a bordered paragraph under doNotUseHTMLParagraphAutoSpacing',
             '<w:doNotUseHTMLParagraphAutoSpacing/>', ['HornbeamOpen'], ['HornbeamBoxed'], ['HornbeamNext'], 2 * space),
            ('page-top', 'A bordered paragraph with 14pt before and after moved to the top of page 2', '', fill,
             ['HornbeamBoxed'], ['HornbeamNext'], space)]:
        for control in (False, True):
            case_id = 'border-spacing-' + kind + ('-control' if control else '')
            rim = 0 if control else edge
            between = 2 * space if compat else space
            # Each label's page and the top of its line.
            tops = {label: (1, 72 + line * index) for index, label in enumerate(lead)}
            page, top = (2, 72 - line) if kind == 'page-top' else (1, 72 + line * (len(lead) - 1))
            for index, label in enumerate(boxed):
                top += line + (rim if index == 0 else between) + (0 if index or page == 2 else space)
                tops[label] = (page, top)
            top += line + rim + gap
            tops[after[0]] = (page, top)
            close = [] if kind == 'page-top' else ['HornbeamClose']
            if close:
                tops[close[0]] = (page, top + line + space)
            settings = f'<w:settings xmlns:w="{W}">' + SETTINGS_BODY.replace('<w:compat>', '<w:compat>' + compat) + '</w:settings>'
            add(case_id, 'paragraphs', description + (', without the border' if control else '')
                + ' (Word 2024 measured, Docxodus #1677)', [' '.join(lead + boxed + after + close)],
                ''.join(spaced(label) for label in lead) + ''.join(spaced(label, not control) for label in boxed)
                + ''.join(spaced(label, False) for label in after) + ''.join(spaced(label) for label in close),
                styles_xml=styles, extra_parts={'word/settings.xml': settings},
                assertions=[{'type': 'marker-region', 'version': 2, 'marker': label, 'occurrence': 1, 'page': where,
                             'rect': [0, start, 612, start + line]}
                            for label, (where, start) in tops.items() if label in (lead[0], lead[-1], *boxed, *after, *close)])


def bordered_box_cases(add):
    """What else Word 2024 does with the box around bordered paragraphs (Docxodus #1692): a paragraph's
    w:between is a rule below it with w:space on both sides, also beside a paragraph of the same box
    that has none; contextual spacing applies across the edge of the box; a page start or a keep on
    a bordered paragraph is honoured; and shading fills the box to its border. Each control drops
    only the property under test. Regions are each label's 16pt line slot and page, which hold
    Word's word boxes; the shading pair also declares the fill Word paints."""
    styles = (f'<w:styles xmlns:w="{W}"><w:docDefaults><w:rPrDefault><w:rPr>'
              f'<w:rFonts w:ascii="{FONT}" w:hAnsi="{FONT}" w:eastAsia="{FONT}" w:cs="{FONT}"/>'
              '<w:color w:val="000000"/><w:sz w:val="24"/></w:rPr></w:rPrDefault><w:pPrDefault><w:pPr>'
              '<w:spacing w:before="0" w:after="0" w:line="240" w:lineRule="auto"/></w:pPr></w:pPrDefault></w:docDefaults>'
              '<w:style w:type="paragraph" w:default="1" w:styleId="Normal"><w:name w:val="Normal"/></w:style></w:styles>')
    sides = ''.join(f'<w:{side} w:val="single" w:sz="4" w:space="1" w:color="000000"/>'
                    for side in ('top', 'left', 'bottom', 'right'))
    between = '<w:between w:val="single" w:sz="4" w:space="1" w:color="000000"/>'
    box, ruled = f'<w:pBdr>{sides}</w:pBdr>', f'<w:pBdr>{sides}{between}</w:pBdr>'
    contextual, page_start, keep = '<w:contextualSpacing/>', '<w:pageBreakBefore/>', '<w:keepNext/>'
    fill = [176, 196, 222]
    shading = '<w:shd w:val="clear" w:color="auto" w:fill="B0C4DE"/>'

    def spaced(text, value=0, before='', after=''):
        return para(text, f'{before}<w:spacing w:before="{value * 20}" w:after="{value * 20}" w:line="320" w:lineRule="exact"/>{after}')

    def painted(left, top, right, bottom):
        # Word's fill, in points; coverage is its area in the 96dpi pixels the inspection counts.
        return {'type': 'color-geometry', 'version': 1, 'page': 1, 'rgb': fill, 'adjudicated': 'word', 'tolerancePt': 2,
                'coverageTolerance': .1, 'boundsPt': [left, top, right, bottom], 'coverage': (right - left) * (bottom - top) / .75 ** 2}

    lead = [f'Whitebeam{n:02d}' for n in range(1, 40)]
    # kind: description, body, what the control drops, then each label's page and line top with and
    # without it, and the fill Word paints with and without it.
    for kind, description, body, dropped, tops, control_tops, fills in [
            ('between', 'A rule between the three paragraphs of a box, 14pt before and after each',
             spaced('WhitebeamOpen') + ''.join(spaced(label, 14, ruled) for label in ('WhitebeamOne', 'WhitebeamTwo', 'WhitebeamThree'))
             + spaced('WhitebeamNext', 14) + spaced('WhitebeamClose'), between,
             # 14pt, w:space, the 0.5pt rule and w:space again separate the members.
             {'WhitebeamOpen': (1, 72), 'WhitebeamOne': (1, 103.5), 'WhitebeamTwo': (1, 136), 'WhitebeamThree': (1, 168.5),
              'WhitebeamNext': (1, 200), 'WhitebeamClose': (1, 230)},
             {'WhitebeamOpen': (1, 72), 'WhitebeamOne': (1, 103.5), 'WhitebeamTwo': (1, 133.5), 'WhitebeamThree': (1, 163.5),
              'WhitebeamNext': (1, 195), 'WhitebeamClose': (1, 225)}, None),
            ('between-mixed', 'A paragraph without w:between between two that have it, in one box',
             spaced('WhitebeamOpen') + spaced('WhitebeamOne', 14, ruled) + spaced('WhitebeamTwo', 14, box)
             + spaced('WhitebeamThree', 14, ruled) + spaced('WhitebeamClose'), between,
             # Below the first: 14pt, its rule and the rule's w:space. Below the second: 14pt and the third's w:space.
             {'WhitebeamOpen': (1, 72), 'WhitebeamOne': (1, 103.5), 'WhitebeamTwo': (1, 135), 'WhitebeamThree': (1, 166),
              'WhitebeamClose': (1, 197.5)},
             {'WhitebeamOpen': (1, 72), 'WhitebeamOne': (1, 103.5), 'WhitebeamTwo': (1, 133.5), 'WhitebeamThree': (1, 163.5),
              'WhitebeamClose': (1, 195)}, None),
            ('contextual-edge', 'Contextual spacing on a bordered paragraph and both neighbours of its style',
             spaced('WhitebeamOpen', 0, '', contextual) + spaced('WhitebeamBoxed', 14, box, contextual)
             + spaced('WhitebeamNext', 14, '', contextual) + spaced('WhitebeamClose'), contextual,
             {'WhitebeamOpen': (1, 72), 'WhitebeamBoxed': (1, 89.5), 'WhitebeamNext': (1, 107), 'WhitebeamClose': (1, 123)},
             {'WhitebeamOpen': (1, 72), 'WhitebeamBoxed': (1, 103.5), 'WhitebeamNext': (1, 135), 'WhitebeamClose': (1, 165)}, None),
            ('page-start', 'A bordered paragraph with pageBreakBefore',
             spaced('WhitebeamOpen') + spaced('WhitebeamBoxed', 14, page_start + box) + spaced('WhitebeamNext', 14), page_start,
             {'WhitebeamOpen': (1, 72), 'WhitebeamBoxed': (2, 73.5), 'WhitebeamNext': (2, 105)},
             {'WhitebeamOpen': (1, 72), 'WhitebeamBoxed': (1, 103.5), 'WhitebeamNext': (1, 135)}, None),
            ('keep-next', 'A bordered paragraph kept with a next paragraph that does not fit the page',
             ''.join(spaced(label) for label in lead) + spaced('WhitebeamKept', 0, keep + box) + spaced('WhitebeamNext'), keep,
             {lead[0]: (1, 72), lead[-1]: (1, 680), 'WhitebeamKept': (2, 73.5), 'WhitebeamNext': (2, 91)},
             {lead[0]: (1, 72), lead[-1]: (1, 680), 'WhitebeamKept': (1, 697.5), 'WhitebeamNext': (2, 72)}, None),
            ('shading', 'A shaded bordered paragraph, 14pt before and after',
             spaced('WhitebeamOpen') + spaced('WhitebeamBoxed', 14, box + shading) + spaced('WhitebeamClose'), box,
             {'WhitebeamOpen': (1, 72), 'WhitebeamBoxed': (1, 103.5), 'WhitebeamClose': (1, 135)},
             {'WhitebeamOpen': (1, 72), 'WhitebeamBoxed': (1, 102), 'WhitebeamClose': (1, 132)},
             # Inside the border, through its w:space; without one, the line itself (Word runs 1.4pt past the text).
             (painted(69.6, 102.5, 542.5, 120.5), painted(70.6, 102, 541.5, 118)))]:
        for control in (False, True):
            where = control_tops if control else tops
            labels = re.findall(r'Whitebeam\w+', body)
            add('border-' + kind + ('-control' if control else ''), 'paragraphs',
                description + (', without ' + {between: 'the rule', contextual: 'contextual spacing', page_start: 'the page start',
                                               keep: 'the keep', box: 'the border'}[dropped] if control else '')
                + ' (Word 2024 measured, Docxodus #1692)', [' '.join(labels)],
                body.replace(dropped, '') if control else body, styles_xml=styles,
                assertions=[{'type': 'marker-region', 'version': 2, 'marker': label, 'occurrence': 1, 'page': page,
                             'rect': [0, top, 612, top + 16]} for label, (page, top) in where.items()]
                + ([fills[control]] if fills else []))


def bordered_slab_cases(add):
    """Inside a box each paragraph owns a slab, from the paragraph above (or the top border) to its
    own last line and space after (or the bottom border), and Word 2024 fills that slab with the
    paragraph's own shading and draws its w:between rule at the slab's foot; a box open on one side
    is still filled from its top border to its bottom border; and w:keepNext on the last paragraph
    of a box moves that paragraph alone, splitting the box (Docxodus #1692). Regions are each
    label's 16pt line slot and page, which hold Word's word boxes; fills and the coloured rule are
    declared as Word paints them."""
    styles = (f'<w:styles xmlns:w="{W}"><w:docDefaults><w:rPrDefault><w:rPr>'
              f'<w:rFonts w:ascii="{FONT}" w:hAnsi="{FONT}" w:eastAsia="{FONT}" w:cs="{FONT}"/>'
              '<w:color w:val="000000"/><w:sz w:val="24"/></w:rPr></w:rPrDefault><w:pPrDefault><w:pPr>'
              '<w:spacing w:before="0" w:after="0" w:line="240" w:lineRule="auto"/></w:pPr></w:pPrDefault></w:docDefaults>'
              '<w:style w:type="paragraph" w:default="1" w:styleId="Normal"><w:name w:val="Normal"/></w:style></w:styles>')

    def border(sides=('top', 'left', 'bottom', 'right'), space=1, between=''):
        return '<w:pBdr>' + ''.join(f'<w:{side} w:val="single" w:sz="4" w:space="{space}" w:color="000000"/>'
                                    for side in sides) + between + '</w:pBdr>'

    def shade(rgb):
        return '<w:shd w:val="clear" w:color="auto" w:fill="%02X%02X%02X"/>' % tuple(rgb)

    def spaced(text, before=0, after=0, props=''):
        return para(text, f'{props}<w:spacing w:before="{before * 20}" w:after="{after * 20}" w:line="320" w:lineRule="exact"/>')

    def painted(rgb, left, top, right, bottom):
        # Word's paint, in points; coverage is its area in the 96dpi pixels the inspection counts.
        return {'type': 'color-geometry', 'version': 1, 'page': 1, 'rgb': rgb, 'adjudicated': 'word', 'tolerancePt': 2,
                'coverageTolerance': .1, 'boundsPt': [left, top, right, bottom], 'coverage': (right - left) * (bottom - top) / .75 ** 2}

    blue, sand, ink = [176, 196, 222], [224, 176, 128], [0, 72, 120]
    box, keep = border(), '<w:keepNext/>'
    # A 3pt rule in its own colour, so that the raster scan can place it.
    ruled = border(between='<w:between w:val="single" w:sz="24" w:space="1" w:color="%02X%02X%02X"/>' % tuple(ink))
    lead = [f'Blackthorn{n:02d}' for n in range(1, 39)]
    led = ''.join(spaced(label) for label in lead)

    def pair(first, second):
        return spaced('BlackthornOpen') + first + second + spaced('BlackthornClose')

    # kind: description of the input and of its control, both bodies, each label's page and line top
    # in both, and what Word paints in both.
    for kind, description, control_description, body, control_body, tops, control_tops, paints, control_paints in [
            ('keep-last', 'keepNext on the last of two paragraphs in one box, whose next paragraph does not fit the page',
             'Two paragraphs in one box whose next paragraph does not fit the page, without the keep',
             led + spaced('BlackthornOne', props=box) + spaced('BlackthornTwo', props=keep + box) + spaced('BlackthornNext'),
             led + spaced('BlackthornOne', props=box) + spaced('BlackthornTwo', props=box) + spaced('BlackthornNext'),
             {lead[0]: (1, 72), lead[-1]: (1, 664), 'BlackthornOne': (1, 681.5), 'BlackthornTwo': (2, 72), 'BlackthornNext': (2, 89.5)},
             {lead[0]: (1, 72), lead[-1]: (1, 664), 'BlackthornOne': (1, 681.5), 'BlackthornTwo': (1, 697.5), 'BlackthornNext': (2, 72)},
             [], []),
            ('shading-mixed', 'Two paragraphs of one box with different shading, 5pt after the first and 20pt before the second',
             'Two paragraphs of one box with the same shading, 5pt after the first and 20pt before the second',
             pair(spaced('BlackthornOne', 14, 5, box + shade(blue)), spaced('BlackthornTwo', 20, 14, box + shade(sand))),
             pair(spaced('BlackthornOne', 14, 5, box + shade(blue)), spaced('BlackthornTwo', 20, 14, box + shade(blue))),
             {'BlackthornOpen': (1, 72), 'BlackthornOne': (1, 103.5), 'BlackthornTwo': (1, 139.5), 'BlackthornClose': (1, 171)},
             {'BlackthornOpen': (1, 72), 'BlackthornOne': (1, 103.5), 'BlackthornTwo': (1, 139.5), 'BlackthornClose': (1, 171)},
             [painted(blue, 69.6, 102.5, 542.5, 124.6), painted(sand, 69.6, 124.6, 542.5, 156.5)],
             [painted(blue, 69.6, 102.5, 542.5, 156.5)]),
            ('shading-open-side', 'A shaded paragraph with top, left and bottom borders and none on the right',
             'A shaded paragraph with a border on all four sides',
             pair(spaced('BlackthornOne', 14, 14, border(('top', 'left', 'bottom'), 4) + shade(blue)), ''),
             pair(spaced('BlackthornOne', 14, 14, border(space=4) + shade(blue)), ''),
             {'BlackthornOpen': (1, 72), 'BlackthornOne': (1, 106.5), 'BlackthornClose': (1, 141)},
             {'BlackthornOpen': (1, 72), 'BlackthornOne': (1, 106.5), 'BlackthornClose': (1, 141)},
             [painted(blue, 70.6, 102.5, 541.5, 126.5)], [painted(blue, 66.6, 102.5, 545.5, 126.5)]),
            ('between-position', 'A rule between two paragraphs of a box, 5pt after the first and 20pt before the second',
             'A rule between two paragraphs of a box, 20pt after the first and 5pt before the second',
             pair(spaced('BlackthornOne', 14, 5, ruled), spaced('BlackthornTwo', 20, 14, ruled)),
             pair(spaced('BlackthornOne', 14, 20, ruled), spaced('BlackthornTwo', 5, 14, ruled)),
             {'BlackthornOpen': (1, 72), 'BlackthornOne': (1, 103.5), 'BlackthornTwo': (1, 144.5), 'BlackthornClose': (1, 176)},
             {'BlackthornOpen': (1, 72), 'BlackthornOne': (1, 103.5), 'BlackthornTwo': (1, 144.5), 'BlackthornClose': (1, 176)},
             [painted(ink, 69.6, 125.5, 542.5, 128.5)], [painted(ink, 69.6, 140.5, 542.5, 143.5)])]:
        for control in (False, True):
            content = control_body if control else body
            add('border-' + kind + ('-control' if control else ''), 'paragraphs',
                (control_description if control else description) + ' (Word 2024 measured, Docxodus #1692)',
                [' '.join(re.findall(r'Blackthorn\w+', content))], content, styles_xml=styles,
                assertions=[{'type': 'marker-region', 'version': 2, 'marker': label, 'occurrence': 1, 'page': page,
                             'rect': [0, top, 612, top + 16]} for label, (page, top) in (control_tops if control else tops).items()]
                + (control_paints if control else paints))


def para(text='', props='', runs=None):
    return f'<w:p><w:pPr>{props}</w:pPr>{run(text) if runs is None else runs}</w:p>'


def section_mark_cases(add):
    """Empty paragraphs that only carry a section break (Docxodus #1572). Word 2024 sets the mark on
    the preceding paragraph's last line; each control carries the same break on that line itself."""
    single = '<w:spacing w:before="0" w:after="0" w:line="240" w:lineRule="auto"/>'
    spaced = '<w:spacing w:before="0" w:after="160" w:line="259" w:lineRule="auto"/>'
    mark = lambda props: para(props=props + section(), runs='')
    for name, props, kind in (('continuous', single, 'continuous'), ('spaced', spaced, 'continuous'),
                              ('two-column', single, 'continuous')):
        labels = ['HeronAbove', 'HeronBelow']
        final = section(2 if name == 'two-column' else 1, kind)
        for control in (False, True):
            body = (para(labels[0], props + (section() if control else '')) + ('' if control else mark(props))
                    + para(labels[1], props))
            add('section-mark-' + name + ('-control' if control else ''), 'sections',
                f'Empty paragraph carrying a section break before a {kind} {name} section; control carries the break '
                'on the preceding line (Docxodus #1572)', labels, body, final,
                assertions=[{'type': 'marker-reference-position', 'version': 1, 'marker': label, 'tolerancePt': 0.5}
                            for label in labels])
    brk = '<w:p><w:r><w:br w:type="page"/></w:r></w:p>'
    labels = [f'Kestrel{n}{line}' for n in ('One', 'Two', 'Three') for line in ('Open', 'Close')]
    for control in (False, True):
        part = lambda n: para(labels[2 * n], single) + para(labels[2 * n + 1], single)
        gap = mark(single) if control else brk + mark(single)
        add('section-mark-after-page-break' + ('-control' if control else ''), 'sections',
            'Page break before an empty next-page section mark adds no page; control has the mark alone (Docxodus #1572)',
            labels, part(0) + gap + part(1) + gap + part(2), section(),
            assertions=[{'type': 'marker-region', 'version': 2, 'marker': label, 'occurrence': 1,
                         'page': index // 2 + 1, 'rect': [0, 0, 612, 792]} for index, label in enumerate(labels)])


def custom_xml_link(content, wrapped):
    """Original inline carrier shared by the PDF and redline comparison cases."""
    if wrapped:
        content = ('<w:customXml w:element="entry"><w:customXmlPr>'
                   '<w:attr w:name="key" w:val="cedar"/></w:customXmlPr>' + content + '</w:customXml>')
    return '<w:hyperlink w:anchor="BirchTarget">' + content + '</w:hyperlink>'


# Docxodus #1384: package shapes the Open XML SDK refuses at open. Each reproducer breaks exactly one
# of the control's three well-formed features: a typed embedded-font part, a glossary document with
# its own content type, and an external hyperlink under its own relationship id.
PACKAGE_SHAPES = ('typed-parts-control', 'untyped-font', 'generic-glossary', 'shared-relationship-id')
PACKAGE_LINK_TARGET = 'https://example.com/terms'
# An invented font key; the embedded part holds placeholder bytes, not a font program.
PACKAGE_FONT_KEY = '{5D0C8A31-7B42-4E96-A1F3-2C6B9E4D7A10}'


def package_shape(shape):
    """Extra parts, relationships and content types for one #1384 package shape.

    Returns the literal parts, the main document's added relationships as (id, type, target[, mode])
    and the [Content_Types].xml elements to add. The hyperlink relationship id is `rSettings`, the
    settings part's own id, for the shared-id reproducer, and `rLink` otherwise."""
    from .common import PLACEHOLDER_FONT_BYTES
    if shape not in PACKAGE_SHAPES:
        raise ValueError('Unknown package shape: ' + shape)
    wml = 'application/vnd.openxmlformats-officedocument.wordprocessingml.'
    parts = {
        'word/fontTable.xml': (f'<w:fonts xmlns:w="{W}" xmlns:r="{R}"><w:font w:name="ExampleSans">'
                               f'<w:embedRegular w:fontKey="{PACKAGE_FONT_KEY}" r:id="rIdEmb1"/></w:font></w:fonts>'),
        'word/_rels/fontTable.xml.rels': ('<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
                                          f'<Relationship Id="rIdEmb1" Type="{R}/font" Target="fonts/ExampleSans-regular.ttf"/></Relationships>'),
        'word/fonts/ExampleSans-regular.ttf': PLACEHOLDER_FONT_BYTES,
        'word/glossary/document.xml': (f'<w:glossaryDocument xmlns:w="{W}"><w:docParts><w:docPart><w:docPartPr>'
                                       '<w:name w:val="ExampleBlock"/><w:category><w:name w:val="General"/><w:gallery w:val="placeholder"/></w:category>'
                                       '<w:guid w:val="{8E2F4B6A-1C3D-4A5E-9F70-B1D2C3E4F5A6}"/></w:docPartPr>'
                                       '<w:docPartBody><w:p/></w:docPartBody></w:docPart></w:docParts></w:glossaryDocument>'),
    }
    link = 'rSettings' if shape == 'shared-relationship-id' else 'rLink'
    relations = [('rFontTable', 'fontTable', 'fontTable.xml'), ('rGlossary', 'glossaryDocument', 'glossary/document.xml'),
                 (link, 'hyperlink', PACKAGE_LINK_TARGET, 'External')]
    content_types = f'<Override PartName="/word/fontTable.xml" ContentType="{wml}fontTable+xml"/>'
    if shape != 'untyped-font':
        content_types += '<Default Extension="ttf" ContentType="application/x-font-ttf"/>'
    if shape != 'generic-glossary':
        content_types += f'<Override PartName="/word/glossary/document.xml" ContentType="{wml}document.glossary+xml"/>'
    return {'parts': parts, 'relations': relations, 'content_types': content_types, 'link': link}



def comment_view_note(identifier=11, text='Review the cedar clause.'):
    return (f'<w:comment w:id="{identifier}" w:author="Cedar" w:initials="C" w:date="2026-01-01T00:00:00Z">'
            + para(text) + '</w:comment>')


def comment_view_mark(kind, identifier=11):
    marker = f'<w:comment{kind} w:id="{identifier}"/>'
    return '<w:r>' + marker + '</w:r>' if kind == 'Reference' else marker


def comment_view_wrapper(kind, content, tag='cedar'):
    if kind == 'sdt':
        return f'<w:sdt><w:sdtPr><w:tag w:val="{tag}"/><w:id w:val="4100"/></w:sdtPr><w:sdtContent>' + content + '</w:sdtContent></w:sdt>'
    if kind == 'customxml':
        return f'<w:customXml w:element="{tag}">' + content + '</w:customXml>'
    return content


def comment_view_cases():
    """Literal source/expected documents shared by PDF and independent redline fixtures."""
    cases = []
    for name, before, after in [('comment-add-customxml', '', 'customxml'),
                               ('comment-remove-sdt', 'sdt', ''),
                               ('comment-wrapper-control', 'sdt', 'sdt')]:
        documents = []
        for revised, wrapper in [(False, before), (True, after)]:
            word = 'revised' if revised and before == after else 'inner'
            body = (para(runs=run('Maple opening') + comment_view_mark('RangeStart'))
                    + comment_view_wrapper(wrapper, para(runs=run(f'Cedar {word} clause')
                        + comment_view_mark('RangeEnd') + comment_view_mark('Reference')))
                    + para('Birch closing'))
            documents.append({'body': body, 'comments_xml': comment_view_note()})
        cases.append({'id': name, 'operation': 'compare', 'issue': 1195, 'control': before == after,
                      'sources': documents, 'expected': [documents[1], documents[0]], 'wrappers': (before, after)})
    for added in (True, False):
        def document(commented, revised):
            opening = run('Maple clause')
            if commented:
                opening = comment_view_mark('RangeStart') + opening + comment_view_mark('RangeEnd') + comment_view_mark('Reference')
            return {'body': para(runs=opening) + para('Birch closing' + (' revised' if revised else '')),
                    'comments_xml': comment_view_note() if commented else None}
        sources = [document(False, False), document(added, False), document(False, True)]
        cases.append({'id': 'reviewer-added-comment' if added else 'reviewer-comment-control',
                      'operation': 'consolidate', 'issue': 1196, 'control': not added,
                      'sources': sources, 'expected': [document(added, True), sources[0]]})
    return cases


def duplicate_comment_cases():
    """Invalid duplicate references must not manufacture a second comment in either view."""
    cases = []
    for wrapper in ('sdt', 'customxml'):
        for duplicate in (True, False):
            def document(tag, extra):
                content = (comment_view_mark('RangeStart') + run('Cedar clause' if tag == 'Maple' else 'Cedar revised clause')
                           + comment_view_mark('RangeEnd') + comment_view_mark('Reference') * (2 if extra else 1))
                return {'body': para('Maple opening') + comment_view_wrapper(wrapper, para(runs=content), tag)
                        + para('Birch closing'), 'comments_xml': comment_view_note()}
            cases.append({'id': 'duplicate-comment-' + wrapper + ('' if duplicate else '-control'),
                          'operation': 'compare', 'issue': 1197, 'control': not duplicate, 'wrapper': wrapper,
                          'sources': [document('Maple', duplicate), document('Birch', duplicate)],
                          'expected': [document('Birch', False), document('Maple', False)]})
    return cases


def removed_comment_cases(stories=('body',)):
    """A removed comment's reference is in an edited or unchanged paragraph."""
    cases = []
    for story in stories:
        for edited in (True, False):
            def document(revised):
                content = (('' if revised else comment_view_mark('RangeStart', 0)) + para('Dune clause')
                           + ('' if revised else comment_view_mark('RangeEnd', 0))
                           + para(runs=run('Reed tail revised' if revised and edited else 'Reed tail')
                                  + ('' if revised else comment_view_mark('Reference', 0))))
                doc = dict(body=content, comments_xml=None if revised else comment_view_note(0, 'Check dune clause'))
                if story != 'body':
                    doc.update(body=para('Willow body'), story=(story, content),
                               final_section=section().replace('<w:sectPr>', f'<w:sectPr><w:{story}Reference w:type="default" r:id="rStory"/>'))
                return doc
            sources = [document(False), document(True)]
            cases.append(dict(id='removed-comment-' + story + ('-edited' if edited else '-unchanged-control'),
                              story=story, edited=edited, operation='compare', issue=1211, control=not edited,
                              description='Removed comment reference in a ' + story + ' paragraph',
                              sources=sources, expected=[sources[1], sources[0]]))
    return cases


def note_insertion_cases():
    """An inserted paragraph renumbers existing footnotes; a suffix is the control."""
    cases = []
    for before in (True, False):
        def document(inserted, edited):
            entries = [('Cedar lead', None), ('Dune citation' + (' revised' if edited else ''), 'Cobalt reference'),
                       ('Reed citation', 'Amber reference'), ('Willow tail', None)]
            if inserted:
                entries.insert(0 if before else len(entries), ('Birch inserted clause', 'Birch added reference'))
            body, notes = '', []
            for text, note in entries:
                content = run(text)
                if note:
                    identifier = len(notes) + 1
                    content += f'<w:r><w:rPr><w:vertAlign w:val="superscript"/></w:rPr><w:footnoteReference w:id="{identifier}"/></w:r>'
                    notes.append((identifier, para(runs='<w:r><w:footnoteRef/></w:r>' + run(' ' + note))))
                body += para(runs=content)
            return dict(body=body, footnote_list=notes)
        sources = [document(False, False), document(True, False), document(False, True)]
        cases.append(dict(id='consolidated-note-' + ('prefix' if before else 'suffix-control'), before=before,
                          directory='note-views', category='notes', operation='consolidate', issue=1212,
                          control=not before, description='Inserted paragraph cites a footnote ' + ('before' if before else 'after') + ' existing notes',
                          sources=sources, expected=[document(True, True), sources[0]]))
    return cases


def bookmark_review_container(kind, content):
    if kind == 'sdt':
        return comment_view_wrapper('sdt', content)
    if kind == 'cell':
        return table([['<w:tc><w:tcPr/>' + content + '</w:tc>', cell('Birch register')]])
    return content


def bookmark_reviewer_cases():
    """Original paragraph, wrapper and cell cases plus independently selectable removals."""
    cases = []
    start = '<w:bookmarkStart w:id="7" w:name="CedarRange"/>'
    end = '<w:bookmarkEnd w:id="7"/>'
    for container in ('paragraph', 'sdt', 'cell'):
        for edited in (True, False):
            def document(marked, changed):
                word = 'meadow' if changed and edited else 'grove'
                content = (start if marked else '') + run('Cedar ' + word) + (end if marked else '')
                return dict(body=bookmark_review_container(container, para(runs=content))
                            + para('Willow tail' + (' revised' if changed and not edited else '')))
            sources = [document(not edited, False), document(True, False), document(not edited, True)]
            cases.append(dict(id='reviewer-bookmark-' + container + ('-edited' if edited else '-outside-control'),
                              container=container, edited=edited, directory='bookmark-reviewers', category='paragraphs',
                              operation='consolidate', issue=1212, control=not edited,
                              description='Reviewer bookmark with a text edit ' + ('inside ' if edited else 'outside ') + container,
                              sources=sources, expected=[document(True, True), sources[0]]))
    for moved in (True, False):
        def document(position):
            return dict(body=''.join((start if i == position else '') + para(text) + (end if i == position else '')
                                    for i, text in enumerate(('Cedar clause', 'Dune clause', 'Willow tail'))))
        sources = [document(0), document(-1), document(1 if moved else 0)]
        cases.append(dict(id='reviewer-bookmark-' + ('move-and-remove' if moved else 'single-remove-control'),
                          moved=moved, directory='bookmark-reviewers', category='paragraphs', operation='consolidate',
                          issue=1212, control=not moved, description='Independent reviewer decisions for a shared bookmark',
                          sources=sources, expected=[document(1 if moved else -1), sources[0]]))
    return cases


def bookmark_conflict_cases():
    """Competing names resolve against the base while an independent text edit survives."""
    cases = []
    start = '<w:bookmarkStart w:id="7" w:name="SharedRange"/>'
    end = '<w:bookmarkEnd w:id="7"/>'
    def document(position=-1, inline=False, extent=None, revised=False):
        body = ''
        for i, text in enumerate(('Cedar clause', 'Dune clause', 'Reed tail' + (' revised' if revised else ''))):
            content = run(text)
            if i == position and inline:
                length = len(text) if extent is None else extent
                content = start + run(text[:length]) + end + (run(text[length:]) if length < len(text) else '')
            body += (start if i == position and not inline else '') + para(runs=content)
            body += end if i == position and not inline else ''
        return dict(body=body)
    for kind in ('block-position', 'mixed-position', 'inline-extent', 'consensus-control'):
        control = kind == 'consensus-control'
        first_inline = kind == 'inline-extent'
        sources = [document(), document(0, first_inline),
                   document(0 if control or first_inline else 1, kind in ('mixed-position', 'inline-extent'),
                            5 if first_inline else None, revised=True)]
        cases.append(dict(id='bookmark-name-' + kind, directory='bookmark-name-conflicts', category='paragraphs',
                          operation='consolidate', issue=1212, control=control,
                          description='Same-name reviewer bookmarks with ' + kind.replace('-', ' '),
                          sources=sources, expected=[document(0 if control else -1, revised=True), sources[0]]))
    return cases


def complex_field(instruction, result_runs, begin=True, end=True):
    """Complex field characters; a field may open or close outside this run sequence."""
    out = ''
    if begin:
        out += ('<w:r><w:fldChar w:fldCharType="begin"/></w:r>'
                f'<w:r><w:instrText xml:space="preserve">{escape(instruction)}</w:instrText></w:r>'
                '<w:r><w:fldChar w:fldCharType="separate"/></w:r>')
    out += result_runs
    if end:
        out += '<w:r><w:fldChar w:fldCharType="end"/></w:r>'
    return out


def comment_identity_cases():
    """Package-local ids cannot identify different notes or independent reviewer additions."""
    def marked(text, identifier):
        content = run(text)
        return content if identifier is None else (comment_view_mark('RangeStart', identifier) + content
                + comment_view_mark('RangeEnd', identifier) + comment_view_mark('Reference', identifier))
    cases = []
    for kind in ('reused-id', 'replaced-id', 'distinct-control'):
        def document(revised):
            old = 1 if revised and kind != 'distinct-control' else 0
            new = 2 if kind == 'distinct-control' else 0
            keep = not revised or kind != 'replaced-id'
            return {'body': para(runs=marked('AlderFirst', new if revised else None) + run(' ')
                    + marked('BirchSecond', old if keep else None)
                    + run(' tail revised' if revised else ' tail')),
                    'comments_xml': (comment_view_note(old, 'Old cedar note') if keep else '')
                        + (comment_view_note(new, 'New willow note') if revised else '')}
        sources = [document(False), document(True)]
        cases.append({'id': 'comment-identity-' + kind, 'kind': kind, 'operation': 'compare',
                      'sources': sources, 'expected': [sources[1], sources[0]]})
    for kind in ('reviewer-collision', 'reviewer-identical', 'reviewer-control'):
        def document(first, second):
            body, notes = '', ''
            for index, (word, changed) in enumerate((('Alder', first), ('Birch', second))):
                identifier = index if kind == 'reviewer-control' or (first and second) else 0
                body += para(runs=marked(word + (' revised' if changed else ''), identifier if changed else None))
                if changed:
                    notes += comment_view_note(identifier, 'Check clause' if kind == 'reviewer-identical' else 'Check ' + word.lower())
            return {'body': body, 'comments_xml': notes or None}
        sources = [document(False, False), document(True, False), document(False, True)]
        cases.append({'id': 'comment-identity-' + kind, 'kind': kind, 'operation': 'consolidate',
                      'sources': sources, 'expected': [document(True, True), sources[0]]})
    return [dict(case, issue=1210, control=case['kind'].endswith('control'),
                 description='Comment definition identity across reused ids') for case in cases]


def consolidated_field_cases():
    """Independent field-envelope and ordinary-text consolidation documents."""
    cases = []
    for kind in ('result-edit', 'prefix-delete', 'bookmark-added', 'plain-control'):
        def document(reviewer, final=False):
            edited = reviewer == 1 or final
            prefix = 'Alder ' if edited and kind == 'prefix-delete' else 'Alder birch '
            result = '7' if edited and kind != 'prefix-delete' else '1'
            content = run(result) if kind == 'plain-control' else complex_field(' PAGE ', run(result))
            if edited and kind == 'bookmark-added':
                content = '<w:bookmarkStart w:id="5" w:name="CedarRange"/>' + content + '<w:bookmarkEnd w:id="5"/>'
            suffix = ' tail more' if reviewer == 2 or final else ' tail'
            return {'body': para(runs=run(prefix) + content + run(suffix))}
        sources = [document(i) for i in range(3)]
        cases.append({'id': 'consolidated-field-' + kind, 'kind': kind, 'operation': 'consolidate',
                      'issue': 1206, 'control': kind == 'plain-control', 'directory': 'field-views',
                      'description': 'Complex field boundaries across independent reviewer edits',
                      'sources': sources, 'expected': [document(0, True), sources[0]]})
    return cases


def bookmark_boundary_cases():
    """PDF views complement the redline track's bookmark-extent checks."""
    def document(text):
        return {'body': para(runs='<w:bookmarkStart w:id="5" w:name="AlderRange"/>' + run(text)
                             + '<w:bookmarkEnd w:id="5"/>') + para('Cedar closing ledger.')}
    return [dict(id='bookmark-boundary-' + kind, operation='compare', issue=1218,
                 control=kind == 'insertion-control', directory='bookmark-views',
                 description='Bookmark extent when editing its enclosed text',
                 sources=[document('Alder survey'), document(revised)],
                 expected=[document(revised), document('Alder survey')])
            for kind, revised in [('replacement', 'Alder study'), ('insertion-control', 'Alder ridge survey')]]


def section(cols=1, kind=None):
    mode = f'<w:type w:val="{kind}"/>' if kind else ''
    return f'<w:sectPr>{mode}<w:pgSz w:w="12240" w:h="15840"/><w:pgMar w:top="1440" w:right="1440" w:bottom="1440" w:left="1440" w:header="720" w:footer="720"/><w:cols w:num="{cols}" w:space="480"/></w:sectPr>'


def style_frame_direct_cases(add):
    """A paragraph style defines a page-anchored footer frame and the paragraph carries its own
    partial `w:framePr` (Docxodus #1276). Defaults, section and footer layout repeat those of the
    `footer-paragraph-text-frame` pair."""
    frame_styles = f'<w:styles xmlns:w="{W}"><w:docDefaults><w:rPrDefault><w:rPr><w:rFonts w:ascii="{FONT}" w:hAnsi="{FONT}"/><w:sz w:val="24"/></w:rPr></w:rPrDefault><w:pPrDefault><w:pPr><w:spacing w:after="0" w:line="240" w:lineRule="exact"/></w:pPr></w:pPrDefault></w:docDefaults></w:styles>'
    frame_section = section().replace('<w:sectPr>', '<w:sectPr><w:footerReference w:type="default" r:id="rStory"/>')
    # #1276: a paragraph style defines a page-anchored footer frame; the paragraph's own framePr
    # sets only w:wrap. The control restates every style attribute directly, so both resolve alike.
    style_frame = 'w:w="8640" w:wrap="auto" w:vAnchor="text" w:hAnchor="page" w:x="1008" w:y="40"'
    stamp_styles = frame_styles.replace('</w:styles>', '<w:style w:type="paragraph" w:customStyle="1" w:styleId="StampFrame">'
                                        f'<w:name w:val="Stamp Frame"/><w:pPr><w:framePr {style_frame}/></w:pPr></w:style></w:styles>')
    for case_id, direct in [('footer-style-frame-partial-direct', 'w:wrap="auto"'), ('footer-style-frame-full-direct-control', style_frame)]:
        body_text, frame_text, centered = 'ElmStampBody Keep the stamp ledger dry.', 'ElmStamp01 Archive stamp.', 'ElmSheet01 Leaf control.'
        footer = para(frame_text, f'<w:pStyle w:val="StampFrame"/><w:framePr {direct}/>') + para(centered, '<w:jc w:val="center"/>')
        add(case_id, 'paragraphs', 'Style-defined footer frame under a direct framePr that sets only w:wrap (Docxodus #1276)'
            if direct != style_frame else 'The same style-defined footer frame with every frame attribute restated directly (control)',
            [body_text, frame_text, centered], para(body_text), sect=frame_section,
            styles_xml=stamp_styles, story=('footer', footer),
            assertions=[{'type': 'marker-reference-position', 'version': 1, 'marker': marker,
                         'tolerancePt': 0.5} for marker in ('ElmStampBody', 'ElmStamp01', 'ElmSheet01')])
    # #1276 review: the style centres its frame with w:xAlign; the paragraph's own framePr sets w:x.
    # The paragraph's offset wins over the style's alignment. The control restates every attribute.
    align_frame = 'w:w="2880" w:wrap="around" w:vAnchor="text" w:hAnchor="page" w:xAlign="center" w:y="40"'
    offset_frame = 'w:w="2880" w:wrap="around" w:vAnchor="text" w:hAnchor="page" w:x="2000" w:y="40"'
    align_styles = frame_styles.replace('</w:styles>', '<w:style w:type="paragraph" w:customStyle="1" w:styleId="CentredFrame">'
                                        f'<w:name w:val="Centred Frame"/><w:pPr><w:framePr {align_frame}/></w:pPr></w:style></w:styles>')
    for case_id, direct in [('footer-style-frame-align-direct-offset', 'w:wrap="around" w:x="2000"'), ('footer-style-frame-align-full-direct-control', offset_frame)]:
        body_text, frame_text, centered = 'LarchAlignBody Keep the tally sheet flat.', 'LarchAlign01 Tally mark.', 'LarchSheet01 Leaf control.'
        footer = para(frame_text, f'<w:pStyle w:val="CentredFrame"/><w:framePr {direct}/>') + para(centered, '<w:jc w:val="center"/>')
        add(case_id, 'paragraphs', "Style-centred footer frame under a direct framePr that sets only w:wrap and w:x (Docxodus #1276)"
            if direct != offset_frame else 'The same style-centred footer frame with every frame attribute restated directly, w:x in place of w:xAlign (control)',
            [body_text, frame_text, centered], para(body_text), sect=frame_section,
            styles_xml=align_styles, story=('footer', footer),
            assertions=[{'type': 'marker-reference-position', 'version': 1, 'marker': marker,
                         'tolerancePt': 0.5} for marker in ('LarchAlignBody', 'LarchAlign01', 'LarchSheet01')])


def cell(text, extra='', nested=''):
    return '<w:tc><w:tcPr>' + extra + '</w:tcPr>' + para(text) + nested + (para() if nested else '') + '</w:tc>'


def table(rows, props='', width=9360):
    borders = '<w:tblBorders>' + ''.join(f'<w:{side} w:val="single" w:sz="6" w:color="444444"/>' for side in ('top', 'left', 'bottom', 'right', 'insideH', 'insideV')) + '</w:tblBorders>'
    return f'<w:tbl><w:tblPr><w:tblW w:w="{width}" w:type="dxa"/>{borders}{props}</w:tblPr><w:tblGrid><w:gridCol w:w="{width//2}"/><w:gridCol w:w="{width//2}"/></w:tblGrid>' + ''.join('<w:tr>' + ''.join(row) + '</w:tr>' for row in rows) + '</w:tbl>'


def drawing(wrap):
    polygon = '<wp:wrapPolygon edited="0"><wp:start x="10800" y="0"/><wp:lineTo x="21600" y="10800"/><wp:lineTo x="10800" y="21600"/><wp:lineTo x="0" y="10800"/><wp:lineTo x="10800" y="0"/></wp:wrapPolygon>'
    wrap_xml = '<wp:wrapSquare wrapText="bothSides"/>' if wrap == 'square' else '<wp:wrapTight wrapText="bothSides">' + polygon + '</wp:wrapTight>'
    return f'''<w:r><w:drawing><wp:anchor distT="0" distB="0" distL="91440" distR="91440" simplePos="0" relativeHeight="1" behindDoc="0" locked="0" layoutInCell="1" allowOverlap="1">
    <wp:simplePos x="0" y="0"/><wp:positionH relativeFrom="column"><wp:posOffset>0</wp:posOffset></wp:positionH><wp:positionV relativeFrom="paragraph"><wp:posOffset>0</wp:posOffset></wp:positionV>
    <wp:extent cx="1371600" cy="1371600"/><wp:effectExtent l="0" t="0" r="0" b="0"/>{wrap_xml}<wp:docPr id="1" name="Authored diamond" descr="Black diamond generated by this repository"/><wp:cNvGraphicFramePr/>
    <a:graphic><a:graphicData uri="http://schemas.openxmlformats.org/drawingml/2006/picture"><pic:pic><pic:nvPicPr><pic:cNvPr id="1" name="diamond.png"/><pic:cNvPicPr/></pic:nvPicPr><pic:blipFill><a:blip r:embed="rImage"/><a:stretch><a:fillRect/></a:stretch></pic:blipFill><pic:spPr><a:xfrm><a:off x="0" y="0"/><a:ext cx="1371600" cy="1371600"/></a:xfrm><a:prstGeom prst="rect"><a:avLst/></a:prstGeom></pic:spPr></pic:pic></a:graphicData></a:graphic>
    </wp:anchor></w:drawing></w:r>'''


def zip_write(path, parts):
    path.parent.mkdir(parents=True, exist_ok=True)
    with ZipFile(path, 'w', compression=ZIP_DEFLATED, compresslevel=9) as archive:
        for name, payload in sorted(parts.items()):
            item = ZipInfo(name, (2026, 1, 1, 0, 0, 0))
            item.compress_type = ZIP_DEFLATED
            item.external_attr = 0o100644 << 16
            item.create_system = 3  # Unix, as on Linux CI; ZipInfo otherwise records the host OS
            archive.writestr(item, payload.encode() if isinstance(payload, str) else payload)


# The settings every package carries; a case that needs one more setting prepends it (schema order).
SETTINGS_BODY = '<w:footnotePr><w:numFmt w:val="decimal"/></w:footnotePr><w:endnotePr><w:numFmt w:val="lowerRoman"/></w:endnotePr><w:compat><w:compatSetting w:name="compatibilityMode" w:uri="http://schemas.microsoft.com/office/word" w:val="15"/></w:compat>'

def package(path, body, final_section=None, notes=None, image=False, namespaces_extra='', styles_xml=None, story=None, notes_xml=None, stories=None, extra_parts=None, footnote_list=None, numbering_xml=None, comments_xml=None, comments_extended_xml=None, comments_ids_xml=None, comments_extensible_xml=None, font=FONT, relations_extra=(), content_types_extra=''):
    namespaces = f'xmlns:w="{W}" xmlns:r="{R}" xmlns:wp="http://schemas.openxmlformats.org/drawingml/2006/wordprocessingDrawing" xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main" xmlns:pic="http://schemas.openxmlformats.org/drawingml/2006/picture"'
    namespaces += namespaces_extra
    styles = f'''<w:styles xmlns:w="{W}"><w:docDefaults><w:rPrDefault><w:rPr><w:rFonts w:ascii="{font}" w:hAnsi="{font}" w:eastAsia="{font}" w:cs="{font}"/><w:sz w:val="22"/><w:color w:val="000000"/></w:rPr></w:rPrDefault><w:pPrDefault><w:pPr><w:spacing w:after="120" w:line="276" w:lineRule="auto"/><w:widowControl/></w:pPr></w:pPrDefault></w:docDefaults><w:style w:type="paragraph" w:default="1" w:styleId="Normal"><w:name w:val="Normal"/></w:style><w:style w:type="paragraph" w:styleId="Title"><w:name w:val="Title"/><w:basedOn w:val="Normal"/><w:pPr><w:keepNext/><w:spacing w:after="240"/></w:pPr><w:rPr><w:b/><w:sz w:val="32"/></w:rPr></w:style></w:styles>'''
    if styles_xml is not None:
        styles = styles_xml
    relations = [('rStyles', 'styles', 'styles.xml'), ('rSettings', 'settings', 'settings.xml')]
    overrides = [('document', 'document.main'), ('styles', 'styles'), ('settings', 'settings')]
    parts = {'word/document.xml': f'<w:document {namespaces}><w:body>{body}{final_section or section()}</w:body></w:document>', 'word/styles.xml': styles, 'word/settings.xml': f'<w:settings xmlns:w="{W}">{SETTINGS_BODY}</w:settings>'}
    for index, (kind, content) in enumerate(([story] if story else []) + (stories or [])):
        root = 'hdr' if kind == 'header' else 'ftr'
        parts[f'word/{kind}1.xml'] = f'<w:{root} xmlns:w="{W}">{content}</w:{root}>'
        relations.append(('rStory' if index == 0 else f'rStory{index}', kind, kind + '1.xml'))
        overrides.append((kind + '1', kind))
    if notes:
        kind, text = notes
        content = notes_xml if notes_xml is not None else para(runs=f"<w:r><w:{kind}Ref/></w:r>" + run(" " + text))
        parts[f'word/{kind}s.xml'] = f'<w:{kind}s xmlns:w="{W}"><w:{kind} w:type="separator" w:id="-1"><w:p><w:r><w:separator/></w:r></w:p></w:{kind}><w:{kind} w:type="continuationSeparator" w:id="0"><w:p><w:r><w:continuationSeparator/></w:r></w:p></w:{kind}><w:{kind} w:id="1">{content}</w:{kind}></w:{kind}s>'
        relations.append(('rNotes', kind + 's', kind + 's.xml'))
        overrides.append((kind + 's', kind + 's'))
    if comments_xml is not None:
        parts['word/comments.xml'] = f'<w:comments xmlns:w="{W}">{comments_xml}</w:comments>'
        relations.append(('rComments', 'comments', 'comments.xml'))
        overrides.append(('comments', 'comments'))
    if comments_extended_xml is not None:
        parts['word/commentsExtended.xml'] = comments_extended_xml
        relations.append(('rCommentTopology', 'http://schemas.microsoft.com/office/2011/relationships/commentsExtended', 'commentsExtended.xml'))
        overrides.append(('commentsExtended', 'commentsExtended'))
    for name, payload, relation in [
            ('commentsIds', comments_ids_xml, 'http://schemas.microsoft.com/office/2016/09/relationships/commentsIds'),
            ('commentsExtensible', comments_extensible_xml, 'http://schemas.microsoft.com/office/2018/08/relationships/commentsExtensible')]:
        if payload is not None:
            parts[f'word/{name}.xml'] = payload
            relations.append(('r' + name, relation, name + '.xml'))
            overrides.append((name, name))
    if numbering_xml is not None:
        parts['word/numbering.xml'] = numbering_xml
        relations.append(('rNumbering', 'numbering', 'numbering.xml'))
        overrides.append(('numbering', 'numbering'))
    if footnote_list:
        assert not notes, 'Use either one note or a list of footnotes'
        # Several numbered footnotes, each given as (id, literal note content).
        separators = '<w:footnote w:type="separator" w:id="-1"><w:p><w:r><w:separator/></w:r></w:p></w:footnote><w:footnote w:type="continuationSeparator" w:id="0"><w:p><w:r><w:continuationSeparator/></w:r></w:p></w:footnote>'
        parts['word/footnotes.xml'] = f'<w:footnotes xmlns:w="{W}">{separators}' + ''.join(f'<w:footnote w:id="{i}">{c}</w:footnote>' for i, c in footnote_list) + '</w:footnotes>'
        relations.append(('rNotes', 'footnotes', 'footnotes.xml'))
        overrides.append(('footnotes', 'footnotes'))
    if image:
        parts['word/media/diamond.png'] = png(160, 160, lambda x, y: (0, 0, 0, 255) if abs(x - 79.5) + abs(y - 79.5) < 75 else (255, 255, 255, 0), alpha=True)
        relations.append(('rImage', 'image', 'media/diamond.png'))
    relations.extend(relations_extra)
    parts['word/_rels/document.xml.rels'] = '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">' + ''.join(f'<Relationship Id="{i}" Type="{kind if kind.startswith("http") else R + "/" + kind}" Target="{target}"' + ''.join(f' TargetMode="{m}"' for m in mode) + '/>' for i, kind, target, *mode in relations) + '</Relationships>'
    parts['_rels/.rels'] = f'<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships"><Relationship Id="rDocument" Type="{R}/officeDocument" Target="word/document.xml"/></Relationships>'
    parts['[Content_Types].xml'] = '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types"><Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/><Default Extension="xml" ContentType="application/xml"/><Default Extension="png" ContentType="image/png"/>' + content_types_extra + ''.join(f'<Override PartName="/word/{name}.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.{kind}+xml"/>' for name, kind in overrides) + '</Types>'
    if extra_parts:
        parts.update(extra_parts)
    zip_write(path, parts)


def kept_note_parts(body, notes):
    pkg = 'http://schemas.openxmlformats.org/package/2006/relationships'
    content_types = ''.join(
        f'<Override PartName="/word/{part}.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.{kind}+xml"/>'
        for part, kind in [('document', 'document.main'), ('styles', 'styles'), ('footnotes', 'footnotes')])
    return {
        '[Content_Types].xml': f'<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types"><Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/><Default Extension="xml" ContentType="application/xml"/>{content_types}</Types>',
        '_rels/.rels': f'<Relationships xmlns="{pkg}"><Relationship Id="rId1" Type="{R}/officeDocument" Target="word/document.xml"/></Relationships>',
        'word/_rels/document.xml.rels': f'<Relationships xmlns="{pkg}"><Relationship Id="rId1" Type="{R}/styles" Target="styles.xml"/><Relationship Id="rId2" Type="{R}/footnotes" Target="footnotes.xml"/></Relationships>',
        'word/styles.xml': f'<w:styles xmlns:w="{W}"><w:docDefaults><w:rPrDefault><w:rPr><w:rFonts w:ascii="Times New Roman" w:hAnsi="Times New Roman" w:cs="Times New Roman"/><w:sz w:val="22"/></w:rPr></w:rPrDefault><w:pPrDefault><w:pPr><w:spacing w:before="0" w:after="0" w:line="300" w:lineRule="exact"/></w:pPr></w:pPrDefault></w:docDefaults><w:style w:type="paragraph" w:default="1" w:styleId="Normal"><w:name w:val="Normal"/></w:style></w:styles>',
        'word/footnotes.xml': f'<w:footnotes xmlns:w="{W}">{notes}</w:footnotes>',
        'word/document.xml': f'<w:document xmlns:w="{W}"><w:body>{body}<w:sectPr><w:pgSz w:w="8000" w:h="6400"/><w:pgMar w:top="200" w:right="200" w:bottom="200" w:left="200" w:header="0" w:footer="0" w:gutter="0"/></w:sectPr></w:body></w:document>',
    }


def kept_note_flow_cases():
    """Reproduce the original #1217 Word inputs, including omitted package defaults.

    These literal six-part packages deliberately carry no settings part. Their original
    run/paragraph spelling and implicit separators must survive deterministic regeneration.
    Page arrays are native Word observations, not renderer-derived expectations.
    """
    def paragraph(text, pitch=15, keep_next=False, keep_lines=False, note_id=None,
                  lines=1, definition=False, widow=None):
        props = ('<w:keepNext/>' if keep_next else '') + ('<w:keepLines/>' if keep_lines else '')
        if widow is not None:
            props += '<w:widowControl/>' if widow else '<w:widowControl w:val="0"/>'
        props += f'<w:spacing w:before="0" w:after="0" w:line="{pitch * 20}" w:lineRule="exact"/>'
        content = '<w:r><w:footnoteRef/></w:r>' if definition else ''
        content += '<w:r><w:br/></w:r>'.join(
            f'<w:r><w:t>{text}{i:02d}</w:t></w:r>' for i in range(1, lines + 1))
        if note_id is not None:
            content += f'<w:r><w:rPr><w:vertAlign w:val="superscript"/></w:rPr><w:footnoteReference w:id="{note_id}"/></w:r>'
        return f'<w:p><w:pPr>{props}</w:pPr>{content}</w:p>'

    def note(note_id, pitch):
        return f'<w:footnote w:id="{note_id}">' + ''.join(
            paragraph(f'WillowNote{note_id:02d}Part{part:02d}', pitch=pitch, definition=part == 1)
            for part in range(1, 4)) + '</w:footnote>'


    # pitch, keepNext, variant, heading page, all 17 citation-line pages, three note pages, tail.
    heading_layouts = [
        (20, False, '', 1, [2] * 17, [2, 3, 3], 3),
        (20, True, '', 2, [3] * 17, [3, 4, 4], 4),
        (40, False, '', 1, [2] * 15 + [3, 3], [3, 3, 3], 3),
        (40, True, '', 2, [3] * 15 + [4, 4], [4, 4, 4], 4),
        (20, True, 'no-keep-lines', 1, [1] * 13 + [2] * 4, [2, 2, 2], 2),
        (20, True, 'separator-15pt', 2, [3] * 17, [3, 4, 4], 4),
        (20, True, 'separator-one-twip', 2, [3] * 17, [3, 4, 4], 4),
        (40, True, 'no-keep-lines', 1, [1] * 13 + [2] * 4, [2, 2, 2], 2),
        (40, True, 'separator-15pt', 2, [3] * 15 + [4, 4], [4, 4, 4], 4),
        (40, True, 'separator-one-twip', 2, [3] * 15 + [4, 4], [4, 4, 4], 4),
        (40, True, 'widow-off', 2, [3] * 16 + [4], [4, 4, 4], 4),
        (40, True, 'widow-on', 2, [3] * 15 + [4, 4], [4, 4, 4], 4),
    ]
    for pitch, kept, variant, heading_page, cite_pages, note_pages, tail_page in heading_layouts:
        body = ''.join(paragraph(f'WillowLead{i:02d}') for i in range(1, 7))
        body += paragraph('WillowHeading', keep_next=kept)
        body += paragraph('WillowCite', keep_lines=variant != 'no-keep-lines', note_id=1, lines=17,
                          widow=(variant == 'widow-on') if variant.startswith('widow-') else None)
        body += paragraph('WillowTail')
        notes = note(1, pitch)
        if variant.startswith('separator-'):
            line = 300 if variant == 'separator-15pt' else 1
            notes = ''.join(
                f'<w:footnote w:type="{kind}" w:id="{i}"><w:p><w:pPr><w:spacing w:before="0" w:after="0" w:line="{line}" w:lineRule="exact"/></w:pPr><w:r><w:{mark}/></w:r></w:p></w:footnote>'
                for kind, i, mark in [('separator', -1, 'separator'), ('continuationSeparator', 0, 'continuationSeparator')]) + notes
        pages = {f'WillowLead{i:02d}01': 1 for i in range(1, 7)}
        pages['WillowHeading01'] = heading_page
        pages.update({f'WillowCite{i:02d}': p for i, p in enumerate(cite_pages, 1)})
        pages['WillowTail01'] = tail_page
        pages.update({('1' if i == 1 else '') + f'WillowNote01Part{i:02d}01': p
                      for i, p in enumerate(note_pages, 1)})
        cid = (f'heading-policy-note-{pitch}pt-{variant}' if variant
               else f'heading-note-{pitch}pt-keep-{str(kept).lower()}') + '-times-new-roman'
        yield cid, (f'300pt band; six lead paragraphs; heading keepNext={kept}; '
                    f'17-line citing paragraph; three {pitch}pt note paragraphs'
                    + (f'; {variant} control' if variant else '') + ' (Docxodus #1217)'), kept_note_parts(body, notes), pages, ['1']

    # pitch: eight heading pages, eight citing pages, all 24 note-paragraph pages, tail.
    dense_layouts = {
        20: ([1, 1, 1, 2, 2, 2, 3, 3], [1, 1, 1, 2, 2, 2, 3, 3],
             [1, 1, 1, 1, 1, 1, 1, 1, 1, 2, 2, 2, 2, 2, 2, 2, 2, 2, 3, 3, 3, 3, 3, 3], 3),
        39: ([1, 1, 2, 2, 3, 3, 4, 5], [1, 1, 2, 2, 3, 3, 4, 5],
             [1, 1, 1, 1, 1, 2, 2, 2, 2, 2, 3, 3, 3, 3, 3, 4, 4, 4, 4, 4, 4, 5, 5, 5], 5),
        40: ([1, 1, 2, 2, 3, 3, 4, 5], [1, 1, 2, 2, 3, 3, 4, 5],
             [1, 1, 1, 1, 1, 2, 2, 2, 2, 2, 3, 3, 3, 3, 3, 4, 4, 4, 4, 4, 4, 5, 5, 5], 5),
        41: ([1, 1, 2, 2, 3, 3, 4, 5], [1, 1, 2, 2, 3, 3, 4, 5],
             [1, 1, 1, 1, 1, 2, 2, 2, 2, 2, 3, 3, 3, 3, 3, 4, 4, 4, 4, 4, 4, 5, 5, 5], 5),
        89: ([1, 2, 3, 5, 6, 7, 9, 10], [1, 2, 4, 5, 6, 8, 9, 10],
             [1, 1, 2, 2, 3, 3, 4, 4, 4, 5, 5, 6, 6, 7, 7, 8, 8, 8, 9, 9, 10, 10, 11, 11], 11),
        90: ([1, 2, 3, 5, 6, 7, 9, 10], [1, 2, 4, 5, 6, 8, 9, 10],
             [1, 1, 2, 2, 3, 3, 4, 4, 4, 5, 5, 6, 6, 7, 7, 8, 8, 8, 9, 9, 10, 10, 11, 11], 11),
        91: ([1, 2, 3, 5, 6, 8, 9, 11], [1, 2, 4, 5, 7, 8, 10, 11],
             [1, 1, 2, 2, 3, 3, 4, 4, 5, 5, 6, 6, 7, 7, 8, 8, 9, 9, 10, 10, 11, 11, 12, 12], 12),
    }
    for pitch, (heading_pages, cite_pages, note_pages, tail_page) in dense_layouts.items():
        body = ''.join(paragraph(f'WillowHeading{i:02d}', keep_next=True)
                       + paragraph(f'WillowCite{i:02d}', keep_lines=True, note_id=i) for i in range(1, 9))
        body += paragraph('WillowTail')
        pages = {}
        for i in range(1, 9):
            pages[f'WillowHeading{i:02d}01'] = heading_pages[i - 1]
            pages[f'WillowCite{i:02d}01'] = cite_pages[i - 1]
            for part in range(1, 4):
                pages[(str(i) if part == 1 else '') + f'WillowNote{i:02d}Part{part:02d}01'] = note_pages[(i - 1) * 3 + part - 1]
        pages['WillowTail01'] = tail_page
        yield f'dense-chain-note-{pitch}pt-times-new-roman', (
            f'300pt band; eight 30pt kept heading/citation pairs; each cites three {pitch}pt note paragraphs '
            '(Docxodus #1217)'), kept_note_parts(body, ''.join(note(i, pitch) for i in range(1, 9))), pages, [str(i) for i in range(1, 9)]


def kept_note_paragraph_inputs():
    """Original literal mode/widow controls and long notes with unbreakable line labels.

    The source shapes preserve the separately captured Word input hashes. In particular,
    settings are omitted in the legacy controls and modes 14/15 differ only in settings.
    """
    spacing = '<w:spacing w:before="0" w:after="0" w:line="300" w:lineRule="exact"/>'
    body = (f'<w:p><w:pPr>{spacing}</w:pPr><w:r><w:t>SpruceCite01</w:t></w:r>'
            '<w:r><w:rPr><w:vertAlign w:val="superscript"/></w:rPr><w:footnoteReference w:id="1"/></w:r></w:p>'
            f'<w:p><w:pPr>{spacing}</w:pPr><w:r><w:t>SpruceTail01</w:t></w:r></w:p>')
    variants = [(20, 'widow-default', None), (20, 'widow-off', None), (20, 'widow-on', None),
                (18, 'fitting', None), (19, 'deferred', None), (21, 'widow-default', None),
                (19, 'widow-off', None), (19, 'widow-on', None),
                (21, 'widow-default', 14), (21, 'widow-default', 15)]
    settings = lambda mode: (f'<w:settings xmlns:w="{W}"><w:compat><w:compatSetting '
                            'w:name="compatibilityMode" w:uri="http://schemas.microsoft.com/office/word" '
                            f'w:val="{mode}"/></w:compat></w:settings>')
    for count, variant, mode in variants:
        widow = '<w:widowControl w:val="0"/>' if variant == 'widow-off' else '<w:widowControl/>' if variant == 'widow-on' else ''
        content = '<w:r><w:footnoteRef/></w:r>' + '<w:r><w:br/></w:r>'.join(
            f'<w:r><w:t>SpruceNoteLine{i:02d}</w:t></w:r>' for i in range(1, count + 1))
        note = f'<w:footnote w:id="1"><w:p><w:pPr><w:keepLines/>{widow}{spacing}</w:pPr>{content}</w:p></w:footnote>'
        parts = kept_note_parts(body, note)
        if mode is not None:
            parts['word/settings.xml'] = settings(mode)
            parts['word/_rels/document.xml.rels'] = parts['word/_rels/document.xml.rels'].replace('</Relationships>',
                f'<Relationship Id="rIdFixtureSettings" Type="{R}/settings" Target="settings.xml"/></Relationships>')
            parts['[Content_Types].xml'] = parts['[Content_Types].xml'].replace('</Types>',
                '<Override PartName="/word/settings.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.settings+xml"/></Types>')
        cid = (f'kept-note-mechanism-normal-mode{mode}-opc-default-ns-times-new-roman' if mode is not None
               else f'kept-note-{count}-lines-{variant}-times-new-roman')
        yield cid, f'One kept {count}-line note; widow {variant}; compatibility {mode or "omitted"} (Docxodus #1217)', parts, 'short', count, variant, mode

    # These static package declarations/styles are literal source, not a loaded template.
    long_parts = {'[Content_Types].xml': '<?xml version="1.0" encoding="utf-8"?><Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">\n  <Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>\n  <Default Extension="xml" ContentType="application/xml"/>\n  <Override PartName="/word/document.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.document.main+xml"/>\n  <Override PartName="/word/styles.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.styles+xml"/>\n  <Override PartName="/word/footnotes.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.footnotes+xml"/>\n<Override PartName="/word/settings.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.settings+xml"/></Types>', '_rels/.rels': '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">\n  <Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="word/document.xml"/>\n</Relationships>', 'word/_rels/document.xml.rels': '<?xml version="1.0" encoding="utf-8"?><Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">\n  <Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/styles" Target="styles.xml"/>\n  <Relationship Id="rId2" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/footnotes" Target="footnotes.xml"/>\n<Relationship Id="rFixtureSettings" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/settings" Target="settings.xml"/></Relationships>', 'word/styles.xml': '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n<w:styles xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main">\n  <w:docDefaults><w:rPrDefault><w:rPr>\n    <w:rFonts w:ascii="Times New Roman" w:hAnsi="Times New Roman"/>\n    <w:sz w:val="24"/><w:szCs w:val="24"/>\n  </w:rPr></w:rPrDefault></w:docDefaults>\n  <w:style w:type="paragraph" w:default="1" w:styleId="Normal"><w:name w:val="Normal"/></w:style>\n  <w:style w:type="paragraph" w:styleId="FootnoteText"><w:name w:val="footnote text"/>\n    <w:basedOn w:val="Normal"/>\n    <w:pPr><w:spacing w:before="0" w:after="0" w:line="240" w:lineRule="auto"/></w:pPr>\n    <w:rPr><w:sz w:val="20"/><w:szCs w:val="20"/></w:rPr>\n  </w:style>\n  <w:style w:type="character" w:styleId="FootnoteReference"><w:name w:val="footnote reference"/>\n    <w:rPr><w:vertAlign w:val="superscript"/></w:rPr>\n  </w:style>\n</w:styles>'}
    for cite, mode in [(1, 15), (1, 14), (16, 15), (16, 14)]:
        body = ''.join(
            '<w:p><w:pPr><w:spacing w:before="0" w:after="0" w:line="240" w:lineRule="auto"/></w:pPr>'
            f'<w:r><w:t xml:space="preserve">SpruceBody{i:02d}</w:t></w:r>'
            + ('<w:r><w:rPr><w:rStyle w:val="FootnoteReference"/></w:rPr><w:footnoteReference w:id="1"/></w:r>' if i == cite else '')
            + '</w:p>' for i in range(1, 31))
        content = '<w:t xml:space="preserve"> SpruceLongNote001</w:t>' + ''.join(
            f'<w:br/><w:t>SpruceLongNote{i:03d}</w:t>' for i in range(2, 121))
        parts = dict(long_parts)
        parts['word/document.xml'] = '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main" xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships"><w:body>\n  ' + body + '\n  <w:sectPr>\n    <w:pgSz w:w="12240" w:h="15840"/>\n    <w:pgMar w:top="1440" w:right="1440"\n      w:bottom="1440" w:left="1440"\n      w:header="720" w:footer="720" w:gutter="0"/>\n    <w:cols w:space="720"/>\n  </w:sectPr>\n</w:body></w:document>'
        parts['word/footnotes.xml'] = '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n<w:footnotes xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main">\n  <w:footnote w:type="separator" w:id="-1"><w:p><w:r><w:separator/></w:r></w:p></w:footnote>\n  <w:footnote w:type="continuationSeparator" w:id="0"><w:p><w:r><w:continuationSeparator/></w:r></w:p></w:footnote>\n  <w:footnote w:id="1"><w:p><w:pPr><w:pStyle w:val="FootnoteText"/><w:keepLines/></w:pPr><w:r><w:rPr><w:rStyle w:val="FootnoteReference"/></w:rPr><w:footnoteRef/></w:r><w:r>' + content + '</w:r></w:p></w:footnote>\n</w:footnotes>'
        if cite == 16:
            parts['word/document.xml'] = parts['word/document.xml'].replace(
                '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n',
                '<?xml version="1.0" encoding="utf-8"?>').replace(
                '<w:pgMar w:top="1440" w:right="1440"\n      w:bottom="1440" w:left="1440"\n      w:header="720" w:footer="720" w:gutter="0"/>',
                '<w:pgMar w:top="1440" w:right="1440" w:bottom="1440" w:left="1440" w:header="720" w:footer="720" w:gutter="0"/>')
        parts['word/settings.xml'] = settings(mode)
        cid = f'kept-note-120-lines-citation-{cite}-mode-{mode}-times-new-roman'
        yield cid, f'120 explicit note lines; body citation {cite}; compatibility {mode} (Docxodus #1217)', parts, 'long', 120, cite, mode


def justification_line_inputs():
    # Original literal OOXML/text, captured independently in Word before the fix.
    # Static twip widths preserve the held-out boundary probes without font dependencies.
    texts = ['Maple01 Auditors examine each record before the morning meeting and explain the findings to all '
     'participants. A second reviewer checks the dates and quantities while the secretary prepares a clear '
     'account for the next committee meeting.',
     'Maple01  Auditors  examine  each  record  before  the  morning  meeting  and  explain  the  '
     'findings  to  all  participants.  A  second  reviewer  checks  the  dates  and  quantities  while  '
     'the  secretary  prepares  a  clear  account  for  the  next  committee  meeting.',
     'WWWW WWWW WWWW WWWW WWWW WWWW WWWW WWWW WWWW',
     'schedule  to  the  project  office.  Each  report  includes  the  measured  quantity  and  the  '
     'name  of  the  person  responsible  for  the  next  review.']
    parts = {'[Content_Types].xml': '<Types '
                            'xmlns="http://schemas.openxmlformats.org/package/2006/content-types"><Default '
                            'Extension="rels" '
                            'ContentType="application/vnd.openxmlformats-package.relationships+xml"/><Default '
                            'Extension="xml" ContentType="application/xml"/><Override '
                            'PartName="/word/document.xml" '
                            'ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.document.main+xml"/><Override '
                            'PartName="/word/styles.xml" '
                            'ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.styles+xml"/><Override '
                            'PartName="/word/settings.xml" '
                            'ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.settings+xml"/></Types>',
     '_rels/.rels': '<Relationships '
                    'xmlns="http://schemas.openxmlformats.org/package/2006/relationships"><Relationship '
                    'Id="main" '
                    'Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" '
                    'Target="word/document.xml"/></Relationships>',
     'word/_rels/document.xml.rels': '<Relationships '
                                     'xmlns="http://schemas.openxmlformats.org/package/2006/relationships"><Relationship '
                                     'Id="styles" '
                                     'Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/styles" '
                                     'Target="styles.xml"/><Relationship Id="settings" '
                                     'Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/settings" '
                                     'Target="settings.xml"/></Relationships>',
     'word/settings.xml': '<w:settings '
                          'xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main"><w:compat><w:compatSetting '
                          'w:name="compatibilityMode" w:uri="http://schemas.microsoft.com/office/word" '
                          'w:val="15"/></w:compat></w:settings>',
     'word/styles.xml': '<w:styles '
                        'xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main"><w:docDefaults><w:rPrDefault><w:rPr><w:rFonts '
                        'w:ascii="Times New Roman" w:hAnsi="Times New Roman" w:eastAsia="Times New Roman" '
                        'w:cs="Times New Roman"/><w:color w:val="000000"/><w:sz '
                        'w:val="22"/></w:rPr></w:rPrDefault><w:pPrDefault><w:pPr><w:widowControl '
                        'w:val="0"/><w:spacing w:after="120" w:line="276" '
                        'w:lineRule="auto"/></w:pPr></w:pPrDefault></w:docDefaults><w:style '
                        'w:type="paragraph" w:default="1" w:styleId="Normal"><w:name '
                        'w:val="Normal"/></w:style></w:styles>'}
    rows = {11: [(0, 2559, 0),
          (0, 2551, 0),
          (0, 2547, 0),
          (0, 2539, 0),
          (1, 2670, 0),
          (1, 2662, 0),
          (1, 2658, 0),
          (1, 2650, 0),
          (0, 3301, 360),
          (0, 3293, 360),
          (0, 3289, 360),
          (0, 3281, 360),
          (1, 1274, 240),
          (1, 1266, 240),
          (1, 1262, 240),
          (1, 1254, 240),
          (2, 1556, 0),
          (2, 1554, 0)],
     12: [(3, -16, 0),
          (3, -20, 0),
          (3, -22, 0),
          (3, -24, 0),
          (3, -25, 0),
          (3, -26, 0),
          (3, -28, 0),
          (3, -30, 0),
          (3, -32, 0),
          (0, 1940, 0),
          (0, 1932, 0),
          (0, 1928, 0),
          (0, 1920, 0),
          (1, 2060, 0),
          (1, 2052, 0),
          (1, 2048, 0),
          (1, 2040, 0),
          (0, 2782, 360),
          (0, 2774, 360),
          (0, 2770, 360),
          (0, 2762, 360),
          (1, 560, 240),
          (1, 552, 240),
          (1, 548, 240),
          (1, 540, 240),
          (2, 846, 0),
          (2, 844, 0)]}
    for size, paragraphs in rows.items():
        current = dict(parts)
        current['word/styles.xml'] = current['word/styles.xml'].replace('w:val="22"', f'w:val="{size * 2}"')
        body = ''.join(
            f'<w:p><w:pPr><w:ind w:right="{right}" w:firstLine="{indent}"/>'
            '<w:jc w:val="both"/></w:pPr><w:r><w:t xml:space="preserve">'
            + escape(texts[text]) + '</w:t></w:r></w:p>' for text, right, indent in paragraphs)
        current['word/document.xml'] = '<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main"><w:body>' + body + '<w:sectPr><w:pgSz w:w="12240" w:h="15840"/><w:pgMar w:top="1440" w:right="1440" w:bottom="1440" w:left="1440" w:header="720" w:footer="720" w:gutter="0"/></w:sectPr></w:body></w:document>'
        yield f'justify-gap-choice-heldout-mode-15-size-{size}', size, current, [texts[t] for t, _, _ in paragraphs]


def native_precision_inputs():
    # Original literal OOXML/text captured in Word before the precision change.
    # Keep the input bytes independent of font measurement and output coordinates.
    parts = {'[Content_Types].xml': '<Types '
                            'xmlns="http://schemas.openxmlformats.org/package/2006/content-types"><Default '
                            'Extension="rels" '
                            'ContentType="application/vnd.openxmlformats-package.relationships+xml"/><Default '
                            'Extension="xml" ContentType="application/xml"/><Override '
                            'PartName="/word/document.xml" '
                            'ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.document.main+xml"/><Override '
                            'PartName="/word/styles.xml" '
                            'ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.styles+xml"/><Override '
                            'PartName="/word/settings.xml" '
                            'ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.settings+xml"/></Types>',
     '_rels/.rels': '<Relationships '
                    'xmlns="http://schemas.openxmlformats.org/package/2006/relationships"><Relationship '
                    'Id="main" '
                    'Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" '
                    'Target="word/document.xml"/></Relationships>',
     'word/_rels/document.xml.rels': '<Relationships '
                                     'xmlns="http://schemas.openxmlformats.org/package/2006/relationships"><Relationship '
                                     'Id="styles" '
                                     'Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/styles" '
                                     'Target="styles.xml"/><Relationship Id="settings" '
                                     'Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/settings" '
                                     'Target="settings.xml"/></Relationships>',
     'word/settings.xml': '<w:settings '
                          'xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main"><w:compat><w:compatSetting '
                          'w:name="compatibilityMode" w:uri="http://schemas.microsoft.com/office/word" '
                          'w:val="15"/></w:compat></w:settings>',
     'word/styles.xml': '<w:styles '
                        'xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main"><w:docDefaults><w:rPrDefault><w:rPr><w:rFonts '
                        'w:ascii="Times New Roman" w:hAnsi="Times New Roman" w:eastAsia="Times New Roman" '
                        'w:cs="Times New Roman"/><w:color w:val="000000"/><w:sz '
                        'w:val="24"/></w:rPr></w:rPrDefault><w:pPrDefault><w:pPr><w:widowControl '
                        'w:val="0"/><w:spacing w:after="120" w:line="276" '
                        'w:lineRule="auto"/></w:pPr></w:pPrDefault></w:docDefaults><w:style '
                        'w:type="paragraph" w:default="1" w:styleId="Normal"><w:name '
                        'w:val="Normal"/></w:style></w:styles>'}
    prefix = '<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main"><w:body>'
    suffix = '<w:sectPr><w:pgSz w:w="12240" w:h="15840"/><w:pgMar w:top="1440" w:right="1440" w:bottom="1440" w:left="1440" w:header="720" w:footer="720" w:gutter="0"/></w:sectPr></w:body></w:document>'
    prose = 'The parties will inspect the sample, record the agreed date, and send the written schedule to the project office.'
    paragraphs = [(char * count, 'left', 468) for char, count in
                  [('C', 48), ('a', 60), ('l', 80), ('p', 60), ('s', 70), ('w', 48), ('i', 80)]]
    paragraphs += [(pair * 30, 'left', 468) for pair in ['pa', 'ie']]
    paragraphs += [(' '.join(['pa'] * 28), 'left', 468),
                   (' '.join(['pa'] * 28), 'both', 468),
                   (' '.join(['pa'] * 50), 'both', 468),
                   ('  '.join(['pa'] * 45), 'both', 468),
                   (prose, 'left', 250), (prose, 'both', 250),
                   ('AVATAR To WA ffi office AVATAR To WA ffi office', 'left', 468)]
    body = ''.join('<w:p><w:pPr>' +
                   (f'<w:ind w:right="{(468 - width) * 20}"/>' if width != 468 else '') +
                   f'<w:jc w:val="{align}"/></w:pPr><w:r><w:t xml:space="preserve">' +
                   escape(text) + '</w:t></w:r></w:p>' for text, align, width in paragraphs)
    for size in [12, 11]:
        actual = dict(parts)
        actual['word/document.xml'] = prefix + body + suffix
        actual['word/styles.xml'] = parts['word/styles.xml'].replace('<w:sz w:val="24"/>', f'<w:sz w:val="{size * 2}"/>')
        yield (f'glyph-advances-mode-15-size-{size}',
               f'Native Word {size}pt glyph and word advances, repeated spaces and wrapping (Docxodus #1124)',
               actual, [p[0] for p in paragraphs], ['Times New Roman'])
    text = ' '.join(['Ag test word'] * 24)
    variants = [(font, size, 276) for font in ['Times New Roman', 'Arial'] for size in [10, 13, 16]]
    variants += [('Times New Roman', 12, 240), ('Times New Roman', 12, 360)]
    body = ''
    for font, size, line in variants:
        properties = (f'<w:rPr><w:rFonts w:ascii="{font}" w:hAnsi="{font}" w:eastAsia="{font}" w:cs="{font}"/>'
                      f'<w:sz w:val="{size * 2}"/></w:rPr>')
        body += (f'<w:p><w:pPr><w:spacing w:after="60" w:line="{line}" w:lineRule="auto"/>'
                 '<w:ind w:right="6480"/><w:jc w:val="left"/>' + properties + '</w:pPr><w:r>' + properties +
                 '<w:t xml:space="preserve">' + text + '</w:t></w:r></w:p>')
    actual = dict(parts)
    actual['word/document.xml'] = prefix + body + suffix
    yield ('baseline-rounding-font-size-holdouts-mode-15',
           'Native Word long-paragraph auto-spacing across two fonts and new sizes, with single/1.5 controls (Docxodus #1124)',
           actual, [text] * len(variants), ['Times New Roman', 'Arial'])



def export_reliability_cases(add):
    """Original compact packages isolating availability and content-preservation mechanisms."""
    pitch = '<w:spacing w:before="0" w:after="0" w:line="240" w:lineRule="exact"/>'
    styles = (f'<w:styles xmlns:w="{W}"><w:docDefaults><w:rPrDefault><w:rPr>'
              f'<w:rFonts w:ascii="{FONT}" w:hAnsi="{FONT}" w:cs="{FONT}"/><w:sz w:val="20"/>'
              '</w:rPr></w:rPrDefault><w:pPrDefault><w:pPr>' + pitch + '<w:widowControl w:val="0"/>'
              '</w:pPr></w:pPrDefault></w:docDefaults></w:styles>')

    def paper(height=8800, refs='', margin=800):
        return (f'<w:sectPr>{refs}<w:pgSz w:w="7600" w:h="{height}"/>'
                f'<w:pgMar w:top="{margin}" w:right="800" w:bottom="{margin}" w:left="800" '
                'w:header="200" w:footer="200"/></w:sectPr>')

    def table(contents, widths=(6000,), indent=0):
        return ('<w:tbl><w:tblPr><w:tblW w:w="' + str(sum(widths)) + '" w:type="dxa"/>'
                '<w:tblLayout w:type="fixed"/><w:tblInd w:w="' + str(indent) + '" w:type="dxa"/>'
                '<w:tblCellMar><w:left w:w="0" w:type="dxa"/><w:right w:w="0" w:type="dxa"/>'
                '</w:tblCellMar></w:tblPr><w:tblGrid>' + ''.join(f'<w:gridCol w:w="{w}"/>' for w in widths)
                + '</w:tblGrid><w:tr>' + ''.join(f'<w:tc><w:tcPr><w:tcW w:w="{w}" w:type="dxa"/>'
                    '</w:tcPr>' + body + '</w:tc>' for w, body in zip(widths, contents)) + '</w:tr></w:tbl>')

    def case(name, category, description, texts, body, **kwargs):
        add('export-reliability-' + name, category, description, texts, body,
            sect=kwargs.pop('sect', paper()), styles_xml=kwargs.pop('styles_xml', styles), **kwargs)

    # Adjacent running-story paragraph margins are additive in the final flex band.
    for story in ('header', 'footer'):
        labels = [f'Larch{story.title()}{letter}' for letter in 'ABCD']
        for control in (False, True):
            gap = 0 if control else 400
            content = ''.join(para(t, f'<w:spacing w:before="{gap}" w:after="{gap}" w:line="240" w:lineRule="exact"/>') for t in labels)
            ref = f'<w:{story}Reference w:type="default" r:id="rStory"/>'
            case(story + '-spacing' + ('-control' if control else ''), 'paragraphs',
                 f'{story.title()} with four adjacent {gap / 20:g}pt paragraph margins; full story text required (Docxodus #1432)',
                 ['LarchBody'] + labels, para('LarchBody'), sect=paper(refs=ref), story=(story, content))

    # Both edge cells remain inside the paper but outside the body-width story band.
    for story in ('header', 'footer'):
        labels = ['HL', 'LarchHeaderCore', 'HR'] if story == 'header' else ['FL', 'LarchFooterCore', 'FR']
        for control in (False, True):
            widths = (360, 5280 if control else 6000, 360)
            content = table([para(t) for t in labels], widths, 0 if control else -360)
            ref = f'<w:{story}Reference w:type="default" r:id="rStory"/>'
            case(story + '-margin-cells' + ('-control' if control else ''), 'tables',
                 f'{story.title()} table with edge cells ' + ('inside the text width (control)' if control else 'in both side margins') + '; paper contains every label',
                 ['LarchBody'] + labels, para('LarchBody'), sect=paper(refs=ref), story=(story, content),
                 assertions=[{'type': 'marker-region', 'version': 2, 'marker': label, 'occurrence': 1,
                              'page': 1, 'rect': [x - 2, 8 if story == 'header' else 415, x + 18, 25 if story == 'header' else 434]}
                             for label, x in [(labels[0], 40 if control else 22), (labels[2], 322 if control else 340)]])

    for control in (False, True):
        empty_table = '' if control else '<w:tbl><w:tblPr/><w:tblGrid/></w:tbl>'
        case('rowless-table' + ('-control' if control else ''), 'tables',
             'An empty table retains source identity without painted rows; ordinary paragraph control',
             ['LarchLedger'], empty_table + para('LarchLedger'))
        hidden = para(props='<w:rPr><w:vanish/></w:rPr>',
                      runs=run('PrivateLarchToken', '<w:vanish/>') + run(''))
        joined = (para('LarchLead ', '<w:rPr><w:specVanish/></w:rPr>') + hidden + para(' LarchTail'))
        case('hidden-joined-source' + ('-control' if control else ''), 'paragraphs',
             'Hidden paragraph mark and hidden text with an empty visible run; ordinary joined-text control',
             ['LarchLead', 'LarchTail'], para('LarchLead LarchTail') if control else joined)
        ending = para() if control else para(props='<w:rPr><w:vanish/></w:rPr>')
        case('hidden-final-mark' + ('-control' if control else ''), 'paragraphs',
             'Final hidden paragraph mark owns the section boundary; visible blank-line control',
             ['LarchBoundary'], para('LarchBoundary') + ending)

    for control in (False, True):
        content = para('LarchBox') + ('' if control else para())
        drawing = ('<w:r><w:pict><v:shape style="width:126pt;height:12pt" stroked="f" filled="f">'
                   '<v:textbox inset="0,0,0,0"><w:txbxContent>' + content + '</w:txbxContent>'
                   '</v:textbox></v:shape></w:pict></w:r>')
        case('textbox-blank-tail' + ('-control' if control else ''), 'images',
             'Fixed-height text box with a wholly clipped blank final line; no-tail control',
             ['LarchBox', 'LarchAfterBox'], para(runs=drawing) + para('LarchAfterBox'),
             namespaces_extra=' xmlns:v="urn:schemas-microsoft-com:vml"')

    labels = [f'LarchKeep{i:02d}' for i in range(1, 35)]
    lines = '<w:r><w:br/></w:r>'.join(run(t) for t in labels)
    for control in (False, True):
        case('oversized-kept-paragraph' + ('-control' if control else ''), 'paragraphs',
             'Thirty-four lines exceed a fresh page with keepLines; unkept control (Docxodus #1430)',
             labels + ['LarchKeepEnd'], para(props=pitch + ('' if control else '<w:keepLines/>'), runs=lines) + para('LarchKeepEnd'),
             sect=paper(height=4000, margin=400))

    labels = [f'LarchCell{i:02d}' for i in range(1, 35)]
    lines = '<w:r><w:br/></w:r>'.join(run(t) for t in labels)
    for shape in ('paragraph', 'nested', 'control'):
        if shape == 'paragraph':
            body = table([para(runs=lines), para('SideCell')], (4800, 1200))
        elif shape == 'nested':
            rows = ''.join('<w:tr><w:tc>' + para(t) + '</w:tc></w:tr>' for t in labels)
            inner = '<w:tbl><w:tblPr/><w:tblGrid><w:gridCol w:w="4800"/></w:tblGrid>' + rows + '</w:tbl>' + para()
            body = table([inner, para('SideCell')], (4800, 1200))
        else:
            body = ''.join(para(t) for t in labels) + para('SideCell')
        case('body-cell-' + shape, 'tables',
             'Oversized body cell holding ' + shape + '; every numbered line and neighbour required (Docxodus #1433)',
             labels + ['SideCell'], body, sect=paper(height=4000, margin=400))

    for control in (False, True):
        labels = [f'LarchCitation{i:02d}' for i in range(1, 5 if control else 27)]
        rows = ''
        for i, text in enumerate(labels):
            reference = '<w:r><w:rPr><w:vertAlign w:val="superscript"/></w:rPr><w:footnoteReference w:id="1"/></w:r>' if i == 1 else ''
            rows += '<w:tr><w:tc>' + para(runs=run(text) + reference) + '</w:tc></w:tr>'
        body = '<w:tbl><w:tblPr/><w:tblGrid><w:gridCol w:w="6000"/></w:tblGrid>' + rows + '</w:tbl>'
        case('oversized-citing-table' + ('-control' if control else ''), 'notes',
             'Table exceeds a fresh page and owns a footnote citation; four-row fitting control (Docxodus #1435)',
             labels + ['1', '1', 'LarchNote'], body, sect=paper(height=4000, margin=400), notes=('footnote', 'LarchNote'),
             assertions=[{'type': 'same-page', 'version': 1, 'markers': ['LarchCitation02', 'LarchNote']}])

    for control in (False, True):
        case('unused-xml' + ('-control' if control else ''), 'paragraphs',
             'Malformed unreferenced XML remains warning-only; well-formed unused-part control (Docxodus #1434)',
             ['LarchUnusedPart'], para('LarchUnusedPart'),
             extra_parts={'word/larch-unused.xml': '<larch/>' if control else '<larch>'})

    for control in (False, True):
        labels = ['LarchWest', 'LarchMiddle', 'LarchEast']
        width = 2000 if control else 3600
        case('body-table-width' + ('-control' if control else ''), 'tables',
             'Fixed table is wider than the paper; proportional fitting preserves every cell; fitting-width control',
             labels, table([para(t) for t in labels], (width, width, width)))

    # A generated pale page wash makes body labels readable over the floating background.
    for shape in ('page-absolute', 'page-relative', 'inline-control'):
        inline = shape == 'inline-control'
        cx, cy = (914400, 228600) if inline else ((2540000, 1270000) if shape == 'page-relative' else (4826000, 5588000))
        payload = ('<pic:pic><pic:nvPicPr><pic:cNvPr id="4" name="Larch pale grid"/><pic:cNvPicPr/></pic:nvPicPr>'
                   '<pic:blipFill><a:blip r:embed="rLarchImage"/><a:stretch><a:fillRect/></a:stretch></pic:blipFill>'
                   f'<pic:spPr><a:xfrm><a:off x="0" y="0"/><a:ext cx="{cx}" cy="{cy}"/></a:xfrm>'
                   '<a:prstGeom prst="rect"><a:avLst/></a:prstGeom></pic:spPr></pic:pic>')
        start = '<wp:inline distT="0" distB="0" distL="0" distR="0">' if inline else (
            '<wp:anchor distT="0" distB="0" distL="0" distR="0" simplePos="0" relativeHeight="1" '
            'behindDoc="1" locked="0" layoutInCell="1" allowOverlap="1"><wp:simplePos x="0" y="0"/>'
            '<wp:positionH relativeFrom="page"><wp:posOffset>0</wp:posOffset></wp:positionH>'
            '<wp:positionV relativeFrom="page"><wp:posOffset>0</wp:posOffset></wp:positionV>')
        relative = ('<wp14:sizeRelH relativeFrom="page"><wp14:pctWidth>100000</wp14:pctWidth></wp14:sizeRelH>'
                    '<wp14:sizeRelV relativeFrom="page"><wp14:pctHeight>100000</wp14:pctHeight></wp14:sizeRelV>') if shape == 'page-relative' else ''
        picture = ('<w:r><w:drawing>' + start + f'<wp:extent cx="{cx}" cy="{cy}"/>'
                   + ('' if inline else '<wp:wrapNone/>') + '<wp:docPr id="4" name="Larch page wash"/>'
                   '<wp:cNvGraphicFramePr/><a:graphic><a:graphicData uri="http://schemas.openxmlformats.org/drawingml/2006/picture">'
                   + payload + '</a:graphicData></a:graphic>' + relative + ('</wp:inline>' if inline else '</wp:anchor>')
                   + '</w:drawing></w:r>')
        content = ('<w:p xmlns:r="' + R + '" xmlns:wp="http://schemas.openxmlformats.org/drawingml/2006/wordprocessingDrawing" '
                   'xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main" '
                   'xmlns:pic="http://schemas.openxmlformats.org/drawingml/2006/picture" '
                   'xmlns:wp14="http://schemas.microsoft.com/office/word/2010/wordprocessingDrawing">'
                   '<w:pPr>' + pitch + '</w:pPr>' + picture + '</w:p>')
        extras = {'word/media/larch-grid.png': png(64, 64, lambda x, y: (218, 232, 246) if x % 16 == 0 or y % 16 == 0 else (244, 248, 252)),
                  'word/_rels/header1.xml.rels': '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
                    f'<Relationship Id="rLarchImage" Type="{R}/image" Target="media/larch-grid.png"/></Relationships>'}
        case('header-picture-' + shape, 'images',
             'Original pale header picture: ' + shape + '; page-relative variants sit at the paper origin behind body text',
             ['LarchPaperMark'], para('LarchPaperMark'),
             sect=paper(refs='<w:headerReference w:type="default" r:id="rStory"/>'), story=('header', content), extra_parts=extras,
             assertions=[{'type': 'marker-region', 'version': 2, 'marker': 'LarchPaperMark', 'occurrence': 1,
                          'page': 1, 'rect': [35, 35, 345, 80]}])

    for control in (False, True):
        height = '23.075pt' if control else '461.5'
        row = ('<w:tbl><w:tblPr/><w:tblGrid><w:gridCol w:w="6000"/></w:tblGrid><w:tr><w:trPr>'
               f'<w:trHeight w:val="{height}" w:hRule="atLeast"/></w:trPr><w:tc>' + para('LarchFractionalRow')
               + '</w:tc></w:tr></w:tbl>')
        case('fractional-row' + ('-control' if control else ''), 'tables',
             'Bare fractional twip row height; equivalent point-valued control (Docxodus #1436)',
             ['LarchFractionalRow'], row)
        position = '84.075pt' if control else '1681.5'
        content = run('LarchTabLeft') + '<w:r><w:tab/></w:r>' + run('LarchTabRight')
        case('fractional-tab' + ('-control' if control else ''), 'paragraphs',
             'Bare fractional twip tab position; equivalent point-valued control (Docxodus #1436)',
             ['LarchTabLeft', 'LarchTabRight'], para(props=f'<w:tabs><w:tab w:val="left" w:pos="{position}"/></w:tabs>', runs=content))

    # Original Cobalt cases for later export-layout mechanisms; previous inputs stay byte-identical.
    for story in ('header', 'footer'):
        for control in (False, True):
            labels = [f'Cobalt{story.title()}{side}' for side in ('West', 'Middle', 'East')]
            widths = (2000, 2000, 2000) if control else (3400, 3400, 3400)
            content = table([para(label) for label in labels], widths)
            case(story + '-wide-table' + ('-control' if control else ''), 'tables',
                 'Running-story table wider than the paper retains every proportionally fitted column; body-width control',
                 ['CobaltStoryBody'] + labels, para('CobaltStoryBody'),
                 sect=paper(refs=f'<w:{story}Reference w:type="default" r:id="rStory"/>'), story=(story, content))

    # Default and explicit style ids resolve to one contextual-spacing group inside a box.
    contextual_styles = styles.replace('</w:styles>',
        '<w:style w:type="paragraph" w:default="1" w:styleId="CobaltBase"><w:name w:val="Cobalt Base"/></w:style>'
        '<w:style w:type="paragraph" w:styleId="CobaltOther"><w:name w:val="Cobalt Other"/><w:basedOn w:val="CobaltBase"/></w:style></w:styles>')
    for mode in ('same-style', 'ordinary-control', 'different-style-control'):
        labels = [f'CobaltBoxLine{i}' for i in range(1, 6)]
        box_content = ''
        for i, label in enumerate(labels):
            style_id = 'CobaltOther' if mode == 'different-style-control' and i % 2 else 'CobaltBase'
            style_prop = f'<w:pStyle w:val="{style_id}"/>' if i % 2 or mode == 'different-style-control' else ''
            properties = (style_prop + '<w:spacing w:before="160" w:after="100" w:line="220" w:lineRule="exact"/>'
                          + '<w:contextualSpacing w:val="' + ('0' if mode == 'ordinary-control' else '1') + '"/>')
            box_content += para(label, properties)
        height = 76 if mode == 'same-style' else 130
        box = ('<w:r><w:pict><v:shape style="width:180pt;height:' + str(height) + 'pt" stroked="f" filled="f">'
               '<v:textbox inset="0,0,0,0"><w:txbxContent>' + box_content + '</w:txbxContent></v:textbox></v:shape></w:pict></w:r>')
        case('textbox-contextual-' + mode, 'paragraphs',
             'Five textbox paragraphs share the resolved default style; contextual spacing groups them while disabled and distinct-style controls keep margins',
             labels + ['CobaltBoxDone'], para(runs=box) + para('CobaltBoxDone'), styles_xml=contextual_styles,
             namespaces_extra=' xmlns:v="urn:schemas-microsoft-com:vml"')

    for mode in ('blank', 'visible-control', 'border-control'):
        props = ('<w:rPr><w:sz w:val="0"/><w:szCs w:val="0"/></w:rPr>'
                 + ('<w:spacing w:line="280" w:lineRule="exact"/><w:pBdr><w:bottom w:val="single" w:sz="8" w:space="2" w:color="294E70"/></w:pBdr>'
                    if mode == 'border-control' else '<w:spacing w:line="276" w:lineRule="auto"/>'))
        visible = mode == 'visible-control'
        blank = para(props=props, runs=run('CobaltVisible' if visible else ' ', '<w:sz w:val="20"/>' if visible else '<w:sz w:val="0"/>'))
        texts = ['CobaltBefore', 'CobaltAfter'] + (['CobaltVisible'] if visible else [])
        case('zero-font-' + mode, 'paragraphs',
             'Zero-font blank mark under automatic spacing; positive text and painted-border controls',
             texts, para('CobaltBefore') + blank + para('CobaltAfter'))

    for control in (False, True):
        frame = '' if control else '<w:framePr w:w="2400" w:hAnchor="page" w:vAnchor="page" w:x="1200" w:y="2000" w:wrap="notBeside"/>'
        contents = table([para('CobaltFrame', frame)], (4000,))
        case('frame-cell' + ('-control' if control else ''), 'tables',
             'Cell text promoted into a legacy paragraph frame retains table and cell source ownership; ordinary cell control',
             ['CobaltFrame', 'CobaltEnd'], contents + para('CobaltEnd'))

    for mode in ('single', 'dashed', 'integral-control'):
        border_size, border_space = (16, 3) if mode == 'integral-control' else (10, 1)
        labels = [f'CobaltPanel{i:02d}' for i in range(1, 23)]
        body = ''
        for i, label in enumerate(labels):
            color = '225577' if i % 2 else '775522'
            borders = ''.join(f'<w:{side} w:val="{mode if mode != "integral-control" else "single"}" w:sz="{border_size}" w:space="{border_space}" w:color="{color}"/>' for side in ('top', 'left', 'bottom', 'right'))
            body += para(label, '<w:pBdr>' + borders + '</w:pBdr>' + pitch)
        case('border-reopen-' + mode, 'paragraphs',
             'Twenty-two separate paragraph borders accumulate serialized-style rounding; integral-pixel border control (Docxodus #1439)',
             labels + ['CobaltPanelEnd'], body + para('CobaltPanelEnd'), sect=paper(height=14400))

    def cobalt_picture(width, height, number=1, *, y=None, floating=False):
        cx, cy = round(width * 12700), round(height * 12700)
        if y is None and not floating:
            opening, closing, placement = '<wp:inline distT="0" distB="0" distL="0" distR="0">', '</wp:inline>', ''
        else:
            opening = '<wp:anchor distT="0" distB="0" distL="0" distR="0" simplePos="0" relativeHeight="2" behindDoc="0" locked="0" layoutInCell="1" allowOverlap="1">'
            closing = '</wp:anchor>'
            placement = ('<wp:simplePos x="0" y="0"/><wp:positionH relativeFrom="' + ('column' if floating else 'page')
                         + '">' + ('<wp:align>right</wp:align>' if floating else '<wp:posOffset>762000</wp:posOffset>') + '</wp:positionH>'
                         '<wp:positionV relativeFrom="' + ('paragraph' if floating else 'page') + '"><wp:posOffset>'
                         + str(round((y or 0) * 12700)) + '</wp:posOffset></wp:positionV>')
        wrap = '' if y is None and not floating else ('<wp:wrapSquare wrapText="bothSides"/>' if floating else '<wp:wrapNone/>')
        return ('<w:r><w:drawing>' + opening + placement + f'<wp:extent cx="{cx}" cy="{cy}"/>' + wrap
                + f'<wp:docPr id="{number}" name="Cobalt tile {number}"/><wp:cNvGraphicFramePr/>'
                '<a:graphic><a:graphicData uri="http://schemas.openxmlformats.org/drawingml/2006/picture"><pic:pic>'
                f'<pic:nvPicPr><pic:cNvPr id="{number}" name="Cobalt tile"/><pic:cNvPicPr/></pic:nvPicPr>'
                '<pic:blipFill><a:blip r:embed="rCobalt"/><a:stretch><a:fillRect/></a:stretch></pic:blipFill>'
                f'<pic:spPr><a:xfrm><a:off x="0" y="0"/><a:ext cx="{cx}" cy="{cy}"/></a:xfrm>'
                '<a:prstGeom prst="rect"><a:avLst/></a:prstGeom></pic:spPr></pic:pic></a:graphicData></a:graphic>'
                + closing + '</w:drawing></w:r>')

    picture_parts = {'word/media/cobalt-tile.png': png(64, 64, lambda x, y: (35, 90, 145) if (x // 8 + y // 8) % 2 else (238, 192, 76))}
    picture_relations = [('rCobalt', 'image', 'media/cobalt-tile.png')]
    picture_pitch = '<w:spacing w:before="0" w:after="0" w:line="240" w:lineRule="auto"/>'
    for control in (False, True):
        units = [cobalt_picture(72, 100, i + 1) + run(f' CobaltTile{i + 1}') for i in range(3)]
        body = ''.join(para(props=picture_pitch, runs=unit) for unit in units) if control else para(props=picture_pitch, runs='<w:r><w:br/></w:r>'.join(units))
        case('inline-picture-lines' + ('-control' if control else ''), 'images',
             'Three complete inline pictures share one paragraph across pages; separate-paragraph control (Docxodus #1440)',
             ['CobaltTile1', 'CobaltTile2', 'CobaltTile3'], body, sect=paper(height=4800, margin=400),
             extra_parts=picture_parts, relations_extra=picture_relations)

    for mode in ('oversized', 'fitting-control', 'fitting-pair'):
        height = 470 if mode == 'oversized' else 160
        count = 2 if mode == 'fitting-pair' else 1
        units = [cobalt_picture(60, height, i + 1) + run(f' CobaltTall{i + 1}') for i in range(count)]
        case('inline-picture-' + mode, 'images',
             'Truly oversized picture fits proportionally; individually fitting pictures retain original dimensions (Docxodus #1446)',
             [f'CobaltTall{i + 1}' for i in range(count)], para(props=picture_pitch, runs='<w:r><w:br/></w:r>'.join(units)),
             sect=paper(height=4800, margin=400), extra_parts=picture_parts, relations_extra=picture_relations)

    def cobalt_shape(top):
        anchored = cobalt_picture(90, 60, y=top)
        graphic = ('<a:graphic><a:graphicData uri="http://schemas.microsoft.com/office/word/2010/wordprocessingShape">'
                   '<wps:wsp xmlns:wps="http://schemas.microsoft.com/office/word/2010/wordprocessingShape"><wps:cNvSpPr/>'
                   '<wps:spPr><a:xfrm><a:off x="0" y="0"/><a:ext cx="1143000" cy="762000"/></a:xfrm>'
                   '<a:prstGeom prst="rect"><a:avLst/></a:prstGeom><a:solidFill><a:srgbClr val="3573A6"/></a:solidFill>'
                   '<a:ln><a:noFill/></a:ln></wps:spPr><wps:bodyPr/></wps:wsp></a:graphicData></a:graphic>')
        return anchored[:anchored.index('<a:graphic>')] + graphic + anchored[anchored.index('</a:graphic>') + len('</a:graphic>'):]

    for control in (False, True):
        box_text = para('CobaltBoxInk') if control else para()
        body_pr = ('<wps:txbx><w:txbxContent>' + box_text + '</w:txbxContent></wps:txbx>'
                   '<wps:bodyPr lIns="0" tIns="0" rIns="0" bIns="0"><a:noAutofit/></wps:bodyPr>')
        box = cobalt_shape(110 if control else 540).replace('<a:solidFill><a:srgbClr val="3573A6"/></a:solidFill>', '<a:noFill/>').replace('<wps:bodyPr/>', body_pr)
        case('off-paper-blank-box' + ('-control' if control else ''), 'images',
             'Wholly off-paper fixed text box contains only a blank line; visible on-paper textbox control',
             ['CobaltBlankBoxBody'] + (['CobaltBoxInk'] if control else []), para(runs=box + run('CobaltBlankBoxBody')))

    for mode, top in [('off-paper', 530), ('visible-control', 90), ('edge-control', 410)]:
        case('drawing-' + mode, 'images',
             'Page-positioned shape is clipped at its paper boundary without appending blank pages; visible and crossing-edge controls (Docxodus #1443)',
             ['CobaltPaper'], para(runs=cobalt_shape(top) + run('CobaltPaper')),
             extra_parts=picture_parts, relations_extra=picture_relations)

    for control in (False, True):
        labels = [f'CobaltFlow{i:02d}' for i in range(1, 32)]
        body = para(props='<w:spacing w:before="0" w:after="0" w:line="300" w:lineRule="exact"/>', runs='<w:r><w:br/></w:r>'.join(run(t) for t in labels)) + para(runs=run('CobaltFloat') + cobalt_picture(220, 130 if control else 220, floating=True)) + para('CobaltFloatDone')
        case('floating-picture-height' + ('-control' if control else ''), 'images',
             'Wrapped picture extends beyond its ordinary line box after preceding flow; shorter fitting control (Docxodus #1448)',
             labels + ['CobaltFloat', 'CobaltFloatDone'], body, sect=paper(height=16000, margin=1400),
             styles_xml=styles.replace('<w:pPrDefault><w:pPr>' + pitch + '<w:widowControl w:val="0"/></w:pPr></w:pPrDefault>', ''),
             extra_parts=picture_parts, relations_extra=picture_relations)

    vml = ('<w:p xmlns:v="urn:schemas-microsoft-com:vml" xmlns:r="' + R + '"><w:r><w:pict>'
           '<v:shape style="position:absolute;margin-left:0pt;margin-top:0pt;width:380pt;height:440pt;'
           'mso-position-horizontal-relative:page;mso-position-vertical-relative:page;z-index:-2" stroked="f">'
           '<v:imagedata r:id="rCobalt"/></v:shape></w:pict></w:r></w:p>')
    extras = {'word/media/cobalt-tile.png': png(64, 64, lambda x, y: (220, 234, 248) if x % 8 == 0 or y % 8 == 0 else (246, 250, 253))}
    extras['word/_rels/header1.xml.rels'] = ('<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
        f'<Relationship Id="rCobalt" Type="{R}/image" Target="media/cobalt-tile.png"/></Relationships>')
    case('header-vml-background', 'images',
         'Original page-sized VML background stays behind body text; existing page-absolute DrawingML case supplies the control (Docxodus #1447)',
         ['CobaltVmlBody'], para('CobaltVmlBody'),
         sect=paper(refs='<w:headerReference w:type="default" r:id="rStory"/>'), story=('header', vml), extra_parts=extras,
         assertions=[{'type': 'marker-region', 'version': 2, 'marker': 'CobaltVmlBody', 'occurrence': 1, 'page': 1, 'rect': [35, 35, 345, 80]}])


def export_inline_context_cases(add, cases):
    """Original Flint probes for continuation through inline layout contexts."""
    styles = (f'<w:styles xmlns:w="{W}"><w:docDefaults><w:rPrDefault><w:rPr>'
              f'<w:rFonts w:ascii="{FONT}" w:hAnsi="{FONT}" w:cs="{FONT}"/><w:sz w:val="22"/>'
              '</w:rPr></w:rPrDefault><w:pPrDefault><w:pPr><w:spacing w:before="0" w:after="0"/>'
              '<w:widowControl w:val="0"/></w:pPr></w:pPrDefault></w:docDefaults></w:styles>')
    paper = ('<w:sectPr><w:pgSz w:w="6800" w:h="9200"/><w:pgMar w:top="800" w:right="1000" '
             'w:bottom="800" w:left="1000" w:header="200" w:footer="200"/></w:sectPr>')

    def case(name, category, description, texts, body, **kwargs):
        add('export-inline-context-' + name, category, description, texts, body,
            sect=paper, styles_xml=styles, **kwargs)

    # Single naturally wrapping paragraph; only the spacing mode changes in its control.
    sentences = [f'FlintPulse{i:02d} follows a copper ribbon around the quiet gallery.' for i in range(1, 58)]
    for mode in ('automatic', 'automatic-note', 'exact-control'):
        content = ''
        for index, text in enumerate(sentences):
            content += run(text + ' ', '<w:b/>' if index % 7 == 0 else '')
            if mode == 'automatic-note' and index == 22:
                content += '<w:r><w:footnoteReference w:id="1"/></w:r>'
        spacing = '<w:spacing w:line="280" w:lineRule="exact"/>' if mode == 'exact-control' else '<w:spacing w:line="300" w:lineRule="auto"/>'
        texts = sentences + ['FlintReceipt']
        note = {}
        if mode == 'automatic-note':
            texts += ['1', '1', 'FlintMarginNote']
            note = {'notes': ('footnote', 'FlintMarginNote'),
                    'assertions': [{'type': 'same-page', 'version': 1, 'markers': ['FlintPulse23', 'FlintMarginNote']}]}
        case('paragraph-' + mode, 'paragraphs',
             'Long styled paragraph crosses pages with automatic baseline spacing; exact-line and citation controls (Docxodus #1451)',
             texts, para(props=spacing, runs=content) + para('FlintReceipt'), **note)

    for control in (False, True):
        pieces = [run(text + ' ') for text in sentences]
        if not control:
            pieces.insert(25, '<w:r><w:tab/></w:r>' + run(' '))
        props = '<w:spacing w:line="280" w:lineRule="exact"/><w:tabs><w:tab w:val="left" w:leader="dot" w:pos="2400"/></w:tabs>'
        case('empty-tab' + ('-control' if control else ''), 'paragraphs',
             'Tab after naturally wrapping prose creates an empty dotted inline advance; no-tab control (Docxodus #1455)',
             sentences + ['FlintTabReceipt'], para(props=props, runs=''.join(pieces)) + para('FlintTabReceipt'))
        if not control:
            cases[-1]['pdfTextNormalization'] = 'isolated-dot-leaders-v1'

    for control in (False, True):
        texts, rows = [], []
        for index in range(1, 48):
            labels = [f'FlintWest{index:02d}', f'FlintEast{index:02d}']
            texts += labels
            rows.append('<w:tr>' + ''.join('<w:tc><w:tcPr><w:tcW w:w="2400" w:type="dxa"/></w:tcPr>'
                        + para(label, '<w:spacing w:line="300" w:lineRule="exact"/>') + '</w:tc>' for label in labels) + '</w:tr>')
        start = '' if control else '<w:bookmarkStart w:id="31" w:name="FlintTable"/>'
        end = '' if control else '<w:bookmarkEnd w:id="31"/>'
        body = ('<w:tbl><w:tblPr><w:tblW w:w="4800" w:type="dxa"/><w:tblLayout w:type="fixed"/></w:tblPr>'
                '<w:tblGrid><w:gridCol w:w="2400"/><w:gridCol w:w="2400"/></w:tblGrid>' + start + ''.join(rows) + end + '</w:tbl>'
                + para('FlintTableReceipt'))
        case('table-bookmark' + ('-control' if control else ''), 'tables',
             'Table-level empty bookmark precedes many ordinary rows; unbookmarked control (Docxodus #1456)',
             texts + ['FlintTableReceipt'], body)

    for mode in ('tall', 'fitting-control', 'unmerged-control'):
        count = 5 if mode == 'fitting-control' else 37
        bridge_start = 3 if mode == 'fitting-control' else 15
        merged = mode != 'unmerged-control'
        rows, texts = [], []
        for index in range(1, count + 1):
            left = 'FlintN' if index == 1 else ''
            middle = 'FlintMergeBridge' if index == bridge_start else (f'FlintBridge{index:02d}' if index < bridge_start else '')
            right = f'FlintGrid{index:02d}'
            cells = []
            for column, width, content in [(0, 800, left), (1, 2400, middle), (3, 1600, right)]:
                props = f'<w:tcW w:w="{width}" w:type="dxa"/>' + ('<w:gridSpan w:val="2"/>' if column == 1 else '')
                if merged and (column == 0 or column == 1 and index >= bridge_start):
                    props += '<w:vMerge w:val="restart"/>' if index == (1 if column == 0 else bridge_start) else '<w:vMerge/>'
                cells.append('<w:tc><w:tcPr>' + props + '</w:tcPr>' + para(content, '<w:spacing w:line="300" w:lineRule="exact"/>') + '</w:tc>')
                if content:
                    texts.append(content)
            rows.append('<w:tr>' + ''.join(cells) + '</w:tr>')
        body = ('<w:tbl><w:tblPr><w:tblW w:w="4800" w:type="dxa"/><w:tblLayout w:type="fixed"/></w:tblPr>'
                '<w:tblGrid><w:gridCol w:w="800"/><w:gridCol w:w="1200"/><w:gridCol w:w="1200"/><w:gridCol w:w="1600"/></w:tblGrid>'
                + ''.join(rows) + '</w:tbl>' + para('FlintGridReceipt'))
        case('merged-grid-' + mode, 'tables',
             'Overlapping vertical merges and a horizontal span exceed a fresh page; fitting and unmerged controls (Docxodus #1458)',
             texts + ['FlintGridReceipt'], body)

    for mode in ('empty', 'wrap-only', 'ordinary-control'):
        frame = '' if mode == 'ordinary-control' else ('<w:framePr/>' if mode == 'empty' else '<w:framePr w:wrap="auto"/>')
        inherited = styles.replace('</w:styles>', '<w:style w:type="paragraph" w:styleId="FlintFlow"><w:name w:val="Flint Flow"/>'
                                  '<w:pPr>' + frame + '<w:spacing w:line="280" w:lineRule="exact"/></w:pPr></w:style></w:styles>')
        labels = [f'FlintFrame{index:02d} orchard cart.' for index in range(1, 48)]
        add('export-inline-context-style-frame-' + mode, 'paragraphs',
            'Inherited empty or wrap-only frame properties retain ordinary multi-page flow; style without frame control',
            labels + ['FlintFrameReceipt'], ''.join(para(label, '<w:pStyle w:val="FlintFlow"/>') for label in labels) + para('FlintFrameReceipt'),
            sect=paper, styles_xml=inherited)

    case('positioned-frame-control', 'paragraphs',
         'A directly positioned fitting frame retains its authored page position',
         ['FlintPositioned', 'FlintFrameBody'],
         para('FlintPositioned', '<w:framePr w:w="2800" w:hAnchor="page" w:vAnchor="page" w:x="1200" w:y="1800" w:wrap="notBeside"/>') + para('FlintFrameBody'),
         assertions=[{'type': 'marker-region', 'version': 2, 'marker': 'FlintPositioned', 'occurrence': 1, 'page': 1, 'rect': [55, 85, 205, 115]}])

    for mode in ('encoded-anchor', 'encoded-wrap', 'signed-control', 'positive-control'):
        distance = '4294964756' if mode.startswith('encoded') else ('-2540' if mode == 'signed-control' else '25400')
        anchor_distance = '0' if mode == 'encoded-wrap' else distance
        wrap_distance = f' distT="{distance}" distB="{distance}"' if mode == 'encoded-wrap' else ''
        rule = ('<w:r><w:drawing><wp:anchor distT="' + anchor_distance + '" distB="' + anchor_distance + '" distL="0" distR="0" '
                'simplePos="0" relativeHeight="4" behindDoc="0" locked="0" layoutInCell="1" allowOverlap="1">'
                '<wp:simplePos x="0" y="0"/><wp:positionH relativeFrom="column"><wp:posOffset>50800</wp:posOffset></wp:positionH>'
                '<wp:positionV relativeFrom="paragraph"><wp:posOffset>177800</wp:posOffset></wp:positionV>'
                '<wp:extent cx="1219200" cy="0"/><wp:wrapTopAndBottom' + wrap_distance + '/>'
                '<wp:docPr id="21" name="Flint separator rule"/><a:graphic>'
                '<a:graphicData uri="http://schemas.microsoft.com/office/word/2010/wordprocessingShape">'
                '<wps:wsp><wps:cNvSpPr/><wps:spPr><a:xfrm><a:off x="0" y="0"/><a:ext cx="1219200" cy="0"/></a:xfrm>'
                '<a:prstGeom prst="line"><a:avLst/></a:prstGeom><a:noFill/><a:ln w="12700">'
                '<a:solidFill><a:srgbClr val="6D3790"/></a:solidFill></a:ln></wps:spPr><wps:bodyPr/></wps:wsp>'
                '</a:graphicData></a:graphic></wp:anchor></w:drawing></w:r>')
        case('wrap-clearance-' + mode, 'images',
             'Negative top/bottom wrap clearance encoded as uint32 retains its signed size; direct-signed and positive controls',
             ['FlintRuleBefore', 'FlintRuleAfter'], para('FlintRuleBefore') + para(runs=rule) + para('FlintRuleAfter'),
             namespaces_extra=' xmlns:wps="http://schemas.microsoft.com/office/word/2010/wordprocessingShape"')

    for control in (False, True):
        label = 'decodable-control' if control else 'undecodable'
        header = ('<w:p xmlns:r="' + R + '" xmlns:wp="http://schemas.openxmlformats.org/drawingml/2006/wordprocessingDrawing" '
                  'xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main" xmlns:pic="http://schemas.openxmlformats.org/drawingml/2006/picture">'
                  '<w:r><w:drawing><wp:anchor distT="0" distB="0" distL="0" distR="0" simplePos="0" relativeHeight="1" '
                  'behindDoc="1" locked="0" layoutInCell="1" allowOverlap="1"><wp:simplePos x="0" y="0"/>'
                  '<wp:positionH relativeFrom="page"><wp:posOffset>203200</wp:posOffset></wp:positionH>'
                  '<wp:positionV relativeFrom="page"><wp:posOffset>152400</wp:posOffset></wp:positionV>'
                  '<wp:extent cx="609600" cy="609600"/><wp:wrapNone/><wp:docPr id="27" name="FI"/>'
                  '<a:graphic><a:graphicData uri="http://schemas.openxmlformats.org/drawingml/2006/picture"><pic:pic>'
                  '<pic:nvPicPr><pic:cNvPr id="27" name="FI"/><pic:cNvPicPr/></pic:nvPicPr>'
                  '<pic:blipFill><a:blip r:embed="rFlintCorner"/><a:stretch><a:fillRect/></a:stretch></pic:blipFill>'
                  '<pic:spPr><a:xfrm><a:off x="0" y="0"/><a:ext cx="609600" cy="609600"/></a:xfrm>'
                  '<a:prstGeom prst="rect"><a:avLst/></a:prstGeom></pic:spPr></pic:pic></a:graphicData></a:graphic>'
                  '</wp:anchor></w:drawing></w:r></w:p>')
        payload = png(48, 48, lambda x, y: (105, 65, 155) if y % 12 < 3 else (248, 203, 97)) if control else b'Flint original undecodable raster placeholder.\n'
        extras = {'word/media/flint-corner.png': payload,
                  'word/_rels/header1.xml.rels': '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
                  f'<Relationship Id="rFlintCorner" Type="{R}/image" Target="media/flint-corner.png"/></Relationships>'}
        add('export-inline-context-header-image-' + label, 'images',
            'Repeated anchored header image retains warning identity when deliberately undecodable; generated PNG control',
            ['FlintLeafOne', 'FlintLeafTwo'] + ([] if control else ['FI', 'FI']), para('FlintLeafOne') + para('FlintLeafTwo', '<w:pageBreakBefore/>'),
            sect=paper.replace('<w:sectPr>', '<w:sectPr><w:headerReference w:type="default" r:id="rStory"/>'),
            styles_xml=styles, story=('header', header), extra_parts=extras,
            assertions=[{'type': 'marker-region', 'version': 2, 'marker': text, 'occurrence': 1, 'page': index,
                         'rect': [45, 35, 295, 115]} for index, text in enumerate(['FlintLeafOne', 'FlintLeafTwo'], 1)])

    for mode in ('oversized-kept', 'fitting-kept-control', 'oversized-unkept-control'):
        kept = mode != 'oversized-unkept-control'
        count = 8 if mode == 'fitting-kept-control' else 43
        labels = [f'FlintCell{index:02d} amber tray.' for index in range(1, count + 1)]
        properties = '<w:spacing w:line="280" w:lineRule="exact"/>' + ('<w:keepLines/><w:keepNext/><w:widowControl/>' if kept else '<w:widowControl w:val="0"/>')
        paragraph = para(props=properties, runs='<w:r><w:br/></w:r>'.join(run(label) for label in labels))
        body = ('<w:tbl><w:tblPr><w:tblW w:w="4800" w:type="dxa"/><w:tblLayout w:type="fixed"/></w:tblPr>'
                '<w:tblGrid><w:gridCol w:w="4800"/></w:tblGrid><w:tr><w:trPr>' + ('<w:cantSplit/>' if kept else '')
                + '</w:trPr><w:tc><w:tcPr><w:tcW w:w="4800" w:type="dxa"/></w:tcPr>' + paragraph
                + '</w:tc></w:tr></w:tbl>' + para('FlintCellReceipt'))
        case('cell-' + mode, 'tables',
             'Terminal cell paragraph carries row/line/next/widow keeps beyond a fresh body; fitting-kept and long-unkept composition controls',
             labels + ['FlintCellReceipt'], body)

    tile = png(48, 48, lambda x, y: (115, 55, 145) if x == y or x + y == 47 or x % 12 < 3 else (245, 192, 87))
    for wrap in ('square', 'tight'):
        for control in (False, True):
            height, width = (190 if control else 510), 130
            cx, cy = width * 12700, height * 12700
            contour = ('<wp:wrapPolygon edited="0"><wp:start x="0" y="0"/><wp:lineTo x="21600" y="0"/>'
                       '<wp:lineTo x="21600" y="21600"/><wp:lineTo x="0" y="21600"/><wp:lineTo x="0" y="0"/></wp:wrapPolygon>')
            wrap_xml = '<wp:wrapSquare wrapText="bothSides"/>' if wrap == 'square' else '<wp:wrapTight wrapText="bothSides">' + contour + '</wp:wrapTight>'
            anchor = ('<w:r><w:drawing><wp:anchor distT="38100" distB="38100" distL="38100" distR="38100" simplePos="0" '
                      'relativeHeight="3" behindDoc="0" locked="0" layoutInCell="1" allowOverlap="1"><wp:simplePos x="0" y="0"/>'
                      '<wp:positionH relativeFrom="column"><wp:align>right</wp:align></wp:positionH>'
                      '<wp:positionV relativeFrom="paragraph"><wp:posOffset>0</wp:posOffset></wp:positionV>'
                      f'<wp:extent cx="{cx}" cy="{cy}"/>' + wrap_xml + '<wp:docPr id="16" name="Flint woven tile"/>'
                      '<wp:cNvGraphicFramePr/><a:graphic><a:graphicData uri="http://schemas.openxmlformats.org/drawingml/2006/picture">'
                      '<pic:pic><pic:nvPicPr><pic:cNvPr id="16" name="Flint woven tile"/><pic:cNvPicPr/></pic:nvPicPr>'
                      '<pic:blipFill><a:blip r:embed="rFlintTile"/><a:stretch><a:fillRect/></a:stretch></pic:blipFill>'
                      f'<pic:spPr><a:xfrm><a:off x="0" y="0"/><a:ext cx="{cx}" cy="{cy}"/></a:xfrm>'
                      '<a:prstGeom prst="rect"><a:avLst/></a:prstGeom></pic:spPr></pic:pic></a:graphicData></a:graphic>'
                      '</wp:anchor></w:drawing></w:r>')
            case('float-' + wrap + ('-control' if control else ''), 'images',
                 'Floating picture taller than a fresh body fits proportionally; ordinary-size same-wrap control (Docxodus #1450)',
                 ['FlintFloatStart', 'FlintFloatEnd'], para(runs=run('FlintFloatStart') + anchor) + para('FlintFloatEnd'),
                 extra_parts={'word/media/flint-weave.png': tile}, relations_extra=[('rFlintTile', 'image', 'media/flint-weave.png')])

    for mode in ('long', 'fitting-control', 'ordinary-control'):
        lines = [f'FlintSegment{index:02d} linen shelf.' for index in range(1, 11 if mode == 'fitting-control' else 42)]
        marked = mode != 'ordinary-control'
        prefix = run('F7: ') + '<w:r><w:tab/></w:r>' if marked else ''
        content = prefix + '<w:r><w:br/></w:r>'.join(run(' ' + label) for label in lines)
        properties = ('<w:spacing w:line="300" w:lineRule="exact"/><w:keepLines w:val="0"/><w:widowControl w:val="0"/>'
                      '<w:tabs><w:tab w:val="left" w:leader="dot" w:pos="800"/></w:tabs>')
        case('tab-segment-' + mode, 'paragraphs',
             'Manual prefix and left tab form a nonempty inline-flex segment in a long paragraph; fitting and ordinary controls',
             (['F7:'] if marked else []) + lines + ['FlintSegmentReceipt'], para(props=properties, runs=content) + para('FlintSegmentReceipt'))
        if marked:
            cases[-1]['pdfTextNormalization'] = 'isolated-dot-leaders-v1'

    for control in (False, True):
        count, shape_height, image_width, image_height = (1, 50, 170, 240) if control else (4, 90, 210, 320)
        placeholders = ''.join('<w:r><w:pict><v:oval id="FlintOval' + str(index) + '" alt="[SHAPE]" '
                               'style="width:48pt;height:' + str(shape_height) + 'pt"/></w:pict></w:r>' for index in range(count))
        cx, cy = image_width * 12700, image_height * 12700
        bitmap = ('<w:r><w:drawing><wp:inline distT="0" distB="0" distL="0" distR="0">'
                  f'<wp:extent cx="{cx}" cy="{cy}"/><wp:docPr id="24" name="Flint atom picture"/>'
                  '<a:graphic><a:graphicData uri="http://schemas.openxmlformats.org/drawingml/2006/picture"><pic:pic>'
                  '<pic:nvPicPr><pic:cNvPr id="24" name="Flint atom picture"/><pic:cNvPicPr/></pic:nvPicPr>'
                  '<pic:blipFill><a:blip r:embed="rFlintTile"/><a:stretch><a:fillRect/></a:stretch></pic:blipFill>'
                  f'<pic:spPr><a:xfrm><a:off x="0" y="0"/><a:ext cx="{cx}" cy="{cy}"/></a:xfrm>'
                  '<a:prstGeom prst="rect"><a:avLst/></a:prstGeom></pic:spPr></pic:pic></a:graphicData></a:graphic>'
                  '</wp:inline></w:drawing></w:r>')
        case('shape-atoms' + ('-control' if control else ''), 'images',
             'Unsupported inline VML ovals retain their authored fallback labels beside a complete bitmap; fitting composition control, not oval-rendering parity',
             ['[SHAPE]'] * count + ['FlintShapeReceipt'],
             para(props='<w:keepLines w:val="0"/><w:widowControl w:val="0"/>', runs=placeholders + bitmap) + para('FlintShapeReceipt'),
             namespaces_extra=' xmlns:v="urn:schemas-microsoft-com:vml"',
             extra_parts={'word/media/flint-weave.png': tile}, relations_extra=[('rFlintTile', 'image', 'media/flint-weave.png')])

    for dialect in ('drawingml', 'vml'):
        for inner in ('natural', 'exact'):
            for multiple in (1, 3):
                labels = [f'FlintBoxLine{index}' for index in range(1, 5)]
                box_body = ''.join(para(label, '<w:spacing w:line="280" w:lineRule="exact"/>' if inner == 'exact' else '') for label in labels)
                if dialect == 'vml':
                    drawing_xml = ('<w:r><w:pict><v:shape style="width:176pt;height:68pt" stroked="f" filled="f">'
                                   '<v:textbox inset="0,0,0,0"><w:txbxContent>' + box_body + '</w:txbxContent></v:textbox></v:shape></w:pict></w:r>')
                else:
                    drawing_xml = ('<w:r><w:drawing><wp:inline distT="0" distB="0" distL="0" distR="0">'
                                   '<wp:extent cx="2235200" cy="863600"/><wp:docPr id="18" name="Flint inset panel"/>'
                                   '<a:graphic><a:graphicData uri="http://schemas.microsoft.com/office/word/2010/wordprocessingShape">'
                                   '<wps:wsp><wps:cNvSpPr txBox="1"/><wps:spPr><a:xfrm><a:off x="0" y="0"/>'
                                   '<a:ext cx="2235200" cy="863600"/></a:xfrm><a:prstGeom prst="rect"><a:avLst/></a:prstGeom>'
                                   '<a:noFill/><a:ln><a:noFill/></a:ln></wps:spPr><wps:txbx><w:txbxContent>' + box_body
                                   + '</w:txbxContent></wps:txbx><wps:bodyPr lIns="0" tIns="0" rIns="0" bIns="0">'
                                   '<a:noAutofit/></wps:bodyPr></wps:wsp></a:graphicData></a:graphic></wp:inline></w:drawing></w:r>')
                case(f'textbox-{dialect}-{inner}-host{multiple}', 'paragraphs',
                     'Inline textbox uses its own line heights and stays outside host glyph-baseline lifting; single/triple host-spacing pair (Docxodus #1457)',
                     labels + ['FlintBoxReceipt'], para(props=f'<w:spacing w:line="{multiple * 240}" w:lineRule="auto"/>', runs=drawing_xml) + para('FlintBoxReceipt'),
                     namespaces_extra=' xmlns:v="urn:schemas-microsoft-com:vml" xmlns:wps="http://schemas.microsoft.com/office/word/2010/wordprocessingShape"')


def export_story_context_cases(add, cases):
    """Original Jasper probes for positioned stories and explicit wrapping rules."""
    styles = (f'<w:styles xmlns:w="{W}"><w:docDefaults><w:rPrDefault><w:rPr>'
              f'<w:rFonts w:ascii="{FONT}" w:hAnsi="{FONT}" w:cs="{FONT}"/><w:sz w:val="24"/>'
              '</w:rPr></w:rPrDefault><w:pPrDefault><w:pPr><w:spacing w:before="0" w:after="0"/>'
              '<w:widowControl w:val="0"/></w:pPr></w:pPrDefault></w:docDefaults></w:styles>')
    paper = ('<w:sectPr><w:pgSz w:w="9200" w:h="9600"/><w:pgMar w:top="800" w:right="1000" '
             'w:bottom="800" w:left="1000" w:header="200" w:footer="200"/></w:sectPr>')

    def case(name, category, description, texts, body, **kwargs):
        add('export-story-context-' + name, category, description, texts, body,
            sect=paper, styles_xml=styles, **kwargs)

    namespaces = ' xmlns:v="urn:schemas-microsoft-com:vml" xmlns:wps="http://schemas.microsoft.com/office/word/2010/wordprocessingShape"'

    def fixed_box(dialect, content, width, height, placement=''):
        if dialect == 'vml':
            return ('<w:r><w:pict><v:shape style="' + placement + f'width:{width}pt;height:{height}pt" '
                    'filled="f" stroked="f"><v:textbox inset="0,0,0,0"><w:txbxContent>' + content
                    + '</w:txbxContent></v:textbox></v:shape></w:pict></w:r>')
        cx, cy = width * 12700, height * 12700
        return ('<w:r><w:drawing><wp:inline distT="0" distB="0" distL="0" distR="0">'
                f'<wp:extent cx="{cx}" cy="{cy}"/><wp:docPr id="63" name="Jasper column card"/>'
                '<a:graphic><a:graphicData uri="http://schemas.microsoft.com/office/word/2010/wordprocessingShape">'
                '<wps:wsp><wps:cNvSpPr txBox="1"/><wps:spPr><a:xfrm><a:off x="0" y="0"/>'
                f'<a:ext cx="{cx}" cy="{cy}"/></a:xfrm><a:prstGeom prst="rect"><a:avLst/></a:prstGeom>'
                '<a:noFill/><a:ln><a:noFill/></a:ln></wps:spPr><wps:txbx><w:txbxContent>' + content
                + '</w:txbxContent></wps:txbx><wps:bodyPr lIns="0" tIns="0" rIns="0" bIns="0">'
                '<a:noAutofit/></wps:bodyPr></wps:wsp></a:graphicData></a:graphic></wp:inline></w:drawing></w:r>')

    for dialect in ('drawingml', 'vml'):
        for mode in ('isolated-control', 'mixed', 'single'):
            paragraphs, labels = [], []
            for index in range(1, 6):
                row = [f'Jasper{column}{index:02d}' for column in ('A', 'B', 'C')]
                labels += row
                elements = [f'<w:t>{row[0]}</w:t>', '<w:tab/>', f'<w:t>{row[1]}</w:t>', '<w:tab/>', f'<w:t>{row[2]}</w:t>']
                groups = elements if mode == 'isolated-control' else ([elements[0], ''.join(elements[1:])] if mode == 'mixed' else [''.join(elements)])
                content = ''.join('<w:r><w:rPr><w:i/><w:color w:val="4A286F"/></w:rPr>' + group + '</w:r>' for group in groups)
                properties = ('<w:spacing w:line="300" w:lineRule="exact"/><w:tabs><w:tab w:val="left" w:pos="2000"/>'
                              '<w:tab w:val="left" w:pos="4200"/></w:tabs>')
                paragraphs.append(para(props=properties, runs=content))
            case(f'mixed-tabs-{dialect}-{mode}', 'paragraphs',
                 'Nested textbox tab/text run partitions retain the same three authored columns; isolated-run control (Docxodus #1465)',
                 labels + ['JasperColumnsReceipt'], para(runs=fixed_box(dialect, ''.join(paragraphs), 300, 90)) + para('JasperColumnsReceipt'),
                 namespaces_extra=namespaces,
                 assertions=[{'type': 'marker-region', 'version': 2, 'marker': marker, 'occurrence': 1, 'page': 1,
                              'rect': [x - 4, 35, x + 80, 65]} for marker, x in [('JasperB01', 150), ('JasperC01', 260)]])

    for basis in ('page', 'margin', 'inline-control'):
        labels, boxes, assertions = [], [], []
        count = 1 if basis == 'inline-control' else 4
        for index in range(count):
            lines = [f'JasperPanel{index + 1}{letter}' for letter in ('A', 'B', 'C')]
            labels += lines
            content = ''.join(para(line, '<w:spacing w:line="300" w:lineRule="exact"/>') for line in lines)
            placement = ''
            if basis != 'inline-control':
                x, y = 25 + (index % 2) * 225, 70 + (index // 2) * 185
                left, top = (x - 50, y - 40) if basis == 'margin' else (x, y)
                placement = (f'position:absolute;margin-left:{left}pt;margin-top:{top}pt;'
                             f'mso-position-horizontal-relative:{basis};mso-position-vertical-relative:{basis};'
                             f'z-index:{-7 if index % 2 else 7};')
                assertions.append({'type': 'marker-region', 'version': 2, 'marker': lines[0], 'occurrence': 1,
                                   'page': 1, 'rect': [x - 3, y - 3, x + 175, y + 25]})
            boxes.append(fixed_box('vml', content, 185, 115, placement))
        case('vml-panels-' + basis, 'paragraphs',
             'Four explicitly positioned VML panels exceed body height if stacked inline; page/margin and fitting inline controls (Docxodus #1462)',
             labels + ['JasperPanelsReceipt'], para(runs=''.join(boxes)) + para('JasperPanelsReceipt'),
             namespaces_extra=namespaces, assertions=assertions)

    for mode in ('continued', 'fitting-control', 'unlinked-control'):
        labels = [f'JasperFlow{index:02d}' for index in range(1, 9 if mode == 'fitting-control' else 43)]
        content = para(props='<w:spacing w:before="0" w:after="0" w:line="260" w:lineRule="exact"/>',
                       runs=run(' '.join(labels), '<w:sz w:val="20"/>'))
        boxes = []
        dimensions = [(160, 310)] if mode == 'unlinked-control' else [(160, 75), (190, 150)]
        for index, (width, height) in enumerate(dimensions):
            cx, cy = width * 12700, height * 12700
            story = ('<wps:txbx' + ('' if mode == 'unlinked-control' else ' id="69"') + '><w:txbxContent>'
                     + content + '</w:txbxContent></wps:txbx>') if index == 0 else '<wps:linkedTxbx id="69" seq="1"/>'
            boxes.append('<w:r><w:drawing><wp:inline distT="0" distB="0" distL="0" distR="0">'
                         f'<wp:extent cx="{cx}" cy="{cy}"/><wp:docPr id="{70 + index}" name="Jasper linked tray {index + 1}"/>'
                         '<a:graphic><a:graphicData uri="http://schemas.microsoft.com/office/word/2010/wordprocessingShape">'
                         '<wps:wsp><wps:cNvSpPr txBox="1"/><wps:spPr><a:xfrm><a:off x="0" y="0"/>'
                         f'<a:ext cx="{cx}" cy="{cy}"/></a:xfrm><a:prstGeom prst="rect"><a:avLst/></a:prstGeom>'
                         '<a:noFill/><a:ln w="6350"><a:solidFill><a:srgbClr val="705345"/></a:solidFill></a:ln></wps:spPr>'
                         + story + '<wps:bodyPr lIns="0" tIns="0" rIns="0" bIns="0"><a:noAutofit/></wps:bodyPr>'
                         '</wps:wsp></a:graphicData></a:graphic></wp:inline></w:drawing></w:r>')
        case('linked-textboxes-' + mode, 'paragraphs',
             'One ordinary story continues through unequal fixed WPS boxes; fitting linked and taller unlinked controls',
             labels + ['JasperLinkedReceipt'], para(runs=''.join(boxes)) + para('JasperLinkedReceipt'), namespaces_extra=namespaces)

    for dialect in ('drawingml', 'vml'):
        for clipped in (False, True):
            labels = ['JasperClipA', 'JasperClipB', 'JasperClipC', 'JasperClipTail']
            run_properties = f'<w:rFonts w:ascii="{FONT}" w:hAnsi="{FONT}"/><w:sz w:val="20"/>'
            content = ''.join(para(props='<w:spacing w:before="0" w:after="0" w:line="240" w:lineRule="exact"/>',
                                   runs=run(label, run_properties)) for label in labels[:3] + [' ', ' '] + labels[3:])
            case('source-clip-' + dialect + ('-clipped' if clipped else '-visible-control'), 'paragraphs',
                 'Two blank exact lines separate the final paragraph from a fixed zero-inset clip by more than two font ems; taller visible control',
                 labels[:3 if clipped else 4] + ['JasperClipReceipt'],
                 para(runs=fixed_box(dialect, content, 170, 36 if clipped else 84)) + para('JasperClipReceipt'),
                 namespaces_extra=namespaces)
            if clipped:
                cases[-1]['clippedTokens'] = {'JasperClipTail': 1}

    for raised in (False, True):
        content = para(props='<w:spacing w:before="0" w:after="0" w:line="280" w:lineRule="exact"/>',
                       runs=run('JasperLiftLabel', '<w:sz w:val="22"/>'))
        box = fixed_box('drawingml', content, 170, 32)
        box = box.replace('<w:r>', '<w:r><w:rPr><w:position w:val="' + ('36' if raised else '0') + '"/></w:rPr>', 1)
        case('raised-inline-box' + ('-raised' if raised else '-unraised-control'), 'paragraphs',
             'An explicit positive run position raises an inline textbox into the paper margin while preserving ordinary body flow; unraised control',
             ['JasperLiftLabel', 'JasperLiftReceipt'], para(runs=box) + para('JasperLiftReceipt'), namespaces_extra=namespaces,
             assertions=[{'type': 'marker-region', 'version': 2, 'marker': 'JasperLiftLabel', 'occurrence': 1,
                          'page': 1, 'rect': [45, 5 if raised else 35, 220, 38 if raised else 70]}])

    for outside in (False, True):
        labels = ['JasperOffA', 'JasperOffB']
        content = ''.join(para(props='<w:spacing w:before="0" w:after="0" w:line="240" w:lineRule="exact"/>',
                               runs=run(label, f'<w:rFonts w:ascii="{FONT}" w:hAnsi="{FONT}"/><w:sz w:val="20"/>'))
                          for label in labels)
        box = fixed_box('drawingml', content, 140, 30)
        opening = ('<wp:anchor distT="0" distB="0" distL="0" distR="0" simplePos="0" relativeHeight="0" '
                   'behindDoc="0" locked="0" layoutInCell="1" allowOverlap="1"><wp:simplePos x="0" y="0"/>'
                   '<wp:positionH relativeFrom="margin"><wp:posOffset>' + ('-10160000' if outside else '0')
                   + '</wp:posOffset></wp:positionH><wp:positionV relativeFrom="paragraph"><wp:posOffset>0</wp:posOffset></wp:positionV>')
        box = box.replace('<wp:inline distT="0" distB="0" distL="0" distR="0">', opening)
        box = box.replace('<wp:docPr', '<wp:wrapNone/><wp:docPr').replace('</wp:inline>', '</wp:anchor>')
        case('offpaper-margin-paragraph-' + ('outside' if outside else 'visible-control'), 'paragraphs',
             'A fixed zero-inset margin/paragraph textbox lies wholly beyond paper under a conservative horizontal bound; same on-paper control',
             ([] if outside else labels) + ['JasperOffReceipt'],
             para(runs=box) + para('JasperOffReceipt', '<w:spacing w:before="800" w:after="0"/>'), namespaces_extra=namespaces)
        if outside:
            cases[-1]['clippedTokens'] = dict(Counter(labels))

    for dialect in ('drawingml', 'vml'):
        for mode in ('wrapping-prefix', 'short-prefix-control', 'inset-control'):
            labels = [f'JasperTab{index:02d}' for index in range(1, 4 if mode == 'short-prefix-control' else 39)]
            content = para(props='<w:spacing w:before="0" w:after="0" w:line="260" w:lineRule="exact"/>'
                                 '<w:tabs><w:tab w:val="left" w:pos="1800"/></w:tabs>',
                           runs=run(' '.join(labels) + ' ', '<w:sz w:val="20"/>') + '<w:r><w:tab/></w:r>'
                           + run('JasperTabStop', '<w:sz w:val="20"/>'))
            box = fixed_box(dialect, content, 280 if mode == 'inset-control' else 260, 180)
            if mode == 'inset-control':
                box = (box.replace('inset="0,0,0,0"', 'inset="10pt,0,10pt,0"') if dialect == 'vml'
                       else box.replace('lIns="0" tIns="0" rIns="0" bIns="0"', 'lIns="127000" tIns="0" rIns="127000" bIns="0"'))
            case(f'textbox-tab-width-{dialect}-{mode}', 'paragraphs',
                 'Known fixed textbox content width permits a long prefix to wrap before an isolated tab; short-prefix and equivalent inset controls',
                 labels + ['JasperTabStop', 'JasperTabWidthReceipt'], para(runs=box) + para('JasperTabWidthReceipt'),
                 namespaces_extra=namespaces)

    for kind in ('oval', 'rect'):
        for positioned in (False, True):
            placement = ('position:absolute;margin-left:8pt;margin-top:12pt;mso-position-horizontal-relative:page;'
                         'mso-position-vertical-relative:page;' if positioned else '')
            shape = ('<w:r><w:pict><v:' + kind + ' alt="[SHAPE]" style="' + placement
                     + f'width:160pt;height:{450 if positioned else 60}pt;z-index:-9"><v:fill color="#DCE9D2"/>'
                     + '</v:' + kind + '></w:pict></w:r>')
            case('vml-leaf-' + kind + ('-positioned' if positioned else '-inline-control'), 'images',
                 'Page-positioned legacy leaf keeps its authored fallback outside body flow; fitting inline control, not oval/rectangle fidelity',
                 ['[SHAPE]', 'JasperLeafBefore', 'JasperLeafAfter'], para(runs=shape + run('JasperLeafBefore')) + para('JasperLeafAfter'),
                 namespaces_extra=namespaces)

    for behind in (False, True):
        for tall in (False, True):
            height, width = (430 if tall else 64), 135
            cx, cy = width * 12700, height * 12700
            drawing_xml = ('<w:r><w:drawing><wp:anchor distT="0" distB="0" distL="0" distR="0" simplePos="0" '
                           f'relativeHeight="6" behindDoc="{int(behind)}" locked="0" layoutInCell="1" allowOverlap="1">'
                           '<wp:simplePos x="0" y="0"/><wp:positionH relativeFrom="column"><wp:posOffset>25400</wp:posOffset></wp:positionH>'
                           '<wp:positionV relativeFrom="paragraph"><wp:posOffset>0</wp:posOffset></wp:positionV>'
                           f'<wp:extent cx="{cx}" cy="{cy}"/><wp:wrapTopAndBottom/><wp:docPr id="67" name="Jasper pale column"/>'
                           '<a:graphic><a:graphicData uri="http://schemas.microsoft.com/office/word/2010/wordprocessingShape">'
                           '<wps:wsp><wps:cNvSpPr/><wps:spPr><a:xfrm><a:off x="0" y="0"/>'
                           f'<a:ext cx="{cx}" cy="{cy}"/></a:xfrm><a:prstGeom prst="rect"><a:avLst/></a:prstGeom>'
                           '<a:solidFill><a:srgbClr val="DCE9D2"/></a:solidFill><a:ln w="12700">'
                           '<a:solidFill><a:srgbClr val="4A6A3A"/></a:solidFill></a:ln></wps:spPr><wps:bodyPr/>'
                           '</wps:wsp></a:graphicData></a:graphic></wp:anchor></w:drawing></w:r>')
            case('shape-clearance-' + ('behind' if behind else 'front') + ('-oversized' if tall else '-fitting-control'), 'images',
                 'Top/bottom text clearance larger than the body has an explicit warned fallback; fitting and stacking-order controls',
                 ['JasperClearanceStart', 'JasperClearanceEnd'], para(runs=drawing_xml + run('JasperClearanceStart')) + para('JasperClearanceEnd'),
                 namespaces_extra=namespaces)

    tile = png(40, 40, lambda x, y: (75, 125, 90) if (x // 5 + y // 5) % 2 else (220, 238, 205))
    for mode in ('square-front', 'square-behind', 'none-behind-control'):
        behind = mode != 'square-front'
        square = mode != 'none-behind-control'
        wrap = '<wp:wrapSquare wrapText="right"/>' if square else '<wp:wrapNone/>'
        drawing_xml = ('<w:r><w:drawing><wp:anchor distT="0" distB="0" distL="0" distR="50800" simplePos="0" '
                       f'relativeHeight="5" behindDoc="{int(behind)}" locked="0" layoutInCell="1" allowOverlap="1">'
                       '<wp:simplePos x="0" y="0"/><wp:positionH relativeFrom="column"><wp:posOffset>0</wp:posOffset></wp:positionH>'
                       '<wp:positionV relativeFrom="paragraph"><wp:posOffset>0</wp:posOffset></wp:positionV>'
                       '<wp:extent cx="1117600" cy="863600"/>' + wrap + '<wp:docPr id="61" name="Jasper checker panel"/>'
                       '<a:graphic><a:graphicData uri="http://schemas.openxmlformats.org/drawingml/2006/picture"><pic:pic>'
                       '<pic:nvPicPr><pic:cNvPr id="61" name="Jasper checker panel"/><pic:cNvPicPr/></pic:nvPicPr>'
                       '<pic:blipFill><a:blip r:embed="rJasperCheck"/><a:stretch><a:fillRect/></a:stretch></pic:blipFill>'
                       '<pic:spPr><a:xfrm><a:off x="0" y="0"/><a:ext cx="1117600" cy="863600"/></a:xfrm>'
                       '<a:prstGeom prst="rect"><a:avLst/></a:prstGeom></pic:spPr></pic:pic></a:graphicData></a:graphic>'
                       '</wp:anchor></w:drawing></w:r>')
        case('picture-' + mode, 'images',
             'Explicit square wrapping remains active independently of behind-text stacking; nonwrapping behind-text control',
             ['JasperWrapMarker', 'JasperWrapReceipt'], para(runs=drawing_xml + run('JasperWrapMarker')) + para('JasperWrapReceipt'),
             extra_parts={'word/media/jasper-check.png': tile}, relations_extra=[('rJasperCheck', 'image', 'media/jasper-check.png')],
             assertions=[{'type': 'marker-region', 'version': 2, 'marker': 'JasperWrapMarker', 'occurrence': 1,
                          'page': 1, 'rect': [138 if square else 45, 35, 400 if square else 170, 85]}])


def table_remainder_cases(add):
    """Original Alder ledger: available space precedes splittable rows or cell paragraphs."""
    pitch = '<w:keepLines w:val="0"/><w:widowControl w:val="0"/><w:spacing w:before="0" w:after="0" w:line="320" w:lineRule="exact"/>'
    paper = '<w:sectPr><w:pgSz w:w="7200" w:h="7440"/><w:pgMar w:top="720" w:right="720" w:bottom="720" w:left="720" w:header="360" w:footer="360"/></w:sectPr>'
    styles = (f'<w:styles xmlns:w="{W}"><w:docDefaults><w:rPrDefault><w:rPr>'
              f'<w:rFonts w:ascii="{FONT}" w:hAnsi="{FONT}"/><w:sz w:val="22"/>'
              '</w:rPr></w:rPrDefault></w:docDefaults><w:style w:type="paragraph" w:default="1" '
              'w:styleId="Normal"><w:name w:val="Normal"/></w:style></w:styles>')
    for shape in ('rows', 'oversized', 'cell', 'kept-control', 'cell-cant-split-control'):
        count = 30 if shape == 'oversized' else 12
        lead = [f'AlderLead{i:02d}' for i in range(1, 11)]
        labels = [f'AlderEntry{i:02d}' for i in range(1, count + 1)]
        paragraphs = [para(label, ('<w:keepNext/>' if shape == 'kept-control' and i < count - 1 else '') + pitch)
                      for i, label in enumerate(labels)]
        def row(content):
            keep = '<w:trPr><w:cantSplit/></w:trPr>' if shape == 'cell-cant-split-control' else ''
            return '<w:tr>' + keep + '<w:tc><w:tcPr><w:tcW w:w="5760" w:type="dxa"/></w:tcPr>' + content + '</w:tc></w:tr>'
        rows = row(''.join(paragraphs)) if shape.startswith('cell') else ''.join(map(row, paragraphs))
        body = ''.join(para(label, pitch) for label in lead)
        body += ('<w:tbl><w:tblPr><w:tblW w:w="5760" w:type="dxa"/><w:tblLayout w:type="fixed"/>'
                 '<w:tblCellMar><w:top w:w="0" w:type="dxa"/><w:left w:w="0" w:type="dxa"/>'
                 '<w:bottom w:w="0" w:type="dxa"/><w:right w:w="0" w:type="dxa"/></w:tblCellMar>'
                 '</w:tblPr><w:tblGrid><w:gridCol w:w="5760"/></w:tblGrid>' + rows + '</w:tbl>')
        body += para('AlderComplete', pitch)
        # Leave 12pt after eight rows, avoiding exact-fit rounding while requiring the
        # full useful prefix. A fresh page holds eighteen rows with the same margin.
        positions = [(labels[0], 2 if shape.endswith('control') else 1),
                     (labels[-1], 3 if shape == 'oversized' else 2)]
        if not shape.endswith('control'):
            positions += [(labels[7], 1), (labels[8], 2)]
        if shape == 'oversized':
            positions += [(labels[25], 2), (labels[26], 3)]
        add('table-page-remainder-' + shape, 'tables',
            'Alder ledger ' + shape + ': split into the available page band; explicit keep controls move intact (Docxodus #1569)',
            lead + labels + ['AlderComplete'], body, sect=paper, styles_xml=styles,
            assertions=[dict(type='marker-region', marker=marker, occurrence=1, page=page, rect=[36, 36, 324, 336])
                        for marker, page in positions])


def column_fragmentation_cases(add):
    """Independent Larch register: one child spans several page-column bands."""
    styles = (f'<w:styles xmlns:w="{W}"><w:docDefaults><w:rPrDefault><w:rPr>'
              '<w:rFonts w:ascii="Liberation Serif" w:hAnsi="Liberation Serif"/><w:sz w:val="22"/>'
              '</w:rPr></w:rPrDefault><w:pPrDefault><w:pPr><w:keepNext w:val="0"/>'
              '<w:keepLines w:val="0"/><w:widowControl w:val="0"/>'
              '<w:spacing w:before="0" w:after="0" w:line="300" w:lineRule="exact"/>'
              '</w:pPr></w:pPrDefault></w:docDefaults></w:styles>')
    settings = (f'<w:settings xmlns:w="{W}"><w:compat><w:compatSetting w:name="compatibilityMode" '
                'w:uri="http://schemas.microsoft.com/office/word" w:val="15"/></w:compat></w:settings>')
    for shape in ('paragraph', 'table'):
        for flow in ('one-column-control', 'balanced', 'sequential'):
            columns = 1 if flow == 'one-column-control' else 2
            labels = [f'Larch{i:03d}' for i in range(1, 54)]
            if shape == 'paragraph':
                body = para(runs='<w:r><w:br/></w:r>'.join(run(label) for label in labels))
            else:
                rows, labels = [], []
                for index in range(1, 54):
                    pair = [f'Larch{side}{index:03d}' for side in ('A', 'B')]
                    labels.extend(pair)
                    rows.append('<w:tr>' + ''.join('<w:tc><w:tcPr><w:tcW w:w="1440" w:type="dxa"/>'
                        '</w:tcPr>' + para(label) + '</w:tc>' for label in pair) + '</w:tr>')
                body = ('<w:tbl><w:tblPr><w:tblW w:w="2880" w:type="dxa"/><w:tblLayout w:type="fixed"/>'
                        '<w:tblCellMar><w:top w:w="0" w:type="dxa"/><w:left w:w="0" w:type="dxa"/>'
                        '<w:bottom w:w="0" w:type="dxa"/><w:right w:w="0" w:type="dxa"/></w:tblCellMar>'
                        '</w:tblPr><w:tblGrid><w:gridCol w:w="1440"/><w:gridCol w:w="1440"/></w:tblGrid>'
                        + ''.join(rows) + '</w:tbl>')
            paper = ('<w:sectPr>' + ('<w:type w:val="continuous"/>' if flow == 'sequential' else '')
                     + '<w:pgSz w:w="7680" w:h="5280"/><w:pgMar w:top="720" w:right="720" '
                     'w:bottom="720" w:left="720" w:header="0" w:footer="0"/>'
                     f'<w:cols w:num="{columns}" w:space="480"/></w:sectPr>')
            # 53 source lines/rows plus the receipt: 12 lines per 192pt column, with 12pt spare.
            pages = 5 if columns == 1 else 3
            add(f'column-fragments-{shape}-{flow}', 'tables' if shape == 'table' else 'paragraphs',
                f'One tall Larch {shape} and its receipt in {flow} flow (part of Docxodus #1558)',
                labels + ['LarchReceipt'], body + para('LarchReceipt'), sect=paper, styles_xml=styles,
                extra_parts={'word/settings.xml': settings},
                assertions=[dict(type='marker-region', marker=labels[0], occurrence=1, page=1, rect=[0, 0, 384, 264]),
                            dict(type='marker-region', marker=labels[-1], occurrence=1, page=pages, rect=[0, 0, 384, 264]),
                            dict(type='same-page', version=1, markers=[labels[-1], 'LarchReceipt'])])



def page_break_paragraph_cases(add):
    """Original Yew dispatch notes: page boundaries and intentional blank-line controls."""
    styles = (f'<w:styles xmlns:w="{W}"><w:docDefaults><w:rPrDefault><w:rPr>'
              '<w:rFonts w:ascii="Liberation Serif" w:hAnsi="Liberation Serif"/><w:sz w:val="22"/>'
              '</w:rPr></w:rPrDefault><w:pPrDefault><w:pPr>'
              '<w:spacing w:before="0" w:after="0" w:line="300" w:lineRule="exact"/>'
              '</w:pPr></w:pPrDefault></w:docDefaults></w:styles>')
    paper = ('<w:sectPr><w:pgSz w:w="5760" w:h="4320"/><w:pgMar w:top="480" '
             'w:right="480" w:bottom="480" w:left="480" w:header="0" w:footer="0"/></w:sectPr>')
    boundary = '<w:r><w:br w:type="page"/></w:r>'
    for kind in ('own', 'end', 'middle', 'no-break-control', 'blank-control', 'line-control', 'split-mark', 'split-mark-off'):
        labels = ['YewDispatch', 'YewReceipt']
        first, last = para(labels[0]), para(labels[1])
        if kind in ('own', 'split-mark', 'split-mark-off'):
            body = first + para(runs=boundary) + last
        elif kind == 'end':
            body = para(runs=run(labels[0]) + boundary) + last
        elif kind == 'middle':
            labels.insert(1, 'YewArrival')
            body = para(runs=run(labels[0]) + boundary + run(labels[1])) + last
        elif kind == 'no-break-control':
            body = first + last
        elif kind == 'blank-control':
            body = first + para() + last
        else:
            body = para(runs=run(labels[0]) + '<w:r><w:br/></w:r>' + run(labels[1]))
        flag = '<w:splitPgBreakAndParaMark/>' if kind == 'split-mark' else (
            '<w:splitPgBreakAndParaMark w:val="0"/>' if kind == 'split-mark-off' else '')
        settings = (f'<w:settings xmlns:w="{W}"><w:compat>{flag}<w:compatSetting w:name="compatibilityMode" '
                    'w:uri="http://schemas.microsoft.com/office/word" w:val="15"/></w:compat></w:settings>')
        page = 1 if kind.endswith('control') else 2
        offset = 30 if kind == 'blank-control' else 15 if kind in ('middle', 'split-mark', 'no-break-control', 'line-control') else 0
        assertions = [dict(type='marker-region', marker=labels[0], occurrence=1, page=1, rect=[24, 24, 264, 40]),
                      dict(type='marker-region', marker=labels[-1], occurrence=1, page=page, rect=[24, 24 + offset, 264, 40 + offset])]
        if kind == 'middle':
            assertions.append(dict(type='marker-region', marker=labels[1], occurrence=1, page=2, rect=[24, 24, 264, 40]))
        add(f'page-break-paragraph-{kind}', 'paragraphs',
            f'Yew dispatch page break with {kind} paragraph content (Docxodus #1570)', labels, body,
            sect=paper, styles_xml=styles, extra_parts={'word/settings.xml': settings}, assertions=assertions)

def authored_table_width_cases(add):
    """Original Ash inventory: fixed widths and explicit layout/placement controls."""
    styles = (f'<w:styles xmlns:w="{W}"><w:docDefaults><w:rPrDefault><w:rPr>'
              '<w:rFonts w:ascii="Liberation Serif" w:hAnsi="Liberation Serif"/><w:sz w:val="22"/>'
              '</w:rPr></w:rPrDefault><w:pPrDefault><w:pPr>'
              '<w:spacing w:before="0" w:after="0" w:line="300" w:lineRule="exact"/>'
              '</w:pPr></w:pPrDefault></w:docDefaults></w:styles>')
    paper = ('<w:sectPr><w:pgSz w:w="12240" w:h="15840"/><w:pgMar w:top="1440" '
             'w:right="1440" w:bottom="1440" w:left="1440" w:header="0" w:footer="0"/></w:sectPr>')
    settings = (f'<w:settings xmlns:w="{W}"><w:compat><w:compatSetting w:name="compatibilityMode" '
                'w:uri="http://schemas.microsoft.com/office/word" w:val="15"/></w:compat></w:settings>')
    for kind in ('center', 'center-continuation', 'center-inferred', 'left-control',
                 'negative-control', 'percentage-control', 'border-overhang', 'text-clipping'):
        centered = kind.startswith('center')
        width = 580 if kind in ('border-overhang', 'text-clipping') else 510
        count = 24 if kind == 'center-continuation' else 1
        percentage = kind == 'percentage-control'
        indent = -40 if kind == 'negative-control' else 0
        widths = [round(width * 20 / 3), width * 20 - round(width * 20 / 3)]
        labels, rows = [], []
        for row in range(count):
            cells = []
            for column, cell_width in enumerate(widths):
                text = f'Ash{row + 1:02d}{"AB"[column]}'
                if kind == 'text-clipping':
                    text += ' The orchard workers inspect every wooden ladder before returning the baskets to the southern shed.'
                labels.append(text)
                cells.append(f'<w:tc><w:tcPr><w:tcW w:type="dxa" w:w="{cell_width}"/></w:tcPr>' + para(text) + '</w:tc>')
            rows.append('<w:tr><w:trPr><w:trHeight w:val="640" w:hRule="atLeast"/></w:trPr>' + ''.join(cells) + '</w:tr>')
        table = ('<w:tbl><w:tblPr>' + f'<w:tblW w:type="{"pct" if percentage else "dxa"}" w:w="{5000 if percentage else width * 20}"/>'
                 + f'<w:jc w:val="{"center" if centered else "left"}"/><w:tblInd w:type="dxa" w:w="{indent * 20}"/>'
                 + '<w:tblBorders>' + ''.join(f'<w:{side} w:val="single" w:sz="8" w:color="234567"/>'
                   for side in ('top', 'left', 'bottom', 'right', 'insideH', 'insideV')) + '</w:tblBorders>'
                 + ('' if percentage or kind == 'center-inferred' else '<w:tblLayout w:type="fixed"/>')
                 + '<w:tblCellMar><w:left w:type="dxa" w:w="0"/><w:right w:type="dxa" w:w="0"/></w:tblCellMar></w:tblPr>'
                 + '<w:tblGrid>' + ''.join(f'<w:gridCol w:w="{w}"/>' for w in widths) + '</w:tblGrid>' + ''.join(rows) + '</w:tbl>')
        left = (612 - width) / 2 if centered else 72 + indent
        resolved = 468 if percentage else width
        assertions = [] if kind == 'text-clipping' else [
            dict(type='marker-region', marker='Ash01A', occurrence=1, page=1, rect=[left, 72, left + 40, 90]),
            dict(type='marker-region', marker='Ash01B', occurrence=1, page=1, rect=[left + resolved / 3, 72, left + resolved / 3 + 40, 90])]
        if kind == 'center-continuation':
            assertions.extend([
                dict(type='marker-region', marker='Ash24A', occurrence=1, page=2, rect=[left, 72, left + 40, 720]),
                dict(type='marker-region', marker='Ash24B', occurrence=1, page=2, rect=[left + resolved / 3, 72, left + resolved / 3 + 40, 720])])
        add(f'authored-table-width-{kind}', 'tables',
            f'Ash inventory {kind} with authored {width}pt grid (Docxodus #1563)', labels + ['AshComplete'],
            table + para('AshComplete'), sect=paper, styles_xml=styles,
            extra_parts={'word/settings.xml': settings}, assertions=assertions)



def paragraph_text_independence_cases(add, cases):
    """Original Hazel prose: unrelated content must not change another paragraph's lines."""
    prefixes = {
        'justify': 'Hazel01 Our quiet harbor crew checks every lantern before an evening ferry reaches its northern landing',
        'kern': 'Hazel01 We Visit A Quiet Valley Where Tall Willows Wave Beside Warm Water',
    }
    # Independently measured 12pt Liberation Serif advances: the justified prefix
    # is 502.107421875pt; the kerning prefix is 395.173828125pt off / 384.685546875pt on.
    variants = [(kind, neighbor, None, 0) for kind in prefixes for neighbor in ('plain', 'bold', 'table', 'list', 'link')]
    variants += [('kern', 'bold', owner, size) for owner in ('run', 'defaults', 'style') for size in (16, 28)]
    for kind, neighbor, owner, size in variants:
        width = 501 if kind == 'justify' else 390
        prefix = prefixes[kind]
        text = prefix + (' while HazelTail waits beside a gate.' if kind == 'justify' else ' while HazelTail names every boat before nightfall.')
        kern = f'<w:kern w:val="{size}"/>' if owner else ''
        first_count = len(prefix.split()) - (kind == 'kern' and size != 16)
        styles = (f'<w:styles xmlns:w="{W}"><w:docDefaults><w:rPrDefault><w:rPr>'
            '<w:rFonts w:ascii="Liberation Serif" w:hAnsi="Liberation Serif"/>'
            + (kern if owner == 'defaults' else '') + '<w:sz w:val="24"/></w:rPr></w:rPrDefault>'
            '<w:pPrDefault><w:pPr><w:spacing w:before="0" w:after="0" w:line="240" w:lineRule="auto"/>'
            '</w:pPr></w:pPrDefault></w:docDefaults><w:style w:type="paragraph" w:default="1" w:styleId="Hazel">'
            '<w:name w:val="Hazel"/><w:rPr>' + (kern if owner == 'style' else '') + '</w:rPr></w:style></w:styles>')
        closing = para('HazelNote keeps neat records.')
        labels = [text, 'HazelNote keeps neat records.']
        if neighbor == 'bold':
            closing = para(runs=run('HazelNote keeps ') + run('neat', '<w:b/>') + run(' records.'))
        elif neighbor == 'table':
            closing = ('<w:tbl><w:tblPr><w:tblW w:w="2000" w:type="dxa"/></w:tblPr><w:tblGrid><w:gridCol w:w="2000"/>'
                '</w:tblGrid><w:tr><w:tc><w:tcPr><w:tcW w:w="2000" w:type="dxa"/></w:tcPr>'
                + para('HazelCell') + '</w:tc></w:tr></w:tbl>')
            labels[1] = 'HazelCell'
        elif neighbor == 'list':
            closing = para('HazelList', '<w:numPr><w:ilvl w:val="0"/><w:numId w:val="1"/></w:numPr>')
            labels[1] = '1. HazelList'
        elif neighbor == 'link':
            closing = para(runs='<w:hyperlink r:id="rHazelLink">' + run('HazelLink') + '</w:hyperlink>')
            labels[1] = 'HazelLink'
        numbering = (f'<w:numbering xmlns:w="{W}"><w:abstractNum w:abstractNumId="0"><w:lvl w:ilvl="0"><w:start w:val="1"/>'
            '<w:numFmt w:val="decimal"/><w:lvlText w:val="%1."/><w:lvlJc w:val="left"/>'
            '<w:pPr><w:ind w:left="720" w:hanging="360"/></w:pPr></w:lvl></w:abstractNum>'
            '<w:num w:numId="1"><w:abstractNumId w:val="0"/></w:num></w:numbering>')
        words = text.split()
        assert len(set(words)) == len(words), 'Line markers must be unique'
        assertions = []
        for index, word in enumerate(words):
            top = 72 if index < first_count else 86
            assertions.append(dict(type='marker-region', marker=word, occurrence=1, page=1,
                rect=[0, top, 612, top + 14]))
        suffix = f'-{owner}-{size}' if owner else ''
        add(f'paragraph-text-{kind}-{neighbor}{suffix}', 'paragraphs',
            f'Hazel {kind} beside {neighbor}, kerning {owner or "absent"} {size} (Docxodus #1550/#1562)', labels,
            para(props='<w:jc w:val="' + ('both' if kind == 'justify' else 'left') + '"/>',
                 runs=run(text, kern if owner == 'run' else '')) + closing,
            sect=f'<w:sectPr><w:pgSz w:w="12240" w:h="15840"/><w:pgMar w:top="1440" w:right="{int((540 - width) * 20)}" w:bottom="1440" w:left="1440"/></w:sectPr>',
            styles_xml=styles, numbering_xml=numbering if neighbor == 'list' else None,
            relations_extra=[('rHazelLink', 'hyperlink', 'https://example.com/', 'External')] if neighbor == 'link' else [],
            extra_parts={'word/settings.xml': f'<w:settings xmlns:w="{W}"><w:compat><w:compatSetting w:name="compatibilityMode" '
                'w:uri="http://schemas.microsoft.com/office/word" w:val="15"/></w:compat></w:settings>'}, assertions=assertions)
        cases[-1]['pdfCompanion'] = dict(profile=dict(review='final', comments='hidden'),
            pageSizePt=[612, 792], requiredTokens=cases[-1]['tokens'], exactInventory=True)


def text_placement_cases(add, cases):
    """Original Hazel prose inside a paragraph's own structure: Word chooses justified lines and
    kerning per paragraph and run, whatever runs, links, list numbers or cells carry the text."""
    prefixes = {
        'justify': 'Hazel01 Our quiet harbor crew checks every lantern before an evening ferry reaches its northern landing',
        'kern': 'Hazel01 We Visit A Quiet Valley Where Tall Willows Wave Beside Warm Water',
    }
    tails = {'justify': ' while HazelTail waits beside a gate.', 'kern': ' while HazelTail names every boat before nightfall.'}
    # Independently measured 12pt Liberation Serif advances, as in paragraph_text_independence_cases.
    # The justified prefix is 502.107421875pt in a 501pt band; bold `northern` adds 5.34375pt and
    # condensing still strains less than stretching the 463.11328125pt line without `landing`.
    # The kerning prefix is 395.173828125pt off and 384.685546875pt on in a 390pt column.
    variants = [('justify', 'both', placement) for placement in ('unspaced', 'bold', 'link', 'list', 'cell')]
    variants += [('justify', 'left', placement) for placement in ('bold', 'list', 'cell')]
    variants += [('kern', 'left', placement) for placement in ('bold', 'zero', 'at-size')]
    numbering = (f'<w:numbering xmlns:w="{W}"><w:abstractNum w:abstractNumId="0"><w:lvl w:ilvl="0"><w:start w:val="1"/>'
        '<w:numFmt w:val="decimal"/><w:lvlText w:val="%1."/><w:lvlJc w:val="left"/>'
        '<w:pPr><w:ind w:left="720" w:hanging="360"/></w:pPr></w:lvl></w:abstractNum>'
        '<w:num w:numId="1"><w:abstractNumId w:val="0"/></w:num></w:numbering>')
    for kind, jc, placement in variants:
        prefix, band = prefixes[kind], 501 if kind == 'justify' else 390
        text = prefix + tails[kind]
        kern = {'zero': '<w:kern w:val="0"/>', 'at-size': '<w:kern w:val="24"/>'}.get(placement, '')
        marked = 'northern' if kind == 'justify' else 'HazelTail'
        runs = run(text, kern)
        if placement == 'bold':
            at = text.index(marked)
            runs = run(text[:at]) + run(marked, '<w:b/>') + run(text[at + len(marked):])
        elif placement == 'link':
            at = text.index('harbor')
            runs = run(text[:at]) + '<w:hyperlink r:id="rHazelLink">' + run('harbor') + '</w:hyperlink>' + run(text[at + 6:])
        props = '<w:jc w:val="' + jc + '"/>'
        if placement == 'list':
            props = '<w:numPr><w:ilvl w:val="0"/><w:numId w:val="1"/></w:numPr>' + props
        body = para(props=props, runs=runs)
        # The text band is `band` wide in every placement: a list item's 0.5in indent and a cell's
        # default 0.075in margins widen the page column or the cell to keep it.
        column = band + (36 if placement == 'list' else 0)
        if placement == 'cell':
            cell = int((band + 10.8) * 20)
            body = ('<w:tbl><w:tblPr><w:tblW w:w="' + str(cell) + '" w:type="dxa"/><w:tblLayout w:type="fixed"/>'
                '<w:tblCellMar><w:left w:w="108" w:type="dxa"/><w:right w:w="108" w:type="dxa"/></w:tblCellMar>'
                '</w:tblPr><w:tblGrid><w:gridCol w:w="' + str(cell) + '"/></w:tblGrid><w:tr><w:tc><w:tcPr><w:tcW w:w="'
                + str(cell) + '" w:type="dxa"/></w:tcPr>' + body + '</w:tc></w:tr></w:tbl>')
            column = band + 10.8
        closing = 'HazelNote keeps neat records.'
        spacing = '' if placement == 'unspaced' else '<w:spacing w:before="0" w:after="0" w:line="240" w:lineRule="auto"/>'
        styles = (f'<w:styles xmlns:w="{W}"><w:docDefaults><w:rPrDefault><w:rPr>'
            '<w:rFonts w:ascii="Liberation Serif" w:hAnsi="Liberation Serif"/><w:sz w:val="24"/></w:rPr></w:rPrDefault>'
            f'<w:pPrDefault><w:pPr>{spacing}</w:pPr></w:pPrDefault></w:docDefaults>'
            '<w:style w:type="paragraph" w:default="1" w:styleId="Hazel"><w:name w:val="Hazel"/></w:style></w:styles>')
        words = text.split()
        assert len(set(words)) == len(words), 'Line markers must be unique'
        # Word condenses the justified line and kerns only the requested run at or above its size.
        whole = (kind == 'justify' and jc == 'both') or placement == 'at-size'
        first_count = len(prefix.split()) - (not whole)
        assertions = []
        for index, word in enumerate(words):
            line_top = 72 if index < first_count else 86
            assertions.append(dict(type='marker-region', marker=word, occurrence=1, page=1,
                rect=[0, line_top, 612, line_top + 14]))
        labels = [('1. ' if placement == 'list' else '') + text, closing]
        add(f'text-placement-{kind}-{jc}-{placement}', 'paragraphs',
            f'Hazel {kind} {jc} with {placement} placement (Docxodus #1550/#1562)', labels,
            body + para(closing),
            sect=f'<w:sectPr><w:pgSz w:w="12240" w:h="15840"/><w:pgMar w:top="1440" w:right="{round((540 - column) * 20)}" w:bottom="1440" w:left="1440"/></w:sectPr>',
            styles_xml=styles, numbering_xml=numbering if placement == 'list' else None,
            relations_extra=[('rHazelLink', 'hyperlink', 'https://example.com/', 'External')] if placement == 'link' else [],
            extra_parts={'word/settings.xml': f'<w:settings xmlns:w="{W}"><w:compat><w:compatSetting w:name="compatibilityMode" '
                'w:uri="http://schemas.microsoft.com/office/word" w:val="15"/></w:compat></w:settings>'}, assertions=assertions)
        cases[-1]['pdfCompanion'] = dict(profile=dict(review='final', comments='hidden'),
            pageSizePt=[612, 792], requiredTokens=cases[-1]['tokens'], exactInventory=True)


def last_line_leading_cases(add):
    """Original Thistle lines: a page's last double-spaced line needs only its text height (Docxodus #1571).
    The text area is 23 full 12pt double-spaced pitches plus 15pt or 13pt; Liberation Serif's single
    line is 2355/2048 x 12 = 13.7988pt, so only the 15pt remainder holds the 24th line's text."""
    labels = [f'Thistle{index:02d} marks the dune path.' for index in range(1, 52)]
    body = ''.join(para(label, '<w:spacing w:before="0" w:after="0" w:line="480" w:lineRule="auto"/>') for label in labels)
    styles = (f'<w:styles xmlns:w="{W}"><w:docDefaults><w:rPrDefault><w:rPr>'
              '<w:rFonts w:ascii="Liberation Serif" w:hAnsi="Liberation Serif" w:cs="Liberation Serif"/><w:sz w:val="24"/>'
              '</w:rPr></w:rPrDefault></w:docDefaults><w:style w:type="paragraph" w:default="1" w:styleId="Normal">'
              '<w:name w:val="Normal"/></w:style></w:styles>')
    for spare, bottom, count in ((15, 1404, 24), (13, 1444, 23)):
        assertions = [dict(type='marker-region', marker=f'Thistle{index:02d}', occurrence=1,
                           page=1 if index <= count else 2, rect=[0, 0, 612, 792]) for index in (1, count, count + 1)]
        add(f'last-line-leading-double-spare{spare}', 'paragraphs',
            f'Thistle double-spaced lines with a {spare}pt remainder: {count} fit page 1 (Docxodus #1571)', labels, body,
            sect=f'<w:sectPr><w:pgSz w:w="12240" w:h="15840"/><w:pgMar w:top="1440" w:right="1440" w:bottom="{bottom}" '
                 'w:left="1440" w:header="720" w:footer="720"/></w:sectPr>', styles_xml=styles, assertions=assertions)


def note_page_foot_cases(add):
    """Original Rowan paragraphs at a page foot (Docxodus #1738): 10pt Liberation Serif, justified and
    double-spaced, each citing one-line notes about 70% of the way through. Under widow control Word
    keeps a paragraph's leading beside the notes it brings, so the fifth paragraph breaks before its
    citing line, which moves to page 2 with its note. Before compatibility mode 15 a fifth paragraph
    that brings no note ends page 1 with its leading under the note band. In mode 15 Word keeps every
    last line's leading above a band that holds notes (Docxodus #1751), so that paragraph, and a last
    line without widow control, continue on page 2. Controls: the four paragraphs alone, eight at 1.5
    lines, and the mode 14 counterparts. RowanEnd closes the last paragraph; each marker's region is
    the page Word 2024 prints it on."""
    mode_14 = {'word/settings.xml': f'<w:settings xmlns:w="{W}">' + SETTINGS_BODY.replace('w:val="15"', 'w:val="14"') + '</w:settings>'}
    styles = (f'<w:styles xmlns:w="{W}"><w:docDefaults><w:rPrDefault><w:rPr>'
              f'<w:rFonts w:ascii="{FONT}" w:hAnsi="{FONT}" w:eastAsia="{FONT}" w:cs="{FONT}"/>'
              '<w:color w:val="000000"/><w:sz w:val="20"/></w:rPr></w:rPrDefault><w:pPrDefault><w:pPr>'
              '<w:spacing w:before="0" w:after="0" w:line="278" w:lineRule="auto"/></w:pPr></w:pPrDefault></w:docDefaults>'
              '<w:style w:type="paragraph" w:default="1" w:styleId="Normal"><w:name w:val="Normal"/></w:style></w:styles>')
    superscript = '<w:rPr><w:vertAlign w:val="superscript"/></w:rPr>'
    # w:line, notes each paragraph cites, each note's page, RowanEnd's page
    def case(kind, description, line, cites, pages, end, mode=15, widow=True, issue='#1738'):
        body, notes, texts = '', [], []
        for number, count in enumerate(cites, 1):
            text = ' '.join(f'In season {number} the orchard crew pruned row {row}, logged the yield by hand, '
                            'and compared it with the estimate kept in the shed.' for row in range(1, 5))
            if number == len(cites):
                text += ' RowanEnd'
            cut = text.index(' ', int(len(text) * 0.7))
            runs = run(text[:cut])
            for _ in range(count):
                note = len(notes) + 1
                runs += run(f' RowanCite{note}') + f'<w:r>{superscript}<w:footnoteReference w:id="{note}"/></w:r>'
                notes.append((note, para(props='<w:spacing w:after="0"/>', runs=f'<w:r>{superscript}<w:footnoteRef/></w:r>'
                                         + run(f' RowanNote{note} is filed with the cooperative.'))))
                texts += [f'RowanCite{note}', str(note), str(note), f'RowanNote{note} is filed with the cooperative.']
            body += para(props=('' if widow else '<w:widowControl w:val="0"/>')
                         + f'<w:spacing w:after="0" w:line="{line}" w:lineRule="auto"/><w:ind w:firstLine="720"/><w:jc w:val="both"/>',
                         runs=runs + run(text[cut:]))
            texts.append(text)
        assertions = [{'type': 'marker-region', 'marker': 'RowanEnd', 'occurrence': 1, 'page': end, 'rect': [0, 0, 612, 792]}]
        for note, page in enumerate(pages, 1):
            assertions += [{'type': 'marker-region', 'marker': f'RowanNote{note}', 'occurrence': 1, 'page': page, 'rect': [0, 0, 612, 792]},
                           {'type': 'same-page', 'version': 1, 'markers': [f'RowanCite{note}', f'RowanNote{note}']}]
        add('notes-page-foot-' + kind, 'notes', f'Double-spaced citing paragraphs at a page foot: {description} (Docxodus {issue})',
            texts, body, styles_xml=styles, footnote_list=notes, assertions=assertions, extra_parts=mode_14 if mode == 14 else None)

    case('citing-line', 'the fifth paragraph cites a note on the line that would end page 1', 480, [1] * 5, [1, 1, 1, 1, 2], 2)
    case('citing-line-control', 'control: the first four paragraphs alone', 480, [1] * 4, [1] * 4, 1)
    case('uncited-line', 'the first paragraph cites two notes and the fifth none, compatibility mode 14', 480,
         [2, 1, 1, 1, 0], [1] * 5, 1, mode=14)
    case('one-and-a-half-control', 'control: eight paragraphs at 1.5 lines', 360, [1] * 8, [1] * 6 + [2, 2], 2)
    case('uncited-line-mode-15', 'the first paragraph cites two notes and the fifth none, compatibility mode 15', 480,
         [2, 1, 1, 1, 0], [1] * 5, 2, issue='#1751')
    case('widow-off', 'widow control off, compatibility mode 15', 480, [1] * 5, [1] * 5, 2, widow=False, issue='#1751')
    case('widow-off-mode-14-control', 'control: widow control off, compatibility mode 14', 480, [1] * 5, [1] * 5, 1,
         mode=14, widow=False, issue='#1751')


def character_width_cases(add, cases, cell=False):
    """Original Sorrel labels isolate percentage scaling at independent font-unit boundaries."""
    advance = 1229 / 2048 * 12
    pitch = 2320 / 2048 * 12
    per_page = math.floor(648 / pitch)
    for count in (12, 120):
        labels = [f'Sorrel{i:03d}' for i in range(1, count + 1)]
        for percent in (80, 100, 150):
            scale = percent / 100
            per_line = math.floor((180 + advance * scale) / (10 * advance * scale))
            assertions = []
            for index, label in enumerate(labels):
                line = index // per_line
                x = 72 + index % per_line * 10 * advance * scale
                y = 72 + line % per_page * pitch
                assertions.append(dict(type='marker-region', marker=label, occurrence=1,
                    page=line // per_page + 1, rect=[x, y, x + 9 * advance * scale, y + pitch]))
            styles = (f'<w:styles xmlns:w="{W}"><w:docDefaults><w:rPrDefault><w:rPr>'
                '<w:rFonts w:ascii="Liberation Mono" w:hAnsi="Liberation Mono"/><w:sz w:val="24"/>'
                '</w:rPr></w:rPrDefault><w:pPrDefault><w:pPr><w:widowControl w:val="0"/>'
                '</w:pPr></w:pPrDefault></w:docDefaults></w:styles>')
            paragraph = para(props='<w:spacing w:before="0" w:after="0" w:line="240" w:lineRule="auto"/>'
                '<w:ind w:right="5760"/>', runs=run(' '.join(labels), f'<w:w w:val="{percent}"/>'))
            if cell:
                paragraph = ('<w:tbl><w:tblPr><w:tblW w:w="9360" w:type="dxa"/><w:tblLayout w:type="fixed"/>'
                    '<w:tblCellMar>' + ''.join(f'<w:{side} w:w="0" w:type="dxa"/>' for side in ('top', 'left', 'bottom', 'right'))
                    + '</w:tblCellMar></w:tblPr><w:tblGrid><w:gridCol w:w="9360"/></w:tblGrid><w:tr><w:tc>'
                    '<w:tcPr><w:tcW w:w="9360" w:type="dxa"/></w:tcPr>' + paragraph + '</w:tc></w:tr></w:tbl>')
            prefix = 'cell-character-width' if cell else 'character-width'
            add(f'{prefix}-{count}-{percent}', 'paragraphs',
                f'Sorrel {count} words at {percent}% character width' + (' in a fixed cell' if cell else '') + ' (Docxodus #1564)', labels,
                paragraph,
                styles_xml=styles, font='Liberation Mono',
                sect='<w:sectPr><w:pgSz w:w="12240" w:h="15840"/><w:pgMar w:top="1440" '
                    'w:right="1440" w:bottom="1440" w:left="1440"/></w:sectPr>', assertions=assertions)
            # Shared physical tolerance for raster-origin quantization, frozen
            # before either renderer is captured; horizontal errors are 13pt+.
            for assertion in cases[-1]['assertions']:
                assertion['tolerancePt'] = 0.5
            cases[-1]['pdfCompanion'] = dict(profile=dict(review='final', comments='hidden'),
                pageSizePt=[612, 792], requiredTokens=dict(Counter(labels)), exactInventory=True)




def wordperfect_justification_cases(add, cases):
    """Original Tansy labels, with line choices from the published expanded-width rule."""
    advance, pitch = 1229 / 2048 * 12, 2320 / 2048 * 12
    styles = (f'<w:styles xmlns:w="{W}"><w:docDefaults><w:rPrDefault><w:rPr>'
        '<w:rFonts w:ascii="Liberation Mono" w:hAnsi="Liberation Mono"/><w:sz w:val="24"/>'
        '</w:rPr></w:rPrDefault><w:pPrDefault><w:pPr><w:widowControl w:val="0"/>'
        '<w:spacing w:before="0" w:after="0" w:line="240" w:lineRule="auto"/>'
        '</w:pPr></w:pPrDefault></w:docDefaults></w:styles>')
    for variant, mode, enabled in [('control', 14, False), ('mode14', 14, True),
                                    ('mode15', 15, True), ('continued', 14, True)]:
        groups = []
        if variant == 'continued':
            groups.append(([f'Tansy{i:05d}' + ('X' if i % 6 == 0 else '') for i in range(1, 301)], 0))
        else:
            for tag, digits, extra, indent in [('A', 4, 'X', 0), ('B', 4, 'XXX', 0), ('C', 3, 'XX', 36)]:
                labels = [f'Tansy{tag}{i:0{digits}d}' for i in range(1, 7)]
                labels[-1] += extra
                labels += [f'Tail{tag}0001', f'Tail{tag}0002']
                groups.append((labels, indent))
        body, tokens, assertions, line_index = '', [], [], 0
        for labels, indent in groups:
            tokens.extend(labels)
            body += para(' '.join(labels), '<w:spacing w:before="0" w:after="0" w:line="240" w:lineRule="auto"/>'
                + (f'<w:ind w:firstLine="{indent * 20}"/>' if indent else '') + '<w:jc w:val="both"/>')
            offset = 0
            while offset < len(labels):
                left = indent if offset == 0 else 0
                actual = 468 - left
                effective = actual * (1 + 281 / 7200) if enabled else actual
                end = offset + 1
                while end < len(labels) and len(' '.join(labels[offset:end + 1])) * advance <= effective:
                    end += 1
                row = labels[offset:end]
                natural = len(' '.join(row)) * advance
                gap = advance
                if len(row) > 1 and (end < len(labels) or natural > actual):
                    gap += (actual - natural) / (len(row) - 1)
                assert gap >= 0
                x, top = 72 + left, 72 + line_index % 47 * pitch
                for label in row:
                    width = len(label) * advance
                    assertions.append(dict(type='marker-region', marker=label, occurrence=1,
                        page=line_index // 47 + 1, rect=[x, top, x + width, top + pitch], tolerancePt=.5))
                    x += width + gap
                offset, line_index = end, line_index + 1
        settings = (f'<w:settings xmlns:w="{W}"><w:compat>'
            + ('<w:wpJustification/>' if enabled else '<w:wpJustification w:val="0"/>')
            + f'<w:compatSetting w:name="compatibilityMode" w:uri="http://schemas.microsoft.com/office/word" '
            f'w:val="{mode}"/></w:compat></w:settings>')
        add(f'wordperfect-justification-{variant}', 'paragraphs',
            f'Tansy expanded-width justification, {variant}, including bounds and indentation (Docxodus #1550)',
            tokens, body, font='Liberation Mono', styles_xml=styles, assertions=assertions,
            extra_parts={'word/settings.xml': settings},
            sect='<w:sectPr><w:pgSz w:w="12240" w:h="15840"/><w:pgMar w:top="1440" '
                'w:right="1440" w:bottom="1440" w:left="1440"/></w:sectPr>')
        for assertion in cases[-1]['assertions']:
            assertion['tolerancePt'] = .5
        cases[-1]['pdfCompanion'] = dict(profile=dict(review='final', comments='hidden'),
            pageSizePt=[612, 792], requiredTokens=dict(Counter(tokens)), exactInventory=True)


def manual_text_width_cases(add, cases):
    """Original Juniper text fits an authored width; following Ledger keeps its own advance."""
    advance = 1229 / 2048 * 12
    pitch = 2320 / 2048 * 12
    styles = (f'<w:styles xmlns:w="{W}"><w:docDefaults><w:rPrDefault><w:rPr>'
        '<w:rFonts w:ascii="Liberation Mono" w:hAnsi="Liberation Mono"/><w:sz w:val="24"/>'
        '</w:rPr></w:rPrDefault><w:pPrDefault><w:pPr><w:widowControl w:val="0"/>'
        '<w:spacing w:before="0" w:after="0" w:line="240" w:lineRule="auto"/>'
        '</w:pPr></w:pPrDefault></w:docDefaults></w:styles>')
    for variant in ('control', 'single-20', 'single-100', 'mixed-100', 'separate-100', 'continued-100'):
        target = 20 if variant == 'single-20' else 100
        fit = f'<w:fitText w:val="{target * 20}" w:id="11"/>'
        if variant == 'control':
            content = run('Juniper')
        elif variant in ('mixed-100', 'separate-100'):
            content = run('Jun', fit) + run('iper',
                '<w:b/>' + fit if variant == 'mixed-100' else fit.replace('"11"', '"12"'))
        else:
            content = run('Juniper', fit)
        labels = [f'Fern{i:03d}' for i in range(120)] if variant == 'continued-100' else []
        tokens = labels[:100] + ['Juniper', 'Ledger'] + labels[100:]
        content = (run(' '.join(labels[:100]) + ' ') if labels else '') + content + run(' Ledger'
            + (' ' + ' '.join(labels[100:]) if labels else ''))
        width = 7 * advance if variant == 'control' else 200 if variant == 'separate-100' else target
        column = 144 if labels else 468
        assertions, x, line = [], 0, 0
        for token in tokens:
            token_width = width if token == 'Juniper' else len(token) * advance
            if x and x + token_width > column:
                x = 0
                line += 1
            top = 72 + line % 47 * pitch
            assertions.append(dict(type='marker-region', marker=token, occurrence=1, page=line // 47 + 1,
                rect=[72 + x, top, 72 + x + token_width, top + pitch], tolerancePt=.5))
            x += token_width + advance
        add(f'manual-text-width-{variant}', 'paragraphs',
            f'Juniper manual text width, {variant}, with ordinary Ledger following (Docxodus #1564)', tokens,
            para(props='<w:spacing w:before="0" w:after="0" w:line="240" w:lineRule="auto"/>'
                + ('<w:ind w:right="6480"/>' if labels else ''), runs=content),
            styles_xml=styles, font='Liberation Mono', assertions=assertions,
            sect='<w:sectPr><w:pgSz w:w="12240" w:h="15840"/><w:pgMar w:top="1440" '
                'w:right="1440" w:bottom="1440" w:left="1440"/></w:sectPr>')
        for assertion in cases[-1]['assertions']:
            assertion['tolerancePt'] = .5
        cases[-1]['pdfCompanion'] = dict(profile=dict(review='final', comments='hidden'),
            pageSizePt=[612, 792], requiredTokens=dict(Counter(tokens)), exactInventory=True)


def footnote_character_width_cases(add, cases):
    """Original Sorrel note continuations and independent footer rounding controls."""
    styles = (f'<w:styles xmlns:w="{W}"><w:docDefaults><w:rPrDefault><w:rPr>'
        '<w:rFonts w:ascii="Liberation Mono" w:hAnsi="Liberation Mono"/><w:sz w:val="24"/>'
        '</w:rPr></w:rPrDefault><w:pPrDefault><w:pPr><w:widowControl w:val="0"/>'
        '<w:spacing w:before="0" w:after="0" w:line="240" w:lineRule="auto"/>'
        '</w:pPr></w:pPrDefault></w:docDefaults></w:styles>')
    variants = [('footnote', count, percent, 0) for count in (12, 400) for percent in (80, 100, 150)]
    variants += [('footer', 12, 80, count) for count in (0, 40)]
    for owner, count, percent, body_count in variants:
        labels = [f'Sorrel{i:03d}' for i in range(1, count + 1)]
        paragraph = para(runs=run(' '.join(labels), f'<w:w w:val="{percent}"/>'))
        if owner == 'footnote':
            body = para(runs=run('HarborCitation') + '<w:r><w:footnoteReference w:id="1"/></w:r>')
            tokens = ['HarborCitation', '1', '1'] + labels
            options = dict(notes=('footnote', ''),
                notes_xml=para(runs='<w:r><w:footnoteRef/></w:r>') + paragraph)
            case_id = f'footnote-character-width-{count}-{percent}'
            reference = ''
        else:
            body_labels = [f'Harbor{i:03d}' for i in range(body_count + 1)]
            body = ''.join(para(runs=run(label,
                '<w:rFonts w:ascii="Liberation Serif" w:hAnsi="Liberation Serif"/>')) for label in body_labels)
            tokens = body_labels + labels
            options = dict(story=('footer', paragraph))
            case_id = f'story-drift-footer-{body_count}'
            reference = '<w:footerReference w:type="default" r:id="rStory"/>'
        add(case_id, 'notes' if owner == 'footnote' else 'paragraphs',
            f'Sorrel {owner} {count} words at {percent}% with {body_count} preceding body lines (Docxodus #1564)',
            tokens, body, styles_xml=styles, font='Liberation Mono',
            sect='<w:sectPr>' + reference + '<w:pgSz w:w="12240" w:h="15840"/>'
                '<w:pgMar w:top="1440" w:right="1440" w:bottom="1440" w:left="1440" '
                'w:header="720" w:footer="720"/></w:sectPr>', **options)
        if owner == 'footer':
            cases[-1]['fonts'].append('Liberation Serif')
        cases[-1]['pdfCompanion'] = dict(profile=dict(review='final', comments='hidden'),
            pageSizePt=[612, 792], requiredTokens=cases[-1]['tokens'], exactInventory=True)


def running_character_width_cases(add, cases):
    """Unchanged Sorrel paragraphs repeat across inherited running stories and margin widths."""
    labels = [f'Sorrel{i:03d}' for i in range(1, 13)]
    body_labels = [f'Ledger{i:03d}' for i in range(1, 5)]
    styles = (f'<w:styles xmlns:w="{W}"><w:docDefaults><w:rPrDefault><w:rPr>'
        '<w:rFonts w:ascii="Liberation Mono" w:hAnsi="Liberation Mono"/><w:sz w:val="24"/>'
        '</w:rPr></w:rPrDefault><w:pPrDefault><w:pPr><w:widowControl w:val="0"/>'
        '</w:pPr></w:pPrDefault></w:docDefaults></w:styles>')
    for owner in ('header', 'footer'):
        def paper(reference):
            return '<w:sectPr>' + (f'<w:{owner}Reference w:type="default" r:id="rStory"/>' if reference else '') + (
                '<w:pgSz w:w="12240" w:h="15840"/><w:pgMar w:top="1440" '
                f'w:right="{1440 if reference else 0}" w:bottom="1440" w:left="1440" '
                'w:header="720" w:footer="720"/></w:sectPr>')
        body = ''.join(para(label, ('<w:pageBreakBefore/>' if i % 2 else '') + (paper(True) if i == 1 else ''))
            for i, label in enumerate(body_labels))
        for percent, picture in [(80, None), (100, None), (150, None), (80, False), (80, True)]:
            paragraph = para(props='<w:spacing w:before="0" w:after="0" w:line="240" w:lineRule="auto"/>'
                '<w:ind w:right="5760"/>' + ('<w:jc w:val="both"/>' if picture is not None else ''),
                runs=run(' '.join(labels), f'<w:w w:val="{percent}"/>'))
            tokens = labels * 4 + body_labels
            case_id = f'running-character-width-{owner}-{percent}' if picture is None else f'running-story-picture-{owner}-' + ('image' if picture else 'control')
            # An independent body picture must not change the justified running story.
            picture_run = re.sub(r'<wp:anchor.*?<wp:extent', '<wp:inline distT="0" distB="0" distL="0" distR="0"><wp:extent', drawing('square'), flags=re.S)
            picture_run = picture_run.replace('<wp:wrapSquare wrapText="bothSides"/>', '').replace('</wp:anchor>', '</wp:inline>').replace('1371600', '152400')
            add(case_id, 'paragraphs',
                f'Sorrel {owner} at {percent}% across inherited sections (Docxodus #1564)', tokens,
                body + (para(runs=picture_run) if picture else ''), image=bool(picture),
                sect=paper(False), story=(owner, paragraph), styles_xml=styles, font='Liberation Mono',
                assertions=[dict(type='marker-region', marker=label, occurrence=1,
                    page=i + 1, rect=[72, 0, 612, 792]) for i, label in enumerate(body_labels)])
            cases[-1]['pdfCompanion'] = dict(profile=dict(review='final', comments='hidden'),
                pageSizePt=[612, 792], requiredTokens=dict(Counter(tokens)), exactInventory=True)


def small_minimum_line_cases(add, cases):
    """Original Primrose words isolate the confirmed 13pt minimum on 10pt text."""
    styles = (f'<w:styles xmlns:w="{W}"><w:docDefaults><w:rPrDefault><w:rPr>'
        '<w:rFonts w:ascii="Liberation Serif" w:hAnsi="Liberation Serif"/><w:sz w:val="20"/>'
        '</w:rPr></w:rPrDefault><w:pPrDefault><w:pPr><w:widowControl w:val="0"/>'
        '</w:pPr></w:pPrDefault></w:docDefaults></w:styles>')
    for name, count, rule, line, pitch in [('short', 18, 'atLeast', 260, 13),
            ('continued', 64, 'atLeast', 260, 13),
            ('natural-control', 18, 'auto', 240, 2355 / 2048 * 10),
            ('sixteen-control', 18, 'atLeast', 320, 16)]:
        labels = [f'Primrose{i // 10}x{i % 10}' for i in range(1, count + 1)]
        per_page = math.floor(648 / pitch)
        # Independent hmtx advances: each label is 10467/2048*10pt wide.
        # One fits this 60pt column; two plus a 2.5pt space cannot fit.
        assertions = [dict(type='marker-region', marker=label, occurrence=1,
            page=i // per_page + 1, rect=[72, 72 + i % per_page * pitch,
                132, 72 + (i % per_page + 1) * pitch], tolerancePt=.5)
            for i, label in enumerate(labels)]
        add(f'small-minimum-{name}', 'paragraphs',
            f'Primrose uniform 10pt text with {name} minimum spacing (Docxodus #1566)', labels,
            para(' '.join(labels), '<w:spacing w:before="0" w:after="0" '
                f'w:line="{line}" w:lineRule="{rule}"/><w:ind w:right="8160"/>'),
            styles_xml=styles, assertions=assertions,
            sect='<w:sectPr><w:pgSz w:w="12240" w:h="15840"/><w:pgMar w:top="1440" '
                'w:right="1440" w:bottom="1440" w:left="1440"/></w:sectPr>')
        for assertion in cases[-1]['assertions']:
            assertion['tolerancePt'] = .5
        cases[-1]['pdfCompanion'] = dict(profile=dict(review='final', comments='hidden'),
            pageSizePt=[612, 792], requiredTokens=dict(Counter(labels)), exactInventory=True)


def fixed_pitch_boundary_cases(add, cases):
    """Original Alder labels distinguish an exact fixed-cell fit from real overflow."""
    styles = (f'<w:styles xmlns:w="{W}"><w:docDefaults><w:rPrDefault><w:rPr>'
        '<w:rFonts w:ascii="Liberation Mono" w:hAnsi="Liberation Mono"/><w:sz w:val="24"/>'
        '</w:rPr></w:rPrDefault><w:pPrDefault><w:pPr><w:widowControl w:val="0"/>'
        '</w:pPr></w:pPrDefault></w:docDefaults></w:styles>')
    for name, mode, alignment, indent, narrow in [
            ('legacy-exact', 14, 'left', 0, 0), ('modern-exact', 15, 'both', 0, 0),
            ('indented-exact', 14, 'left', 36, 0), ('narrow-control', 14, 'left', 0, 1)]:
        first = [f'Alder{i:02d}' for i in range(1, 8)] + ['Elm8' if indent else 'Alder0809']
        assert len(' '.join(first)) == (60 if indent else 65)
        labels = first + ['Birch09', 'Birch10']
        rows = [first[:-1], labels[-3:]] if narrow else [first, labels[-2:]]
        assertions = []
        for index, row in enumerate(rows):
            x, y = 72 + (indent if index == 0 else 0), 72 + index * 2320 / 2048 * 12
            for label in row:
                assertions.append(dict(type='marker-region', marker=label, occurrence=1, page=1,
                    rect=[x, y, x + len(label) * 1229 / 2048 * 12, y + 2320 / 2048 * 12], tolerancePt=.76))
                x += (len(label) + 1) * 7.2
        add(f'fixed-pitch-{name}', 'paragraphs',
            f'Alder {name} fixed-pitch line boundary (Docxodus #1564)', labels,
            para(' '.join(labels), '<w:spacing w:before="0" w:after="0" w:line="240" w:lineRule="auto"/>'
                f'<w:ind w:firstLine="{indent * 20}" w:right="{narrow}"/><w:jc w:val="{alignment}"/>'),
            styles_xml=styles, assertions=assertions, font='Liberation Mono',
            sect='<w:sectPr><w:pgSz w:w="12240" w:h="15840"/><w:pgMar w:top="1440" '
                'w:right="1440" w:bottom="1440" w:left="1440"/></w:sectPr>',
            extra_parts={'word/settings.xml': f'<w:settings xmlns:w="{W}"><w:compat><w:compatSetting '
                f'w:name="compatibilityMode" w:uri="http://schemas.microsoft.com/office/word" w:val="{mode}"/></w:compat></w:settings>'})
        for assertion in cases[-1]['assertions']:
            assertion['tolerancePt'] = .76
        cases[-1]['pdfCompanion'] = dict(profile=dict(review='final', comments='hidden'),
            pageSizePt=[612, 792], requiredTokens=dict(Counter(labels)), exactInventory=True)


def line_content_cases(add, cases):
    """Original labels, one per visual line, whose slots follow each line's own fonts.

    Native Word sizes a line by its text's largest ascent (line gap included) plus its largest
    descent. A list marker adds only its ascent, a break sizes a line only when nothing else is on
    it, and alignment changes nothing. The slots use independent Liberation metrics in 2048ths
    of an em; a mapped Symbol bullet keeps Symbol's 2059 ascent (Docxodus #1565 and #1567).
    """
    serif = (1825 + 87, 443)
    def ascent(size, metrics=serif):
        return metrics[0] / 2048 * size
    def descent(size, metrics=serif):
        return metrics[1] / 2048 * size
    styles = (f'<w:styles xmlns:w="{W}"><w:docDefaults><w:rPrDefault><w:rPr>'
        '<w:rFonts w:ascii="Liberation Serif" w:hAnsi="Liberation Serif"/><w:sz w:val="24"/>'
        '</w:rPr></w:rPrDefault><w:pPrDefault><w:pPr><w:widowControl w:val="0"/>'
        '<w:spacing w:before="0" w:after="0" w:line="240" w:lineRule="auto"/>'
        '</w:pPr></w:pPrDefault></w:docDefaults></w:styles>')
    sect = ('<w:sectPr><w:pgSz w:w="12240" w:h="15840"/><w:pgMar w:top="1440" '
        'w:right="1440" w:bottom="1440" w:left="1440"/></w:sectPr>')
    size = lambda points: f'<w:sz w:val="{points * 2}"/>'
    def brk(points):
        return f'<w:r><w:rPr>{size(points)}</w:rPr><w:br/></w:r>'
    def numbering(kind, glyph, props):
        return (f'<w:numbering xmlns:w="{W}"><w:abstractNum w:abstractNumId="0"><w:lvl w:ilvl="0">'
            f'<w:start w:val="1"/><w:numFmt w:val="{kind}"/><w:lvlText w:val="{glyph}"/><w:lvlJc w:val="left"/>'
            f'<w:pPr><w:ind w:left="720" w:hanging="360"/></w:pPr><w:rPr>{props}</w:rPr></w:lvl></w:abstractNum>'
            '<w:num w:numId="1"><w:abstractNumId w:val="0"/></w:num></w:numbering>')
    numbered = '<w:numPr><w:ilvl w:val="0"/><w:numId w:val="1"/></w:numPr>'
    def slots(lines):
        """Marker-region assertions for (label, height) lines stacked from the top margin."""
        top, out = 72.0, []
        for label, height in lines:
            if label:
                out.append(dict(type='marker-region', marker=label, occurrence=1, page=1,
                    rect=[72, top, 540, top + height]))
            top += height
        return out
    variants = []
    # Empty lines made by two breaks take the breaks' size; the control's breaks are 12pt.
    for name, points in (('break-empty', 8), ('break-control', 12)):
        labels = [f'Yarrow{i:02d}' for i in range(1, 13)]
        runs, lines = '', []
        for i, label in enumerate(labels):
            runs += run(label)
            lines.append((label, ascent(12) + descent(12)))
            if i + 1 < len(labels):
                runs += brk(points)
                if i % 2:
                    runs += brk(points)
                    lines.append((None, ascent(points) + descent(points)))
        variants.append((f'line-content-{name}', labels, para(runs=runs), None, lines,
            f'Yarrow 12pt lines around empty {points}pt break lines'))
    # An 18pt number lifts only its line's ascent; the control's numbers are 12pt.
    for name, marker in (('number-large', 18), ('number-control', 12)):
        labels, body, lines = [], '', []
        for i in range(1, 11):
            first, second = f'Aster{i:02d}a', f'Aster{i:02d}b'
            labels += [f'{i}.', first, second]
            body += para(props=numbered, runs=run(first) + brk(12) + run(second))
            lines += [(first, max(ascent(marker), ascent(12)) + descent(12)), (second, ascent(12) + descent(12))]
        variants.append((f'line-content-{name}', labels, body, numbering('decimal', '%1.', size(marker)), lines,
            f'Aster items under a {marker}pt list number'))
    # Centered lines: a 16pt lead label sizes only its own line; the control's lead is 9pt.
    for name, lead in (('lead-center', 16), ('lead-center-control', 9)):
        labels = [f'Larkspur{i:02d}' for i in range(15)]
        runs = run(labels[0], size(lead))
        lines = [(labels[0], ascent(lead) + descent(lead))]
        for label in labels[1:]:
            runs += brk(9) + run(label, size(9))
            lines.append((label, ascent(9) + descent(9)))
        variants.append((f'line-content-{name}', labels, para(props='<w:jc w:val="center"/>', runs=runs), None,
            lines, f'Centered Larkspur lines after a {lead}pt lead label'))
    # A mapped Symbol bullet keeps Symbol's ascent over the text's descent; the control has no list.
    for name, bulleted in (('bullet-symbol', True), ('bullet-symbol-control', False)):
        labels = [f'Primula{i:02d}' for i in range(1, 13)]
        body = ''.join(para(label, numbered if bulleted else '') for label in labels)
        height = (2059 / 2048 * 12 if bulleted else ascent(12)) + descent(12)
        variants.append((f'line-content-{name}', (['\u2022'] if bulleted else []) * len(labels) + labels, body,
            numbering('bullet', '\uf0b7', '<w:rFonts w:ascii="Symbol" w:hAnsi="Symbol" w:hint="default"/>')
            if bulleted else None, [(label, height) for label in labels],
            'Primula items ' + ('under a Symbol bullet' if bulleted else 'without a list')))
    for case_id, labels, body, numbering_xml, lines, description in variants:
        add(case_id, 'paragraphs', f'{description} (Docxodus #1565/#1567)', labels, body,
            styles_xml=styles, numbering_xml=numbering_xml, sect=sect, assertions=slots(lines))
        for assertion in cases[-1]['assertions']:
            # Chromium rounds glyph origins to 0.75pt; native Word places lines on a 0.12pt grid.
            assertion['tolerancePt'] = .76
        if case_id == 'line-content-bullet-symbol':
            cases[-1]['fonts'].append('Standard Symbols PS')
        cases[-1]['pdfCompanion'] = dict(profile=dict(review='final', comments='hidden'),
            pageSizePt=[612, 792], requiredTokens=dict(Counter(' '.join(labels).split())), exactInventory=True)


def mixed_minimum_line_cases(add, cases):
    """One word per line gives independent mixed-line and page-boundary expectations."""
    styles = (f'<w:styles xmlns:w="{W}"><w:docDefaults><w:rPrDefault><w:rPr>'
        '<w:rFonts w:ascii="Liberation Serif" w:hAnsi="Liberation Serif"/><w:sz w:val="20"/>'
        '</w:rPr></w:rPrDefault><w:pPrDefault><w:pPr><w:widowControl w:val="0"/>'
        '</w:pPr></w:pPrDefault></w:docDefaults></w:styles>')
    for name, count, minimum, large in [('lead-13', 18, 13, 0), ('tail-13', 64, 13, 63),
            ('lead-16', 64, 16, 0), ('tail-16', 18, 16, 17),
            ('uniform-16-control', 18, 16, -1), ('natural-control', 18, 0, -1)]:
        labels = [f'Primrose{i // 10}x{i % 10}' for i in range(1, count + 1)]
        # Each 10pt label is51.108pt; its20pt counterpart fits103pt, but two
        # small labels plus a space need104.717pt. No hard breaks force wrapping.
        runs, assertions, page, top = [], [], 1, 72.0
        for i, label in enumerate(labels):
            size = 20 if i == large else 10
            height = max(minimum, 2355 / 2048 * size)
            if top + height > 720 + 1e-6:
                page, top = page + 1, 72.0
            # H-D baseline minus hhea ascent gives the text bounding-box top.
            ink_top = top + height - 2268 / 2048 * size
            assertions.append(dict(type='marker-region', marker=label, occurrence=1, page=page,
                rect=[72, ink_top, 72 + 10467 / 2048 * size, top + height], tolerancePt=.76))
            runs.append(run(label + (' ' if i + 1 < count else ''), f'<w:sz w:val="{size * 2}"/>'))
            top += height
        spacing = f'w:line="{minimum * 20}" w:lineRule="atLeast"' if minimum else 'w:line="240" w:lineRule="auto"'
        add(f'mixed-minimum-{name}', 'paragraphs',
            f'Primrose {name} mixed-line minimum and baseline (Docxodus #1566)', labels,
            para(props=f'<w:spacing w:before="0" w:after="0" {spacing}/><w:ind w:right="7300"/>',
                runs=''.join(runs)), styles_xml=styles, assertions=assertions,
            sect='<w:sectPr><w:pgSz w:w="12240" w:h="15840"/><w:pgMar w:top="1440" '
                'w:right="1440" w:bottom="1440" w:left="1440"/></w:sectPr>')
        for assertion in cases[-1]['assertions']:
            assertion['tolerancePt'] = .76
        cases[-1]['pdfCompanion'] = dict(profile=dict(review='final', comments='hidden'),
            pageSizePt=[612, 792], requiredTokens=dict(Counter(labels)), exactInventory=True)


def natural_minimum_line_cases(add, cases):
    """Original Oxlip words wrap one per line in a narrow, uniform body paragraph."""
    for count in (18, 64):
        labels = [f'Oxlip{i:02d}' for i in range(1, count + 1)]
        for kind, rule, line in [('natural-control', 'auto', 240), ('ten-control', 'atLeast', 200),
                                 ('sixteen', 'atLeast', 320), ('twenty', 'atLeast', 400)]:
            styles = (f'<w:styles xmlns:w="{W}"><w:docDefaults><w:rPrDefault><w:rPr>'
                '<w:rFonts w:ascii="Liberation Serif" w:hAnsi="Liberation Serif"/><w:sz w:val="40"/>'
                '</w:rPr></w:rPrDefault><w:pPrDefault><w:pPr><w:widowControl w:val="0"/>'
                '</w:pPr></w:pPrDefault></w:docDefaults></w:styles>')
            pitch = 2355 / 2048 * 20
            per_page = math.floor(648 / pitch)
            assertions = [dict(type='marker-region', marker=label, occurrence=1,
                page=index // per_page + 1,
                rect=[72, 72 + index % per_page * pitch, 168, 72 + (index % per_page + 1) * pitch])
                for index, label in enumerate(labels)]
            add(f'natural-minimum-{count}-{kind}', 'paragraphs',
                f'Oxlip {count} naturally wrapped lines with {kind} spacing (Docxodus #1566)', labels,
                para(' '.join(labels), f'<w:spacing w:before="0" w:after="0" '
                    f'w:line="{line}" w:lineRule="{rule}"/><w:ind w:right="7440"/>'), styles_xml=styles,
                sect='<w:sectPr><w:pgSz w:w="12240" w:h="15840"/><w:pgMar w:top="1440" '
                    'w:right="1440" w:bottom="1440" w:left="1440"/></w:sectPr>', assertions=assertions)
            for assertion in cases[-1]['assertions']:
                # Unchanged 10pt-minimum controls overrun a natural slot by 0.335pt
                # under Chromium's 0.75pt glyph-origin quantization.
                assertion['tolerancePt'] = 0.5
            cases[-1]['pdfCompanion'] = dict(profile=dict(review='final', comments='hidden'),
                pageSizePt=[612, 792], requiredTokens=dict(Counter(labels)), exactInventory=True)


def minimum_story_cases(add, cases):
    """Original Poppy text compares below-natural minima within each running/note owner."""
    styles = (f'<w:styles xmlns:w="{W}"><w:docDefaults><w:rPrDefault><w:rPr>'
        '<w:rFonts w:ascii="Liberation Serif" w:hAnsi="Liberation Serif"/><w:sz w:val="40"/>'
        '</w:rPr></w:rPrDefault><w:pPrDefault><w:pPr><w:widowControl w:val="0"/>'
        '<w:spacing w:before="0" w:after="0" w:line="240" w:lineRule="auto"/>'
        '</w:pPr></w:pPrDefault></w:docDefaults></w:styles>')
    for owner in ('header', 'footer', 'footnote', 'endnote'):
        running = owner in ('header', 'footer')
        for length in ('short', 'continued'):
            count = 8 if length == 'short' else 18 if running else 64
            pages = 3 if running and length == 'continued' else 1
            labels = [f'Poppy{i:03d}' for i in range(1, count + 1)]
            body_labels = [f'Garden{i:03d}' for i in range(1, pages + 1)]
            marker = '1' if owner == 'footnote' else 'i'
            body = ''.join(para(props='<w:pageBreakBefore/>' if i else '', runs=run(label + ' ')
                + (f'<w:r><w:{owner}Reference w:id="1"/></w:r>' if not running else ''))
                for i, label in enumerate(body_labels))
            sect = '<w:sectPr>' + (f'<w:{owner}Reference w:type="default" r:id="rStory"/>' if running else '')
            sect += ('<w:pgSz w:w="12240" w:h="15840"/><w:pgMar w:top="1440" w:right="1440" '
                'w:bottom="1440" w:left="1440" w:header="720" w:footer="720"/></w:sectPr>')
            for kind, rule, line in [('natural', 'auto', 240), ('minimum', 'atLeast', 320)]:
                paragraph = para(' '.join(labels), '<w:widowControl w:val="0"/>'
                    f'<w:spacing w:before="0" w:after="0" w:line="{line}" w:lineRule="{rule}"/>'
                    '<w:ind w:right="7440"/>')
                options = dict(story=(owner, paragraph)) if running else dict(notes=(owner, ''),
                    notes_xml=para(runs=f'<w:r><w:{owner}Ref/></w:r>') + paragraph)
                tokens = body_labels + labels * pages + ([] if running else [marker, marker])
                # The shared marker assertion requires unique text; repeated story
                # occurrences are checked per page by the retained story verifier.
                assertions = [dict(type='marker-region', marker=label, occurrence=1,
                    page=n + 1, rect=[72, 0, 540, 792]) for n, label in enumerate(body_labels)]
                # Native/browser natural note controls paginate differently; these
                # fixtures assert continuation within each renderer, not native slots.
                if length == 'short':
                    assertions += [dict(type='marker-region', marker=label, occurrence=1,
                        page=1, rect=[72, 0, 540, 792]) for label in labels]
                add(f'minimum-story-{owner}-{length}-{kind}', 'paragraphs',
                    f'Poppy {owner} {length} story with {kind} spacing (Docxodus #1566)',
                    tokens, body, sect=sect, styles_xml=styles, assertions=assertions, **options)
                cases[-1]['pdfCompanion'] = dict(profile=dict(review='final', comments='hidden'),
                    pageSizePt=[612, 792], requiredTokens=dict(Counter(tokens)), exactInventory=True)


def minimum_owner_cases(add, cases):
    """Original Rue labels isolate natural minimums in cell and numbering owners."""
    pitch = 2355 / 2048 * 20
    per_page = math.floor(648 / pitch)
    styles = (f'<w:styles xmlns:w="{W}"><w:docDefaults><w:rPrDefault><w:rPr>'
        '<w:rFonts w:ascii="Liberation Serif" w:hAnsi="Liberation Serif"/><w:sz w:val="40"/>'
        '</w:rPr></w:rPrDefault><w:pPrDefault><w:pPr><w:widowControl w:val="0"/>'
        '</w:pPr></w:pPrDefault></w:docDefaults></w:styles>')
    for owner in ('cell', 'list-tab', 'list-nothing'):
        numbering = None if owner == 'cell' else (f'<w:numbering xmlns:w="{W}">'
            '<w:abstractNum w:abstractNumId="0"><w:lvl w:ilvl="0"><w:start w:val="1"/>'
            '<w:numFmt w:val="decimal"/><w:suff w:val="' + owner.removeprefix('list-') + '"/>'
            '<w:lvlText w:val="%1."/><w:lvlJc w:val="left"/><w:pPr><w:ind w:left="720" w:hanging="360"/></w:pPr>'
            '<w:rPr><w:rFonts w:ascii="Liberation Serif" w:hAnsi="Liberation Serif"/><w:sz w:val="40"/></w:rPr>'
            '</w:lvl></w:abstractNum><w:num w:numId="1"><w:abstractNumId w:val="0"/></w:num></w:numbering>')
        for count in (18, 64):
            labels = [f'Rue{i:03d}' for i in range(1, count + 1)]
            for kind, rule, line in [('natural', 'auto', 240), ('minimum', 'atLeast', 320)]:
                props = '' if owner == 'cell' else '<w:numPr><w:ilvl w:val="0"/><w:numId w:val="1"/></w:numPr>'
                props += f'<w:spacing w:before="0" w:after="0" w:line="{line}" w:lineRule="{rule}"/>'
                if owner != 'cell':
                    props += '<w:ind w:right="6720"/>'
                body = para(('' if owner == 'cell' else ' ') + ' '.join(labels), props)
                if owner == 'cell':
                    body = ('<w:tbl><w:tblPr><w:tblW w:w="1920" w:type="dxa"/><w:tblLayout w:type="fixed"/>'
                        '<w:tblCellMar>' + ''.join(f'<w:{side} w:w="0" w:type="dxa"/>' for side in ('top', 'left', 'bottom', 'right'))
                        + '</w:tblCellMar></w:tblPr><w:tblGrid><w:gridCol w:w="1920"/></w:tblGrid><w:tr><w:tc>'
                        '<w:tcPr><w:tcW w:w="1920" w:type="dxa"/></w:tcPr>' + body + '</w:tc></w:tr></w:tbl>')
                tokens = labels if owner == 'cell' else ['1.'] + labels
                assertions = [dict(type='marker-region', marker=label, occurrence=1,
                    page=index // per_page + 1, rect=[72, 72 + index % per_page * pitch,
                        204, 72 + (index % per_page + 1) * pitch], tolerancePt=.5)
                    for index, label in enumerate(labels)]
                add(f'minimum-owner-{owner}-{count}-{kind}', 'paragraphs',
                    f'Rue {count} lines in {owner} with {kind} spacing (Docxodus #1566)', tokens, body,
                    styles_xml=styles, numbering_xml=numbering,
                    sect='<w:sectPr><w:pgSz w:w="12240" w:h="15840"/><w:pgMar w:top="1440" '
                        'w:right="1440" w:bottom="1440" w:left="1440"/></w:sectPr>', assertions=assertions)
                for assertion in cases[-1]['assertions']:
                    assertion['tolerancePt'] = .5
                cases[-1]['pdfCompanion'] = dict(profile=dict(review='final', comments='hidden'),
                    pageSizePt=[612, 792], requiredTokens=dict(Counter(tokens)), exactInventory=True)


def space_run_line_cases(add, cases):
    """Original Clover text preserves line metrics while a larger space keeps its advance."""
    labels = [f'Clover{i:02d}' for i in range(1, 65)]
    text_props = '<w:sz w:val="20"/>'
    for multiple in (1, 2):
        for position in ('control', 'leading', 'middle', 'trailing'):
            content = []
            at = {'leading': 0, 'middle': 31, 'trailing': 63}.get(position)
            for index, label in enumerate(labels):
                content.append(run(label, text_props))
                content.append(run(' ', '<w:sz w:val="24"/>' if index == at else text_props))
                content.append(run('settled.', text_props))
                if index < len(labels) - 1:
                    content.append('<w:r><w:rPr>' + text_props + '</w:rPr><w:br/></w:r>')
            styles = (f'<w:styles xmlns:w="{W}"><w:docDefaults><w:rPrDefault><w:rPr>'
                '<w:rFonts w:ascii="Liberation Serif" w:hAnsi="Liberation Serif"/><w:sz w:val="24"/>'
                '</w:rPr></w:rPrDefault><w:pPrDefault><w:pPr><w:widowControl w:val="0"/>'
                f'<w:spacing w:before="0" w:after="0" w:line="{240 * multiple}" w:lineRule="auto"/>'
                '</w:pPr></w:pPrDefault></w:docDefaults></w:styles>')
            step = 2355 / 2048 * 10 * multiple
            per_page = math.floor(648 / step)
            assertions = [dict(type='marker-region', marker=label, occurrence=1, page=index // per_page + 1,
                rect=[72, 72 + index % per_page * step, 540, 72 + (index % per_page + 1) * step])
                for index, label in enumerate(labels)]
            tokens = labels + ['settled.'] * len(labels)
            add(f'space-run-{multiple}-{position}', 'paragraphs',
                f'Clover {multiple}x spacing with a larger space on the {position} line (Docxodus #1565)', tokens,
                para(runs=''.join(content)), styles_xml=styles,
                sect='<w:sectPr><w:pgSz w:w="12240" w:h="15840"/><w:pgMar w:top="1440" '
                    'w:right="1440" w:bottom="1440" w:left="1440"/></w:sectPr>', assertions=assertions)
            for assertion in cases[-1]['assertions']:
                assertion['tolerancePt'] = 3.5
            # Native10pt control advances11.55pt versus unrounded11.499pt.
            # Retained calibration bounds the cumulative per-page slot difference;
            # separate pitch, first-baseline and horizontal-advance checks stay strict.
            cases[-1]['pdfCompanion'] = dict(profile=dict(review='final', comments='hidden'),
                pageSizePt=[612, 792], requiredTokens=dict(Counter(tokens)), exactInventory=True)


def empty_run_line_cases(add, cases):
    """Original Mallow labels retain their line slots when an empty larger run is added."""
    labels = [f'Mallow{i:02d}' for i in range(1, 17)]
    for multiple in (1, 2):
        for position in ('control', 'leading', 'middle', 'trailing'):
            content = []
            at = {'leading': 0, 'middle': 8, 'trailing': 16}.get(position)
            for index in range(17):
                if index == at:
                    content.append(run('', '<w:sz w:val="28"/>'))
                if index < 16:
                    content.append(run(labels[index]))
                    if index < 15:
                        content.append('<w:r><w:br/></w:r>')
            styles = (f'<w:styles xmlns:w="{W}"><w:docDefaults><w:rPrDefault><w:rPr>'
                '<w:rFonts w:ascii="Liberation Serif" w:hAnsi="Liberation Serif"/><w:sz w:val="24"/>'
                '</w:rPr></w:rPrDefault><w:pPrDefault><w:pPr><w:widowControl w:val="0"/>'
                f'<w:spacing w:before="0" w:after="0" w:line="{240 * multiple}" w:lineRule="auto"/>'
                '</w:pPr></w:pPrDefault></w:docDefaults></w:styles>')
            step = 2355 / 2048 * 12 * multiple
            assertions = [dict(type='marker-region', marker=label, occurrence=1, page=1,
                rect=[72, 72 + index * step, 540, 72 + (index + 1) * step], tolerancePt=0.5)
                for index, label in enumerate(labels)]
            add(f'empty-run-{multiple}-{position}', 'paragraphs',
                f'Mallow {multiple}x spacing with {position} empty run (Docxodus #1565)', labels,
                para(runs=''.join(content)), styles_xml=styles,
                sect='<w:sectPr><w:pgSz w:w="12240" w:h="15840"/><w:pgMar w:top="1440" '
                    'w:right="1440" w:bottom="1440" w:left="1440"/></w:sectPr>', assertions=assertions)
            # Chromium's explicit-break glyph origins round to 0.75pt; unchanged
            # controls overrun a natural line slot by at most 0.352pt. Half a point
            # covers that quantization and native sub-twip pitch rounding.
            for assertion in cases[-1]['assertions']:
                assertion['tolerancePt'] = 0.5
            cases[-1]['pdfCompanion'] = dict(profile=dict(review='final', comments='hidden'),
                pageSizePt=[612, 792], requiredTokens=dict(Counter(labels)), exactInventory=True)


def single_line_grid_cases(add, cases):
    """Original Beech labels occupy declared whole grid slots, without fixing glyph baselines."""
    for kind, grid, inherited_off, direct in [
        ('eighteen', 18, False, None), ('twelve', 12, False, None),
        ('snap-off-control', 18, False, False), ('inherited-off-control', 18, True, None),
        ('direct-on', 18, True, True), ('no-grid-control', 0, False, None),
        ('default-type-control', 18, False, None), ('unrelated-table', 18, False, None),
    ]:
        enabled = grid and kind != 'default-type-control' and (direct if direct is not None else not inherited_off)
        step = (24 if grid == 12 else 18) if enabled else 2355 / 2048 * 12
        per_page = math.floor(648 / step)
        labels = [f'Beech{n:03d}' for n in range(1, 81)]
        props = '' if direct is None else f'<w:snapToGrid w:val="{int(direct)}"/>'
        content = ''.join(para(label, props) for label in labels)
        tokens = list(labels)
        if kind == 'unrelated-table':
            content += ('<w:tbl><w:tblPr><w:tblW w:w="9360" w:type="dxa"/></w:tblPr>'
                '<w:tblGrid><w:gridCol w:w="9360"/></w:tblGrid><w:tr><w:tc><w:tcPr>'
                '<w:tcW w:w="9360" w:type="dxa"/></w:tcPr>' + para('BeechTable') + '</w:tc></w:tr></w:tbl>')
            tokens.append('BeechTable')
        styles = (f'<w:styles xmlns:w="{W}"><w:docDefaults><w:rPrDefault><w:rPr>'
            '<w:rFonts w:ascii="Liberation Serif" w:hAnsi="Liberation Serif"/><w:sz w:val="24"/>'
            '</w:rPr></w:rPrDefault><w:pPrDefault><w:pPr>'
            + ('<w:snapToGrid w:val="0"/>' if inherited_off else '')
            + '<w:spacing w:before="0" w:after="0" w:line="240" w:lineRule="auto"/>'
            '</w:pPr></w:pPrDefault></w:docDefaults></w:styles>')
        paper = ('<w:sectPr><w:pgSz w:w="12240" w:h="15840"/><w:pgMar w:top="1440" '
            'w:right="1440" w:bottom="1440" w:left="1440"/>'
            + (f'<w:docGrid w:type="{"default" if kind == "default-type-control" else "lines"}" w:linePitch="{grid * 20}"/>' if grid else '')
            + '</w:sectPr>')
        assertions = [dict(type='marker-region', marker=label, occurrence=1,
            page=index // per_page + 1, rect=[72, 72 + index % per_page * step, 540, 72 + (index % per_page + 1) * step])
            for index, label in enumerate(labels)]
        add('single-line-grid-' + kind, 'paragraphs', 'Beech single-line grid: ' + kind + ' (Docxodus #1551)',
            tokens, content, sect=paper, styles_xml=styles, assertions=assertions)
        if not enabled:
            # Native calibration: LibreOffice rounds natural pitch to 13.8pt. These
            # opt-out controls do not adjudicate that unrelated sub-twip difference.
            for assertion in cases[-1]['assertions']:
                assertion['tolerancePt'] = 0.1
        cases[-1]['pdfCompanion'] = dict(profile=dict(review='final', comments='hidden'),
            pageSizePt=[612, 792], requiredTokens=dict(Counter(tokens)), exactInventory=True)


def automatic_body_spacing_cases(add, cases):
    """Original Birch boundaries separate automatic gaps from the exact line box."""
    styles = (f'<w:styles xmlns:w="{W}"><w:docDefaults><w:rPrDefault><w:rPr>'
        '<w:rFonts w:ascii="Liberation Serif" w:hAnsi="Liberation Serif"/><w:sz w:val="22"/>'
        '</w:rPr></w:rPrDefault><w:pPrDefault><w:pPr>'
        '<w:spacing w:before="0" w:after="0" w:line="320" w:lineRule="exact"/>'
        '</w:pPr></w:pPrDefault></w:docDefaults><w:style w:type="paragraph" w:default="1" '
        'w:styleId="Birch"><w:name w:val="Birch"/></w:style></w:styles>')
    numbering = (f'<w:numbering xmlns:w="{W}"><w:abstractNum w:abstractNumId="7">'
        '<w:multiLevelType w:val="singleLevel"/><w:lvl w:ilvl="0"><w:start w:val="1"/>'
        '<w:numFmt w:val="decimal"/><w:suff w:val="space"/><w:lvlText w:val="%1."/>'
        '<w:lvlJc w:val="left"/><w:pPr><w:ind w:left="720" w:hanging="360"/></w:pPr>'
        '</w:lvl></w:abstractNum>' + ''.join(f'<w:num w:numId="{n}"><w:abstractNumId w:val="7"/>'
        + ('<w:lvlOverride w:ilvl="0"><w:startOverride w:val="1"/></w:lvlOverride>' if n == 8 else '')
        + '</w:num>' for n in (3, 8)) + '</w:numbering>')
    paper = ('<w:sectPr><w:pgSz w:w="12240" w:h="15840"/><w:pgMar w:top="1200" '
        'w:right="1200" w:bottom="1200" w:left="1200"/></w:sectPr>')
    for kind, ids, gap in [
        ('plain-explicit', (0, 0), 14), ('plain-implicit', (0, 0), 14),
        ('enter-list', (0, 3), 14), ('leave-list', (3, 0), 14),
        ('same-list', (3, 3), 0), ('separate-lists', (3, 8), 14),
        ('disabled-control', (3, 3), 5), ('neighbor-control', (3, 3), 30),
    ]:
        enabled = kind != 'disabled-control'
        edge = 14 if enabled else 5
        labels = ['BirchOpening', 'BirchFirst', 'BirchSecond', 'BirchClosing']
        content = para(labels[0])
        counters, rendered_numbers = Counter(), []
        for index, (label, number) in enumerate(zip(labels[1:3], ids)):
            props = ''
            if number:
                props += f'<w:numPr><w:ilvl w:val="0"/><w:numId w:val="{number}"/></w:numPr>'
                counters[number] += 1
                rendered_numbers.append(str(counters[number]) + '.')
            values = '' if kind == 'plain-implicit' else f' w:before="{600 if kind == "neighbor-control" and index == 1 else 100}" w:after="100"'
            before = enabled and not (kind == 'neighbor-control' and index == 1)
            props += f'<w:spacing{values} w:beforeAutospacing="{int(before)}" w:afterAutospacing="{int(enabled)}"/>'
            content += para(label, props)
        content += para(labels[3])
        positions = [60, 76 + edge, 92 + edge + gap, 108 + 2 * edge + gap]
        tokens = labels + rendered_numbers
        add('automatic-body-' + kind, 'paragraphs', 'Birch automatic body spacing: ' + kind + ' (Docxodus #1553)',
            tokens, content, sect=paper, styles_xml=styles, numbering_xml=numbering,
            assertions=[dict(type='marker-region', marker=label, occurrence=1, page=1, rect=[60, y, 400, y + 16])
                        for label, y in zip(labels, positions)])
        cases[-1]['pdfCompanion'] = dict(profile=dict(review='final', comments='hidden'),
            pageSizePt=[612, 792], requiredTokens=dict(Counter(tokens)), exactInventory=True)


def contextual_own_spacing_cases(add, cases):
    """Original Oak paragraphs isolate each paragraph's own contextual spacing."""
    paper = ('<w:sectPr><w:pgSz w:w="12240" w:h="15840"/><w:pgMar w:top="1200" '
             'w:right="1200" w:bottom="1200" w:left="1200"/></w:sectPr>')
    for kind, first, second, inherited, before, after, gap in [
        ('after-first', True, False, False, 0, 12, 0),
        ('after-both-control', True, True, False, 0, 12, 0),
        ('after-neither-control', False, False, False, 0, 12, 12),
        ('before-second', False, True, False, 12, 0, 0),
        ('neighbor-wins-control', True, False, False, 6, 12, 6),
        ('inherited-direct-off', False, None, True, 6, 12, 12),
        ('different-style-control', True, False, False, 0, 12, 12),
        ('drawing-first', True, False, False, 0, 12, 0),
        ('vml-first', True, False, False, 0, 12, 0),
    ]:
        styles = (f'<w:styles xmlns:w="{W}"><w:docDefaults><w:rPrDefault><w:rPr>'
                  '<w:rFonts w:ascii="Liberation Serif" w:hAnsi="Liberation Serif"/><w:sz w:val="22"/>'
                  '</w:rPr></w:rPrDefault><w:pPrDefault><w:pPr>'
                  '<w:spacing w:before="0" w:after="0" w:line="320" w:lineRule="exact"/>'
                  '</w:pPr></w:pPrDefault></w:docDefaults>'
                  '<w:style w:type="paragraph" w:default="1" w:styleId="Oak"><w:name w:val="Oak"/><w:pPr>'
                  f'<w:spacing w:before="{before * 20}" w:after="{after * 20}"/>'
                  + ('<w:contextualSpacing/>' if inherited else '') + '</w:pPr></w:style>'
                  '<w:style w:type="paragraph" w:styleId="Other"><w:name w:val="Other"/><w:basedOn w:val="Oak"/></w:style>'
                  '<w:style w:type="paragraph" w:styleId="End"><w:name w:val="End"/><w:pPr>'
                  '<w:spacing w:before="0" w:after="0"/></w:pPr></w:style></w:styles>')
        def flag(value):
            return '' if value is None else f'<w:contextualSpacing w:val="{int(value)}"/>'
        labels = ['OakFirst', 'OakSecond', 'OakEnd']
        content = (para(labels[0], '<w:spacing w:before="0"/>' + flag(first))
                   + para(labels[1], '<w:pStyle w:val="' + ('Other' if kind == 'different-style-control' else 'Oak') + '"/>' + flag(second))
                   + para(labels[2], '<w:pStyle w:val="End"/>'))
        box = kind in ('drawing-first', 'vml-first')
        top = 100 if box else 60
        if kind == 'vml-first':
            content = para(runs='<w:r><w:pict><v:shape id="OakBox" stroked="f" filled="f" '
                'style="position:absolute;margin-left:60pt;margin-top:100pt;width:200pt;height:140pt;'
                'mso-position-horizontal-relative:page;mso-position-vertical-relative:page">'
                '<v:textbox inset="0,0,0,0"><w:txbxContent>' + content + '</w:txbxContent></v:textbox></v:shape></w:pict></w:r>')
        elif box:
            content = para(runs='<w:r><w:drawing><wp:anchor distT="0" distB="0" distL="0" distR="0" '
                'simplePos="0" relativeHeight="1" behindDoc="0" locked="0" layoutInCell="1" allowOverlap="1">'
                '<wp:simplePos x="0" y="0"/><wp:positionH relativeFrom="page"><wp:posOffset>762000</wp:posOffset></wp:positionH>'
                '<wp:positionV relativeFrom="page"><wp:posOffset>1270000</wp:posOffset></wp:positionV>'
                '<wp:extent cx="2540000" cy="1778000"/><wp:wrapNone/><wp:docPr id="1" name="Oak Box"/>'
                '<a:graphic><a:graphicData uri="http://schemas.microsoft.com/office/word/2010/wordprocessingShape">'
                '<wps:wsp><wps:cNvSpPr txBox="1"/><wps:spPr><a:prstGeom prst="rect"><a:avLst/></a:prstGeom>'
                '<a:noFill/><a:ln><a:noFill/></a:ln></wps:spPr><wps:txbx><w:txbxContent>' + content +
                '</w:txbxContent></wps:txbx><wps:bodyPr lIns="0" tIns="0" rIns="0" bIns="0">'
                '<a:noAutofit/></wps:bodyPr></wps:wsp></a:graphicData></a:graphic></wp:anchor></w:drawing></w:r>')
        positions = [top, top + 16 + gap, top + 32 + gap + after]
        add('contextual-own-' + kind, 'paragraphs',
            'Oak contextual spacing: ' + kind + ' (part of Docxodus #1553)', labels, content, sect=paper,
            styles_xml=styles, namespaces_extra=' xmlns:v="urn:schemas-microsoft-com:vml" xmlns:wps="http://schemas.microsoft.com/office/word/2010/wordprocessingShape"',
            assertions=[dict(type='marker-region', marker=label, occurrence=1, page=1, rect=[60, y, 260, y + 16])
                        for label, y in zip(labels, positions)])
        cases[-1]['pdfCompanion'] = dict(profile=dict(review='final', comments='hidden'),
                                        pageSizePt=[612, 792], requiredTokens=dict(Counter(labels)), exactInventory=True)


def floating_paragraph_cases(add, cases):
    """Original Chive lines isolate source ownership of small pictures across page cuts."""
    styles = (f'<w:styles xmlns:w="{W}"><w:docDefaults><w:rPrDefault><w:rPr>'
        '<w:rFonts w:ascii="Liberation Serif" w:hAnsi="Liberation Serif"/><w:sz w:val="22"/>'
        '</w:rPr></w:rPrDefault><w:pPrDefault><w:pPr><w:keepLines w:val="0"/><w:widowControl w:val="0"/>'
        '<w:spacing w:before="0" w:after="0" w:line="360" w:lineRule="exact"/>'
        '</w:pPr></w:pPrDefault></w:docDefaults></w:styles>')
    paper = ('<w:sectPr><w:pgSz w:w="8640" w:h="11880"/><w:pgMar w:top="720" '
        'w:right="720" w:bottom="720" w:left="720"/></w:sectPr>')
    variants = [(f'none-after-{n}', 'none', [n], 0) for n in (0, 1, 28, 29, 30, 78)]
    variants += [('multiple', 'none', [0, 1, 30, 78], 0), ('plain-control', 'none', [], 0)]
    variants += [(wrap + ('-prefix' if prefix else '-leading'), wrap, [0], prefix)
                 for wrap in ('square', 'tight') for prefix in (0, 24)]
    late_variants = [(f'square-after-{n}', 'square', [n], 0) for n in (1, 28, 29, 30, 78)]
    late_variants += [('tight-after-30', 'tight', [30], 0), ('square-right-after-30', 'square', [30], 0),
                      ('square-after-1-prefix', 'square', [1], 24)]
    # Docxodus #1736: the right-edge tile placed by a column offset (312pt, so its right edge meets
    # the column's) instead of right alignment. Source and expected layout otherwise match the
    # square-right-after-30 control.
    late_variants += [('square-offset-after-30', 'square', [30], 0)]
    for kind, wrap, positions, prefix in variants + late_variants:
        late = (kind, wrap, positions, prefix) in late_variants
        offset_edge = 'offset' in kind
        right_edge = 'right' in kind or offset_edge
        def drawing(number):
            wrapping = ('<wp:wrapNone/>' if wrap == 'none' else '<wp:wrapSquare wrapText="bothSides"/>'
                if wrap == 'square' else '<wp:wrapTight wrapText="bothSides"><wp:wrapPolygon edited="0">'
                '<wp:start x="0" y="0"/><wp:lineTo x="21600" y="0"/><wp:lineTo x="21600" y="21600"/>'
                '<wp:lineTo x="0" y="21600"/><wp:lineTo x="0" y="0"/></wp:wrapPolygon></wp:wrapTight>')
            return ('<w:r><w:drawing><wp:anchor distT="0" distB="0" distL="0" distR="0" simplePos="0" '
                'relativeHeight="1" behindDoc="0" locked="0" layoutInCell="1" allowOverlap="1">'
                '<wp:simplePos x="0" y="0"/><wp:positionH relativeFrom="column">'
                + ('<wp:align>right</wp:align>' if right_edge and not offset_edge else '<wp:posOffset>'
                   + str(312 * 12700 if offset_edge else (180 if kind == 'multiple' and number == 2 else 240) * 12700
                         if wrap == 'none' else 0) + '</wp:posOffset>') + '</wp:positionH>'
                '<wp:positionV relativeFrom="paragraph"><wp:posOffset>0</wp:posOffset></wp:positionV>'
                '<wp:extent cx="609600" cy="609600"/>' + wrapping + f'<wp:docPr id="{number}" name="Chive tile {number}"/>'
                '<a:graphic><a:graphicData uri="http://schemas.openxmlformats.org/drawingml/2006/picture">'
                '<pic:pic><pic:nvPicPr><pic:cNvPr id="0" name="Chive tile"/><pic:cNvPicPr/></pic:nvPicPr>'
                '<pic:blipFill><a:blip r:embed="rChive"/><a:stretch><a:fillRect/></a:stretch></pic:blipFill>'
                '<pic:spPr><a:xfrm><a:off x="0" y="0"/><a:ext cx="609600" cy="609600"/></a:xfrm>'
                '<a:prstGeom prst="rect"><a:avLst/></a:prstGeom></pic:spPr></pic:pic>'
                '</a:graphicData></a:graphic></wp:anchor></w:drawing></w:r>')
        labels = [f'Chive{n:03d}' for n in range(1, 79)]
        lead = [f'ChiveLead{n:03d}' for n in range(1, prefix + 1)]
        runs = ''
        for index, label in enumerate(labels):
            if index: runs += '<w:r><w:br/></w:r>'
            if index in positions: runs += drawing(positions.index(index) + 1)
            runs += run(label + ' recorded.')
        if 78 in positions: runs += drawing(positions.index(78) + 1)
        body = ''.join(para(label) for label in lead) + para(runs=runs) + para('ChiveComplete')
        assertions = []
        for index, label in enumerate(lead + labels + ['ChiveComplete']):
            line = index - prefix
            picture_page = (prefix + positions[0]) // 29 if positions else -1
            wrap_line = index - max(prefix, picture_page * 29) if index // 29 == picture_page else -1
            if not late: wrap_line = line
            left = 84 if wrap != 'none' and not right_edge and 0 <= wrap_line < 3 else 36
            right = 83 if wrap != 'none' and not right_edge and wrap_line == 3 else 384
            assertions.append(dict(type='marker-region', marker=label, occurrence=1, page=index // 29 + 1,
                rect=[left, 36 + index % 29 * 18, right, 54 + index % 29 * 18]))
        image_pages = [min(3, n // 29 + 1) for n in positions]
        assertions += [dict(type='color-reference-geometry', version=1, page=page, rgb=[38, 102, 144],
            tolerancePt=1, coverageTolerance=0.04) for page in sorted(set(image_pages))]
        add(('late-wrapped-paragraph-' if late else 'floating-paragraph-') + kind, 'images',
            'Chive floating picture source ownership: ' + kind
            + (' (Docxodus #1736; control late-wrapped-paragraph-square-right-after-30)' if offset_edge
               else ' (part of Docxodus #1558)'),
            lead + [label + ' recorded.' for label in labels] + ['ChiveComplete'], body,
            sect=paper, styles_xml=styles, assertions=assertions,
            extra_parts={'word/media/chive.png': png(8, 8, lambda x, y: (38, 102, 144))},
            relations_extra=[('rChive', 'image', 'media/chive.png')])
        cases[-1]['pdfCompanion'] = dict(profile=dict(review='final', comments='hidden'),
            pageSizePt=[432, 594], requiredTokens=cases[-1]['tokens'], exactInventory=True)


def inline_text_box_paragraph_cases(add, cases):
    """Original Bryony lines: an inline legacy text box moves whole with its line (Docxodus #1735).

    One 78-line paragraph on the Chive paper, at least 18pt a line, holds a 150 by 60pt text box in
    the line flow after Bryony055. That is the last line to fit on page 2 for any box line over 54 and
    up to 72pt tall, so where a renderer sits the box against its line's text moves no other line. The
    control is the same paragraph without the box. Regions hold Word 2024's word boxes: each label
    in its 18pt line with 1pt to spare (Word sets the text at the bottom of the line), Bryony055
    anywhere in the box's line, the box's story text inside the box, and its fill whole on page 2."""
    styles = (f'<w:styles xmlns:w="{W}"><w:docDefaults><w:rPrDefault><w:rPr>'
        '<w:rFonts w:ascii="Liberation Serif" w:hAnsi="Liberation Serif"/><w:sz w:val="22"/>'
        '</w:rPr></w:rPrDefault><w:pPrDefault><w:pPr><w:keepLines w:val="0"/><w:widowControl w:val="0"/>'
        '<w:spacing w:before="0" w:after="0" w:line="360" w:lineRule="atLeast"/>'
        '</w:pPr></w:pPrDefault></w:docDefaults></w:styles>')
    paper = ('<w:sectPr><w:pgSz w:w="8640" w:h="11880"/><w:pgMar w:top="720" '
        'w:right="720" w:bottom="720" w:left="720"/></w:sectPr>')
    fill = [176, 196, 222]
    box = ('<w:r><w:pict><v:shape id="BryonyBox" type="#_x0000_t202" style="width:150pt;height:60pt" '
           'filled="t" fillcolor="#B0C4DE" stroked="f"><v:textbox><w:txbxContent>' + para('BryonyGauge')
           + '</w:txbxContent></v:textbox></v:shape></w:pict></w:r>')
    labels = [f'Bryony{n:03d}' for n in range(1, 79)]
    for control in (False, True):
        runs = ''
        for index, label in enumerate(labels):
            if index: runs += '<w:r><w:br/></w:r>'
            runs += run(label + ' recorded.') + ('' if control or index != 54 else box)
        # Each label's page and line slot; with the box, page 2 ends on the box's line.
        slots = ([(n // 29 + 1, n % 29) for n in range(79)] if control else
                 [(1, n) for n in range(29)] + [(2, n) for n in range(26)] + [(3, n) for n in range(24)])
        assertions = []
        for label, (page, slot) in zip(labels + ['BryonyComplete'], slots):
            top = 36 + slot * 18
            # The box's line spans the box, 486pt to the 558pt body bottom; its label may sit anywhere in it.
            bottom = 559 if not control and label == 'Bryony055' else top + 19
            assertions.append(dict(type='marker-region', marker=label, occurrence=1, page=page,
                                   rect=[36, top - 1, 384, bottom]))
        if not control:
            # The box follows the label's text at 129.5pt; its story text lies anywhere inside it.
            assertions.append(dict(type='marker-region', marker='BryonyGauge', occurrence=1, page=2,
                                   rect=[128.5, 485, 280.5, 547]))
            # The whole fill on page 2, not cut at a page break; coverage is its area in 96dpi pixels.
            assertions.append({'type': 'color-geometry', 'version': 1, 'page': 2, 'rgb': fill, 'adjudicated': 'word',
                               'tolerancePt': 2, 'coverageTolerance': .1, 'boundsPt': [129.5, 486, 279.5, 546],
                               'coverage': 150 * 60 / .75 ** 2})
        add('inline-text-box-paragraph' + ('-control' if control else ''), 'paragraphs',
            ('Bryony paragraph without its inline text box (control for inline-text-box-paragraph)' if control else
             'Bryony paragraph longer than a page holding an inline legacy text box (Docxodus #1735)'),
            [label + ' recorded.' for label in labels] + ([] if control else ['BryonyGauge']) + ['BryonyComplete'],
            para(runs=runs) + para('BryonyComplete'), sect=paper, styles_xml=styles, assertions=assertions,
            namespaces_extra=' xmlns:v="urn:schemas-microsoft-com:vml"')
        cases[-1]['pdfCompanion'] = dict(profile=dict(review='final', comments='hidden'),
            pageSizePt=[432, 594], requiredTokens=cases[-1]['tokens'], exactInventory=True)


def grouped_paper_placement_cases(add, cases):
    """Original Sedge stories: literal group coordinates, independent of native normalization."""
    styles = (f'<w:styles xmlns:w="{W}"><w:docDefaults><w:rPrDefault><w:rPr>'
              '<w:rFonts w:ascii="Liberation Serif" w:hAnsi="Liberation Serif"/><w:sz w:val="22"/>'
              '</w:rPr></w:rPrDefault><w:pPrDefault><w:pPr>'
              '<w:spacing w:before="0" w:after="0" w:line="320" w:lineRule="exact"/>'
              '</w:pPr></w:pPrDefault></w:docDefaults></w:styles>')
    paper = ('<w:sectPr><w:pgSz w:w="12240" w:h="15840"/><w:pgMar w:top="1200" '
             'w:right="1200" w:bottom="1200" w:left="1200" w:header="240" w:footer="240"/></w:sectPr>')
    word = 'http://schemas.microsoft.com/office/word/2010/'

    def transform(x, y, width, height, children=''):
        return (f'<a:xfrm><a:off x="{x * 12700}" y="{y * 12700}"/>'
                f'<a:ext cx="{width * 12700}" cy="{height * 12700}"/>{children}</a:xfrm>')

    def box(label, x, y, width=120, height=40):
        return ('<wps:wsp><wps:cNvSpPr txBox="1"/><wps:spPr>' + transform(x, y, width, height)
                + '<a:prstGeom prst="rect"><a:avLst/></a:prstGeom><a:noFill/><a:ln><a:noFill/></a:ln>'
                '</wps:spPr><wps:txbx><w:txbxContent>' + para(label) + '</w:txbxContent></wps:txbx>'
                '<wps:bodyPr lIns="0" tIns="0" rIns="0" bIns="0"><a:noAutofit/></wps:bodyPr></wps:wsp>')

    variants = [('group', 'right'), ('group', 'visible-control'), ('nested', 'right'),
                ('nested', 'visible-control'), ('canvas', 'bottom'), ('canvas', 'visible-control'),
                ('canvas-nested', 'right'), ('group', 'right-balloons'), ('paragraph-group', 'right')]
    for kind, edge in variants:
        nested, canvas, paragraph = 'nested' in kind, 'canvas' in kind, kind == 'paragraph-group'
        visible, markup = edge == 'visible-control', edge == 'right-balloons'
        far_x, far_y = (160, 20) if visible else (160, 850) if edge == 'bottom' else (700, 20)
        distant = box('SedgeFar', far_x, far_y)
        if nested:
            # The member frame scales child coordinates by 1/2, after removing chOff.
            distant = box('SedgeFar', 2 * (far_x - 100) + 10, 2 * far_y + 20, 240, 80)
            mapping = '<a:chOff x="127000" y="254000"/><a:chExt cx="2540000" cy="1270000"/>'
            tag = 'wgp' if canvas else 'grpSp'
            distant = (f'<wpg:{tag}><wpg:cNvGrpSpPr/><wpg:grpSpPr>' + transform(100, 0, 100, 50, mapping)
                       + f'</wpg:grpSpPr>{distant}</wpg:{tag}>')
        members = box('SedgeNear', 20, 20) + distant
        if canvas:
            payload, uri = f'<wpc:wpc>{members}</wpc:wpc>', word + 'wordprocessingCanvas'
        else:
            mapping = '<a:chOff x="0" y="0"/><a:chExt cx="3810000" cy="1270000"/>'
            payload = ('<wpg:wgp><wpg:cNvGrpSpPr/><wpg:grpSpPr>' + transform(0, 0, 300, 100, mapping)
                       + f'</wpg:grpSpPr>{members}</wpg:wgp>')
            uri = word + 'wordprocessingGroup'
        drawing = ('<w:r><w:drawing><wp:anchor distT="0" distB="0" distL="0" distR="0" simplePos="0" '
                   'relativeHeight="2" behindDoc="0" locked="0" layoutInCell="1" allowOverlap="1">'
                   '<wp:simplePos x="0" y="0"/>'
                   f'<wp:positionH relativeFrom="{"column" if paragraph else "page"}"><wp:posOffset>{0 if paragraph else 762000}</wp:posOffset></wp:positionH>'
                   f'<wp:positionV relativeFrom="{"paragraph" if paragraph else "page"}"><wp:posOffset>{0 if paragraph else 2286000}</wp:posOffset></wp:positionV>'
                   '<wp:extent cx="3810000" cy="1270000"/><wp:wrapNone/><wp:docPr id="41" name="Sedge windows"/>'
                   f'<a:graphic><a:graphicData uri="{uri}">{payload}</a:graphicData></a:graphic></wp:anchor></w:drawing></w:r>')
        props = ('<w:jc w:val="center"/><w:pPrChange w:id="19" w:author="Sedge Editor" w:date="2026-09-21T08:00:00Z">'
                 '<w:pPr><w:jc w:val="left"/></w:pPr></w:pPrChange>') if markup else ''
        tokens = ['SedgeOpen', 'SedgeHost', 'SedgeClose', 'SedgeNear'] + (['SedgeFar'] if visible else [])
        body = para('SedgeOpen') + para(runs=run('SedgeHost') + drawing) + para('SedgeClose', props)
        assertions = [dict(type='same-page', version=1, markers=tokens)]
        frames = [('SedgeNear', 80, 96 if paragraph else 200)]
        if visible:
            frames.append(('SedgeFar', 60 + far_x, 180 + far_y))
        assertions += [dict(type='marker-region', marker=label, occurrence=1, page=1,
                            rect=[x, y, x + 120, y + 40]) for label, x, y in frames]
        add('group-paper-' + kind + '-' + edge, 'paragraphs',
            'Sedge authored group placement: ' + kind + ', ' + edge + ' (part of Docxodus #1558)', tokens, body,
            sect=paper, styles_xml=styles, assertions=assertions,
            namespaces_extra=f' xmlns:wps="{word}wordprocessingShape" xmlns:wpg="{word}wordprocessingGroup" xmlns:wpc="{word}wordprocessingCanvas"')
        for assertion in cases[-1]['assertions']:
            if assertion['type'] == 'marker-region':
                # Apply after add() supplies its stricter default to every region.
                assertion['tolerancePt'] = 0.1
        if markup:
            cases[-1]['profile']['review'] = 'markup'
        profile = dict(review='markup' if markup else 'final', comments='margin' if markup else 'hidden')
        if markup:
            profile.update(markupPresentation='word', commentColumnPlacement='balloons')
        cases[-1]['pdfCompanion'] = dict(profile=profile, pageSizePt=[612, 792],
            requiredTokens=dict(Counter(tokens + (['Formatted:', 'Centered'] if markup else []))), exactInventory=True,
            **({} if visible else dict(forbiddenTokens=['SedgeFar'])))


def resizing_offpaper_cases(add, cases):
    """Original Fir labels: resizing does not relocate a page-offset text box."""
    styles = (f'<w:styles xmlns:w="{W}"><w:docDefaults><w:rPrDefault><w:rPr>'
              '<w:rFonts w:ascii="Liberation Serif" w:hAnsi="Liberation Serif"/><w:sz w:val="22"/>'
              '</w:rPr></w:rPrDefault><w:pPrDefault><w:pPr>'
              '<w:spacing w:before="0" w:after="0" w:line="320" w:lineRule="exact"/>'
              '</w:pPr></w:pPrDefault></w:docDefaults></w:styles>')
    paper = ('<w:sectPr><w:pgSz w:w="12240" w:h="15840"/><w:pgMar w:top="1200" '
             'w:right="1200" w:bottom="1200" w:left="1200" w:header="240" w:footer="240"/></w:sectPr>')
    for fit in ('auto', 'percent'):
        for edge in ('right', 'bottom', 'visible-control', 'right-balloons'):
            x, y = (650, 160) if edge.startswith('right') else (60, 820 if edge == 'bottom' else 160)
            labels = ['FirWindowOne', 'FirWindowTwo', 'FirWindowThree']
            cx, cy = 160 * 12700, (16 if fit == 'auto' else 80) * 12700
            drawing = ('<w:r><w:drawing><wp:anchor distT="0" distB="0" distL="0" distR="0" simplePos="0" '
                       'relativeHeight="3" behindDoc="0" locked="0" layoutInCell="1" allowOverlap="1">'
                       '<wp:simplePos x="0" y="0"/>'
                       f'<wp:positionH relativeFrom="page"><wp:posOffset>{x * 12700}</wp:posOffset></wp:positionH>'
                       f'<wp:positionV relativeFrom="page"><wp:posOffset>{y * 12700}</wp:posOffset></wp:positionV>'
                       f'<wp:extent cx="{cx}" cy="{cy}"/><wp:wrapNone/><wp:docPr id="31" name="Fir resizing window"/>'
                       '<a:graphic><a:graphicData uri="http://schemas.microsoft.com/office/word/2010/wordprocessingShape">'
                       '<wps:wsp><wps:cNvSpPr txBox="1"/><wps:spPr><a:xfrm><a:off x="0" y="0"/>'
                       f'<a:ext cx="{cx}" cy="{cy}"/></a:xfrm><a:prstGeom prst="rect"><a:avLst/></a:prstGeom>'
                       '<a:noFill/><a:ln><a:noFill/></a:ln></wps:spPr><wps:txbx><w:txbxContent>'
                       + ''.join(para(label) for label in labels) + '</w:txbxContent></wps:txbx>'
                       '<wps:bodyPr lIns="0" tIns="0" rIns="0" bIns="0">'
                       + ('<a:spAutoFit/>' if fit == 'auto' else '')
                       + '</wps:bodyPr></wps:wsp></a:graphicData></a:graphic>'
                       + ('<wp14:sizeRelH relativeFrom="page"><wp14:pctWidth>20000</wp14:pctWidth></wp14:sizeRelH>' if fit == 'percent' else '')
                       + '</wp:anchor></w:drawing></w:r>')
            markup = edge == 'right-balloons'
            props = ('<w:jc w:val="center"/><w:pPrChange w:id="8" w:author="Fir Editor" w:date="2026-09-18T08:00:00Z">'
                     '<w:pPr><w:jc w:val="left"/></w:pPr></w:pPrChange>') if markup else ''
            visible = labels if edge == 'visible-control' else []
            tokens = ['FirOpening', 'FirHost', 'FirClosing'] + visible
            body = para('FirOpening') + para(runs=run('FirHost') + drawing) + para('FirClosing', props)
            assertions = [dict(type='same-page', version=1, markers=tokens)]
            add('resizing-offpaper-' + fit + '-' + edge, 'paragraphs',
                'Fir page-offset ' + fit + ' textbox: ' + edge + ' (part of Docxodus #1558)',
                tokens, body, sect=paper, styles_xml=styles, assertions=assertions,
                namespaces_extra=' xmlns:wps="http://schemas.microsoft.com/office/word/2010/wordprocessingShape" xmlns:wp14="http://schemas.microsoft.com/office/word/2010/wordprocessingDrawing"')
            if markup:
                cases[-1]['profile']['review'] = 'markup'
            companion = dict(profile=dict(review='markup' if markup else 'final', comments='margin' if markup else 'hidden'),
                             pageSizePt=[612, 792], requiredTokens=dict(Counter(tokens + (['Formatted:', 'Centered'] if markup else []))),
                             exactInventory=True)
            if markup:
                companion['profile'].update(markupPresentation='word', commentColumnPlacement='balloons')
            if not visible:
                companion['forbiddenTokens'] = labels
            cases[-1]['pdfCompanion'] = companion


def markup_paper_clip_cases(add, cases):
    """Original Elm labels distinguish source-paper clipping from balloon-sheet geometry."""
    styles = (f'<w:styles xmlns:w="{W}"><w:docDefaults><w:rPrDefault><w:rPr>'
              '<w:rFonts w:ascii="Liberation Serif" w:hAnsi="Liberation Serif"/><w:sz w:val="22"/>'
              '</w:rPr></w:rPrDefault><w:pPrDefault><w:pPr>'
              '<w:spacing w:before="0" w:after="0" w:line="320" w:lineRule="exact"/>'
              '</w:pPr></w:pPrDefault></w:docDefaults></w:styles>')
    paper = ('<w:sectPr><w:pgSz w:w="12240" w:h="15840"/><w:pgMar w:top="1200" '
             'w:right="1200" w:bottom="1200" w:left="1200"/></w:sectPr>')
    for kind, x, y, paragraph, formatting in [
        ('right', 650, 120, False, True), ('left', -190, 120, False, True),
        ('paragraph-foot', 0, 780, True, True), ('partial-foot', 60, 766, False, True),
        ('visible-control', 60, 240, False, True), ('right-control', 650, 120, False, False),
        ('paragraph-foot-control', 0, 780, True, False),
    ]:
        partial = kind == 'partial-foot'
        labels = ['ElmWindowOne', 'ElmWindowTwo', 'ElmWindowThree']
        box_text = ''.join(para(label, '<w:spacing w:before="320"/>' if partial and i == 1 else '')
                           for i, label in enumerate(labels))
        cx, cy = 150 * 12700, 80 * 12700
        drawing = ('<w:r><w:drawing><wp:anchor distT="0" distB="0" distL="0" distR="0" '
                   'simplePos="0" relativeHeight="2" behindDoc="0" locked="0" layoutInCell="1" allowOverlap="1">'
                   '<wp:simplePos x="0" y="0"/>'
                   f'<wp:positionH relativeFrom="{"column" if paragraph else "page"}"><wp:posOffset>{x * 12700}</wp:posOffset></wp:positionH>'
                   f'<wp:positionV relativeFrom="{"paragraph" if paragraph else "page"}"><wp:posOffset>{y * 12700}</wp:posOffset></wp:positionV>'
                   f'<wp:extent cx="{cx}" cy="{cy}"/><wp:wrapNone/><wp:docPr id="21" name="Elm window"/>'
                   '<wp:cNvGraphicFramePr/><a:graphic><a:graphicData uri="http://schemas.microsoft.com/office/word/2010/wordprocessingShape">'
                   '<wps:wsp xmlns:wps="http://schemas.microsoft.com/office/word/2010/wordprocessingShape"><wps:cNvSpPr txBox="1"/>'
                   f'<wps:spPr><a:xfrm><a:off x="0" y="0"/><a:ext cx="{cx}" cy="{cy}"/></a:xfrm>'
                   '<a:prstGeom prst="rect"><a:avLst/></a:prstGeom><a:noFill/><a:ln><a:noFill/></a:ln></wps:spPr>'
                   '<wps:txbx><w:txbxContent>' + box_text + '</w:txbxContent></wps:txbx>'
                   '<wps:bodyPr lIns="0" tIns="0" rIns="0" bIns="0"/>'
                   '</wps:wsp></a:graphicData></a:graphic></wp:anchor></w:drawing></w:r>')
        props = '<w:jc w:val="center"/>'
        if formatting:
            props += ('<w:pPrChange w:id="7" w:author="Elm Editor" w:date="2026-09-17T08:00:00Z">'
                      '<w:pPr><w:jc w:val="left"/></w:pPr></w:pPrChange>')
        visible = labels if kind == 'visible-control' else labels[:1] if partial else []
        tokens = ['ElmOpening', 'ElmHost', 'ElmClosing'] + visible
        body = para('ElmOpening') + para(runs=run('ElmHost') + drawing) + para('ElmClosing', props)
        assertions = [dict(type='marker-region', marker=label, occurrence=1, page=1,
                           rect=[60, 60 + i * 16, 552, 76 + i * 16])
                      for i, label in enumerate(tokens[:3])]
        assertions += [dict(type='marker-region', marker=label, occurrence=1, page=1,
                            rect=[60, y + i * 16, 210, y + (i + 1) * 16]) for i, label in enumerate(visible)]
        add('markup-paper-clip-' + kind, 'paragraphs',
            'Elm authored textbox paper boundary: ' + kind + ' (part of Docxodus #1558)',
            tokens, body, sect=paper, styles_xml=styles, assertions=assertions)
        if formatting:
            cases[-1]['profile']['review'] = 'markup'
        companion = dict(profile=dict(review='markup', comments='margin', markupPresentation='word',
                                     commentColumnPlacement='balloons'), pageSizePt=[612, 792],
                         requiredTokens=dict(Counter(tokens + (['Formatted:'] if formatting else []))))
        hidden = [label for label in labels if label not in visible]
        if hidden:
            companion['forbiddenTokens'] = hidden
        cases[-1]['pdfCompanion'] = companion


def offpaper_content_cases(add, cases):
    """Original Pawpaw and Wolfberry labels: the paper edge clips content placed wholly past it."""
    styles = (f'<w:styles xmlns:w="{W}"><w:docDefaults><w:rPrDefault><w:rPr>'
              '<w:rFonts w:ascii="Liberation Serif" w:hAnsi="Liberation Serif"/><w:sz w:val="22"/>'
              '</w:rPr></w:rPrDefault><w:pPrDefault><w:pPr>'
              '<w:spacing w:before="0" w:after="0" w:line="300" w:lineRule="exact"/>'
              '</w:pPr></w:pPrDefault></w:docDefaults></w:styles>')
    paper = ('<w:sectPr><w:pgSz w:w="12240" w:h="15840"/><w:pgMar w:top="1440" '
             'w:right="1440" w:bottom="1440" w:left="1440" w:header="720" w:footer="720"/></w:sectPr>')

    # A fixed 720pt grid at the 72pt margin of 612pt paper: the fifth column (492-642pt) crosses
    # the paper edge, the sixth (642-792pt) lies wholly past it (Docxodus #1733).
    grid = [1800, 2200, 2400, 2000, 3000, 3000]
    borders = ''.join(f'<w:{side} w:val="single" w:sz="4" w:space="0" w:color="345678"/>'
                      for side in ('top', 'left', 'bottom', 'right', 'insideH', 'insideV'))

    def cell(width, text, span=1):
        return (f'<w:tc><w:tcPr><w:tcW w:w="{width}" w:type="dxa"/>'
                + (f'<w:gridSpan w:val="{span}"/>' if span > 1 else '') + '</w:tcPr>' + para(text) + '</w:tc>')

    def row(labels, last=()):
        # The last row uses all six columns; with columns unused by every row, Word widens the rest.
        if len(last) == 1:
            tail = cell(grid[4] + grid[5], last[0], 2)
        else:
            tail = ''.join(cell(width, label) for width, label in zip(grid[4:], last))
        return ('<w:tr>' + ('' if last else '<w:trPr><w:gridAfter w:val="2"/></w:trPr>')
                + cell(grid[0], labels[0]) + cell(grid[1], labels[1]) + cell(grid[2] + grid[3], labels[2], 2)
                + tail + '</w:tr>')

    for kind in ('beyond', 'edge-control'):
        # The control's crossing cell spans the last two columns, so no cell lies wholly past the edge.
        last = ['PawpawChecked'] + (['PawpawSigned'] if kind == 'beyond' else [])
        rows = [[f'PawpawLine{n}', f'PawpawUnit{n}', f'PawpawCount{n}'] for n in (1, 2)]
        table = ('<w:tbl><w:tblPr>' + f'<w:tblW w:w="{sum(grid)}" w:type="dxa"/><w:tblBorders>{borders}</w:tblBorders>'
                 '<w:tblLayout w:type="fixed"/><w:tblCellMar><w:left w:w="0" w:type="dxa"/>'
                 '<w:right w:w="0" w:type="dxa"/></w:tblCellMar></w:tblPr><w:tblGrid>'
                 + ''.join(f'<w:gridCol w:w="{width}"/>' for width in grid) + '</w:tblGrid>'
                 + ''.join(row(labels) for labels in rows) + row(['PawpawTotal', 'PawpawAll', 'PawpawSum'], last) + '</w:tbl>')
        tokens = (['PawpawInventory'] + [label for labels in rows for label in labels]
                  + ['PawpawTotal', 'PawpawAll', 'PawpawSum', 'PawpawChecked', 'PawpawClosing'])
        add('offpaper-table-cell-' + kind, 'tables',
            'Pawpaw fixed table wider than the paper: ' + ('its last cell lies wholly past the edge'
                if kind == 'beyond' else 'control whose crossing cell spans that column') + '; the crossing cell prints (Docxodus #1733)',
            tokens, para('PawpawInventory') + table + para('PawpawClosing'), sect=paper, styles_xml=styles,
            assertions=[dict(type='marker-region', marker='PawpawChecked', occurrence=1, page=1, rect=[488, 87, 612, 160]),
                        dict(type='same-page', version=1, markers=['PawpawInventory', 'PawpawChecked', 'PawpawClosing'])])
        companion = dict(profile=dict(review='final', comments='hidden'), pageSizePt=[612, 792],
                         requiredTokens=dict(Counter(tokens)), exactInventory=True)
        if kind == 'beyond':
            companion['forbiddenTokens'] = ['PawpawSigned']
        cases[-1]['pdfCompanion'] = companion

    # Two linked fixed frames anchored to the first paragraph, 792pt below its top: both lie
    # wholly below 792pt paper. The control places them 144pt below it (Docxodus #1734).
    def frame(index, left, top, story):
        cx, cy = 216 * 12700, 72 * 12700
        return ('<w:r><w:drawing><wp:anchor distT="0" distB="0" distL="0" distR="0" simplePos="0" '
                f'relativeHeight="{index}" behindDoc="0" locked="0" layoutInCell="1" allowOverlap="1">'
                '<wp:simplePos x="0" y="0"/>'
                f'<wp:positionH relativeFrom="column"><wp:posOffset>{left * 12700}</wp:posOffset></wp:positionH>'
                f'<wp:positionV relativeFrom="paragraph"><wp:posOffset>{top * 12700}</wp:posOffset></wp:positionV>'
                f'<wp:extent cx="{cx}" cy="{cy}"/><wp:wrapNone/><wp:docPr id="{80 + index}" name="Wolfberry frame {index}"/>'
                '<a:graphic><a:graphicData uri="http://schemas.microsoft.com/office/word/2010/wordprocessingShape">'
                '<wps:wsp><wps:cNvSpPr txBox="1"/><wps:spPr><a:xfrm><a:off x="0" y="0"/>'
                f'<a:ext cx="{cx}" cy="{cy}"/></a:xfrm><a:prstGeom prst="rect"><a:avLst/></a:prstGeom>'
                '<a:noFill/><a:ln w="6350"><a:solidFill><a:srgbClr val="5A3E6B"/></a:solidFill></a:ln></wps:spPr>'
                + story + '<wps:bodyPr lIns="0" tIns="0" rIns="0" bIns="0"><a:noAutofit/></wps:bodyPr>'
                '</wps:wsp></a:graphicData></a:graphic></wp:anchor></w:drawing></w:r>')

    story = ['WolfberryGate', 'WolfberryDesk']
    content = '<wps:txbx id="85"><w:txbxContent>' + ''.join(para(label) for label in story) + '</w:txbxContent></wps:txbx>'
    for kind, top in (('below', 792), ('on-paper-control', 144)):
        visible = [] if kind == 'below' else story
        tokens = ['WolfberryNotes', 'WolfberryClosing'] + visible
        boxes = frame(1, 0, top, content) + frame(2, 230, top, '<wps:linkedTxbx id="85" seq="1"/>')
        assertions = [dict(type='same-page', version=1, markers=tokens)]
        if visible:
            assertions.append(dict(type='marker-region', marker='WolfberryGate', occurrence=1, page=1, rect=[68, 210, 290, 236]))
        add('offpaper-linked-story-' + kind, 'paragraphs',
            'Wolfberry linked text-box story ' + ('whose two frames lie wholly below the paper'
                if kind == 'below' else 'with both frames on the paper (control)') + ' (Docxodus #1734)',
            tokens, para(runs=boxes + run('WolfberryNotes')) + para('WolfberryClosing'), sect=paper, styles_xml=styles,
            assertions=assertions,
            namespaces_extra=' xmlns:wps="http://schemas.microsoft.com/office/word/2010/wordprocessingShape"')
        companion = dict(profile=dict(review='final', comments='hidden'), pageSizePt=[612, 792],
                         requiredTokens=dict(Counter(tokens)), exactInventory=True)
        if not visible:
            companion['forbiddenTokens'] = story
        cases[-1]['pdfCompanion'] = companion


def oversized_keep_next_cases(add):
    """Original Rowan inventories exercise an impossible keep without sharing renderer fixtures."""
    styles = (f'<w:styles xmlns:w="{W}"><w:docDefaults><w:rPrDefault><w:rPr>'
              '<w:rFonts w:ascii="Liberation Serif" w:hAnsi="Liberation Serif"/><w:sz w:val="22"/>'
              '</w:rPr></w:rPrDefault><w:pPrDefault><w:pPr>'
              '<w:spacing w:before="0" w:after="0" w:line="360" w:lineRule="exact"/>'
              '</w:pPr></w:pPrDefault></w:docDefaults><w:style w:type="paragraph" w:styleId="RowanKeep">'
              '<w:name w:val="Rowan Keep"/><w:pPr><w:keepNext/></w:pPr></w:style></w:styles>')
    paper = ('<w:sectPr><w:pgSz w:w="12240" w:h="15840"/><w:pgMar w:top="1440" '
             'w:right="1440" w:bottom="1440" w:left="1440"/></w:sectPr>')
    for kind, count, opening, first_page, closing_page in [
        ('direct', 65, 0, 1, 2), ('style', 65, 0, 1, 2), ('both', 65, 0, 1, 2),
        ('after-opening', 65, 7, 2, 3), ('boundary', 72, 0, 1, 3),
        ('fitting-control', 2, 34, 2, 2), ('no-keep-control', 2, 34, 1, 2),
    ]:
        labels = [f'RowanItem{i:03d}' for i in range(1, count + 1)]
        prelude = [f'RowanOpening{i:02d}' for i in range(1, opening + 1)]
        props = '<w:pStyle w:val="RowanKeep"/>' if kind == 'style' else (
            '' if kind == 'no-keep-control' else '<w:keepNext/>' + ('<w:keepLines/>' if kind == 'both' else ''))
        body = (para(runs='<w:r><w:br/></w:r>'.join(run(label) for label in prelude)) if opening else '')
        body += para(props=props, runs='<w:r><w:br/></w:r>'.join(run(label) for label in labels))
        body += para('RowanClosed')
        offset = opening if kind == 'no-keep-control' else 0
        assertions = [dict(type='marker-region', version=2, marker=label, occurrence=1,
                          page=first_page + i // 36,
                          rect=[72, 72 + (offset + i % 36) * 18, 540, 90 + (offset + i % 36) * 18])
                      for i, label in enumerate(labels)]
        assertions += [dict(type='marker-region', version=2, marker=label, occurrence=1,
                           page=1, rect=[72, 72 + i * 18, 540, 90 + i * 18]) for i, label in enumerate(prelude)]
        closing_row = 0 if kind in ('boundary', 'no-keep-control') else count % 36
        assertions.append(dict(type='marker-region', version=2, marker='RowanClosed', occurrence=1,
                               page=closing_page, rect=[72, 72 + closing_row * 18, 540, 90 + closing_row * 18]))
        add(f'oversized-keep-next-{kind}', 'paragraphs',
            f'Rowan {kind}: {count} exact-spaced lines after {opening} opening lines (part of Docxodus #1558)',
            prelude + labels + ['RowanClosed'], body, sect=paper, styles_xml=styles, assertions=assertions)


def block_content_height_cases(add):
    """Original Fern labels and bitmap; dimensions differ from the renderer's regression fixtures."""
    styles = (f'<w:styles xmlns:w="{W}"><w:docDefaults><w:rPrDefault><w:rPr>'
              '<w:rFonts w:ascii="Liberation Serif" w:hAnsi="Liberation Serif"/><w:sz w:val="22"/>'
              '</w:rPr></w:rPrDefault><w:pPrDefault><w:pPr>'
              '<w:widowControl w:val="0"/><w:spacing w:before="0" w:after="0" w:line="240" w:lineRule="auto"/>'
              '</w:pPr></w:pPrDefault></w:docDefaults></w:styles>')
    paper = ('<w:sectPr><w:pgSz w:w="12240" w:h="15840"/><w:pgMar w:top="1440" '
             'w:right="1440" w:bottom="1440" w:left="1440"/></w:sectPr>')
    settings = (f'<w:settings xmlns:w="{W}"><w:compat><w:compatSetting w:name="compatibilityMode" '
                'w:uri="http://schemas.microsoft.com/office/word" w:val="15"/></w:compat></w:settings>')
    for multiple in (1, 1.15, 2):
        extent = 85 * 12700
        picture = ('<w:r><w:drawing><wp:inline distT="0" distB="0" distL="0" distR="0">'
                   f'<wp:extent cx="{extent}" cy="{extent}"/><wp:docPr id="51" name="Fern tile"/>'
                   '<a:graphic><a:graphicData uri="http://schemas.openxmlformats.org/drawingml/2006/picture">'
                   '<pic:pic><pic:nvPicPr><pic:cNvPr id="51" name="Fern tile"/><pic:cNvPicPr/></pic:nvPicPr>'
                   '<pic:blipFill><a:blip r:embed="rFern"/><a:stretch><a:fillRect/></a:stretch></pic:blipFill>'
                   f'<pic:spPr><a:xfrm><a:off x="0" y="0"/><a:ext cx="{extent}" cy="{extent}"/></a:xfrm>'
                   '<a:prstGeom prst="rect"><a:avLst/></a:prstGeom></pic:spPr></pic:pic></a:graphicData></a:graphic>'
                   '</wp:inline></w:drawing></w:r>')
        end_top = 72 + 85 + 12.65 * multiple
        key = f'{multiple:g}'.replace('.', '-')
        add(f'block-content-height-picture-{key}', 'images',
            f'Fern picture-only paragraph at {multiple:g} natural-line spacing (Docxodus #1568)',
            ['FernAbove', 'FernBelow'], para('FernAbove') + para(
                props=f'<w:spacing w:before="0" w:after="0" w:line="{round(240 * multiple)}" w:lineRule="auto"/>',
                runs=picture) + para('FernBelow'), sect=paper, styles_xml=styles,
            extra_parts={'word/settings.xml': settings, 'word/media/fern.png': png(12, 12,
                lambda x, y: (42, 112, 74) if (x + y) % 4 else (230, 196, 96))},
            relations_extra=[('rFern', 'image', 'media/fern.png')],
            assertions=[dict(type='marker-region', marker='FernBelow', occurrence=1, page=1,
                             rect=[72, end_top - .7, 180, end_top + 13.5])] + [
                dict(type='color-reference-geometry', version=1, page=1, rgb=rgb,
                     tolerancePt=1.5, coverageTolerance=.08) for rgb in ([42, 112, 74], [230, 196, 96])])
    for kind, top, bottom, border, count, lines in [
            ('no-margin-control', 0, 0, 0, 5, 1), ('top-margin', 4, 0, 0, 5, 1),
            ('both-margins', 4, 7, 0, 5, 1), ('border-margins', 4, 7, 1.5, 5, 1),
            ('continuation', 4, 7, 1.5, 22, 1), ('tall-content-control', 4, 7, 0, 5, 3)]:
        labels, rows = [], []
        for row in range(count):
            cells = []
            for column in ('A', 'B'):
                texts = [f'Fern{row + 1:02d}{column}{line + 1}' for line in range(lines)]
                labels.extend(texts)
                cells.append('<w:tc><w:tcPr><w:tcW w:type="dxa" w:w="3600"/></w:tcPr>'
                             + ''.join(para(text) for text in texts) + '</w:tc>')
            rows.append('<w:tr><w:trPr><w:trHeight w:val="560" w:hRule="atLeast"/></w:trPr>'
                        + ''.join(cells) + '</w:tr>')
        borders = ('<w:tblBorders>' + ''.join(f'<w:{side} w:val="single" w:sz="{round(border * 8)}" w:color="326446"/>'
                   for side in ('top', 'left', 'bottom', 'right', 'insideH', 'insideV')) + '</w:tblBorders>') if border else ''
        table = ('<w:tbl><w:tblPr><w:tblW w:type="dxa" w:w="7200"/>' + borders
                 + '<w:tblLayout w:type="fixed"/><w:tblCellMar>'
                 + f'<w:top w:type="dxa" w:w="{top * 20}"/><w:left w:type="dxa" w:w="80"/>'
                 + f'<w:bottom w:type="dxa" w:w="{bottom * 20}"/><w:right w:type="dxa" w:w="80"/>'
                 + '</w:tblCellMar></w:tblPr><w:tblGrid><w:gridCol w:w="3600"/><w:gridCol w:w="3600"/></w:tblGrid>'
                 + ''.join(rows) + '</w:tbl>')
        pitch = max(28, lines * 12.65) + top + bottom + border
        third_top = 72 + top + border + 2 * pitch
        assertions = [dict(type='marker-region', marker='Fern03A1', occurrence=1, page=1,
                           rect=[72, third_top - .7, 180, third_top + 14])]
        if kind == 'continuation':
            # Sixteen rows do not fit the 648pt band once outer borders are included.
            last_top = 72 + top + border + 6 * pitch
            assertions.append(dict(type='marker-region', marker='Fern22A1', occurrence=1, page=2,
                                   rect=[72, last_top - .7, 180, last_top + 14]))
        add(f'block-content-height-row-{kind}', 'tables', f'Fern minimum row with {kind} (Docxodus #1568)',
            labels + ['FernComplete'], table + para('FernComplete'), sect=paper, styles_xml=styles,
            extra_parts={'word/settings.xml': settings}, assertions=assertions)

def preset_polygon_cases(add):
    """Original Elder drawings: page-positioned geometry with independent dimensions and labels."""
    wps = 'http://schemas.microsoft.com/office/word/2010/wordprocessingShape'
    wpg = 'http://schemas.microsoft.com/office/word/2010/wordprocessingGroup'
    namespaces = f' xmlns:wps="{wps}" xmlns:wpg="{wpg}"'
    styles = (f'<w:styles xmlns:w="{W}"><w:docDefaults><w:rPrDefault><w:rPr>'
              '<w:rFonts w:ascii="Liberation Serif" w:hAnsi="Liberation Serif"/><w:sz w:val="22"/>'
              '</w:rPr></w:rPrDefault><w:pPrDefault><w:pPr><w:spacing w:before="0" w:after="0" '
              'w:line="240" w:lineRule="auto"/></w:pPr></w:pPrDefault></w:docDefaults></w:styles>')
    paper = ('<w:sectPr><w:pgSz w:w="12240" w:h="15840"/><w:pgMar w:top="1440" '
             'w:right="1440" w:bottom="1440" w:left="1440"/></w:sectPr>')

    def shape(preset, guides=(), flip=False, x=0, y=0, width=73 * 12700, height=41 * 12700, color='2E7B73'):
        adjustments = ''.join(f'<a:gd name="{name}" fmla="val {value}"/>' for name, value in guides)
        return ('<wps:wsp><wps:cNvSpPr/><wps:spPr>'
                f'<a:xfrm flipH="{int(flip)}"><a:off x="{x}" y="{y}"/><a:ext cx="{width}" cy="{height}"/></a:xfrm>'
                f'<a:prstGeom prst="{preset}"><a:avLst>{adjustments}</a:avLst></a:prstGeom>'
                + (f'<a:solidFill><a:srgbClr val="{color}"/></a:solidFill>' if color else '<a:noFill/>')
                + '<a:ln><a:noFill/></a:ln></wps:spPr><wps:bodyPr/></wps:wsp>')

    for key, preset, guides, flip in [
            ('triangle', 'triangle', (), False), ('triangle-adjusted', 'triangle', (('adj', 30000),), False),
            ('triangle-flipped', 'triangle', (('adj', 30000),), True), ('star', 'star5', (), False),
            ('star-adjusted', 'star5', (('adj', 14500),), False),
            ('star-factors', 'star5', (('adj', 19098), ('hf', 98000), ('vf', 107000)), False),
            ('group', None, (), False), ('nested-group', None, (), False), ('rectangle-control', 'rect', (), False)]:
        width, height = (180, 70) if preset is None else (73, 41)
        if preset is None:
            # Unequal 1/2 and 1/3 scales, with a translated child coordinate system.
            ox, oy = (0, 0) if key == 'nested-group' else (7000, 9000)
            children = shape('triangle', (('adj', 30000),), x=ox, y=oy, width=146 * 12700, height=123 * 12700)
            children += shape('star5', x=ox + 180 * 12700, y=oy + 60 * 12700,
                              width=146 * 12700, height=123 * 12700, color='B46A3E')
            # Keep the authored group extents explicit; native import otherwise fits painted children.
            children += shape('rect', x=ox, y=oy, width=360 * 12700, height=210 * 12700, color=None)
            if key == 'nested-group':
                children = ('<wpg:grpSp><wpg:cNvGrpSpPr/><wpg:grpSpPr><a:xfrm><a:off x="7000" y="9000"/>'
                            f'<a:ext cx="{360 * 12700}" cy="{210 * 12700}"/><a:chOff x="0" y="0"/>'
                            f'<a:chExt cx="{360 * 12700}" cy="{210 * 12700}"/></a:xfrm></wpg:grpSpPr>'
                            + children + '</wpg:grpSp>')
            content = ('<wpg:wgp><wpg:cNvGrpSpPr/><wpg:grpSpPr><a:xfrm><a:off x="0" y="0"/>'
                       f'<a:ext cx="{width * 12700}" cy="{height * 12700}"/><a:chOff x="7000" y="9000"/>'
                       f'<a:chExt cx="{360 * 12700}" cy="{210 * 12700}"/></a:xfrm></wpg:grpSpPr>'
                       + children + '</wpg:wgp>')
        else:
            content = shape(preset, guides, flip)
        drawing = ('<w:r><w:drawing><wp:anchor distT="0" distB="0" distL="0" distR="0" simplePos="0" '
                   'relativeHeight="3" behindDoc="0" locked="0" layoutInCell="1" allowOverlap="1">'
                   '<wp:simplePos x="0" y="0"/><wp:positionH relativeFrom="page"><wp:posOffset>1143000</wp:posOffset></wp:positionH>'
                   '<wp:positionV relativeFrom="page"><wp:posOffset>1828800</wp:posOffset></wp:positionV>'
                   f'<wp:extent cx="{width * 12700}" cy="{height * 12700}"/><wp:wrapNone/><wp:docPr id="63" name="Elder geometry"/>'
                   f'<a:graphic><a:graphicData uri="{wpg if preset is None else wps}">{content}</a:graphicData></a:graphic>'
                   '</wp:anchor></w:drawing></w:r>')
        colors = [[46, 123, 115]] + ([[180, 106, 62]] if preset is None else [])
        add('preset-polygon-' + key, 'images', 'Elder ' + key + ' geometry (part of Docxodus #1554)',
            ['ElderBefore', 'ElderAnchor', 'ElderAfter'], para('ElderBefore') + para(runs=run('ElderAnchor') + drawing)
            + para('ElderAfter'), sect=paper, styles_xml=styles, namespaces_extra=namespaces,
            assertions=[dict(type='color-reference-geometry', version=1, page=1, rgb=rgb,
                             tolerancePt=1.5, coverageTolerance=.08) for rgb in colors])



def custom_path_cases(add):
    """Original Willow geometry, distinct from renderer regressions in dimensions and coordinates."""
    wps = 'http://schemas.microsoft.com/office/word/2010/wordprocessingShape'
    wpg = 'http://schemas.microsoft.com/office/word/2010/wordprocessingGroup'
    styles = (f'<w:styles xmlns:w="{W}"><w:docDefaults><w:rPrDefault><w:rPr>'
              '<w:rFonts w:ascii="Liberation Serif" w:hAnsi="Liberation Serif"/><w:sz w:val="22"/>'
              '</w:rPr></w:rPrDefault><w:pPrDefault><w:pPr><w:spacing w:before="0" w:after="0" '
              'w:line="240" w:lineRule="auto"/></w:pPr></w:pPrDefault></w:docDefaults></w:styles>')
    paper = ('<w:sectPr><w:pgSz w:w="12240" w:h="15840"/><w:pgMar w:top="1440" '
             'w:right="1440" w:bottom="1440" w:left="1440"/></w:sectPr>')

    def point(x, y):
        return f'<a:pt x="{x}" y="{y}"/>'

    def commands(name, *points):
        return f'<a:{name}>' + ''.join(point(*p) for p in points) + f'</a:{name}>'

    def contour(points):
        return commands('moveTo', points[0]) + ''.join(commands('lnTo', p) for p in points[1:]) + '<a:close/>'

    def path(value, attrs='stroke="0"', width=600, height=400):
        return f'<a:path w="{width}" h="{height}" {attrs}>{value}</a:path>'

    triangle = contour([(50, 350), (210, 30), (550, 350)])
    quadratic = commands('moveTo', (50, 300)) + commands('quadBezTo', (300, -120), (550, 300))
    quadratic += commands('lnTo', (550, 350)) + commands('lnTo', (50, 350)) + '<a:close/>'
    cubic = commands('moveTo', (50, 320)) + commands('cubicBezTo', (75, 20), (490, 50), (550, 320))
    cubic += commands('lnTo', (50, 320)) + '<a:close/>'
    outer = contour([(40, 40), (560, 40), (560, 360), (40, 360)])
    inner = [(180, 130), (180, 270), (420, 270), (420, 130)]
    variants = {
        'polygon': path(triangle), 'quadratic': path(quadratic), 'cubic': path(cubic),
        'open-stroke': path(commands('moveTo', (50, 80)) + commands('lnTo', (550, 320)), 'fill="none"'),
        'hole': path(outer + contour(inner)), 'same-winding-hole': path(outer + contour(list(reversed(inner)))),
        'multiple': path(triangle) + path(commands('moveTo', (100, 400)) + commands('lnTo', (1100, 400)),
                                        'fill="none"', 1200, 800),
        'flipped': path(triangle), 'group': path(triangle),
        'invisible-control': path(triangle, 'fill="none" stroke="false"'), 'rectangle-control': None,
    }

    def shape(paths, x=0, y=0, width=113, height=67, flip=False, color='306690'):
        geometry = ('<a:prstGeom prst="rect"><a:avLst/></a:prstGeom>' if paths is None else
                    '<a:custGeom><a:avLst/><a:gdLst/><a:ahLst/><a:cxnLst/>'
                    '<a:rect l="0" t="0" r="r" b="b"/><a:pathLst>' + paths + '</a:pathLst></a:custGeom>')
        return ('<wps:wsp><wps:cNvSpPr/><wps:spPr>'
                f'<a:xfrm flipH="{int(flip)}" flipV="{int(flip)}"><a:off x="{x}" y="{y}"/>'
                f'<a:ext cx="{width * 12700}" cy="{height * 12700}"/></a:xfrm>' + geometry
                + (f'<a:solidFill><a:srgbClr val="{color}"/></a:solidFill>' if color else '<a:noFill/>')
                + ('<a:ln w="19050"><a:solidFill><a:srgbClr val="BA603A"/></a:solidFill></a:ln>'
                   if color and paths is not None else '<a:ln><a:noFill/></a:ln>')
                + '</wps:spPr><wps:bodyPr/></wps:wsp>')

    for key, paths in variants.items():
        grouped = key == 'group'
        width, height = (240, 100) if grouped else (113, 67)
        content = shape(paths, flip=key == 'flipped')
        if grouped:
            # Translated, unequally scaled child coordinates. The transparent frame prevents
            # native import from replacing the declared child space with occupied bounds.
            children = shape(path(triangle), x=6000, y=8000, width=226, height=201)
            children += shape(path(cubic), x=6000 + 250 * 12700, y=8000 + 90 * 12700,
                              width=200, height=180, color='BA603A')
            children += shape(None, x=6000, y=8000, width=480, height=300, color=None)
            content = ('<wpg:wgp><wpg:cNvGrpSpPr/><wpg:grpSpPr><a:xfrm><a:off x="0" y="0"/>'
                       f'<a:ext cx="{width * 12700}" cy="{height * 12700}"/><a:chOff x="6000" y="8000"/>'
                       f'<a:chExt cx="{480 * 12700}" cy="{300 * 12700}"/></a:xfrm></wpg:grpSpPr>'
                       + children + '</wpg:wgp>')
        drawing = ('<w:r><w:drawing><wp:anchor distT="0" distB="0" distL="0" distR="0" simplePos="0" '
                   'relativeHeight="7" behindDoc="0" locked="0" layoutInCell="1" allowOverlap="1">'
                   '<wp:simplePos x="0" y="0"/><wp:positionH relativeFrom="page"><wp:posOffset>1346200</wp:posOffset></wp:positionH>'
                   '<wp:positionV relativeFrom="page"><wp:posOffset>2133600</wp:posOffset></wp:positionV>'
                   f'<wp:extent cx="{width * 12700}" cy="{height * 12700}"/><wp:wrapNone/><wp:docPr id="79" name="Willow paths"/>'
                   f'<a:graphic><a:graphicData uri="{wpg if grouped else wps}">{content}</a:graphicData></a:graphic>'
                   '</wp:anchor></w:drawing></w:r>')
        colors = [] if key == 'invisible-control' else [[186, 96, 58]] if key == 'open-stroke' else [[48, 102, 144]]
        if key in ('multiple', 'group'):
            colors.append([186, 96, 58])
        add('custom-path-' + key, 'images', 'Willow ' + key + ' literal custom path (part of Docxodus #1554)',
            ['WillowBefore', 'WillowAnchor', 'WillowAfter'], para('WillowBefore')
            + para(runs=run('WillowAnchor') + drawing) + para('WillowAfter'), sect=paper, styles_xml=styles,
            namespaces_extra=f' xmlns:wps="{wps}" xmlns:wpg="{wpg}"',
            assertions=[dict(type='color-reference-geometry', version=1, page=1, rgb=rgb,
                             tolerancePt=1.5, coverageTolerance=.08) for rgb in colors])


def vml_line_cases(add):
    """Original Hazel labels and independently chosen endpoint dimensions."""
    styles = (f'<w:styles xmlns:w="{W}"><w:docDefaults><w:rPrDefault><w:rPr>'
              '<w:rFonts w:ascii="Liberation Serif" w:hAnsi="Liberation Serif"/><w:sz w:val="22"/>'
              '</w:rPr></w:rPrDefault><w:pPrDefault><w:pPr><w:spacing w:before="0" w:after="0" '
              'w:line="240" w:lineRule="auto"/></w:pPr></w:pPrDefault></w:docDefaults></w:styles>')
    paper = ('<w:sectPr><w:pgSz w:w="12240" w:h="15840"/><w:pgMar w:top="1440" '
             'w:right="1440" w:bottom="1440" w:left="1440"/></w:sectPr>')
    for key, start, end, mixed, paint in [
            ('horizontal', '0,0', '83pt,0', True, True),
            ('horizontal-alone', '0,0', '83pt,0', False, True),
            ('vertical', '0,0', '0,47pt', True, True),
            ('vertical-alone', '0,0', '0,47pt', False, True),
            ('diagonal', '0,0', '83pt,29pt', True, True),
            ('positive-origin', '7pt,11pt', '90pt,40pt', True, True),
            ('unitless', '0,0', '76,40', True, True),
            ('hidden-stroke', '0,0', '83pt,29pt', True, False),
            ('text-control', None, None, True, False)]:
        drawing = '' if start is None else ('<w:r><w:pict>'
            f'<v:line from="{start}" to="{end}" strokecolor="#267C71" strokeweight="1.5pt" '
            f'stroked="{"t" if paint else "f"}"/></w:pict></w:r>')
        labels = ['HazelBefore'] + (['HazelAnchor', 'HazelTail'] if mixed else []) + ['HazelAfter']
        middle = run('HazelAnchor ' if start is None else 'HazelAnchor') + drawing + run('HazelTail') if mixed else drawing
        assertions = [dict(type='marker-reference-position', version=1, marker=label, tolerancePt=1.5)
                      for label in labels]
        if paint:
            assertions.append(dict(type='color-reference-geometry', version=1, page=1, rgb=[38, 124, 113],
                                   tolerancePt=1.5, coverageTolerance=.08))
            assertions.append(dict(type='colored-rule-widths', version=1, page=1, rgb=[38, 124, 113],
                                   widthsPt=[1.5], tolerancePt=.01))
        add('vml-line-' + key, 'images', 'Hazel ' + key + ' inline VML line (part of Docxodus #1554)',
            labels, para('HazelBefore') + para(runs=middle) + para('HazelAfter'), sect=paper, styles_xml=styles,
            namespaces_extra=' xmlns:v="urn:schemas-microsoft-com:vml"', assertions=assertions)

def plain_math_cases(add, cases):
    """Original Maple operands; source topology is independent of native font substitution."""
    m = 'http://schemas.openxmlformats.org/officeDocument/2006/math'
    term = lambda text: '<m:r><m:t>' + text + '</m:t></m:r>'
    formulas = {
        'fraction': ('<m:f><m:num>' + term('27.5') + '</m:num><m:den>' + term('9') + '</m:den></m:f>',
                     ['27.5', '9'], ['mfrac', ['mn', '27.5'], ['mn', '9']]),
        'root': ('<m:rad><m:radPr><m:degHide m:val="1"/></m:radPr><m:deg/><m:e>' + term('64') + '</m:e></m:rad>',
                 ['√64'], ['msqrt', ['mn', '64']]),
        'indexed': ('<m:rad><m:deg>' + term('3') + '</m:deg><m:e>' + term('125') + '</m:e></m:rad>',
                    ['3', '√125'], ['mroot', ['mn', '125'], ['mn', '3']]),
    }
    styles = (f'<w:styles xmlns:w="{W}"><w:docDefaults><w:rPrDefault><w:rPr>'
              '<w:rFonts w:ascii="Liberation Serif" w:hAnsi="Liberation Serif"/><w:sz w:val="24"/>'
              '</w:rPr></w:rPrDefault><w:pPrDefault><w:pPr><w:spacing w:before="0" w:after="0" '
              'w:line="240" w:lineRule="auto"/></w:pPr></w:pPrDefault></w:docDefaults></w:styles>')
    settings = (f'<w:settings xmlns:w="{W}" xmlns:m="{m}"><m:mathPr>'
                '<m:mathFont m:val="DejaVu Serif"/></m:mathPr></w:settings>')
    for kind, (formula, operands, tree) in formulas.items():
        for display in (False, True):
            expression = '<m:oMath>' + formula + '</m:oMath>'
            if display: expression = '<m:oMathPara>' + expression + '</m:oMathPara>'
            add('plain-math-' + kind + ('-display' if display else '-inline'), 'paragraphs',
                'Maple ' + kind + ' operands and equation structure (part of Docxodus #1554)',
                ['MapleBegin', *operands, 'MapleEnd'], para('MapleBegin') + para(runs=expression) + para('MapleEnd'),
                styles_xml=styles, namespaces_extra=f' xmlns:m="{m}"', extra_parts={'word/settings.xml': settings},
                assertions=[{'type': 'same-page', 'version': 1, 'markers': ['MapleBegin', *operands, 'MapleEnd']},
                            {'type': 'required-font-family', 'version': 1, 'family': 'DejaVu Serif'}])
            cases[-1]['fonts'].append('DejaVu Serif')
            cases[-1]['htmlAssertions'] = [{'type': 'math-expression', 'version': 1, 'marker': 'MapleFormula',
                                           'display': 'block' if display else 'inline', 'tree': tree}]
    # Docxodus #1710: the settings Word writes into every document it saves, each at the value it has when
    # absent, so Word draws these exactly as the fraction cases above, which are their controls.
    word_settings = settings.replace('</m:mathPr>', '<m:brkBin m:val="before"/><m:brkBinSub m:val="--"/>'
        '<m:smallFrac m:val="0"/><m:dispDef/><m:lMargin m:val="0"/><m:rMargin m:val="0"/>'
        '<m:defJc m:val="centerGroup"/><m:wrapIndent m:val="1440"/><m:intLim m:val="subSup"/>'
        '<m:naryLim m:val="undOvr"/></m:mathPr>')
    formula, operands, tree = formulas['fraction']
    for display in (False, True):
        expression = '<m:oMath>' + formula + '</m:oMath>'
        if display: expression = '<m:oMathPara>' + expression + '</m:oMathPara>'
        add('plain-math-word-settings-' + ('display' if display else 'inline'), 'paragraphs',
            'Maple fraction under the math settings Word saves by default (Docxodus #1710)',
            ['MapleBegin', *operands, 'MapleEnd'], para('MapleBegin') + para(runs=expression) + para('MapleEnd'),
            styles_xml=styles, namespaces_extra=f' xmlns:m="{m}"', extra_parts={'word/settings.xml': word_settings},
            assertions=[{'type': 'same-page', 'version': 1, 'markers': ['MapleBegin', *operands, 'MapleEnd']},
                        {'type': 'required-font-family', 'version': 1, 'family': 'DejaVu Serif'}])
        cases[-1]['fonts'].append('DejaVu Serif')
        cases[-1]['htmlAssertions'] = [{'type': 'math-expression', 'version': 1, 'marker': 'MapleFormula',
                                       'display': 'block' if display else 'inline', 'tree': tree}]
    for kind, text in [('fraction', 'MaplePlain 27.5 / 9'), ('root', 'MaplePlain root 64 index 3')]:
        add('plain-math-' + kind + '-prose-control', 'paragraphs', 'Ordinary Maple prose without an equation',
            ['MapleBegin', text, 'MapleEnd'], para('MapleBegin') + para(text) + para('MapleEnd'), styles_xml=styles,
            assertions=[{'type': 'same-page', 'version': 1, 'markers': ['MapleBegin', 'MaplePlain', 'MapleEnd']}])


def spaced_math_cases(add, cases):
    """A display equation whose math text holds spaces (Docxodus #1705). Word's gallery Taylor expansion
    sets its condition after a plain-style run of two spaces, and Word draws each space at the math
    font's space width; Docxodus turned any equation holding one into a [MATH] placeholder, so its
    operands never reached the PDF. The control holds an operator in that run instead, which Docxodus
    already drew. Original Yarrow labels; the operands are those of the plain Maple fraction."""
    m = 'http://schemas.openxmlformats.org/officeDocument/2006/math'
    styles = (f'<w:styles xmlns:w="{W}"><w:docDefaults><w:rPrDefault><w:rPr>'
              '<w:rFonts w:ascii="Liberation Serif" w:hAnsi="Liberation Serif"/><w:sz w:val="24"/>'
              '</w:rPr></w:rPrDefault><w:pPrDefault><w:pPr><w:spacing w:before="0" w:after="0" '
              'w:line="240" w:lineRule="auto"/></w:pPr></w:pPrDefault></w:docDefaults></w:styles>')
    settings = (f'<w:settings xmlns:w="{W}" xmlns:m="{m}"><m:mathPr>'
                '<m:mathFont m:val="DejaVu Serif"/></m:mathPr></w:settings>')
    for control, middle, operands in ((False, '  ', ['27.5', '9']), (True, '+', ['27.5', '+', '9'])):
        formula = ('<m:r><m:t>27.5</m:t></m:r><m:r><m:rPr><m:sty m:val="p"/></m:rPr>'
                   f'<m:t xml:space="preserve">{middle}</m:t></m:r><m:r><m:t>9</m:t></m:r>')
        add('spaced-math-display' + ('-control' if control else ''), 'paragraphs',
            'Yarrow display equation with ' + ('an operator (control)' if control else 'a plain run of two spaces')
            + ' between its operands (Docxodus #1705)',
            ['YarrowBegin', *operands, 'YarrowEnd'],
            para('YarrowBegin') + para(runs='<m:oMathPara><m:oMath>' + formula + '</m:oMath></m:oMathPara>') + para('YarrowEnd'),
            styles_xml=styles, namespaces_extra=f' xmlns:m="{m}"', extra_parts={'word/settings.xml': settings},
            assertions=[{'type': 'same-page', 'version': 1, 'markers': ['YarrowBegin', *operands, 'YarrowEnd']},
                        {'type': 'required-font-family', 'version': 1, 'family': 'DejaVu Serif'}])
        cases[-1]['fonts'].append('DejaVu Serif')


# Word 2024 marker boxes (page, rect in points) for the tall-row cases, from its own PDF of each input.
TALL_ROW_WORD = {
    'aligned-tall-row-center': {'SorrelLine001': (1, [72.744, 84.263, 136.423, 96.485]), 'SorrelRight': (1, [306.77, 390.293, 358.183, 402.515]), 'SorrelLine070': (2, [72.744, 276.293, 136.423, 288.515]), 'SorrelClosing': (2, [72.024, 288.773, 133.208, 300.995])},
    'aligned-tall-row-top-control': {'SorrelLine001': (1, [72.744, 84.263, 136.423, 96.485]), 'SorrelRight': (1, [306.77, 84.263, 358.183, 96.485]), 'SorrelLine070': (2, [72.744, 276.293, 136.423, 288.515]), 'SorrelClosing': (2, [72.024, 288.773, 133.208, 300.995])},
    'minimum-row-content-auto-control': {'SorrelOpening': (1, [72.024, 71.783, 136.917, 84.005]), 'SorrelLine001': (2, [72.744, 72.263, 136.423, 84.485]), 'SorrelLine070': (3, [72.744, 264.293, 136.423, 276.515]), 'SorrelClosing': (3, [72.024, 276.773, 133.208, 288.995])},
    'minimum-row-content': {'SorrelOpening': (1, [72.024, 71.783, 136.917, 84.005]), 'SorrelLine001': (2, [72.744, 72.263, 136.423, 84.485]), 'SorrelLine070': (3, [72.744, 264.293, 136.423, 276.515]), 'SorrelClosing': (4, [72.024, 71.783, 133.208, 84.005])},
    'minimum-row-oversized-exact-control': {'SorrelOpening': (1, [72.024, 71.783, 136.917, 84.005]), 'SorrelLeft': (2, [72.744, 72.263, 118.019, 84.485]), 'SorrelRight': (2, [306.77, 72.263, 358.183, 84.485]), 'SorrelClosing': (3, [72.024, 71.783, 133.208, 84.005])},
    'minimum-row-oversized': {'SorrelOpening': (1, [72.024, 71.783, 136.917, 84.005]), 'SorrelLeft': (2, [72.744, 72.263, 118.019, 84.485]), 'SorrelRight': (2, [306.77, 72.263, 358.183, 84.485]), 'SorrelClosing': (3, [72.024, 71.783, 133.208, 84.005])},
}


def tall_row_cases(add):
    """Original Sorrel rows taller than a page; each reproducer has a one-difference control (Docxodus #1558)."""
    styles = (f'<w:styles xmlns:w="{W}"><w:docDefaults><w:rPrDefault><w:rPr>'
              '<w:rFonts w:ascii="Liberation Serif" w:hAnsi="Liberation Serif" w:cs="Liberation Serif"/>'
              '<w:sz w:val="22"/></w:rPr></w:rPrDefault><w:pPrDefault><w:pPr>'
              '<w:spacing w:before="0" w:after="0" w:line="240" w:lineRule="exact"/>'
              '</w:pPr></w:pPrDefault></w:docDefaults></w:styles>')
    paper = ('<w:sectPr><w:pgSz w:w="12240" w:h="15840"/><w:pgMar w:top="1440" w:right="1440" '
             'w:bottom="1440" w:left="1440" w:header="720" w:footer="720" w:gutter="0"/></w:sectPr>')
    edges = ''.join(f'<w:{side} w:val="single" w:sz="4" w:color="205080"/>'
                    for side in ('top', 'left', 'bottom', 'right', 'insideV'))

    def table(cells, height=''):
        grid = ''.join(f'<w:gridCol w:w="{9360 // len(cells)}"/>' for _ in cells)
        return (f'<w:tbl><w:tblPr><w:tblW w:w="9360" w:type="dxa"/><w:tblBorders>{edges}</w:tblBorders>'
                f'<w:tblLayout w:type="fixed"/></w:tblPr><w:tblGrid>{grid}</w:tblGrid><w:tr><w:trPr>{height}</w:trPr>'
                + ''.join(f'<w:tc><w:tcPr><w:tcW w:w="{9360 // len(cells)}" w:type="dxa"/>{props}</w:tcPr>{content}</w:tc>'
                          for props, content in cells) + '</w:tr></w:tbl>')

    lines = [f'SorrelLine{i:03d}' for i in range(1, 71)]
    tall = para(runs='<w:r><w:br/></w:r>'.join(run(label) for label in lines))
    cases = {
        # A minimum taller than the page: Word ends the row at the body foot; exact runs to the paper edge.
        'minimum-row-oversized': ('<w:trHeight w:val="16000"/>', [('', para('SorrelLeft')), ('', para('SorrelRight'))]),
        'minimum-row-oversized-exact-control': ('<w:trHeight w:val="16000" w:hRule="exact"/>',
                                                [('', para('SorrelLeft')), ('', para('SorrelRight'))]),
        # Content taller than the page in a minimum-height row: each page's part keeps the capped minimum.
        'minimum-row-content': ('<w:cantSplit/><w:trHeight w:val="15000"/>', [('', tall)]),
        'minimum-row-content-auto-control': ('<w:cantSplit/>', [('', tall)]),
        # A tall row whose cells are centered: the short cell centers in the row's first-page part.
        'aligned-tall-row-center': ('', [('<w:vAlign w:val="center"/>', tall), ('<w:vAlign w:val="center"/>', para('SorrelRight'))]),
        'aligned-tall-row-top-control': ('', [('<w:vAlign w:val="top"/>', tall), ('<w:vAlign w:val="top"/>', para('SorrelRight'))]),
    }
    for case_id, (height, cells) in cases.items():
        labels = ['SorrelOpening'] + [label for _, content in cells for label in re.findall(r'Sorrel\w+', content)] + ['SorrelClosing']
        body = para('SorrelOpening') + table(cells, height) + para('SorrelClosing')
        assertions = [dict(type='marker-region', version=2, marker=marker, occurrence=1, page=page,
                           rect=rect, tolerancePt=1.5, adjudicated='word')
                      for marker, (page, rect) in TALL_ROW_WORD.get(case_id, {}).items()]
        add(case_id, 'tables', f'Sorrel {case_id.replace("-", " ")} (Docxodus #1558)', labels, body,
            sect=paper, styles_xml=styles, assertions=assertions)


def table_range_boundary_cases(add, cases):
    """Original Medlar log: a 40-row table taller than a page whose every row holds a tracked
    custom XML insertion range between its first and second cells (Docxodus #1737).

    The range markers are row-level children of `w:tr`; they hold no text, and the reference
    layout prints neither a mark nor a different row for them. The control is the same table
    without the markers. The final print keeps the layout comparison; the companion prints the
    All Markup balloon profile, where a renderer that puts what it draws for the markers beside
    the cells, rather than in one, can no longer split the table between rows.
    """
    styles = (f'<w:styles xmlns:w="{W}"><w:docDefaults><w:rPrDefault><w:rPr>'
              '<w:rFonts w:ascii="Liberation Serif" w:hAnsi="Liberation Serif" w:cs="Liberation Serif"/>'
              '<w:sz w:val="22"/></w:rPr></w:rPrDefault><w:pPrDefault><w:pPr>'
              '<w:spacing w:before="0" w:after="0" w:line="240" w:lineRule="exact"/>'
              '</w:pPr></w:pPrDefault></w:docDefaults></w:styles>')
    paper = ('<w:sectPr><w:pgSz w:w="12240" w:h="15840"/><w:pgMar w:top="1440" w:right="1440" '
             'w:bottom="1440" w:left="1440" w:header="720" w:footer="720" w:gutter="0"/></w:sectPr>')
    edges = ''.join(f'<w:{side} w:val="single" w:sz="4" w:space="0" w:color="000000"/>'
                    for side in ('top', 'left', 'bottom', 'right', 'insideH', 'insideV'))
    widths = (1800, 4560, 3000)

    def cell(width, label):
        return f'<w:tc><w:tcPr><w:tcW w:w="{width}" w:type="dxa"/></w:tcPr>{para(label)}</w:tc>'

    for case_id, ranges in (('table-range-boundaries', True), ('table-range-boundaries-control', False)):
        labels, rows = ['MedlarOpening'], ''
        for i in range(1, 41):
            row = [f'MedlarStep{i:02d}', f'MedlarTray{i:02d}', f'MedlarWeight{i:02d}']
            labels += row
            marker = (f'<w:customXmlInsRangeStart w:id="{i}" w:author="Medlar Reviewer" w:date="2026-01-05T09:00:00Z"/>'
                      f'<w:customXmlInsRangeEnd w:id="{i}"/>') if ranges else ''
            rows += ('<w:tr>' + cell(widths[0], row[0]) + marker
                     + cell(widths[1], row[1]) + cell(widths[2], row[2]) + '</w:tr>')
        labels.append('MedlarClosing')
        table = (f'<w:tbl><w:tblPr><w:tblW w:w="9360" w:type="dxa"/><w:tblBorders>{edges}</w:tblBorders>'
                 '<w:tblLayout w:type="fixed"/><w:tblCellMar><w:top w:w="200" w:type="dxa"/>'
                 '<w:bottom w:w="200" w:type="dxa"/></w:tblCellMar></w:tblPr><w:tblGrid>'
                 + ''.join(f'<w:gridCol w:w="{width}"/>' for width in widths) + '</w:tblGrid>' + rows + '</w:tbl>')
        # Word 2024 prints both inputs alike, in final and in All Markup: rows 1-19, 20-38 and 39-40.
        assertions = [dict(type='marker-region', marker=f'MedlarStep{row:02d}', occurrence=1, page=page,
                           rect=[0, 0, 612, 792], adjudicated='word') for row, page in ((1, 1), (20, 2), (39, 3))]
        add(case_id, 'tables',
            'Medlar table taller than a page ' + ('with a tracked custom XML range between the cells of every row'
                                                  if ranges else 'without range markers (control)') + ' (Docxodus #1737)',
            labels, para('MedlarOpening') + table + para('MedlarClosing'), sect=paper, styles_xml=styles,
            assertions=assertions)
        cases[-1]['pdfCompanion'] = dict(
            profile=dict(review='markup', comments='margin', markupPresentation='word', commentColumnPlacement='balloons'),
            pageSizePt=[612, 792], requiredTokens=dict(Counter(labels)))


def markup_sheet_cases(add, cases):
    """Original Mariner logbook: where Word's All Markup print puts the shrunken page (Docxodus #1559, #1577).

    Word 2024's Save as PDF zooms the page and its 3.7in markup area by the 1/600 step nearest the
    paper's width over theirs, and centres the shrunken page on the paper's height: on Letter with
    1in margins the zoom is 455/600 and the band above the page 95.4pt; on A4, 452/600 and 103.7pt.
    The commented first line and its balloon label must print inside those bands. A page whose
    document has nothing for the balloons prints at full size, the control.
    """
    styles = (f'<w:styles xmlns:w="{W}"><w:docDefaults><w:rPrDefault><w:rPr>'
              '<w:rFonts w:ascii="Liberation Serif" w:hAnsi="Liberation Serif"/><w:sz w:val="24"/>'
              '</w:rPr></w:rPrDefault><w:pPrDefault><w:pPr>'
              '<w:spacing w:before="0" w:after="0" w:line="276" w:lineRule="exact"/>'
              '</w:pPr></w:pPrDefault></w:docDefaults></w:styles>')
    note = ('<w:comment w:id="0" w:author="Mariner Editor" w:initials="ME" w:date="2026-01-01T00:00:00Z">'
            + para('MarinerNote checks the tide table.') + '</w:comment>')
    opening = 'MarinerOpen leaves the east dock.'
    lines = [f'Mariner{i:02d} logs the harbor watch.' for i in range(2, 12)]
    balloon = ['Commented', '[ME1]:', 'MarinerNote checks the tide table.']
    profile = dict(review='markup', comments='margin', markupPresentation='word', commentColumnPlacement='balloons')
    for name, width, height, line_rect, label_rect, commented in [
        ('letter', 12240, 15840, [50, 144, 300, 172], [430, 144, 520, 178], True),
        ('a4', 11906, 16838, [48, 150, 300, 180], [415, 150, 505, 186], True),
        ('nothing-to-show-control', 12240, 15840, [70, 70, 300, 92], None, False),
    ]:
        anchor = run(opening)
        if commented:
            anchor = ('<w:commentRangeStart w:id="0"/>' + anchor
                      + '<w:commentRangeEnd w:id="0"/><w:r><w:commentReference w:id="0"/></w:r>')
        body = para(runs=anchor) + ''.join(para(text) for text in lines)
        sect = (f'<w:sectPr><w:pgSz w:w="{width}" w:h="{height}"/><w:pgMar w:top="1440" w:right="1440" '
                'w:bottom="1440" w:left="1440" w:header="720" w:footer="720" w:gutter="0"/></w:sectPr>')
        assertions = [dict(type='marker-region', marker='MarinerOpen', occurrence=1, page=1, rect=line_rect)]
        if label_rect:
            assertions.append(dict(type='marker-region', marker='Commented', occurrence=1, page=1, rect=label_rect))
        add('markup-sheet-' + name, 'paragraphs',
            'Mariner All Markup sheet position: ' + name + ' (Docxodus #1559, #1577)',
            [opening] + lines + (balloon if commented else []), body, sect=sect, styles_xml=styles,
            comments_xml=note if commented else None, assertions=assertions)
        cases[-1]['profile'] = dict(profile)


def universal_measure_page_cases(add):
    """Original Juniper labels: an A4 page whose size and margins are universal measures, as a Strict
    save writes every twips measure, against the same page in twips (Docxodus #1764)."""
    forms = {'units': ('595.30pt', '841.90pt', '56.70pt', '35.40pt', '0pt'),
             'twips-control': ('11906', '16838', '1134', '708', '0')}
    for kind, (width, height, margin, distance, gutter) in forms.items():
        sect = (f'<w:sectPr><w:pgSz w:w="{width}" w:h="{height}"/><w:pgMar w:top="{margin}" w:right="{margin}" '
                f'w:bottom="{margin}" w:left="{margin}" w:header="{distance}" w:footer="{distance}" w:gutter="{gutter}"/></w:sectPr>')
        # The right-aligned word ends at the right margin, 538.6pt across an A4 page; on a Letter page
        # it would end at 555.3pt.
        add('section-page-universal-measures' + ('' if kind == 'units' else '-twips-control'), 'sections',
            'Juniper A4 page whose size and margins are written ' + ('with units (595.30pt, 56.70pt)' if kind == 'units'
                else 'in twips (control)') + ' (Docxodus #1764)',
            ['JuniperLedger', 'JuniperEdge'], para('JuniperLedger') + para('JuniperEdge', '<w:jc w:val="right"/>'), sect=sect,
            assertions=[dict(type='marker-region', marker='JuniperLedger', occurrence=1, page=1, rect=[55.5, 50, 160, 74]),
                        dict(type='marker-region', marker='JuniperEdge', occurrence=1, page=1, rect=[420, 72, 540.5, 100])])


def strict_chart_part_cases(add):
    """Original Kiln labels: a bar chart whose part alone is written in the Strict namespaces, inside a
    Transitional package, and the same chart part in the Transitional namespaces (Docxodus #1764)."""
    transitional = ('http://schemas.openxmlformats.org/drawingml/2006/chart', 'http://schemas.openxmlformats.org/drawingml/2006/main')
    strict = ('http://purl.oclc.org/ooxml/drawingml/chart', 'http://purl.oclc.org/ooxml/drawingml/main')

    def points(values):
        return f'<c:ptCount val="{len(values)}"/>' + ''.join(f'<c:pt idx="{i}"><c:v>{v}</c:v></c:pt>' for i, v in enumerate(values))

    labels = ['KilnNorth', 'KilnSouth', 'KilnEast']
    for kind in ('strict-part', 'transitional-part-control'):
        c, a = strict if kind == 'strict-part' else transitional
        darken = '75%' if kind == 'strict-part' else '75000'
        # Literal categories and values, no workbook. The value axis is pinned to 0-50 in steps of 10,
        # so every renderer prints the same six labels beside the three categories.
        chart = (f'<c:chartSpace xmlns:c="{c}" xmlns:a="{a}"><c:chart><c:autoTitleDeleted val="1"/><c:plotArea><c:layout/>'
                 '<c:barChart><c:barDir val="col"/><c:grouping val="clustered"/><c:varyColors val="0"/>'
                 '<c:ser><c:idx val="0"/><c:order val="0"/>'
                 f'<c:spPr><a:solidFill><a:srgbClr val="5B9BD5"><a:lumMod val="{darken}"/></a:srgbClr></a:solidFill></c:spPr>'
                 f'<c:cat><c:strLit>{points(labels)}</c:strLit></c:cat>'
                 f'<c:val><c:numLit><c:formatCode>General</c:formatCode>{points([41, 36, 29])}</c:numLit></c:val></c:ser>'
                 '<c:axId val="501"/><c:axId val="502"/></c:barChart>'
                 '<c:catAx><c:axId val="501"/><c:scaling><c:orientation val="minMax"/></c:scaling><c:delete val="0"/>'
                 '<c:axPos val="b"/><c:crossAx val="502"/></c:catAx>'
                 '<c:valAx><c:axId val="502"/><c:scaling><c:orientation val="minMax"/><c:max val="50"/><c:min val="0"/></c:scaling>'
                 '<c:delete val="0"/><c:axPos val="l"/><c:numFmt formatCode="General" sourceLinked="0"/><c:crossAx val="501"/>'
                 '<c:majorUnit val="10"/></c:valAx>'
                 '</c:plotArea><c:plotVisOnly val="1"/></c:chart></c:chartSpace>')
        drawing = ('<w:r><w:drawing><wp:inline distT="0" distB="0" distL="0" distR="0"><wp:extent cx="4572000" cy="2743200"/>'
                   '<wp:docPr id="1" name="Kiln chart"/><a:graphic>'
                   f'<a:graphicData uri="{transitional[0]}"><c:chart r:id="rKilnChart"/></a:graphicData></a:graphic>'
                   '</wp:inline></w:drawing></w:r>')
        add('chart-' + kind, 'images',
            'Kiln bar chart whose chart part is written in the ' + ('Strict namespaces inside a Transitional package'
                if kind == 'strict-part' else 'Transitional namespaces (control)') + ' (Docxodus #1764)',
            ['KilnFirings'] + labels + [str(tick) for tick in range(0, 60, 10)] + ['KilnClosing'], para('KilnFirings') + para(runs=drawing) + para('KilnClosing'),
            namespaces_extra=f' xmlns:c="{transitional[0]}"', extra_parts={'word/charts/chart1.xml': chart},
            relations_extra=[('rKilnChart', 'chart', 'charts/chart1.xml')],
            content_types_extra='<Override PartName="/word/charts/chart1.xml" '
                                'ContentType="application/vnd.openxmlformats-officedocument.drawingml.chart+xml"/>',
            assertions=[dict(type='same-page', version=1, markers=['KilnFirings'] + labels + ['KilnClosing'])])


def on_spelled_hidden_mark_cases(add):
    """Original Rowan labels: a paragraph mark hidden with `<w:vanish w:val="on"/>`, an ST_OnOff spelling of
    on, against the same mark hidden with `w:val="1"` (Docxodus #1786). A hidden paragraph mark joins its
    paragraph to the next, so `RowanTail` follows `RowanLead` on one line in both."""
    for kind, value in (('on', 'on'), ('one-control', '1')):
        body = (para(props=f'<w:rPr><w:vanish w:val="{value}"/></w:rPr>', runs=run('RowanLead')) + para(' RowanTail'))
        add('hidden-mark-on-spelling' + ('' if kind == 'on' else '-one-control'), 'paragraphs',
            'Rowan paragraph whose mark is hidden with w:vanish w:val="' + value + '"'
            + ('' if kind == 'on' else ' (control)') + '; it joins the next paragraph (Docxodus #1786)',
            ['RowanLead', 'RowanTail'], body,
            assertions=[{'type': 'marker-reference-position', 'version': 1, 'marker': 'RowanTail', 'tolerancePt': 1.5}])


WISTERIA_LINK_STYLE = '<w:rStyle w:val="Hyperlink"/>'
WISTERIA_STYLES = (f'<w:styles xmlns:w="{W}"><w:docDefaults><w:rPrDefault><w:rPr><w:rFonts w:ascii="{FONT}" '
                   f'w:hAnsi="{FONT}" w:eastAsia="{FONT}" w:cs="{FONT}"/><w:sz w:val="22"/><w:color w:val="000000"/>'
                   '</w:rPr></w:rPrDefault><w:pPrDefault><w:pPr><w:spacing w:after="120" w:line="276" '
                   'w:lineRule="auto"/></w:pPr></w:pPrDefault></w:docDefaults>'
                   '<w:style w:type="paragraph" w:default="1" w:styleId="Normal"><w:name w:val="Normal"/></w:style>'
                   '<w:style w:type="paragraph" w:styleId="Heading1"><w:name w:val="heading 1"/><w:basedOn w:val="Normal"/>'
                   '<w:next w:val="Normal"/><w:pPr><w:keepNext/><w:spacing w:before="240"/><w:outlineLvl w:val="0"/></w:pPr>'
                   '<w:rPr><w:b/><w:sz w:val="28"/></w:rPr></w:style>'
                   '<w:style w:type="paragraph" w:styleId="TOC1"><w:name w:val="toc 1"/><w:basedOn w:val="Normal"/>'
                   '<w:next w:val="Normal"/><w:pPr><w:tabs><w:tab w:val="right" w:leader="dot" w:pos="9350"/></w:tabs>'
                   '<w:spacing w:after="100"/></w:pPr></w:style>'
                   '<w:style w:type="character" w:default="1" w:styleId="DefaultParagraphFont">'
                   '<w:name w:val="Default Paragraph Font"/></w:style>'
                   '<w:style w:type="character" w:styleId="Hyperlink"><w:name w:val="Hyperlink"/>'
                   '<w:basedOn w:val="DefaultParagraphFont"/><w:rPr><w:color w:val="0563C1"/><w:u w:val="single"/></w:rPr>'
                   '</w:style></w:styles>')


def wisteria_link(form, instruction, content, relation=None):
    """The same link content in one of the forms Word writes a link in: a complex HYPERLINK field, a simple
    one (`w:fldSimple`) or a `w:hyperlink`, which takes the field's `\\l` location or the relationship of
    its address."""
    if form == 'complex':
        return complex_field(instruction, content)
    if form == 'simple':
        return f'<w:fldSimple w:instr="{escape(instruction, {chr(34): "&quot;"})}">{content}</w:fldSimple>'
    location = re.fullmatch(r' HYPERLINK \\l "([^"]+)" ', instruction)
    target = f'w:anchor="{location.group(1)}" w:history="1"' if location else f'r:id="{relation}"'
    return f'<w:hyperlink {target}>{content}</w:hyperlink>'


def field_link_cases(add, cases):
    """Original Wisteria labels: links written as fields (Docxodus #1870).

    A simple field, `w:fldSimple` with a HYPERLINK instruction, is a link to the field's address, as the
    `w:hyperlink` control is. The delivered HTML checks each label's link target; a printed page cannot
    tell plain text from a link drawn in the same ink. One label is a plain run and one is in the
    Hyperlink character style, so a link that brings its own colour or underline shows on the page.

    A table of contents whose entries are HYPERLINK fields, complex or simple, nested in the TOC field's
    result: each entry's text and leader tab are in the Hyperlink character style, then a PAGEREF field
    gives the heading's page. LibreOffice draws such an entry black and not underlined, as it draws the
    control's entries, written as `w:hyperlink w:anchor`. So did Word in the Word reference PDFs measured
    for Docxodus #1870 (see JSv4/Docxodus#1879), whose entries were `w:hyperlink` elements and complex
    fields with a leader tab and a PAGEREF field, and a simple field with neither. The same link written in
    the same form outside the table of contents (`WisteriaLantern`) keeps the style's blue and underline.
    Every entry must also be a link to its heading's bookmark. Each case differs from its control only in
    the form of its links. Spaces around each leader tab keep the leader's dots apart from the words in PDF
    text.

    Each label's delivered HTML must also have the colour and the decoration lines the document gives it:
    black and none for `WisteriaArbor` and the entries, the style's blue and an underline for
    `WisteriaPergola` and `WisteriaLantern`. In the PDF, the Hyperlink style's blue (0563C1) must cover
    what it covers in the reference: only `WisteriaPergola`, or only `WisteriaLantern`, each with its
    underline. The bounds and coverage tolerances are the static-image cases' 1.5pt and 8%. That check
    sees only that one colour, so a link drawn in another blue, or underlined in black, passes it; the
    HTML colour and decoration checks fail both."""
    href = lambda label, target: {'type': 'marker-attribute', 'version': 1, 'marker': label, 'attribute': 'href',
                                  'equals': target}
    style = lambda label, linked: [{'type': 'marker-computed-style', 'version': 1, 'marker': label, 'property': name,
                                    'equals': value} for name, value in
                                   (('color', 'rgb(5, 99, 193)' if linked else 'rgb(0, 0, 0)'),
                                    ('text-decoration-line', 'underline' if linked else 'none'))]
    blue = lambda: [{'type': 'color-reference-geometry', 'version': 1, 'page': 1, 'rgb': [5, 99, 193],
                     'tolerancePt': 1.5, 'coverageTolerance': 0.08}]
    links = [('WisteriaArbor', 'https://example.com/wisteria-arbor', ''),
             ('WisteriaPergola', 'https://example.com/wisteria-pergola', WISTERIA_LINK_STYLE)]
    relations = [('r' + label, 'hyperlink', target, 'External') for label, target, _ in links]
    for form in ('simple', 'element'):
        body = ''.join(para(runs=wisteria_link(form, f' HYPERLINK "{target}" ', run(label, props), 'r' + label))
                       for label, target, props in links)
        add('field-link-simple-hyperlink' + ('-control' if form == 'element' else ''), 'paragraphs',
            'Wisteria links, a plain run and one in the Hyperlink style, written as ' +
            ('w:hyperlink elements (control)' if form == 'element' else 'simple HYPERLINK fields (w:fldSimple)') +
            ' (Docxodus #1870)', [label for label, _, _ in links], body, styles_xml=WISTERIA_STYLES,
            relations_extra=relations, assertions=blue())
        cases[-1]['htmlAssertions'] = [href(label, target) for label, target, _ in links]
        cases[-1]['htmlAssertions'] += [d for label, _, props in links for d in style(label, bool(props))]
    entries = [('WisteriaGate', 'Garden gate'), ('WisteriaTerrace', 'Garden terrace'), ('WisteriaCourt', 'Garden court')]
    toc_begin = complex_field(' TOC \\o "1-3" \\h \\z \\u ', '', end=False)
    toc_end = '<w:r><w:fldChar w:fldCharType="end"/></w:r>'
    for form in ('complex', 'simple', 'element'):
        body = ''
        for i, (label, _) in enumerate(entries):
            location = f'_Toc9000{i + 1}'
            content = (run(label + ' ', WISTERIA_LINK_STYLE) + f'<w:r><w:rPr>{WISTERIA_LINK_STYLE}</w:rPr><w:tab/></w:r>' +
                       run(' ') + complex_field(f' PAGEREF {location} \\h ', run('1', '<w:webHidden/>')))
            body += para(props='<w:pStyle w:val="TOC1"/>', runs=(toc_begin if i == 0 else '') +
                         wisteria_link(form, f' HYPERLINK \\l "{location}" ', content) +
                         (toc_end if i == len(entries) - 1 else ''))
        body += para(runs=run('See ') + wisteria_link(form, ' HYPERLINK \\l "_Toc90001" ',
                                                       run('WisteriaLantern', WISTERIA_LINK_STYLE)))
        for i, (_, heading) in enumerate(entries):
            body += para(props='<w:pStyle w:val="Heading1"/>', runs=f'<w:bookmarkStart w:id="{i + 1}" '
                         f'w:name="_Toc9000{i + 1}"/>' + run(heading) + f'<w:bookmarkEnd w:id="{i + 1}"/>')
        add({'complex': 'field-link-toc-complex-entries', 'simple': 'field-link-toc-simple-entries',
             'element': 'field-link-toc-element-entries-control'}[form], 'paragraphs',
            'Wisteria table of contents whose entries are ' +
            {'complex': "complex HYPERLINK fields nested in the TOC field's result",
             'simple': "simple HYPERLINK fields (w:fldSimple) in the TOC field's result",
             'element': 'w:hyperlink w:anchor elements (control)'}[form] +
            ', and the same link outside it (Docxodus #1870)',
            [f'{label} 1' for label, _ in entries] + ['See WisteriaLantern'] + [h for _, h in entries], body,
            styles_xml=WISTERIA_STYLES, assertions=blue())
        cases[-1]['pdfTextNormalization'] = 'isolated-dot-leaders-v1'
        cases[-1]['htmlAssertions'] = [href(label, f'#_Toc9000{i + 1}') for i, (label, _) in enumerate(entries)]
        cases[-1]['htmlAssertions'].append(href('WisteriaLantern', '#_Toc90001'))
        cases[-1]['htmlAssertions'] += [d for label, _ in entries for d in style(label, False)] + style('WisteriaLantern', True)


def split_direction_mark_cases(add):
    """Original Tamarisk labels: text a renderer moves to a new parent keeps its invisible direction marks
    (Docxodus #1862). An HTML renderer may write a left-to-right mark after a line break and right-to-left
    marks around right-to-left runs; none is a visible word. Three reproducers move such text: a page break
    splitting a left-to-right paragraph that holds a line break, a page break splitting a right-to-left
    paragraph of right-to-left runs, and a link holding a line break inside a HYPERLINK field's result. The
    left-to-right control drops the page break and the field control drops the field. The right-to-left control
    has a line break in the page break's place, so each label keeps a line of its own and the order of two
    right-to-left runs on one line, which the reproducer never sets, is not measured.

    The line break that writes the left-to-right mark is pinned too: the word after it must start where the
    reference starts it, within 0.5pt, so a renderer that loses the break while moving the text (and prints
    both words on one line) fails although every word is printed.

    The line break comes before the page break because LibreOffice 25.8.7.3 drops a page break that a line
    break directly follows. The right-to-left runs hold Latin labels: Poppler extracts Hebrew words from a
    LibreOffice PDF in visual order, so a Hebrew inventory could not be met by the reference."""
    page_break, line_break = '<w:r><w:br w:type="page"/></w:r>', '<w:r><w:br/></w:r>'
    full_page = lambda label, page: {'type': 'marker-region', 'marker': label, 'occurrence': 1, 'page': page,
                                     'rect': [0, 0, 612, 792]}
    after_break = lambda label: [{'type': 'marker-reference-position', 'version': 1, 'marker': label, 'tolerancePt': 0.5}]
    for direction in ('ltr', 'rtl'):
        if direction == 'ltr':
            labels = ['TamariskLanding', 'TamariskBeacon', 'TamariskCove']
            before = run(labels[0]) + line_break + run(labels[1] + ' ')
            after, props, shape, instead = run(labels[2]), '', 'Tamarisk paragraph with a line break', ''
        else:
            labels = ['TamariskQuay', 'TamariskMole']
            # w:szCs gives the right-to-left runs the 11pt the other labels have; renderers differ on its default.
            rtl = '<w:szCs w:val="22"/><w:rtl/>'
            before, after = run(labels[0] + ' ', rtl), run(labels[1], rtl)
            props, shape = '<w:bidi/>', 'Right-to-left Tamarisk paragraph of right-to-left runs'
            instead = line_break
        for control in (False, True):
            add(f'direction-mark-page-split-{direction}' + ('-control' if control else ''), 'paragraphs',
                shape + ((' (control: a line break instead of the page break)' if instead else ' (control: no page break)')
                         if control else ', split by a page break') + ' (Docxodus #1862)',
                labels, para(props=props, runs=before + (instead if control else page_break) + after),
                assertions=[full_page(label, 1 if control or label != labels[-1] else 2) for label in labels]
                + (after_break(labels[1]) if direction == 'ltr' else []))
    labels = ['TamariskChart', 'TamariskSounding']
    link = f'<w:hyperlink r:id="rTamariskLink"><w:r><w:t>{labels[0]}</w:t><w:br/><w:t>{labels[1]}</w:t></w:r></w:hyperlink>'
    for control in (False, True):
        add('direction-mark-field-link-line-break' + ('-control' if control else ''), 'paragraphs',
            'Tamarisk link holding a line break' + (' (control: outside any field)' if control
            else ' inside a HYPERLINK field\'s result') + ' (Docxodus #1862)',
            labels, para(runs=link if control else complex_field(' HYPERLINK "https://example.com/" ', link)),
            relations_extra=[('rTamariskLink', 'hyperlink', 'https://example.com/', 'External')],
            assertions=[full_page(label, 1) for label in labels] + after_break(labels[1]))


def story_field_link_cases(add, cases):
    """Original Vetch labels: a link written as a complex HYPERLINK field in a footnote and in a header
    (Docxodus #1876).

    The field links to a bookmark in the body (`\\l`), so the package needs no relationship outside the main
    document. Its result, `VetchNote` in the footnote and `VetchHeader` in the header, must be a link to that
    bookmark in the delivered HTML, as it is in the body and as the control's `w:hyperlink w:anchor` is in both
    stories. The pair differs only in the form of the two links."""
    href = lambda label: {'type': 'marker-attribute', 'version': 1, 'marker': label, 'attribute': 'href',
                          'equals': '#VetchMark'}
    for form in ('complex', 'element'):
        link = lambda label: wisteria_link(form, ' HYPERLINK \\l "VetchMark" ', run(label))
        reference = '<w:r><w:rPr><w:vertAlign w:val="superscript"/></w:rPr><w:footnoteReference w:id="1"/></w:r>'
        body = (para(runs=run('VetchBody ') + reference) +
                para(runs='<w:bookmarkStart w:id="1" w:name="VetchMark"/>' + run('VetchTarget') + '<w:bookmarkEnd w:id="1"/>'))
        note = para(runs='<w:r><w:rPr><w:vertAlign w:val="superscript"/></w:rPr><w:footnoteRef/></w:r>' + run(' ') +
                    link('VetchNote'))
        add('field-link-note-header' + ('-control' if form == 'element' else ''), 'notes',
            'Vetch links in a footnote and a header written as ' +
            ('w:hyperlink w:anchor elements (control)' if form == 'element' else 'complex HYPERLINK fields') +
            ' (Docxodus #1876)', ['VetchHeader', 'VetchBody', '1', 'VetchTarget', '1', 'VetchNote'], body,
            sect=section().replace('<w:sectPr>', '<w:sectPr><w:headerReference w:type="default" r:id="rStory"/>'),
            story=('header', para(runs=link('VetchHeader'))), notes=('footnote', ''), notes_xml=note)
        cases[-1]['htmlAssertions'] = [href('VetchNote'), href('VetchHeader')]
    # The same field in an endnote. A paginated view already groups a header's or footer's fields, so the header
    # half above cannot tell a renderer that links note fields from one that does not; the endnote can.
    for form in ('complex', 'element'):
        reference = '<w:r><w:rPr><w:vertAlign w:val="superscript"/></w:rPr><w:endnoteReference w:id="1"/></w:r>'
        body = (para(runs=run('VetchEnd ') + reference) +
                para(runs='<w:bookmarkStart w:id="1" w:name="VetchMark"/>' + run('VetchTarget') + '<w:bookmarkEnd w:id="1"/>'))
        note = para(runs='<w:r><w:rPr><w:vertAlign w:val="superscript"/></w:rPr><w:endnoteRef/></w:r>' + run(' ') +
                    wisteria_link(form, ' HYPERLINK \\l "VetchMark" ', run('VetchEndnote')))
        add('field-link-endnote' + ('-control' if form == 'element' else ''), 'notes',
            'Vetch link in an endnote written as ' +
            ('a w:hyperlink w:anchor element (control)' if form == 'element' else 'a complex HYPERLINK field') +
            ' (Docxodus #1876)', ['VetchEnd', 'i', 'VetchTarget', 'i', 'VetchEndnote'], body,
            notes=('endnote', ''), notes_xml=note)
        cases[-1]['htmlAssertions'] = [href('VetchEndnote')]


def simple_field_complex_link_cases(add, cases):
    """Original Fennel labels: a complex HYPERLINK field inside a simple field (Docxodus #1878).

    A `w:fldSimple` (here a QUOTE field) holds `FennelQuoted` and a complex HYPERLINK field whose result is
    `FennelLinked`. The schema allows a complex field inside a simple field's result; it must convert as it does in
    a paragraph, so `FennelLinked` is a link to its address and `FennelQuoted` is no link. The control moves the
    complex field out, just after the simple field."""
    address = 'https://example.com/fennel-linked'
    instruction = escape(' QUOTE "FennelLiteral" ', {'"': '&quot;'})
    link = complex_field(f' HYPERLINK "{address}" ', run('FennelLinked'))
    for control in (False, True):
        inner = run('FennelQuoted ') + ('' if control else link)
        body = para(runs=f'<w:fldSimple w:instr="{instruction}">{inner}</w:fldSimple>' + (link if control else ''))
        add('field-link-inside-simple-field' + ('-control' if control else ''), 'paragraphs',
            'Fennel complex HYPERLINK field ' + ('after a simple QUOTE field (control)' if control
            else 'inside a simple QUOTE field\'s result') + ' (Docxodus #1878)', ['FennelQuoted', 'FennelLinked'], body)
        cases[-1]['htmlAssertions'] = [
            {'type': 'marker-attribute', 'version': 1, 'marker': 'FennelLinked', 'attribute': 'href', 'equals': address},
            {'type': 'marker-dom-attribute', 'version': 1, 'marker': 'FennelQuoted', 'attribute': 'href', 'equals': None}]


def nested_field_code_cases(add, cases):
    """Original Burdock labels: a field nested in another field's code (Docxodus #1875).

    A field shows its result only. Whatever sits between its begin and separate characters is its code, and a
    field nested there feeds the outer field its result without showing it, as measured in Word reference PDFs
    for Docxodus #1875. `{ IF { PAGE } > 1 "BurdockLater" "BurdockFirst" }` shows `BurdockFirst`, with no `1`
    before it; `{ HYPERLINK "{ MERGEFIELD BurdockUrl }" }` shows `BurdockVisit`, a link to the MERGEFIELD's
    result, with no address before it. Each control writes the nested field's result into the code as plain
    text: the same document as Word shows it. LibreOffice 25.8.7.3 shows the nested result as text and makes no
    link of the merged HYPERLINK, so the reproducers' direct LibreOffice captures are ineligible; their reference
    is the control's capture (`docs/REFERENCE_CONTROLS.md`)."""
    instruction = lambda text: f'<w:r><w:instrText xml:space="preserve">{escape(text)}</w:instrText></w:r>'
    shapes = {'if': ('BurdockWhen', [' IF ', (' PAGE ', '1'), ' > 1 "BurdockLater" "BurdockFirst" '], 'BurdockFirst'),
              'hyperlink': ('BurdockMerge', [' HYPERLINK "', (' MERGEFIELD BurdockUrl ', 'https://example.com/burdock-merged'),
                                             '" '], 'BurdockVisit')}
    for name, (lead, code, result) in shapes.items():
        for control in (False, True):
            parts = ''.join(instruction(part) if isinstance(part, str) else
                            instruction(part[1]) if control else complex_field(part[0], run(part[1])) for part in code)
            field = ('<w:r><w:fldChar w:fldCharType="begin"/></w:r>' + parts + '<w:r><w:fldChar w:fldCharType="separate"/></w:r>'
                     + run(result) + '<w:r><w:fldChar w:fldCharType="end"/></w:r>')
            add(f'nested-field-code-{name}' + ('-control' if control else ''), 'paragraphs',
                f'Burdock {name.upper()} field whose code ' + ('holds the nested field\'s result as text (control)' if control
                else 'holds a nested field') + ' (Docxodus #1875)', [lead, result], para(runs=run(lead + ' ') + field))
            if name == 'hyperlink':
                cases[-1]['htmlAssertions'] = [{'type': 'marker-attribute', 'version': 1, 'marker': result,
                                                'attribute': 'href', 'equals': 'https://example.com/burdock-merged'}]


def toc_field_page_number_cases(add, cases):
    """Original Campion labels: where a contents entry written as a HYPERLINK field ends its page number
    (Docxodus #1877).

    The #1870 contents entries again, complex, simple or (control) `w:hyperlink w:anchor`, each a link holding the
    entry text and its right dot-leader tab in the Hyperlink style and a PAGEREF field. The three headings start
    pages 2, 3 and 4, so each page number is a unique word. Each page number must start where LibreOffice starts
    it, within 1.5pt: a field entry whose leader tab is too short ends its number several points before the
    right tab stop. The vertical tolerance absorbs small line-pitch differences between renderers."""
    entries = [('CampionGate', 'Campion north'), ('CampionTerrace', 'Campion middle'), ('CampionCourt', 'Campion south')]
    toc_begin = complex_field(' TOC \\o "1-3" \\h \\z \\u ', '', end=False)
    toc_end = '<w:r><w:fldChar w:fldCharType="end"/></w:r>'
    for form in ('complex', 'simple', 'element'):
        body = ''
        for i, (label, _) in enumerate(entries):
            location = f'_Toc9100{i + 1}'
            content = (run(label + ' ', WISTERIA_LINK_STYLE) + f'<w:r><w:rPr>{WISTERIA_LINK_STYLE}</w:rPr><w:tab/></w:r>' +
                       run(' ') + complex_field(f' PAGEREF {location} \\h ', run(str(i + 2), '<w:webHidden/>')))
            body += para(props='<w:pStyle w:val="TOC1"/>', runs=(toc_begin if i == 0 else '') +
                         wisteria_link(form, f' HYPERLINK \\l "{location}" ', content) +
                         (toc_end if i == len(entries) - 1 else ''))
        for i, (_, heading) in enumerate(entries):
            body += para(props='<w:pStyle w:val="Heading1"/><w:pageBreakBefore/>', runs=f'<w:bookmarkStart w:id="{i + 1}" '
                         f'w:name="_Toc9100{i + 1}"/>' + run(heading) + f'<w:bookmarkEnd w:id="{i + 1}"/>')
        add({'complex': 'field-link-toc-page-number-complex', 'simple': 'field-link-toc-page-number-simple',
             'element': 'field-link-toc-page-number-element-control'}[form], 'paragraphs',
            'Campion contents entries written as ' + {'complex': 'complex HYPERLINK fields', 'simple': 'simple HYPERLINK fields',
                                                     'element': 'w:hyperlink w:anchor elements (control)'}[form] +
            ' with page numbers 2, 3 and 4 (Docxodus #1877)',
            [f'{label} {i + 2}' for i, (label, _) in enumerate(entries)] + [h for _, h in entries], body,
            styles_xml=WISTERIA_STYLES,
            assertions=[{'type': 'marker-reference-position', 'version': 1, 'marker': str(page), 'tolerancePt': 1.5}
                        for page in (2, 3, 4)])
        cases[-1]['pdfTextNormalization'] = 'isolated-dot-leaders-v1'


def toc_entry_own_format_cases(add, cases):
    """Original Bryony labels: a contents entry keeps the colour and underline its run sets itself
    (Docxodus #1878).

    Three `w:hyperlink w:anchor` entries in a TOC field's result. `BryonyRed` is in the Hyperlink style with a
    direct dark red (`C00000`); `BryonyDouble` has a direct double underline and no style; `BryonyPlain` has the
    style only. A contents entry drops what the Hyperlink style gives it, not what its run sets: Word (in Word
    reference PDFs measured for Docxodus #1878, with a direct `FF0000`) and LibreOffice draw such an entry in its
    own colour with no underline, and `BryonyDouble` black and double underlined. The colour is `C00000`, not
    `FF0000`, because the PDF colour check measures ink blended over white channel by channel, and a channel at
    255 carries no blend. The control is the same document without the two direct properties, where every
    entry is black with no line. The delivered HTML's colour and decoration checks decide both cases, and the
    reproducer's PDF must show LibreOffice's red, within the static-image cases' 1.5pt and 8%.

    The `-field` pair writes the same entries as complex HYPERLINK fields, and gives `BryonyDouble`'s leader tab the
    same direct double underline: LibreOffice draws it under the leader. No check names the tab, which holds no word,
    and Word was not measured for it; the page shows it."""
    style = lambda label, colour, lines: [{'type': 'marker-computed-style', 'version': 1, 'marker': label, 'property': name,
                                           'equals': value} for name, value in (('color', colour), ('text-decoration-line', lines))]
    toc_begin = complex_field(' TOC \\o "1-3" \\h \\z \\u ', '', end=False)
    toc_end = '<w:r><w:fldChar w:fldCharType="end"/></w:r>'
    for form, control in [(form, control) for form in ('element', 'complex') for control in (False, True)]:
        entries = [('BryonyRed', 'Bryony north', WISTERIA_LINK_STYLE + ('' if control else '<w:color w:val="C00000"/>')),
                   ('BryonyDouble', 'Bryony middle', '' if control else '<w:u w:val="double"/>'),
                   ('BryonyPlain', 'Bryony south', WISTERIA_LINK_STYLE)]
        body = ''
        for i, (label, _, props) in enumerate(entries):
            location = f'_Toc9200{i + 1}'
            tab = WISTERIA_LINK_STYLE + ('<w:u w:val="double"/>' if form == 'complex' and label == 'BryonyDouble' and not control else '')
            content = (run(label + ' ', props) + f'<w:r><w:rPr>{tab}</w:rPr><w:tab/></w:r>' + run(' ') +
                       complex_field(f' PAGEREF {location} \\h ', run('1', '<w:webHidden/>')))
            body += para(props='<w:pStyle w:val="TOC1"/>', runs=(toc_begin if i == 0 else '') +
                         wisteria_link(form, f' HYPERLINK \\l "{location}" ', content) +
                         (toc_end if i == len(entries) - 1 else ''))
        for i, (_, heading, _) in enumerate(entries):
            body += para(props='<w:pStyle w:val="Heading1"/>', runs=f'<w:bookmarkStart w:id="{i + 1}" '
                         f'w:name="_Toc9200{i + 1}"/>' + run(heading) + f'<w:bookmarkEnd w:id="{i + 1}"/>')
        add('toc-entry-own-format' + ('-field' if form == 'complex' else '') + ('-control' if control else ''), 'paragraphs',
            'Bryony contents entries ' + ('written as complex HYPERLINK fields ' if form == 'complex' else '') +
            'whose runs set ' + ('nothing of their own (control)' if control
            else 'their own red colour and double underline' + (', the leader tab too' if form == 'complex' else '')) +
            ' (Docxodus #1878)',
            [f'{label} 1' for label, _, _ in entries] + [h for _, h, _ in entries], body, styles_xml=WISTERIA_STYLES,
            assertions=[] if control else [{'type': 'color-reference-geometry', 'version': 1, 'page': 1, 'rgb': [192, 0, 0],
                                            'tolerancePt': 1.5, 'coverageTolerance': 0.08}])
        cases[-1]['pdfTextNormalization'] = 'isolated-dot-leaders-v1'
        cases[-1]['htmlAssertions'] = (style('BryonyRed', 'rgb(0, 0, 0)' if control else 'rgb(192, 0, 0)', 'none') +
                                       style('BryonyDouble', 'rgb(0, 0, 0)', 'none' if control else 'underline') +
                                       style('BryonyPlain', 'rgb(0, 0, 0)', 'none'))


def link_note_reference_cases(add, cases):
    """Original Bryony labels: a footnote reference inside a link (Docxodus #1878).

    A link to a reserved address holds `BryonyBefore`, a footnote reference and `BryonyAfter`, written as a
    `w:hyperlink` or as a complex HYPERLINK field. The link goes on after the reference, so both labels must be in
    it. A renderer that nests the reference's own link inside the outer one writes HTML in which the outer link is
    closed at the reference once a browser parses it. The delivered file is serialized from the browser's parsed
    document, so the `href` read from the file and from the browser's document agree; the check reads the browser's
    document, which also holds for a renderer whose file still nests the two links. The control moves the
    reference out of the link, after the space that follows it in both documents (a reference glued to
    `BryonyAfter` would hide the label from a whole-word search)."""
    address = 'https://example.com/bryony-link'
    reference = '<w:r><w:rPr><w:vertAlign w:val="superscript"/></w:rPr><w:footnoteReference w:id="1"/></w:r>'
    for form in ('element', 'complex'):
        for control in (False, True):
            content = run('BryonyBefore ') + ('' if control else reference) + run(' BryonyAfter')
            link = (f'<w:hyperlink r:id="rBryonyLink">{content}</w:hyperlink>' if form == 'element'
                    else complex_field(f' HYPERLINK "{address}" ', content))
            add('link-note-reference-inside' + ('-field' if form == 'complex' else '') + ('-control' if control else ''),
                'notes', 'Bryony link ' + ('written as a complex HYPERLINK field ' if form == 'complex' else '') +
                'with a footnote reference ' + ('after it (control)' if control else 'between its words') + ' (Docxodus #1878)',
                ['BryonyBefore', '1', 'BryonyAfter', '1', 'BryonyNote'],
                para(runs=link + run(' ') + (reference if control else '')), notes=('footnote', 'BryonyNote'),
                relations_extra=[('rBryonyLink', 'hyperlink', address, 'External')] if form == 'element' else ())
            cases[-1]['htmlAssertions'] = [{'type': 'marker-dom-attribute', 'version': 1, 'marker': label, 'attribute': 'href',
                                            'equals': address} for label in ('BryonyBefore', 'BryonyAfter')]


def unused_grid_column_cases(add):
    """Original Quince labels: grid columns no row reaches leave the table (Docxodus #1750)."""
    styles = (f'<w:styles xmlns:w="{W}"><w:docDefaults><w:rPrDefault><w:rPr>'
              '<w:rFonts w:ascii="Liberation Serif" w:hAnsi="Liberation Serif"/><w:sz w:val="22"/>'
              '</w:rPr></w:rPrDefault><w:pPrDefault><w:pPr>'
              '<w:spacing w:before="0" w:after="0" w:line="300" w:lineRule="exact"/>'
              '</w:pPr></w:pPrDefault></w:docDefaults></w:styles>')
    paper = ('<w:sectPr><w:pgSz w:w="12240" w:h="15840"/><w:pgMar w:top="1440" '
             'w:right="1440" w:bottom="1440" w:left="1440" w:header="720" w:footer="720"/></w:sectPr>')
    # A fixed 450pt grid at the 72pt margin. Rows of three cells leave the last two columns
    # unused; Word drops them and widens the three to 90, 225 and 135pt (x 72, 162, 387).
    grid = [1000, 2500, 1500, 2000, 2000]
    borders = ''.join(f'<w:{side} w:val="single" w:sz="4" w:space="0" w:color="345678"/>'
                      for side in ('top', 'left', 'bottom', 'right', 'insideH', 'insideV'))

    def cell(width, text):
        return f'<w:tc><w:tcPr><w:tcW w:w="{width}" w:type="dxa"/></w:tcPr>' + para(text) + '</w:tc>'

    for kind in ('trailing', 'filled-control'):
        # The control's last row fills all five columns, so Word keeps the grid (x 72, 122, 247).
        rows = [[f'Quince{n}', f'QuinceUnit{n}', f'QuinceSum{n}'] for n in (1, 2, 3)]
        last = ['QuinceMark3', 'QuinceSeal3'] if kind == 'filled-control' else []
        body = ''.join('<w:tr>' + ('' if n == 3 and last else '<w:trPr><w:gridAfter w:val="2"/></w:trPr>')
                       + ''.join(cell(width, label) for width, label in zip(grid, labels + (last if n == 3 else [])))
                       + '</w:tr>' for n, labels in enumerate(rows, 1))
        table = ('<w:tbl><w:tblPr>' + f'<w:tblW w:w="{sum(grid)}" w:type="dxa"/><w:tblBorders>{borders}</w:tblBorders>'
                 '<w:tblLayout w:type="fixed"/><w:tblCellMar><w:left w:w="0" w:type="dxa"/>'
                 '<w:right w:w="0" w:type="dxa"/></w:tblCellMar></w:tblPr><w:tblGrid>'
                 + ''.join(f'<w:gridCol w:w="{width}"/>' for width in grid) + '</w:tblGrid>' + body + '</w:tbl>')
        tokens = ['QuinceInventory'] + [label for labels in rows for label in labels] + last + ['QuinceClosing']
        unit, total = ([158, 80, 380, 112], [383, 80, 540, 112]) if kind == 'trailing' else ([118, 80, 240, 112], [243, 80, 370, 112])
        add('table-grid-unused-columns-' + kind, 'tables',
            'Quince fixed table whose rows ' + ('all leave its last two grid columns unused: Word widens the rest to the table width'
                if kind == 'trailing' else 'leave its last two grid columns unused but one, which fills the grid (control)')
            + ' (Docxodus #1750)',
            tokens, para('QuinceInventory') + table + para('QuinceClosing'), sect=paper, styles_xml=styles,
            assertions=[dict(type='marker-region', marker='QuinceUnit1', occurrence=1, page=1, rect=unit),
                        dict(type='marker-region', marker='QuinceSum1', occurrence=1, page=1, rect=total),
                        dict(type='same-page', version=1, markers=['QuinceInventory', 'QuinceSum3', 'QuinceClosing'])])


def reply_width_cases(add, cases, comment_styles):
    """Reply text width, isolated from size: a three-level thread and a flat control (Docxodus #1277)."""
    for case_id, threaded in [('comments-nested-reply-width', True), ('comments-flat-note-width-control', False)]:
        ids = ['00000040', '00000050', '00000060']
        body_text = 'CedarWidthBody The archive crew measures the cedar tray.'
        body = para(runs='<w:commentRangeStart w:id="0"/>' + run(body_text) + '<w:commentRangeEnd w:id="0"/>'
                    + ''.join(f'<w:r><w:commentReference w:id="{i}"/></w:r>' for i in range(3)))
        comments = ''.join(f'<w:comment w:id="{i}" w:author="Cedar Reviewer" w:date="2026-09-10T12:00:00Z">'
                           + f'<w:p xmlns:w14="http://schemas.microsoft.com/office/word/2010/wordml" w14:paraId="{pid}">'
                           + run(f'CedarWidth{i} Measure the tray and record its full width.') + '</w:p></w:comment>'
                           for i, pid in enumerate(ids))
        topology = '<w15:commentsEx xmlns:w15="http://schemas.microsoft.com/office/word/2012/wordml">' + ''.join(
            f'<w15:commentEx w15:paraId="{pid}"' + (f' w15:paraIdParent="{ids[i - 1]}"' if threaded and i else '') + '/>'
            for i, pid in enumerate(ids)) + '</w15:commentsEx>'
        add(case_id, 'paragraphs', 'Root, reply and nested reply whose text must keep the root width (Docxodus #1277)' if threaded else
            'The same three comment bodies without parent relationships',
            [body_text], body, sect=section().replace('w:right="1440"', 'w:right="2880"'),
            styles_xml=comment_styles, comments_xml=comments, comments_extended_xml=topology)
        cases[-1]['htmlProfile'] = {'review': 'final', 'comments': 'margin'}
        cases[-1]['htmlAssertions'] = [{'type': 'marker-block-width', 'version': 1, 'marker': f'CedarWidth{i}',
                                       'reference': 'CedarWidth0', 'tolerancePx': 0.5} for i in (1, 2)]


def generate():
    cases = []
    def add(case_id, category, description, text, body, sect=None, notes=None, image=False, assertions=None, namespaces_extra='', styles_xml=None, story=None, notes_xml=None, stories=None, extra_parts=None, footnote_list=None, numbering_xml=None, comments_xml=None, comments_extended_xml=None, comments_ids_xml=None, comments_extensible_xml=None, font=FONT, literal_parts=None, relations_extra=(), content_types_extra=''):
        assertions = assertions or []
        for assertion in assertions:
            if assertion['type'] == 'marker-region':
                assertion.update(version=2, tolerancePt=0.0001)
        path = ROOT / 'fixtures' / (case_id + '.docx')
        if literal_parts is None:
            package(path, body, sect, notes, image, namespaces_extra, styles_xml, story, notes_xml, stories, extra_parts, footnote_list, numbering_xml, comments_xml, comments_extended_xml, comments_ids_xml, comments_extensible_xml, font=font,
                    relations_extra=relations_extra, content_types_extra=content_types_extra)
        else:
            zip_write(path, literal_parts)
        inventory = dict(sorted(Counter(' '.join(text).split()).items()))
        cases.append({'id': case_id, 'version': 2 if any(a['type'] == 'marker-region' for a in assertions) else 1, 'category': category, 'description': description, 'input': path.relative_to(ROOT).as_posix(), 'sha256': hashlib.sha256(path.read_bytes()).hexdigest(), 'rights': {'author': 'John Scrudato IV', 'license': 'MIT', 'origin': 'Authored by bench/fixtures.py in this repository', 'assets': 'All text and graphics are generated here; no embedded font files'}, 'profile': {'review': 'final', 'comments': 'hidden'}, 'fonts': [font], 'tokens': inventory, 'assertions': assertions, 'generator': {'path': 'bench/fixtures.py', 'sha256': hashlib.sha256(Path(__file__).read_bytes()).hexdigest()}})
    prose = 'The survey team records the height of each tower before the evening check. The next crew compares the notes and keeps the route open for the morning visit.'
    for case_id, ending in [('columns-continuous', 'continuous'), ('columns-balanced', 'balanced ending'), ('columns-break', 'continuous')]:
        title = case_id.replace('-', ' ').title()
        texts = [title]
        body = para(title, '<w:pStyle w:val="Title"/>' + section())
        for i in range(1, 13):
            text = f'C{i:02d} {prose}'
            texts.append(text)
            props = '<w:keepLines/>'
            if case_id == 'columns-balanced' and i == 12:
                props += section(2, 'continuous')
            prefix = '<w:r><w:br w:type="column"/></w:r>' if case_id == 'columns-break' and i == 7 else ''
            body += para(props=props, runs=prefix + run(text))
        assertions = [{'type': 'marker-region', 'version': 1, 'marker': 'C01', 'occurrence': 1, 'page': 'reference', 'rect': [72, 60, 300, 720]}]
        if case_id in ('columns-break', 'columns-balanced'):
            assertions.append({'type': 'marker-region', 'version': 1, 'marker': 'C07', 'occurrence': 1, 'page': 'reference', 'rect': [318, 60, 540, 720]})
        if case_id == 'columns-balanced':
            after = 'AfterColumns The two columns end before this full width paragraph.'
            texts.append(after)
            body += para(after)
        final = section(1, 'continuous') if case_id == 'columns-balanced' else section(2, 'continuous')
        add(case_id, 'columns', 'Two columns with ' + ending + ' section behavior', texts, body, final, assertions=assertions)
    title = 'Service agreement layout'
    texts = [title]
    body = para(title, '<w:pStyle w:val="Title"/>')
    for i in range(1, 25):
        text = f'Clause{i:02d} The parties will inspect the sample, record the agreed date, and send the written schedule to the project office. Each report includes the measured quantity and the name of the person responsible for the next review.'
        texts.append(text)
        body += para(text, '<w:jc w:val="both"/>')
    add('paragraph-contract', 'paragraphs', 'Authored agreement with justified multi-page flow', texts, body)
    # Keep the original Liberation Serif baseline byte-identical. Word Online can
    # export this explicitly requested family without substituting its font.
    add('paragraph-contract-times-new-roman', 'paragraphs',
        'The same justified agreement in Times New Roman for Word adjudication (bench #33)',
        texts, body, font='Times New Roman')
    texts = ['First page', 'The first page contains a short introduction.', 'HeadingMarker', prose]
    body = para(texts[0], '<w:pStyle w:val="Title"/>') + para(texts[1]) + para(texts[2], '<w:pageBreakBefore/><w:keepNext/><w:spacing w:before="360" w:after="120"/>') + para(texts[3])
    add('paragraph-heading', 'paragraphs', 'Space before a heading at a page start', texts, body, assertions=[{'type': 'marker-region', 'version': 1, 'marker': 'HeadingMarker', 'occurrence': 1, 'page': 2, 'rect': [72, 60, 540, 160]}])
    texts = ['Kept heading and paragraph']
    body = para(texts[0], '<w:pStyle w:val="Title"/>')
    for i in range(30):
        text = f'Row{i:02d} A short line establishes the available page band.'
        texts.append(text)
        body += para(text, '<w:spacing w:after="100"/>')
    texts += ['KeepHeading', 'KeepBody ' + prose]
    body += para(texts[-2], '<w:keepNext/><w:spacing w:before="240"/>') + para(texts[-1], '<w:keepLines/>')
    add('paragraph-keep', 'paragraphs', 'Heading and paragraph keep behavior near a page boundary', texts, body, assertions=[{'type': 'same-page', 'version': 1, 'markers': ['KeepHeading', 'KeepBody']}])
    for kind in ('footnote', 'endnote'):
        title, first, note = kind.title() + ' placement', 'NoteAnchor The route is checked before departure.', 'NoteText The recorded distance is five miles.'
        marker = 'i' if kind == 'endnote' else '1'
        texts = [title, first, marker, marker, note, prose]
        body = para(title, '<w:pStyle w:val="Title"/>') + para(runs=run(first + ' ') + f'<w:r><w:rPr><w:vertAlign w:val="superscript"/></w:rPr><w:{kind}Reference w:id="1"/></w:r>') + para(prose)
        assertion = {'type': 'marker-region', 'version': 1, 'marker': 'NoteText', 'occurrence': 1, 'page': 'reference', 'rect': [60, 650, 552, 750]} if kind == 'footnote' else {'type': 'marker-reference-position', 'version': 1, 'marker': 'NoteText', 'tolerancePt': 0.5}
        add('notes-' + kind, 'notes', kind.title() + ' body and automatic marker', texts, body, notes=(kind, note), assertions=[assertion])
        if kind == 'endnote':
            cases[-1]['version'] = 2
    # Docxodus #1314: a tracked section-property change (w:sectPrChange) stores the section's
    # earlier properties as a nested w:sectPr. Here those earlier properties numbered endnotes in
    # decimal and the current section declares no endnote format, so settings' lowerRoman applies
    # and both the citation and the note read "i". A renderer that reads the stored earlier copy as
    # the section's own format prints "1" instead. Shown in markup, where the change is pending.
    # The control is the same section with no pending change.
    change_texts = ['Ledger endnote format', 'ChangeAnchor The survey closes at the eastern gate.', 'i', 'i',
                    'ChangeNote The gate log is kept at the depot.', prose]
    change_body = (para(change_texts[0], '<w:pStyle w:val="Title"/>')
                   + para(runs=run(change_texts[1] + ' ') + '<w:r><w:rPr><w:vertAlign w:val="superscript"/></w:rPr><w:endnoteReference w:id="1"/></w:r>')
                   + para(prose))
    earlier_format = ('<w:sectPrChange w:id="41" w:author="Rowan Reviewer" w:date="2026-09-12T10:00:00Z"><w:sectPr>'
                      '<w:endnotePr><w:numFmt w:val="decimal"/></w:endnotePr></w:sectPr></w:sectPrChange>')
    for case_id, pending in [('notes-endnote-format-section-change', True), ('notes-endnote-format-section-change-control', False)]:
        change_sect = section().replace('</w:sectPr>', earlier_format + '</w:sectPr>') if pending else section()
        add(case_id, 'notes',
            'Endnote markers under a section ' + ('whose pending property change stored an earlier decimal format, shown in markup (Docxodus #1314)'
                                                   if pending else 'with no pending property change, shown in markup (control)'),
            change_texts, change_body, change_sect, notes=('endnote', change_texts[4]))
        cases[-1]['profile'] = {'review': 'markup', 'comments': 'hidden'}
    title = 'Nested table spacing'
    texts = [title, 'OuterLeft', 'OuterRight', 'InnerLeft', 'InnerRight', 'AfterTable']
    inner = table([[cell(texts[3]), cell(texts[4])]], width=4200)
    body = para(title, '<w:pStyle w:val="Title"/>') + table([[cell(texts[1], nested=inner), cell(texts[2])]]) + para(texts[-1])
    # Native Word margins for Docxodus #1219; LibreOffice retains implicit 5.4pt padding.
    # Raw Word boxes and font/schema qualifications are retained with the case evidence.
    add('tables-nested', 'tables', 'Nested table with visible outer and inner cells', texts, body,
        assertions=[{'type': 'marker-region', 'version': 2, 'marker': 'OuterLeft', 'occurrence': 1, 'page': 1, 'rect': [72.525, 105.999, 117.041, 119.176], 'adjudicated': 'word'}, {'type': 'marker-region', 'version': 2, 'marker': 'InnerLeft', 'occurrence': 1, 'page': 1, 'rect': [73.275, 127.249, 116.042, 140.426], 'adjudicated': 'word'}])
    cases[-1]['version'] = 2
    title = 'Inherited cell margins'
    texts = [title, 'CellLeft', 'CellRight', 'SecondLeft', 'SecondRight', 'AfterMargins']
    margins = '<w:tblCellMar>' + ''.join(f'<w:{s} w:w="240" w:type="dxa"/>' for s in ('top', 'left', 'bottom', 'right')) + '</w:tblCellMar>'
    body = para(title, '<w:pStyle w:val="Title"/>') + table([[cell(texts[1]), cell(texts[2])], [cell(texts[3]), cell(texts[4])]], margins) + para(texts[-1])
    add('tables-margins', 'tables', 'Table-level cell margins inherited by each cell', texts, body)
    for wrap in ('square', 'tight'):
        title = wrap.title() + ' image wrapping'
        texts = [title]
        body = para(title, '<w:pStyle w:val="Title"/>')
        for i in range(8):
            text = f'Wrap{i:02d} {prose}'
            texts.append(text)
            body += para(runs=(drawing(wrap) if i == 0 else '') + run(text))
        add('images-' + wrap, 'images', wrap.title() + ' wrapping around an authored diamond', texts, body, image=True)
    # Docxodus #1314: a one-inch picture anchored 264pt from the page's left edge, square-wrapped on
    # both sides, in an A4 section whose pending property change (w:sectPrChange) stored earlier
    # Letter properties. Its centre (300pt) is right of the A4 page centre (297.6pt) but left of the
    # Letter centre (306pt), so a renderer that lays the last section out on the stored Letter page
    # moves the picture to the other side of the text. Either way the paragraph's first word must
    # start at the left margin, beside the picture. The paragraph carries its own properties, which
    # is what exposed the defect: the converter then saw the stored copy before the paragraph's runs.
    # Shown in markup, where the change is pending. The control has no pending change.
    float_text = 'FloatLead Alder survey notes run beside the anchored picture and continue across the column.'
    float_picture = drawing('square').replace(
        '<wp:positionH relativeFrom="column"><wp:posOffset>0</wp:posOffset>',
        '<wp:positionH relativeFrom="page"><wp:posOffset>3352800</wp:posOffset>').replace('1371600', '914400')
    float_margins = '<w:pgMar w:top="1440" w:right="1440" w:bottom="1440" w:left="1440" w:header="720" w:footer="720"/><w:cols w:num="1" w:space="480"/>'
    float_letter = ('<w:sectPrChange w:id="42" w:author="Rowan Reviewer" w:date="2026-09-12T10:00:00Z"><w:sectPr>'
                    '<w:pgSz w:w="12240" w:h="15840"/>' + float_margins + '</w:sectPr></w:sectPrChange>')
    for case_id, pending in [('images-float-side-section-change', True), ('images-float-side-section-change-control', False)]:
        float_sect = '<w:sectPr><w:pgSz w:w="11906" w:h="16838"/>' + float_margins + (float_letter if pending else '') + '</w:sectPr>'
        add(case_id, 'images',
            'Page-anchored picture in an A4 section ' + ('whose pending property change stored earlier Letter properties, shown in markup (Docxodus #1314)'
                                                         if pending else 'with no pending property change, shown in markup (control)'),
            [float_text], para(props='<w:jc w:val="left"/>', runs=float_picture + run(float_text)), float_sect, image=True,
            assertions=[{'type': 'marker-region', 'version': 2, 'marker': 'FloatLead', 'occurrence': 1, 'page': 1, 'rect': [66, 60, 150, 200]}])
        cases[-1]['profile'] = {'review': 'markup', 'comments': 'hidden'}
    # Independent textbox pair for Docxodus #1076. No renderer fixture/helper is imported.
    # The body and following line remain away from the page-positioned textbox.
    texts = ['Drawing register begins.', 'TextboxLabel Cedar sample tray.',
             'FollowingMarker The tray is ready.']
    textbox_styles = f'''<w:styles xmlns:w="{W}"><w:docDefaults><w:rPrDefault><w:rPr>
      <w:rFonts w:ascii="{FONT}" w:hAnsi="{FONT}" w:eastAsia="{FONT}" w:cs="{FONT}"/>
      <w:color w:val="000000"/><w:sz w:val="22"/></w:rPr></w:rPrDefault><w:pPrDefault><w:pPr>
      <w:widowControl/><w:spacing w:after="120" w:line="276" w:lineRule="auto"/>
      </w:pPr></w:pPrDefault></w:docDefaults>
      <w:style w:type="paragraph" w:default="1" w:styleId="Normal"><w:name w:val="Normal"/></w:style></w:styles>'''
    for relative_zero in (False, True):
        relative = ('<wp14:sizeRelH relativeFrom="margin"><wp14:pctWidth>0</wp14:pctWidth></wp14:sizeRelH>'
                    '<wp14:sizeRelV relativeFrom="margin"><wp14:pctHeight>0</wp14:pctHeight></wp14:sizeRelV>') if relative_zero else ''
        box = f'''<w:r><w:drawing><wp:anchor distT="0" distB="0" distL="0" distR="0"
          simplePos="0" relativeHeight="1" behindDoc="0" locked="0" layoutInCell="1" allowOverlap="1">
          <wp:simplePos x="0" y="0"/><wp:positionH relativeFrom="page"><wp:posOffset>1828800</wp:posOffset></wp:positionH>
          <wp:positionV relativeFrom="page"><wp:posOffset>1828800</wp:posOffset></wp:positionV>
          <wp:extent cx="2743200" cy="914400"/><wp:wrapNone/><wp:docPr id="1" name="Authored tray label"/>
          <wp:cNvGraphicFramePr/><a:graphic><a:graphicData uri="http://schemas.microsoft.com/office/word/2010/wordprocessingShape">
          <wps:wsp><wps:cNvSpPr txBox="1"/><wps:spPr><a:xfrm><a:off x="0" y="0"/>
          <a:ext cx="2743200" cy="914400"/></a:xfrm><a:prstGeom prst="rect"><a:avLst/></a:prstGeom><a:noFill/>
          <a:ln w="12700"><a:solidFill><a:srgbClr val="000000"/></a:solidFill></a:ln></wps:spPr>
          <wps:txbx><w:txbxContent>{para(texts[1])}</w:txbxContent></wps:txbx>
          <wps:bodyPr lIns="0" tIns="0" rIns="0" bIns="0"><a:noAutofit/></wps:bodyPr></wps:wsp>
          </a:graphicData></a:graphic>{relative}</wp:anchor></w:drawing></w:r>'''
        cid = 'drawings-textbox-zero-relative' if relative_zero else 'drawings-textbox-absolute'
        add(cid, 'images', 'Page-positioned 216 by 72pt textbox with ' + ('zero relative dimensions' if relative_zero else 'absolute extent'),
            texts, para(runs=run(texts[0]) + box) + para(texts[2]),
            styles_xml=textbox_styles,
            namespaces_extra=' xmlns:wps="http://schemas.microsoft.com/office/word/2010/wordprocessingShape" xmlns:wp14="http://schemas.microsoft.com/office/word/2010/wordprocessingDrawing"',
            assertions=[{'type': 'marker-region', 'version': 2, 'marker': 'TextboxLabel', 'occurrence': 1,
                         'page': 1, 'rect': [144, 144, 360, 216]},
                        {'type': 'same-page', 'version': 1, 'markers': ['TextboxLabel', 'FollowingMarker']}])
        if not relative_zero:
            add('drawings-textbox-empty-host', 'images',
                'Absolute textbox promoted out of a host paragraph containing only the drawing',
                texts[1:], para(runs=box) + para(texts[2]), styles_xml=textbox_styles,
                namespaces_extra=' xmlns:wps="http://schemas.microsoft.com/office/word/2010/wordprocessingShape" xmlns:wp14="http://schemas.microsoft.com/office/word/2010/wordprocessingDrawing"',
                assertions=[{'type': 'marker-region', 'version': 2, 'marker': 'TextboxLabel', 'occurrence': 1,
                             'page': 1, 'rect': [144, 144, 360, 216]},
                            {'type': 'same-page', 'version': 1, 'markers': ['TextboxLabel', 'FollowingMarker']}])
    # Original inline-drawing set for Docxodus #1270: a 144 by 72pt teal rectangle that is a plain
    # DrawingML shape (not a text box), the same rectangle as the only child of a group, each also
    # inside a tracked deletion viewed in markup, and an inline teal picture of the same extent as
    # the control. The rectangle is the only ink between two text paragraphs; the following
    # paragraph's position records the extent it occupies.
    teal_shape = ('<wps:wsp><wps:cNvSpPr/><wps:spPr><a:xfrm><a:off x="0" y="0"/><a:ext cx="1828800" cy="914400"/></a:xfrm>'
                  '<a:prstGeom prst="rect"><a:avLst/></a:prstGeom><a:solidFill><a:srgbClr val="19647E"/></a:solidFill>'
                  '</wps:spPr><wps:bodyPr/></wps:wsp>')
    teal_picture = ('<pic:pic><pic:nvPicPr><pic:cNvPr id="1" name="teal.png"/><pic:cNvPicPr/></pic:nvPicPr><pic:blipFill>'
                    '<a:blip r:embed="rImage"/><a:stretch><a:fillRect/></a:stretch></pic:blipFill><pic:spPr><a:xfrm>'
                    '<a:off x="0" y="0"/><a:ext cx="1828800" cy="914400"/></a:xfrm><a:prstGeom prst="rect"><a:avLst/>'
                    '</a:prstGeom></pic:spPr></pic:pic>')
    drawing_uris = {'shape': 'http://schemas.microsoft.com/office/word/2010/wordprocessingShape',
                    'group': 'http://schemas.microsoft.com/office/word/2010/wordprocessingGroup',
                    'picture': 'http://schemas.openxmlformats.org/drawingml/2006/picture'}
    drawing_payloads = {'shape': teal_shape, 'picture': teal_picture,
                        'group': ('<wpg:wgp><wpg:cNvGrpSpPr/><wpg:grpSpPr><a:xfrm><a:off x="0" y="0"/><a:ext cx="1828800" cy="914400"/>'
                                  '<a:chOff x="0" y="0"/><a:chExt cx="1828800" cy="914400"/></a:xfrm></wpg:grpSpPr>'
                                  + teal_shape + '</wpg:wgp>')}
    for kind, deleted in [('shape', False), ('shape', True), ('group', False), ('group', True), ('picture', False)]:
        texts = ['PanelBefore Optical panel.', 'PanelAfter End of inspection.']
        inline = (f'<w:r><w:drawing><wp:inline distT="0" distB="0" distL="0" distR="0"><wp:extent cx="1828800" cy="914400"/>'
                  f'<wp:docPr id="7" name="Teal inspection panel"/><a:graphic><a:graphicData uri="{drawing_uris[kind]}">'
                  f'{drawing_payloads[kind]}</a:graphicData></a:graphic></wp:inline></w:drawing></w:r>')
        if deleted:
            inline = '<w:del w:id="31" w:author="Review Example" w:date="2026-09-12T10:00:00Z">' + inline + '</w:del>'
        cid = 'drawings-inline-' + kind + ('-deleted' if deleted else '') + ('-control' if kind == 'picture' else '')
        description = ('Inline teal picture control for the shape and group cases' if kind == 'picture' else
                       'Inline teal ' + ('rectangle shape' if kind == 'shape' else 'rectangle as the only child of a group')
                       + (' inside a tracked deletion' if deleted else '') + ' (Docxodus #1270)')
        add(cid, 'images', description, texts, para(texts[0]) + para(runs=inline) + para(texts[1]),
            image=kind == 'picture',
            # The picture control reuses the package's one image relationship with a teal raster.
            extra_parts={'word/media/diamond.png': png(192, 96, lambda x, y: (0x19, 0x64, 0x7E))} if kind == 'picture' else None,
            namespaces_extra=' xmlns:wps="http://schemas.microsoft.com/office/word/2010/wordprocessingShape" xmlns:wpg="http://schemas.microsoft.com/office/word/2010/wordprocessingGroup"',
            assertions=[{'type': 'marker-region', 'version': 2, 'marker': 'PanelAfter', 'occurrence': 1,
                         'page': 1, 'rect': [72, 150, 540, 210]}])
        if deleted:
            cases[-1]['profile'] = {'review': 'markup', 'comments': 'hidden'}
    # Original floating-shape set for Docxodus #1346. Reuse the authored primitive above;
    # positioning, wrapping and paint order are explicit, rather than taken from a template.
    floating_styles = f'''<w:styles xmlns:w="{W}"><w:docDefaults><w:rPrDefault><w:rPr>
      <w:rFonts w:ascii="{FONT}" w:hAnsi="{FONT}"/><w:sz w:val="22"/></w:rPr></w:rPrDefault>
      <w:pPrDefault><w:pPr><w:spacing w:before="0" w:after="0" w:line="320" w:lineRule="atLeast"/>
      </w:pPr></w:pPrDefault></w:docDefaults></w:styles>'''
    def floating_panel(kind='shape', wrap='top-bottom', order=10, behind=False, identifier=7, fill='19647E', unsupported=False):
        payload = drawing_payloads[kind].replace('19647E', fill)
        if unsupported:
            payload = payload.replace('prst="rect"', 'prst="hexagon"')
        polygon = ('<wp:wrapPolygon edited="0"><wp:start x="0" y="0"/><wp:lineTo x="21600" y="10800"/>'
                   '<wp:lineTo x="0" y="21600"/><wp:lineTo x="0" y="0"/></wp:wrapPolygon>')
        wrapping = ('<wp:wrapTopAndBottom/>' if wrap == 'top-bottom' else '<wp:wrapNone/>' if wrap == 'none'
                    else '<wp:wrapSquare wrapText="bothSides"/>' if wrap == 'square'
                    else f'<wp:wrap{wrap.title()} wrapText="bothSides">{polygon}</wp:wrap{wrap.title()}>')
        return (f'<w:r><w:drawing><wp:anchor distT="0" distB="0" distL="0" distR="0" simplePos="0" '
                f'relativeHeight="{order}" behindDoc="{int(behind)}" locked="0" layoutInCell="1" allowOverlap="1">'
                '<wp:simplePos x="0" y="0"/><wp:positionH relativeFrom="column"><wp:posOffset>0</wp:posOffset></wp:positionH>'
                '<wp:positionV relativeFrom="paragraph"><wp:posOffset>0</wp:posOffset></wp:positionV>'
                f'<wp:extent cx="1828800" cy="914400"/>{wrapping}<wp:docPr id="{identifier}" name="Harbor panel {identifier}"/>'
                f'<a:graphic><a:graphicData uri="{drawing_uris[kind]}">{payload}</a:graphicData></a:graphic></wp:anchor></w:drawing></w:r>')
    floating_cases = [
        ('shape-top-bottom', floating_panel(), False, True, 'Floating rectangle reserves top/bottom clearance'),
        ('group-top-bottom', floating_panel('group'), False, True, 'Floating group reserves top/bottom clearance'),
        ('shape-mixed-top-bottom', floating_panel(), True, True, 'Floating rectangle clears text in its own paragraph'),
        ('shape-no-wrap-control', floating_panel(wrap='none'), False, False, 'No-wrap rectangle leaves body line spacing intact'),
        ('shape-behind-text', floating_panel(wrap='none', behind=True), True, False, 'Background rectangle remains behind body text'),
        ('shape-relative-height', floating_panel(wrap='none', order=4294967295)
         + floating_panel(wrap='none', order=2147483648, identifier=8, fill='FF9900'), False, False,
         'Relative height orders overlapping rectangles independently of source order'),
        *[(f'shape-{wrap}', floating_panel(wrap=wrap), False, False,
           f'Column-edge rectangle with {wrap} text wrapping') for wrap in ('square', 'tight', 'through')],
        ('shape-unsupported', floating_panel(unsupported=True), False, True, 'Previously undrawn floating hexagon keeps its six-sided geometry'),
        ('vml-plain', '<w:r><w:pict><v:rect style="width:144pt;height:72pt" fillcolor="#19647E"/></w:pict></w:r>',
         False, True, 'Plain VML rectangle keeps its fill and outline'),
    ]
    for suffix, panel_xml, mixed, clears, description in floating_cases:
        texts = ['HarborBefore The inspection begins.', 'HarborAfter The inspection ends.']
        if mixed:
            texts.insert(1, 'HarborAnchor')
        after_region = ([72, 160, 540, 220] if clears else
                        [216, 100, 540, 140] if suffix == 'shape-square' else
                        [180, 100, 540, 140] if suffix in ('shape-tight', 'shape-through') else
                        [72, 100, 540, 140])
        add('drawings-floating-' + suffix, 'images', description + ' (Docxodus #1346)', texts,
            para(texts[0]) + para(runs=panel_xml + (run('HarborAnchor') if mixed else '')) + para(texts[-1]),
            styles_xml=floating_styles,
            namespaces_extra=' xmlns:wps="http://schemas.microsoft.com/office/word/2010/wordprocessingShape" xmlns:wpg="http://schemas.microsoft.com/office/word/2010/wordprocessingGroup" xmlns:v="urn:schemas-microsoft-com:vml"',
            assertions=[{'type': 'marker-region', 'version': 2, 'marker': 'HarborAfter', 'occurrence': 1,
                         'page': 1, 'rect': after_region}])

    # Independent hidden-header pair for Docxodus #1077. The empty first paragraph
    # is the passing control; the visible second line exposes paragraph-mark flow.
    header_styles = f'''<w:styles xmlns:w="{W}"><w:docDefaults><w:rPrDefault><w:rPr>
      <w:rFonts w:ascii="{FONT}" w:hAnsi="{FONT}" w:eastAsia="{FONT}" w:cs="{FONT}"/>
      <w:color w:val="000000"/><w:sz w:val="22"/></w:rPr></w:rPrDefault><w:pPrDefault><w:pPr>
      <w:spacing w:after="0" w:line="240" w:lineRule="auto"/>
      </w:pPr></w:pPrDefault></w:docDefaults></w:styles>'''
    texts = ['HeaderMarker Night archive register.', 'BodyMarker The cedar drawer is ready.']
    header_section = section().replace('<w:sectPr>', '<w:sectPr><w:headerReference w:type="default" r:id="rStory"/>')
    for hidden in (False, True):
        first = para(runs=run('SecretMarker Concealed archive note.', '<w:vanish/>')) if hidden else para(runs='')
        cid = 'paragraphs-header-hidden' if hidden else 'paragraphs-header-empty'
        add(cid, 'paragraphs', 'Header with ' + ('hidden-only' if hidden else 'empty') + ' first paragraph and visible following line',
            texts, para(texts[1]), sect=header_section, styles_xml=header_styles,
            story=('header', first + para(texts[0])),
            assertions=[{'type': 'marker-region', 'version': 2, 'marker': 'HeaderMarker', 'occurrence': 1,
                         'page': 1, 'rect': [72, 45, 540, 80]}])
    # An original one-glyph pair isolates print measurement from word wrapping.
    # The available paragraph width is negative; its visible inline glyph remains measurable.
    overindent = '<w:ind w:left="5000" w:right="5000"/>'
    for indented in (False, True):
        cid = 'paragraphs-zero-width' if indented else 'paragraphs-inline-control'
        left = 320 if indented else 70
        add(cid, 'paragraphs', 'Visible inline glyph in ' + ('a zero-width' if indented else 'an ordinary') + ' paragraph',
            ['Z'], para('Z', overindent if indented else ''), styles_xml=header_styles,
            assertions=[{'type': 'marker-region', 'version': 2, 'marker': 'Z', 'occurrence': 1,
                         'page': 1, 'rect': [left, 60, left + 35, 105]}])
    # A whole word also wraps into three single-letter lines when its paragraph has no
    # available width. The reference PDF's visible-word inventory and final glyph region
    # ensure that accepting measurable descendants preserves every painted letter.
    add('paragraphs-overindented-word', 'paragraphs',
        'Overindented ABC word with reference letter wrapping and measurable inline descendants',
        ['A B C'], para('ABC', overindent), styles_xml=header_styles,
        assertions=[{'type': 'same-page', 'version': 1, 'markers': ['A', 'B', 'C']},
                    {'type': 'marker-region', 'version': 2, 'marker': 'C', 'occurrence': 1,
                     'page': 1, 'rect': [320, 85, 355, 130]}])
    # Original delivery ledger for Docxodus #1079. Whole rows fit on a page;
    # each pair differs only in the vertical merge elements. Continuations have
    # no visible text, so the pairs declare identical complete token inventories.
    ledger_styles = f'''<w:styles xmlns:w="{W}"><w:docDefaults><w:rPrDefault><w:rPr>
      <w:rFonts w:ascii="{FONT}" w:hAnsi="{FONT}"/><w:sz w:val="22"/>
      </w:rPr></w:rPrDefault><w:pPrDefault><w:pPr><w:spacing w:after="0" w:line="240" w:lineRule="auto"/>
      </w:pPr></w:pPrDefault></w:docDefaults></w:styles>'''
    def ledger(location, first, span, merged, kept=False):
        texts, rows = [], []
        for index in range(1, 21):
            continuing = first < index < first + span
            left = '' if continuing else f'Lot{index:02d} Birch sample.'
            right = f'Entry{index:02d} Delivery ledger.'
            if left:
                texts.append(left)
            texts.append(right)
            merge = ('<w:vMerge w:val="restart"/>' if index == first else '<w:vMerge/>' if continuing else '') if merged else ''
            # The kept control holds each merged row with the next one, the declared intact merge.
            keep = '<w:keepNext/>' if kept and first <= index < first + span - 1 else ''
            cells = '<w:tc><w:tcPr><w:tcW w:w="4680" w:type="dxa"/>' + merge + '</w:tcPr>' + para(left, keep) + '</w:tc>'
            cells += '<w:tc><w:tcPr><w:tcW w:w="4680" w:type="dxa"/></w:tcPr>' + para(right, keep) + '</w:tc>'
            rows.append('<w:tr><w:trPr><w:trHeight w:val="1100" w:hRule="atLeast"/><w:cantSplit/></w:trPr>' + cells + '</w:tr>')
        body = '<w:tbl><w:tblPr><w:tblW w:w="9360" w:type="dxa"/><w:tblLayout w:type="fixed"/></w:tblPr>'
        body += '<w:tblGrid><w:gridCol w:w="4680"/><w:gridCol w:w="4680"/></w:tblGrid>' + ''.join(rows) + '</w:tbl>'
        cid = 'tables-vmerge-' + location + ('-merged' if merged else '-control') + ('-kept' if kept else '')
        assertions = [{'type': 'marker-region', 'version': 2, 'marker': 'Entry20', 'occurrence': 1,
                       'page': 2, 'rect': [305, 60, 540, 720]}]
        if merged:
            assertions.append({'type': 'same-page', 'version': 1,
                               'markers': [f'Entry{n:02d}' for n in range(first, first + span)]})
        add(cid, 'tables', 'Twenty-row ledger with ' + ('an intact' if merged else 'no') + ' vertical merge at ' + location
            + (', each merged row kept with the next' if kept else ''),
            texts, body, styles_xml=ledger_styles, assertions=assertions)
    for location, first, span in [('early', 1, 2), ('boundary', 11, 3)]:
        for merged in (False, True):
            ledger(location, first, span, merged)
    # Original archive register for Docxodus #1080. Ninety short lines occupy
    # three pages. The control uses separate paragraphs; the reproduction uses
    # one paragraph with text-wrapping breaks. Blank variants also test consecutive
    # breaks near page boundaries. No product fixture or helper is imported.
    line_properties = '<w:widowControl w:val="0"/><w:spacing w:before="0" w:after="0" w:line="400" w:lineRule="exact"/>'
    for blanks in (False, True):
        texts = [f'Record{index:03d} Elm archive checked.' for index in range(1, 91)]
        blocks = []
        for index, text in enumerate(texts, 1):
            blocks.append(run(text))
            if blanks and index in (32, 64):
                blocks.append('')
        for hard_breaks in (False, True):
            body = para(props=line_properties, runs='<w:r><w:br/></w:r>'.join(blocks)) if hard_breaks else ''.join(
                para(props=line_properties, runs=block) for block in blocks)
            cid = 'paragraphs-line-breaks-' + ('blanks-' if blanks else 'plain-') + ('breaks' if hard_breaks else 'control')
            add(cid, 'paragraphs', 'Three-page archive register using ' + ('explicit line breaks' if hard_breaks else 'individual paragraphs')
                + (' with two empty lines' if blanks else ''), texts, body, styles_xml=ledger_styles,
                assertions=[{'type': 'marker-region', 'version': 2, 'marker': 'Record001', 'occurrence': 1,
                             'page': 1, 'rect': [72, 72, 540, 105]},
                            {'type': 'marker-region', 'version': 2, 'marker': 'Record090', 'occurrence': 1,
                             'page': 3, 'rect': [72, 60, 540, 720]}])
    # Original archive cards for Docxodus #1081. A half-point height/width
    # exposes Chromium PDF size quantization. Controls change only that axis
    # to an integral point. Strict benchmark physical-geometry checks remain.
    for axis, integral in [('height', (606, 878)), ('width', (626, 852))]:
        for fractional in (False, True):
            width, height = integral
            if fractional:
                if axis == 'height':
                    height += 0.5
                else:
                    width += 0.5
            sect = section().replace('w:w="12240" w:h="15840"', f'w:w="{int(width * 20)}" w:h="{int(height * 20)}"')
            cid = f'paragraphs-page-size-{axis}-' + ('fractional' if fractional else 'control')
            text = 'PageBoxMarker Alder archive card.'
            add(cid, 'paragraphs', 'Archive card with ' + ('a half-point' if fractional else 'an integral') + ' page ' + axis,
                [text], para(text), sect=sect, styles_xml=ledger_styles,
                assertions=[{'type': 'marker-region', 'version': 2, 'marker': 'PageBoxMarker', 'occurrence': 1,
                             'page': 1, 'rect': [72, 60, 540, 105]}])
    # Original running-story number pair for Docxodus #1082. Legacy pgNum
    # blocks must remain decimal even when the section asks for Roman numbering.
    # Complex PAGE controls have an explicit Arabic switch. Simple fields also
    # record the independently discovered cached-result rendering gap.
    for restarted in (False, True):
        for kind in ('field', 'simple-field', 'legacy'):
            start = 12 if restarted else 1
            body_texts = [f'Archive{index:02d} Maple register inspected.' for index in range(1, 4)]
            body = ''.join(para(text, '<w:pageBreakBefore/>' if index else '') for index, text in enumerate(body_texts))
            numbering = f'<w:pgNumType w:fmt="{"upperRoman" if restarted else "decimal"}" w:start="{start}"/>'
            sect = section().replace('<w:sectPr>', '<w:sectPr><w:headerReference w:type="default" r:id="rStory"/>')
            sect = sect.replace('<w:cols ', numbering + '<w:cols ')
            header_run = '<w:r><w:rPr><w:i/><w:sz w:val="24"/></w:rPr>'
            result = header_run + '<w:t>1</w:t></w:r>'
            if kind == 'legacy':
                header = header_run + '<w:pgNum/></w:r>'
            elif kind == 'simple-field':
                header = '<w:fldSimple w:instr=" PAGE \\* Arabic ">' + result + '</w:fldSimple>'
            else:
                header = '<w:r><w:fldChar w:fldCharType="begin"/></w:r><w:r><w:instrText xml:space="preserve"> PAGE \\* Arabic </w:instrText></w:r><w:r><w:fldChar w:fldCharType="separate"/></w:r>' + result + '<w:r><w:fldChar w:fldCharType="end"/></w:r>'
            cid = 'paragraphs-page-number-' + ('restarted-' if restarted else 'ordinary-') + kind
            texts = body_texts + [str(start + index) for index in range(3)]
            add(cid, 'paragraphs', 'Three-page running story with ' + {'legacy': 'legacy pgNum', 'field': 'equivalent complex decimal PAGE field', 'simple-field': 'equivalent simple decimal PAGE field'}[kind]
                + (' and a Roman-numbered section restarted at twelve' if restarted else ''),
                texts, body, sect=sect, styles_xml=ledger_styles,
                story=('header', para(runs=header, props='<w:spacing w:after="0"/>')),
                assertions=[{'type': 'marker-region', 'version': 2, 'marker': str(start + index), 'occurrence': 1,
                             'page': index + 1, 'rect': [72, 30, 540, 65]} for index in range(3)])
    # Independently authored long footnote ledgers for Docxodus #1083.
    for blanks in (False, True):
        texts = [f'Ledger{index:03d} Willow inventory counted.' for index in range(1, 91)]
        line_runs = []
        for index, text in enumerate(texts):
            line_runs.append(run((' ' if index == 0 else '') + text))
            if blanks and (index + 1) % 25 == 0:
                line_runs.extend(['', ''])
        props = '<w:widowControl w:val="0"/><w:spacing w:before="0" w:after="0" w:line="360" w:lineRule="exact"/>'
        marker = '<w:r><w:footnoteRef/></w:r>'
        body_text = 'CiteMarker The Willow inventory has one detailed note.'
        body = para(runs=run(body_text + ' ') + '<w:r><w:footnoteReference w:id="1"/></w:r>')
        for paragraphs in (True, False):
            note = ''.join(para(props=props, runs=(marker if index == 0 else '') + line)
                           for index, line in enumerate(line_runs)) if paragraphs else para(
                               props=props, runs=marker + '<w:r><w:br/></w:r>'.join(line_runs))
            cid = 'notes-explicit-breaks-' + ('blanks-' if blanks else '') + ('paragraph-control' if paragraphs else 'breaks')
            add(cid, 'notes', 'Ninety-line original footnote inventory with ' + ('paragraph boundaries' if paragraphs else 'explicit text-wrapping breaks')
                + (' and two empty lines after each twenty-five entries' if blanks else ''),
                [body_text, '1', '1'] + texts, body, notes=('footnote', ''), notes_xml=note, styles_xml=ledger_styles,
                assertions=[{'type': 'marker-region', 'version': 2, 'marker': 'CiteMarker', 'occurrence': 1,
                             'page': 1, 'rect': [72, 60, 540, 130]},
                            {'type': 'marker-region', 'version': 2, 'marker': 'Ledger090', 'occurrence': 1,
                             'page': 'reference', 'rect': [72, 60, 540, 725]},
                            {'type': 'marker-reference-position', 'version': 1, 'marker': 'Ledger002', 'tolerancePt': 0.5},
                            {'type': 'marker-reference-position', 'version': 1, 'marker': 'Ledger045', 'tolerancePt': 0.5}])
    # Original paragraph-border cards for Docxodus #1084. The optional size
    # has an application-defined default; explicit zero supplies the policy
    # control, and explicit two preserves the thin-border fidelity gap.
    for border_style in ('single', 'dashed'):
        for size in (None, '0', '2'):
            size_attr = '' if size is None else f' w:sz="{size}"'
            borders = ''.join(f'<w:{side} w:val="{border_style}" w:color="246B7D" w:space="4"{size_attr}/>'
                              for side in ('top', 'left', 'bottom', 'right'))
            text = 'BorderCard Juniper register inspected.'
            body = para(text, '<w:pBdr>' + borders + '</w:pBdr><w:spacing w:before="0" w:after="0"/>')
            add('paragraphs-border-size-' + border_style + '-' + ('omitted' if size is None else 'zero' if size == '0' else 'thin'),
                'paragraphs', 'Original border card with ' + border_style + ' borders and ' + ('omitted application-defined size' if size is None else 'explicit size ' + size),
                [text], body, styles_xml=ledger_styles,
                assertions=[{'type': 'marker-region', 'version': 2, 'marker': 'BorderCard', 'occurrence': 1,
                             'page': 1, 'rect': [72, 60, 540, 130]}])
    # Original Elm inventories for Docxodus #1085. Six universal-unit forms
    # share an exact 720-twip control; the original 12pt trigger has its own
    # 240-twip control. Each package exercises physical/logical edges and a
    # bordered hanging paragraph, whose wrapper has a separate indent path.
    indent_styles = ledger_styles.replace(f'w:hAnsi="{FONT}"', f'w:hAnsi="{FONT}" w:cs="{FONT}"')
    # Reference controls for bench #18 omit the conflicting legacy aliases on the logical paragraph.
    indentation_forms = [('pt', '36pt'), ('in', '0.5in'), ('cm', '1.27cm'), ('mm', '12.7mm'),
                         ('pc', '3pc'), ('pi', '3pi'), ('twips', '720'), ('small-pt', '12pt'), ('small-twips', '240')]
    for name, value in indentation_forms + [('twips-logical-only', '720'), ('small-twips-logical-only', '240')]:
        words = 'Elm archive entries remain in order while the register is inspected. '
        texts = [marker + ' ' + (words * 3).strip() for marker in ('InsetMarker', 'LogicalMarker', 'FirstMarker', 'BoxMarker')]
        # Avoid detached bidi punctuation in Poppler's whole-word inventory.
        texts[1] = texts[1].replace('.', '')
        aliases = '' if name.endswith('logical-only') else ' w:left="1440" w:right="1440"'
        props = [f'<w:ind w:left="{value}" w:right="{value}"/>',
                 f'<w:bidi/><w:ind w:start="{value}" w:end="{value}"{aliases}/>',
                 f'<w:ind w:left="{value}" w:firstLine="{value}"/>',
                 f'<w:pBdr><w:bottom w:val="single" w:sz="8" w:color="246B7D"/></w:pBdr><w:ind w:left="{value}" w:hanging="{value}"/>']
        body = ''.join(para(text, prop) for text, prop in zip(texts, props))
        assertions = [{'type': 'marker-region', 'version': 2, 'marker': marker, 'occurrence': 1,
                       'page': 1, 'rect': [72, 60, 540, 400]} for marker in ('InsetMarker', 'LogicalMarker', 'FirstMarker', 'BoxMarker')]
        assertions.append({'type': 'marker-reference-position', 'version': 1, 'marker': 'InsetMarker', 'tolerancePt': 0.5})
        add('paragraphs-indentation-' + name, 'paragraphs', 'Original Elm indentation inventory in ' + value
            + (' without conflicting legacy aliases on the logical paragraph' if not aliases else ''),
            texts, body, styles_xml=indent_styles, assertions=assertions)
    margin_styles = f'<w:styles xmlns:w="{W}"><w:docDefaults><w:rPrDefault><w:rPr><w:rFonts w:ascii="{FONT}" w:hAnsi="{FONT}" w:cs="{FONT}"/><w:sz w:val="22"/></w:rPr></w:rPrDefault><w:pPrDefault><w:pPr><w:widowControl/><w:spacing w:after="120" w:line="276" w:lineRule="auto"/></w:pPr></w:pPrDefault></w:docDefaults><w:style w:type="paragraph" w:default="1" w:styleId="Normal"><w:name w:val="Normal"/></w:style></w:styles>'
    margin_units = [('pt', '54pt', '18pt'), ('in', '0.75in', '0.25in'),
                    ('cm', '1.905cm', '0.635cm'), ('mm', '19.05mm', '6.35mm'),
                    ('pc', '4.5pc', '1.5pc'), ('pi', '4.5pi', '1.5pi'), ('twips', '1080', '360')]
    for name, edge, band in margin_units + [('multipage-pt', '54pt', '18pt'), ('multipage-twips', '1080', '360')]:
        count = 80 if name.startswith('multipage') else 16
        pages = 2 if name.startswith('multipage') else 1
        texts = ['MarginTop Chestnut margin records begin here.',
                 'MarginWide ' + ('The archive crew measures the page before numbering each entry. ' * 5).strip()]
        texts += [f'Chestnut{i:03d} The margin register retains this original line.' for i in range(1, count + 1)]
        texts += ['MarginEnd Chestnut margin records end here.']
        body = ''.join(para(text, '<w:spacing w:after="0" w:line="240" w:lineRule="auto"/>') for text in texts)
        sect = f'<w:sectPr><w:headerReference w:type="default" r:id="rStory"/><w:footerReference w:type="default" r:id="rStory1"/><w:pgSz w:w="12240" w:h="15840"/><w:pgMar w:top="{edge}" w:right="{edge}" w:bottom="{edge}" w:left="{edge}" w:header="{band}" w:footer="{band}" w:gutter="0"/></w:sectPr>'
        header, footer = 'MarginHead Chestnut running header.', 'MarginFoot Chestnut running footer.'
        assertions = [{'type': 'marker-region', 'version': 2, 'marker': 'MarginTop', 'occurrence': 1,
                       'page': 1, 'rect': [54, 54, 558, 738]},
                      {'type': 'marker-reference-position', 'version': 1, 'marker': 'MarginTop', 'tolerancePt': 0.5},
                      {'type': 'marker-region', 'version': 2, 'marker': 'MarginEnd', 'occurrence': 1,
                       'page': pages, 'rect': [54, 54, 558, 738]}]
        if pages == 1:
            assertions += [{'type': 'marker-region', 'version': 2, 'marker': marker, 'occurrence': 1,
                            'page': 1, 'rect': rect} for marker, rect in
                           [('MarginHead', [54, 0, 558, 54]), ('MarginFoot', [54, 738, 558, 792])]]
        add('paragraphs-page-margins-' + name, 'paragraphs', 'Original Chestnut page and story margins in ' + edge,
            texts + [header, footer] * pages, body, sect, assertions=assertions,
            story=('header', para(header)), stories=[('footer', para(footer))], styles_xml=margin_styles)
    for name, value in [('small-mm', '25mm'), ('small-twips', '1417')]:
        text = 'MarginMillimeters Chestnut documents a millimeter left margin.'
        sect = f'<w:sectPr><w:pgSz w:w="12240" w:h="15840"/><w:pgMar w:top="1440" w:right="1440" w:bottom="1440" w:left="{value}" w:header="720" w:footer="720" w:gutter="0"/></w:sectPr>'
        add('paragraphs-page-margins-' + name, 'paragraphs', 'Original Chestnut millimeter margin and rounded twip control',
            [text], para(text), sect, styles_xml=margin_styles, assertions=[{'type': 'marker-reference-position', 'version': 1,
                                                   'marker': 'MarginMillimeters', 'tolerancePt': 0.5}])
    row_styles = f'<w:styles xmlns:w="{W}"><w:docDefaults><w:rPrDefault><w:rPr><w:rFonts w:ascii="{FONT}" w:hAnsi="{FONT}" w:cs="{FONT}"/><w:sz w:val="22"/></w:rPr></w:rPrDefault></w:docDefaults></w:styles>'
    row_units = [('pt', '36pt'), ('in', '0.5in'), ('cm', '1.27cm'), ('mm', '12.7mm'),
                 ('pc', '3pc'), ('pi', '3pi'), ('twips', '720'), ('fractional-pt', '25.075pt'),
                 ('fractional-twips', '502'), ('multipage-pt', '36pt'), ('multipage-twips', '720'),
                 ('exact-pt', '36pt'), ('exact-twips', '720')]
    for name, value in row_units:
        count = 30 if name.startswith('multipage') else 3
        rule = 'exact' if name.startswith('exact') else 'atLeast'
        texts = []
        rows = []
        for index in range(1, count + 1):
            left = f'Birch{index:02d} Original height record.'
            right = f'Entry{index:02d} Complete second cell.'
            texts += [left, right]
            cells = ''.join('<w:tc><w:tcPr><w:tcW w:w="3600" w:type="dxa"/></w:tcPr>'
                            + para(text, '<w:spacing w:after="0"/>') + '</w:tc>' for text in (left, right))
            rows.append(f'<w:tr><w:trPr><w:trHeight w:val="{value}" w:hRule="{rule}"/></w:trPr>{cells}</w:tr>')
        borders = '<w:tblBorders>' + ''.join(f'<w:{side} w:val="single" w:sz="6" w:color="444444"/>'
                    for side in ('top', 'left', 'bottom', 'right', 'insideH', 'insideV')) + '</w:tblBorders>'
        body = '<w:tbl><w:tblPr><w:tblW w:w="7200" w:type="dxa"/>' + borders + '<w:tblLayout w:type="fixed"/></w:tblPr><w:tblGrid><w:gridCol w:w="3600"/><w:gridCol w:w="3600"/></w:tblGrid>' + ''.join(rows) + '</w:tbl>'
        assertions = [{'type': 'marker-region', 'version': 2, 'marker': 'Birch01', 'occurrence': 1,
                       'page': 1, 'rect': [72, 60, 540, 720]},
                      {'type': 'marker-region', 'version': 2, 'marker': f'Birch{count:02d}', 'occurrence': 1,
                       'page': 'reference', 'rect': [72, 60, 540, 720]}]
        assertions.append({'type': 'marker-reference-position', 'version': 1,
                           'marker': f'Birch{count:02d}', 'tolerancePt': 0.5})
        add('tables-row-height-' + name, 'tables', 'Original Birch ledger row height in ' + value + ' with ' + rule,
            texts, body, sect=section().replace('w:footer="720"', 'w:footer="720" w:gutter="0"'), styles_xml=row_styles, assertions=assertions)
    for name, entry in [('control', None), ('zero', '[trash]/0000.dat'),
                        ('upper', '[trash]/ABCD.dat'), ('lower', '[trash]/00af.dat')]:
        text = 'ResourceTop Acacia records retain every original entry.'
        extras = {entry: b'<obsolete>Discarded independent Acacia fragment'} if entry else None
        add('paragraphs-standard-trash-' + name, 'paragraphs', 'Original Acacia ledger with ' + (entry or 'no trash item'),
            [text], para(text), sect=section().replace('w:footer="720"', 'w:footer="720" w:gutter="0"'),
            styles_xml=row_styles, extra_parts=extras, assertions=[
                {'type': 'marker-region', 'version': 2, 'marker': 'ResourceTop', 'occurrence': 1,
                 'page': 1, 'rect': [72, 60, 540, 720]},
                {'type': 'marker-reference-position', 'version': 1, 'marker': 'ResourceTop', 'tolerancePt': 0.5}])
    # Reference control for bench #17: LibreOffice splits the boundary merge across pages,
    # violating the original same-page declaration. Keep-with-next on the merged rows states
    # the same intact merge in markup both Word and LibreOffice honor; see REFERENCE_CONTROLS.md.
    ledger('boundary', 11, 3, True, kept=True)
    # Regression coverage for Docxodus #1122: an exact row keeps its declared height when its
    # content needs more. The second row's cell ends with an empty 36pt paragraph mark in an 18pt
    # exact row; the third row's position shows whether the height rule was honored rather than
    # grown to fit. The excess is a paragraph mark, not text, so the visible-token inventory does
    # not depend on how a provider writes clipped glyphs into the PDF text layer.
    overflow_rows = []
    overflow_texts = []
    for index in range(1, 4):
        left = f'Birch{index:02d} Exact record.'
        right = f'Entry{index:02d} Exact cell.'
        overflow_texts += [left, right]
        tall_mark = para(props='<w:spacing w:after="0"/><w:rPr><w:sz w:val="72"/></w:rPr>', runs='') if index == 2 else ''
        cells = ('<w:tc><w:tcPr><w:tcW w:w="3600" w:type="dxa"/></w:tcPr>' + para(left, '<w:spacing w:after="0"/>') + tall_mark + '</w:tc>'
                 + '<w:tc><w:tcPr><w:tcW w:w="3600" w:type="dxa"/></w:tcPr>' + para(right, '<w:spacing w:after="0"/>') + '</w:tc>')
        overflow_rows.append(f'<w:tr><w:trPr><w:trHeight w:val="360" w:hRule="exact"/></w:trPr>{cells}</w:tr>')
    overflow_borders = '<w:tblBorders>' + ''.join(f'<w:{side} w:val="single" w:sz="6" w:color="444444"/>'
                                                 for side in ('top', 'left', 'bottom', 'right', 'insideH', 'insideV')) + '</w:tblBorders>'
    overflow_body = ('<w:tbl><w:tblPr><w:tblW w:w="7200" w:type="dxa"/>' + overflow_borders + '<w:tblLayout w:type="fixed"/></w:tblPr>'
                     '<w:tblGrid><w:gridCol w:w="3600"/><w:gridCol w:w="3600"/></w:tblGrid>' + ''.join(overflow_rows) + '</w:tbl>')
    add('tables-row-height-exact-overflow', 'tables', 'Birch ledger with an exact 18pt row whose cell content needs more height',
        overflow_texts, overflow_body, sect=section().replace('w:footer="720"', 'w:footer="720" w:gutter="0"'), styles_xml=row_styles,
        assertions=[{'type': 'marker-reference-position', 'version': 1, 'marker': marker, 'tolerancePt': 0.5}
                    for marker in ('Birch01', 'Birch03')])
    # Regression coverage for Docxodus #1115: simple PAGE and NUMPAGES fields in one header.
    # Each page reads "Leaf N of 3": pages 1 and 2 have unique number markers, and the complete
    # inventory requires four 3s, so a cached NUMPAGES or PAGE result fails it.
    folio_texts = [f'Folio{index:02d} Maple register inspected.' for index in range(1, 4)]
    folio_body = ''.join(para(text, '<w:pageBreakBefore/>' if index else '') for index, text in enumerate(folio_texts))
    folio_run = '<w:r><w:rPr><w:i/><w:sz w:val="24"/></w:rPr><w:t>{}</w:t></w:r>'
    folio_run = folio_run.replace('<w:t>', '<w:t xml:space="preserve">')
    folio_header = (folio_run.format('Leaf ') + '<w:fldSimple w:instr=" PAGE ">' + folio_run.format('1') + '</w:fldSimple>'
                    + folio_run.format(' of ') + '<w:fldSimple w:instr=" NUMPAGES ">' + folio_run.format('1') + '</w:fldSimple>')
    folio_sect = section().replace('<w:sectPr>', '<w:sectPr><w:headerReference w:type="default" r:id="rStory"/>')
    add('paragraphs-page-number-numpages-simple-field', 'paragraphs',
        'Three-page running story with simple PAGE and NUMPAGES fields in one italic header line',
        folio_texts + [f'Leaf {index} of 3' for index in range(1, 4)], folio_body, sect=folio_sect, styles_xml=ledger_styles,
        story=('header', para(runs=folio_header, props='<w:spacing w:after="0"/>')),
        assertions=[{'type': 'marker-region', 'version': 2, 'marker': str(index + 1), 'occurrence': 1,
                     'page': index + 1, 'rect': [72, 30, 540, 65]} for index in range(2)])
    # Docxodus #1272: complex PAGE and NUMPAGES fields in a footer line that is wholly a tracked
    # deletion, so both instructions are w:delInstrText. Markup view still shows the struck line,
    # "Sheet N of 3", on every page. Both cached results are 1, so the inventory (one 1, one 2,
    # four 3s) fails a cached PAGE or NUMPAGES. The control is the same footer left undeleted.
    sheet_texts = [f'Rowan{index:02d} tally ledger audited.' for index in range(1, 4)]
    sheet_body = ''.join(para(text, '<w:pageBreakBefore/>' if index else '') for index, text in enumerate(sheet_texts))
    sheet_sect = section().replace('<w:sectPr>', '<w:sectPr><w:footerReference w:type="default" r:id="rStory"/>')
    for case_id, deleted in [('paragraphs-page-number-deleted-field', True), ('paragraphs-page-number-deleted-field-control', False)]:
        text_tag, instruction_tag = ('delText', 'delInstrText') if deleted else ('t', 'instrText')
        sheet_run = '<w:r><w:rPr><w:i/><w:sz w:val="24"/></w:rPr>{}</w:r>'
        def sheet_text(content, tag=text_tag):
            return sheet_run.format(f'<w:{tag} xml:space="preserve">{content}</w:{tag}>')
        def sheet_field(instruction):
            return (sheet_run.format('<w:fldChar w:fldCharType="begin"/>') + sheet_text(instruction, instruction_tag)
                    + sheet_run.format('<w:fldChar w:fldCharType="separate"/>') + sheet_text('1')
                    + sheet_run.format('<w:fldChar w:fldCharType="end"/>'))
        sheet_footer = sheet_text('Sheet ') + sheet_field(' PAGE ') + sheet_text(' of ') + sheet_field(' NUMPAGES ')
        if deleted:
            sheet_footer = '<w:del w:id="31" w:author="Rowan Reviewer" w:date="2026-09-12T10:00:00Z">' + sheet_footer + '</w:del>'
        add(case_id, 'paragraphs',
            'Three-page running story whose footer PAGE and NUMPAGES fields ' + ('sit inside a tracked deletion, shown in markup (Docxodus #1272)'
                                                                                 if deleted else 'are not deleted, shown in markup (control)'),
            sheet_texts + [f'Sheet {index} of 3' for index in range(1, 4)], sheet_body, sect=sheet_sect, styles_xml=ledger_styles,
            story=('footer', para(runs=sheet_footer, props='<w:spacing w:after="0"/>')),
            assertions=[{'type': 'marker-region', 'version': 2, 'marker': str(index + 1), 'occurrence': 1,
                         'page': index + 1, 'rect': [72, 720, 540, 780]} for index in range(2)])
        cases[-1]['profile'] = {'review': 'markup', 'comments': 'hidden'}
    # Regression coverage for Docxodus #1126: horizontal border spacing on indented, hanging and
    # adjacent grouped paragraphs. Text keeps its indentation; borders sit outside it.
    spacing_texts = ['SpacingPlain Juniper card keeps its text at the margin.',
                     'SpacingIndent Juniper card keeps its text at the left indent.',
                     'SpacingGroupOne ' + ('Juniper grouped card wraps across the full measure of its text band. ' * 2).strip(),
                     'SpacingGroupTwo Juniper grouped card shares the same border.',
                     'SpacingHanging ' + ('Juniper hanging card wraps beneath its hanging indent. ' * 3).strip()]
    def spaced_border(space, size='8'):
        return '<w:pBdr>' + ''.join(f'<w:{side} w:val="single" w:sz="{size}" w:space="{space}" w:color="246B7D"/>'
                                    for side in ('top', 'left', 'bottom', 'right')) + '</w:pBdr>'
    spacing_props = [spaced_border('4'),
                     spaced_border('12') + '<w:ind w:left="1440" w:right="720"/>',
                     spaced_border('8') + '<w:ind w:left="720"/>',
                     spaced_border('8') + '<w:ind w:left="720"/>',
                     spaced_border('6', '4') + '<w:ind w:left="1440" w:hanging="720"/>']
    spacing_body = ''.join(para(text, props + '<w:spacing w:before="240" w:after="0"/>' if index in (0, 1, 2, 4) else props + '<w:spacing w:after="0"/>')
                           for index, (text, props) in enumerate(zip(spacing_texts, spacing_props)))
    add('paragraphs-border-spacing-indented', 'paragraphs',
        'Bordered Juniper cards with positive spacing, indents, a grouped pair and a hanging indent',
        spacing_texts, spacing_body, styles_xml=ledger_styles,
        assertions=[{'type': 'marker-reference-position', 'version': 1, 'marker': marker, 'tolerancePt': 0.5}
                    for marker in ('SpacingPlain', 'SpacingIndent', 'SpacingGroupOne', 'SpacingGroupTwo', 'SpacingHanging')])
    # Regression coverage for Docxodus #1125: half-point width and height together, with ink
    # placed near every page edge by small margins.
    edge_texts = ['EdgeTop Rowan card begins near the upper edge.'] + [f'Rowan{index:02d} edge register line.' for index in range(1, 65)] + ['EdgeEnd Rowan card ends near the lower edge.']
    edge_sect = ('<w:sectPr><w:pgSz w:w="12130" w:h="17570"/><w:pgMar w:top="360" w:right="360" w:bottom="360" w:left="360" '
                 'w:header="180" w:footer="180" w:gutter="0"/><w:cols w:num="1" w:space="480"/></w:sectPr>')
    edge_body = ''.join(para(text, '<w:jc w:val="right"/>' if index % 2 else '') for index, text in enumerate(edge_texts))
    add('paragraphs-page-size-edge-ink', 'paragraphs', 'Rowan card with half-point width and height and ink near every edge',
        edge_texts, edge_body, sect=edge_sect, styles_xml=ledger_styles,
        assertions=[{'type': 'marker-reference-position', 'version': 1, 'marker': marker, 'tolerancePt': 0.5}
                    for marker in ('EdgeTop', 'Rowan63', 'EdgeEnd')])
    # core-v18: rendering regressions from Docxodus #1164, #1168, #1171 and #1178-#1182. Lines use
    # exact spacing so each page band holds a known number of lines.
    def exact(twips):
        return f'<w:widowControl w:val="0"/><w:spacing w:before="0" w:after="0" w:line="{twips}" w:lineRule="exact"/>'
    # Docxodus #1164: A4 with 1417-twip (70.85pt) margins around a 14004-twip body band. Twelve exact
    # lines one twip short of the band must stay on page 1; one twip over, the last line moves to page 2.
    # The one-twip margins keep a correct paginator off floating-point ties. Controls use 1416/1418 twips
    # (70.8pt/70.9pt), which have the same band but no fractional tenth of a point.
    for name, margins in [('1417', (1417, 1417, 1417, 1417)), ('1417-control', (1416, 1418, 1418, 1416))]:
        for fill, last, page in [('underfull', 1166, 1), ('overfull', 1168, 2)]:
            top, right, bottom, left = margins
            sect = (f'<w:sectPr><w:pgSz w:w="11906" w:h="16838"/><w:pgMar w:top="{top}" w:right="{right}" w:bottom="{bottom}" '
                    f'w:left="{left}" w:header="709" w:footer="709" w:gutter="0"/><w:cols w:space="708"/></w:sectPr>')
            texts = [f'Geometry{i:02d} Fir margin register entry.' for i in range(1, 13)]
            body = ''.join(para(text, exact(last if i == 12 else 1167)) for i, text in enumerate(texts, 1))
            fill_label = 'fall one twip short of' if fill == 'underfull' else 'overfill by one twip'
            add(f'paragraphs-page-margins-{name}-{fill}', 'paragraphs',
                f'A4 page with {"1417-twip" if name == "1417" else "1416/1418-twip control"} margins; twelve exact lines {fill_label} the body band',
                texts, body, sect=sect, styles_xml=ledger_styles,
                assertions=[{'type': 'marker-region', 'version': 2, 'marker': 'Geometry12', 'occurrence': 1, 'page': page,
                             'rect': [60, 60, 540, 790]},
                            {'type': 'marker-reference-position', 'version': 1, 'marker': 'Geometry01', 'tolerancePt': 0.5},
                            {'type': 'marker-reference-position', 'version': 1, 'marker': 'Geometry12', 'tolerancePt': 0.5}])
    # Positive exact heights keep #1168's clipping. The unchanged exact-zero inputs below use
    # Word's content-height behavior (#1339); their marker positions are checked against references.
    exact_borders = '<w:tblBorders>' + ''.join(f'<w:{side} w:val="single" w:sz="6" w:color="444444"/>' for side in ('top', 'left', 'bottom', 'right', 'insideH', 'insideV')) + '</w:tblBorders>'
    def exact_table(rows, borders=exact_borders):
        return ('<w:tbl><w:tblPr><w:tblW w:w="7200" w:type="dxa"/>' + borders + '<w:tblLayout w:type="fixed"/></w:tblPr>'
                '<w:tblGrid><w:gridCol w:w="3600"/><w:gridCol w:w="3600"/></w:tblGrid>' + ''.join(rows) + '</w:tbl>')
    def exact_row(height, cells, rule='exact', header=False):
        props = ('<w:tblHeader/>' if header else '') + f'<w:trHeight w:val="{height}" w:hRule="{rule}"/>'
        return '<w:tr><w:trPr>' + props + '</w:trPr>' + ''.join(f'<w:tc><w:tcPr><w:tcW w:w="3600" w:type="dxa"/></w:tcPr>{c}</w:tc>' for c in cells) + '</w:tr>'
    blank = para(runs=run('     '), props='<w:spacing w:after="0"/>')
    tight = '<w:spacing w:after="0"/>'
    for name, hidden in [('exact-hidden-paragraph', True), ('exact-hidden-control', False)]:
        texts, rows = [], []
        for index in range(1, 4):
            left, right = f'Hidden{index:02d} Birch record.', f'Entry{index:02d} Exact cell.'
            texts += [left, right]
            cell_xml = para(left, tight) + (para(props=tight, runs='') + blank if index == 2 and hidden else para(props=tight, runs='') if index == 2 else '')
            rows.append(exact_row(300, [cell_xml, para(right, tight)]))
        texts.append('HiddenAfter The ledger continues below the table.')
        add('tables-row-height-' + name, 'tables',
            'Exact 15pt rows; the second row cell ' + ('holds three paragraphs, the third wholly hidden by the row height' if hidden else 'holds two paragraphs, the second partly hidden'),
            texts, exact_table(rows) + para(texts[-1], tight), sect=section().replace('w:footer="720"', 'w:footer="720" w:gutter="0"'), styles_xml=row_styles,
            assertions=[{'type': 'marker-reference-position', 'version': 1, 'marker': marker, 'tolerancePt': 0.5} for marker in ('Hidden03', 'HiddenAfter')])
    for name, only in [('exact-zero-borderless', False), ('exact-zero-only', True)]:
        texts = ['ZeroBefore The register opens above the table.']
        rows = []
        for index in range(1, 4):
            if only or index == 2:
                rows.append(exact_row(0, [blank, blank]))
            else:
                left, right = f'Zero{index:02d} Rowan record.', f'Entry{index:02d} Visible cell.'
                texts += [left, right]
                rows.append(exact_row(360, [para(left, tight), para(right, tight)], rule='atLeast'))
        texts.append('ZeroAfter The register continues below the table.')
        body = para(texts[0], tight) + exact_table(rows, '<w:tblBorders>' + ''.join(f'<w:{side} w:val="nil"/>' for side in ('top', 'left', 'bottom', 'right', 'insideH', 'insideV')) + '</w:tblBorders>') + para(texts[-1], tight)
        add('tables-row-height-' + name, 'tables',
            'Borderless table ' + ('made only of exact zero-height rows' if only else 'with one exact zero-height row between two visible rows'),
            texts, body, sect=section().replace('w:footer="720"', 'w:footer="720" w:gutter="0"'), styles_xml=row_styles,
            assertions=[{'type': 'marker-reference-position', 'version': 1, 'marker': 'ZeroAfter', 'tolerancePt': 0.5}]
            + ([] if only else [{'type': 'marker-reference-position', 'version': 1, 'marker': 'Zero03', 'tolerancePt': 0.5}]))
    # Docxodus #1339: reuse the original Word-adjudicated row fixtures from 7851026. Times
    # New Roman throughout, so a Word capture keeps the declared family and can be eligible.
    rg_font = 'Times New Roman'
    rg_styles = (f'<w:styles xmlns:w="{W}"><w:docDefaults><w:rPrDefault><w:rPr><w:rFonts w:ascii="{rg_font}" w:hAnsi="{rg_font}" w:cs="{rg_font}"/>'
                 '<w:sz w:val="22"/></w:rPr></w:rPrDefault><w:pPrDefault><w:pPr><w:widowControl w:val="0"/><w:spacing w:before="0" w:after="0" w:line="320" w:lineRule="exact"/>'
                 '</w:pPr></w:pPrDefault></w:docDefaults><w:style w:type="paragraph" w:default="1" w:styleId="Normal"><w:name w:val="Normal"/></w:style></w:styles>')
    rg_sect = section().replace('w:footer="720"', 'w:footer="720" w:gutter="0"')
    def rg_borders(on):
        sides = ('top', 'left', 'bottom', 'right', 'insideH', 'insideV')
        if on:
            return '<w:tblBorders>' + ''.join(f'<w:{s} w:val="single" w:sz="8" w:space="0" w:color="000000"/>' for s in sides) + '</w:tblBorders>'
        return '<w:tblBorders>' + ''.join(f'<w:{s} w:val="nil"/>' for s in sides) + '</w:tblBorders>'
    def rg_cell(body, width):
        return f'<w:tc><w:tcPr><w:tcW w:w="{width}" w:type="dxa"/></w:tcPr>{body}</w:tc>'
    def rg_row(cells, height=None, rule='exact', header=False):
        props = '' if height is None else (f'<w:trHeight w:hRule="{rule}"/>' if height == 'absent' else f'<w:trHeight w:val="{height}" w:hRule="{rule}"/>')
        props += '<w:tblHeader/>' if header else ''
        return '<w:tr>' + ('<w:trPr>' + props + '</w:trPr>' if props else '') + ''.join(cells) + '</w:tr>'
    def rg_table(rows, widths, bordered, margins):
        return (f'<w:tbl><w:tblPr><w:tblW w:w="{sum(widths)}" w:type="dxa"/>{rg_borders(bordered)}<w:tblLayout w:type="fixed"/>'
                '<w:tblCellMar>' + ''.join(f'<w:{s} w:w="{m}" w:type="dxa"/>' for s, m in zip(('top', 'left', 'bottom', 'right'), margins)) + '</w:tblCellMar>'
                '</w:tblPr><w:tblGrid>' + ''.join(f'<w:gridCol w:w="{w}"/>' for w in widths) + '</w:tblGrid>' + ''.join(rows) + '</w:tbl>')
    side_margins, no_margins = ('0', '108', '0', '108'), ('0', '0', '0', '0')
    def rg_add(case_id, description, texts, body, sect=rg_sect, clipped=None):
        markers = [t.split()[0] for t in texts]
        add(case_id, 'tables', description, texts, body, sect=sect, styles_xml=rg_styles, font=rg_font,
            assertions=[{'type': 'marker-reference-position', 'version': 1, 'marker': m, 'tolerancePt': 0.5} for m in markers])
        if clipped:
            cases[-1]['clippedTokens'] = clipped
    # #1339: an exact row of height 0 (or with no height stated) is laid out at its content height;
    # the control's positive exact heights, down to one twip, still clip.
    def zero_case(case_id, description, variants):
        texts, body, clipped = [], '', {}
        for label, height, bordered, lines, hidden in variants:
            def two(prefix, count, line=None):
                cells = []
                for side in ('L', 'R'):
                    words = [f'{label}{prefix}{i}{side}' for i in range(1, count + 1)]
                    content = ''.join(para(w, exact(line)) if line else para(w) for w in words) if count else para(runs=run(' '))
                    cells.append(rg_cell(content, 4000))
                    texts.extend(words[:1] if hidden else words)
                    if hidden:
                        clipped.update({w: 1 for w in words[1:]})
                return cells
            texts.append(f'{label}Before')
            rows = [rg_row(two('Top', 1), 360, 'atLeast'), rg_row(two('Mid', lines, 320 if hidden else None), height),
                    rg_row(two('Bot', 1), 360, 'atLeast')]
            texts.append(f'{label}After')
            body += para(f'{label}Before') + rg_table(rows, [4000, 4000], bordered, side_margins) + para(f'{label}After')
        rg_add(case_id, description, texts, body, clipped=clipped or None)
    zero_case('tables-row-height-exact-zero-content-times-new-roman',
              'Exact rows of height 0 or with no height, one and three lines, borderless and bordered, between atLeast rows (Docxodus #1339)',
              [('Alpha', 0, False, 1, False), ('Bravo', 0, True, 1, False), ('Charlie', 0, False, 3, False), ('Kilo', 'absent', True, 1, False)])
    zero_case('tables-row-height-exact-tiny-control-times-new-roman',
              'Control: exact rows of one twip (empty) and eight points (three lines, two hidden) clip to their height (Docxodus #1339)',
              [('Echo', 1, False, 0, False), ('Foxtrot', 1, True, 0, False), ('Lima', 160, True, 3, True)])
    # #1201: a zero-width first grid column (zero tcW, zero cell margins, fixed layout). Its cells
    # hold empty paragraphs, so the case asserts the layout and the export, not clipped glyphs.
    for case_id, width, description in [('tables-zero-width-column-times-new-roman', 0, 'A zero-width first column'),
                                        ('tables-zero-width-column-control-times-new-roman', 480, 'Control: a 24pt first column')]:
        texts, body = [], ''
        for label, height, rule, bordered in [('Alder', 360, 'exact', False), ('Birch', 360, 'atLeast', False), ('Dogwood', 360, 'exact', True)]:
            texts += [f'{label}Before table.', f'{label}Wide cell.', f'{label}After table.']
            body += para(texts[-3]) + rg_table([rg_row([rg_cell(para(runs=''), width), rg_cell(para(texts[-2]), 5400 - width)], height, rule)],
                                               [width, 5400 - width], bordered, no_margins) + para(texts[-1])
        rg_add(case_id, description + ' in exact and atLeast 18pt rows, borderless and bordered (Docxodus #1201)', texts, body)
    # Docxodus #1171: a repeated header row with exact and atLeast rules, and a bordered paragraph
    # inside an exact row. Header text repeats once per page, so it is counted, not used as a marker.
    for rule in ('exact', 'atLeast'):
        texts, rows = [], [exact_row(400, [para('HeaderLeft Ledger column.', tight), para('HeaderRight Entry column.', tight)], rule=rule, header=True)]
        for index in range(1, 61):
            left, right = f'Cedar{index:02d} Repeated ledger.', f'Entry{index:02d} Header table.'
            texts += [left, right]
            rows.append(exact_row(360, [para(left, tight), para(right, tight)]))
        texts += ['HeaderLeft Ledger column.', 'HeaderRight Entry column.'] * 2
        add('tables-header-repeat-' + rule.lower(), 'tables', f'Sixty exact rows under a repeated {rule} header row across two pages',
            texts, exact_table(rows), sect=section().replace('w:footer="720"', 'w:footer="720" w:gutter="0"'), styles_xml=row_styles,
            assertions=[{'type': 'marker-reference-position', 'version': 1, 'marker': marker, 'tolerancePt': 0.5} for marker in ('Cedar01', 'Cedar35', 'Cedar60')])
    for rule in ('exact', 'atLeast'):
        boxed = '<w:pBdr>' + ''.join(f'<w:{side} w:val="single" w:sz="12" w:space="2" w:color="246B7D"/>' for side in ('top', 'left', 'bottom', 'right')) + '</w:pBdr><w:spacing w:after="0"/>'
        texts = ['BoxClip Juniper card.', 'BoxCell Neighbour cell.', 'BoxAfter The card register continues.']
        cell_xml = para(props=boxed, runs=run(texts[0] + ' ') + '<w:r><w:br/></w:r><w:r><w:br/></w:r>' + run('   '))
        body = exact_table([exact_row(360, [cell_xml, para(texts[1], tight)], rule=rule)]) + para(texts[2], tight)
        add('tables-row-height-' + ('exact' if rule == 'exact' else 'atleast') + '-border-clip', 'tables',
            f'Three-line bordered paragraph in an 18pt {rule} row' + (', clipped by the row height with side borders kept; border clipping is measured by the raster score only' if rule == 'exact' else ' (control: the row grows)'),
            texts, body, sect=section().replace('w:footer="720"', 'w:footer="720" w:gutter="0"'), styles_xml=row_styles,
            assertions=[{'type': 'marker-reference-position', 'version': 1, 'marker': marker, 'tolerancePt': 0.5} for marker in ('BoxClip', 'BoxAfter')])
    # Docxodus #1178-#1182: footnote layout around long and carried notes. Every body and note line
    # is an exact 18pt line, so a 648pt body band holds 36 lines.
    note_props = exact(360)
    def reference(number):
        return ' <w:r><w:rPr><w:vertAlign w:val="superscript"/></w:rPr><w:footnoteReference w:id="' + str(number) + '"/></w:r>'
    def note(prefix, count, keep=False):
        lines = [f'{prefix}{i:03d} Spruce note line.' for i in range(1, count + 1)]
        props = note_props + ('<w:keepLines/>' if keep else '')
        if keep:
            content = para(props=props, runs='<w:r><w:rPr><w:vertAlign w:val="superscript"/></w:rPr><w:footnoteRef/></w:r>' + run(' ') + '<w:r><w:br/></w:r>'.join(run(x) for x in lines))
        else:
            content = ''.join(para(props=props, runs=('<w:r><w:rPr><w:vertAlign w:val="superscript"/></w:rPr><w:footnoteRef/></w:r>' + run(' ') if i == 0 else '') + run(x)) for i, x in enumerate(lines))
        return lines, content
    def cite(text, number):
        return para(props=note_props, runs=run(text + ' ').replace('</w:t></w:r>', '</w:t></w:r>', 1).rstrip() + reference(number).strip())
    def body_lines(prefix, count):
        lines = [f'{prefix}{i:02d} Spruce body line.' for i in range(1, count + 1)]
        return lines, ''.join(para(x, note_props) for x in lines)
    note_section = section().replace('w:footer="720"', 'w:footer="720" w:gutter="0"')
    # #1217: the mandatory empty paragraph after a nested table is structural. A synthetic
    # full-size blank run there used to protrude from an otherwise fitting footnote's band.
    body_text = [f'WillowBody{i:02d} Reed ledger line.' for i in range(1, 62)]
    note_text = [f'WillowNote{i:02d} Reed note row.' for i in range(1, 4)]
    note_rows = [para(props=note_props, runs=(
        '<w:r><w:rPr><w:vertAlign w:val="superscript"/></w:rPr><w:footnoteRef/></w:r>'
        + run(' ') if i == 0 else '') + run(text)) for i, text in enumerate(note_text)]
    def note_table(contents, columns=1):
        width = 4320 // columns
        return ('<w:tbl><w:tblPr><w:tblW w:w="4320" w:type="dxa"/>'
                '<w:tblLayout w:type="fixed"/></w:tblPr><w:tblGrid>' + f'<w:gridCol w:w="{width}"/>' * columns
                + '</w:tblGrid>' + ''.join('<w:tr>' + ''.join(
                    f'<w:tc><w:tcPr><w:tcW w:w="{width}" w:type="dxa"/></w:tcPr>' + cell + '</w:tc>'
                    for cell in ([content] if isinstance(content, str) else content))
                    + '</w:tr>' for content in contents) + '</w:tbl>')
    # The reference importer needs a paragraph after a footnote table. Its one-twip line
    # avoids padding away the nested cell's overflowing synthetic blank on unfixed renderers.
    note_table_tail = '<w:p><w:pPr><w:spacing w:before="0" w:after="0" w:line="1" w:lineRule="exact"/><w:rPr><w:sz w:val="2"/></w:rPr></w:pPr></w:p>'
    for nested in (False, True):
        content = note_table(note_rows)
        if nested:
            content = note_table([content + '<w:p/>'])
        add('notes-fitting-' + ('nested-table' if nested else 'table-control'), 'notes',
            'Three-row footnote table' + (' nested in a cell with an unformatted structural tail paragraph'
                                         if nested else ' without an enclosing table (control)'),
            body_text + ['1', '1'] + note_text,
            cite(body_text[0], 1) + ''.join(para(text, note_props) for text in body_text[1:]),
            sect=note_section, styles_xml=ledger_styles, footnote_list=[(1, content + note_table_tail)],
            assertions=[{'type': 'same-page', 'version': 1,
                         'markers': ['WillowBody01', 'WillowNote01', 'WillowNote03']}])
    # Whole rows are the control for nesting, and three lines control each oversized cell shape.
    for name, count, nested, packed, columns, wrapped in [
            ('nested', 80, True, False, 1, False), ('rows-control', 80, False, False, 1, False),
            ('tall-row', 80, False, True, 1, False), ('tall-row-control', 3, False, True, 1, False),
            ('nested-wrapped', 80, True, True, 2, True), ('nested-wrapped-control', 3, True, True, 2, True),
            ('row-wrapped', 80, False, True, 2, True), ('row-wrapped-control', 3, False, True, 2, True)]:
        lines = [[f'Pine{col + 1}N{i:03d} Row.' for i in range(1, count + 1)] for col in range(columns)]
        paragraphs = []
        for col, labels in enumerate(lines):
            ref = ('<w:r><w:rPr><w:vertAlign w:val="superscript"/></w:rPr><w:footnoteRef/></w:r>'
                   + run(' ') if col == 0 else '')
            paragraphs.append([para(props=note_props, runs=ref + '<w:r><w:br/></w:r>'.join(run(x) for x in labels))]
                              if wrapped else [para(props=note_props, runs=(ref if i == 0 else '') + run(text))
                                               for i, text in enumerate(labels)])
        contents = [[''.join(items) for items in paragraphs]] if packed else list(zip(*paragraphs))
        content = note_table(contents, columns)
        if nested:
            content = note_table([content + '<w:p/>'])
        # Literal page membership from the independently captured Word inputs. All body and
        # note markers bind candidates; the existing adjudication policy keeps LO calibration
        # distinct from Word layout rather than changing any scorer or tolerance.
        word_pages = {f'WillowBody{i:02d}': (1 if i == 1 else 3 if i <= 25 else 4)
                      if count == 80 else (1 if i <= 32 else 2) for i in range(1, 62)}
        word_pages.update({f'Pine{col + 1}N{i:03d}': (1 if i <= 34 else 2 if i <= 69 else 3)
                           if count == 80 else 1 for col in range(columns) for i in range(1, count + 1)})
        add('notes-table-flow-' + name + '-times-new-roman', 'notes',
            f'{count} lines in a {columns}-cell footnote table with '
            + ('one wrapped paragraph per cell' if wrapped else 'separate paragraphs')
            + (' inside a nested table' if nested else '') + (' (control)' if 'control' in name else ''),
            body_text + ['1', '1'] + [text for labels in lines for text in labels],
            cite(body_text[0], 1) + ''.join(para(text, note_props) for text in body_text[1:]),
            sect=note_section, styles_xml=ledger_styles.replace(FONT, 'Times New Roman'),
            font='Times New Roman', footnote_list=[(1, content + note_table_tail)],
            assertions=[{'type': 'same-page', 'version': 1,
                         'markers': ['WillowBody01'] + [labels[0].split()[0] for labels in lines]}]
                + [{'type': 'marker-region', 'version': 2, 'marker': marker, 'occurrence': 1,
                    'page': page, 'rect': [60, 60, 552, 732], 'adjudicated': 'word'}
                   for marker, page in word_pages.items()])
    # #1178: a note that fills nearly a whole page under its citing line, cited first and mid-page.
    for name, before in [('notes-tall-note-first-line', 0), ('notes-tall-note-mid-page', 10)]:
        lead, lead_xml = body_lines('TallLead', before)
        tall, tall_xml = note('TallNote', 70)
        after, after_xml = body_lines('TallBody', 30)
        texts = lead + ['TallCite Spruce register cites the tall note.', '1', '1'] + tall + after
        body = lead_xml + cite('TallCite Spruce register cites the tall note.', 1) + after_xml
        keep_line = 30 if before == 0 else 23
        add(name, 'notes', f'Seventy-line footnote cited on body line {before + 1}; the note fills nearly all of the rest of page 1',
            texts, body, sect=note_section, styles_xml=ledger_styles, footnote_list=[(1, tall_xml)],
            assertions=[{'type': 'marker-region', 'version': 2, 'marker': f'TallNote{keep_line:03d}', 'occurrence': 1, 'page': 1, 'rect': [60, 60, 552, 760]},
                        {'type': 'marker-reference-position', 'version': 1, 'marker': 'TallBody01', 'tolerancePt': 0.5},
                        {'type': 'marker-reference-position', 'version': 1, 'marker': 'TallNote070', 'tolerancePt': 0.5}])
    # Note text markers are taken from a note's second or later line: the first line begins with the
    # note number, whose superscript width differs between providers.
    # #1179: once a note continues onto the next page, no later note starts below it on its page.
    for name, long_count in [('notes-continued-note-last', 30), ('notes-continued-note-last-control', 4)]:
        lead, lead_xml = body_lines('SplitLead', 20)
        a_lines, a_xml = note('SplitNoteA', long_count)
        b_lines, b_xml = note('ShortNoteB', 2)
        after, after_xml = body_lines('SplitBody', 30)
        texts = lead + ['SplitCiteA Spruce register cites the long note.', '1', '1', 'SplitCiteB Spruce register cites the short note.', '2', '2'] + a_lines + b_lines + after
        body = lead_xml + cite('SplitCiteA Spruce register cites the long note.', 1) + cite('SplitCiteB Spruce register cites the short note.', 2) + after_xml
        last = a_lines[-1].split()[0]
        assertions = [{'type': 'marker-reference-position', 'version': 1, 'marker': marker, 'tolerancePt': 0.5} for marker in ('SplitCiteB', 'ShortNoteB002', last, 'SplitBody01')]
        if long_count > 4:
            assertions.append({'type': 'same-page', 'version': 1, 'markers': [last, 'ShortNoteB002']})
        add(name, 'notes', 'Two citations on page 1: a ' + ('thirty-line note that continues onto page 2' if long_count > 4 else 'four-line note that fits') + ', then a two-line note',
            texts, body, sect=note_section, styles_xml=ledger_styles, footnote_list=[(1, a_xml), (2, b_xml)], assertions=assertions)
    # #1182: a carried note that does not end on a page; later citations wait for its end.
    a_lines, a_xml = note('CarriedNote', 90)
    b_lines, b_xml = note('DeferredNoteB', 2)
    c_lines, c_xml = note('DeferredNoteC', 2)
    after, after_xml = body_lines('CarriedBody', 12)
    texts = ['CarriedCite Spruce register cites the carried note.', '1', '1', 'DeferredCiteB Spruce register cites a deferred note.', '2', '2',
             'DeferredCiteC Spruce register cites another deferred note.', '3', '3'] + a_lines + b_lines + c_lines + after
    body = (cite('CarriedCite Spruce register cites the carried note.', 1) + cite('DeferredCiteB Spruce register cites a deferred note.', 2)
            + cite('DeferredCiteC Spruce register cites another deferred note.', 3) + after_xml)
    # In Word reference PDFs, the citing paragraphs after a carried note start, with their notes, on
    # the page where the carried note ends; the page between holds only the continuation. LibreOffice
    # 25.8.7.3 places the first deferred citation beside the running continuation instead.
    word = {'adjudicated': 'word'}
    add('notes-carried-note-defers-citations', 'notes', 'Ninety-line note carried across pages; two later citations and their two-line notes follow it where the carried note ends (Word-adjudicated)',
        texts, body, sect=note_section, styles_xml=ledger_styles, footnote_list=[(1, a_xml), (2, b_xml), (3, c_xml)],
        assertions=[{'type': 'marker-region', 'version': 2, 'marker': 'CarriedCite', 'occurrence': 1, 'page': 1, 'rect': [60, 60, 552, 760]},
                    dict({'type': 'same-page', 'version': 1, 'markers': ['CarriedNote090', 'DeferredCiteB', 'DeferredNoteB002']}, **word),
                    {'type': 'same-page', 'version': 1, 'markers': ['DeferredCiteC', 'DeferredNoteC002']},
                    dict({'type': 'marker-region', 'version': 2, 'marker': 'DeferredCiteB', 'occurrence': 1, 'page': 3, 'rect': [60, 60, 552, 760]}, **word)])
    # #1180: a keep-with-next heading and the paragraph it keeps, near the foot of a page whose note
    # continues onto the next one. The kept pair must share a page.
    note_count, chain_lines = 30, 1
    lead, lead_xml = body_lines('KeepLead', 30)
    a_lines, a_xml = note('KeepCarried', note_count)
    b_lines, b_xml = note('KeepNoteTwo', 2)
    after, after_xml = body_lines('KeepTail', 40)
    heading = 'KeepHeading Spruce section heading.'
    chain = [f'KeepFollow{i:02d} Spruce kept paragraph line.' for i in range(1, chain_lines + 1)]
    texts = lead + ['KeepCite Spruce register cites the carried note.', '1', '1', heading] + chain + ['2', '2'] + a_lines + b_lines + after
    chain_xml = para(props=note_props + '<w:keepLines/>', runs='<w:r><w:br/></w:r>'.join(run(x) for x in chain) + reference(2))
    body = lead_xml + cite('KeepCite Spruce register cites the carried note.', 1) + para(heading, note_props + '<w:keepNext/>') + chain_xml + after_xml
    add('notes-keep-next-beside-continuation', 'notes', 'Keep-with-next heading and a one-line kept paragraph citing a two-line note after a thirty-line note cited on line 31',
        texts, body, sect=note_section, styles_xml=ledger_styles, footnote_list=[(1, a_xml), (2, b_xml)],
        assertions=[{'type': 'same-page', 'version': 1, 'markers': ['KeepHeading', 'KeepFollow01']}]
        + [{'type': 'marker-reference-position', 'version': 1, 'marker': marker, 'tolerancePt': 0.5} for marker in ('KeepHeading', 'KeepNoteTwo002', 'KeepTail01')])
    # A table row citing a keep-lines note too tall for the rest of the page.
    lead, lead_xml = body_lines('TableLead', 30)
    after, after_xml = body_lines('TableTail', 8)
    cell_xml = cite('TableCite Spruce row cites a kept note.', 1)
    table_xml = ('<w:tbl><w:tblPr><w:tblW w:w="9360" w:type="dxa"/>' + exact_borders + '<w:tblLayout w:type="fixed"/></w:tblPr>'
                 '<w:tblGrid><w:gridCol w:w="9360"/></w:tblGrid><w:tr><w:tc><w:tcPr><w:tcW w:w="9360" w:type="dxa"/></w:tcPr>' + cell_xml + '</w:tc></w:tr></w:tbl>')
    # Word reference PDFs move the citing row to the next page with its kept note; LibreOffice keeps
    # the row on page 1 and sends the note on alone.
    for count, name in [(12, 'notes-keep-lines-note-in-table'), (2, 'notes-keep-lines-table-fitting-control')]:
        a_lines, a_xml = note('TableKeepNote', count, keep=True)
        texts = lead + ['TableCite Spruce row cites a kept note.', '1', '1'] + a_lines + after
        pairing = {'type': 'same-page', 'version': 1, 'markers': ['TableCite', 'TableKeepNote002', 'TableTail01']}
        if count == 12:
            pairing['adjudicated'] = 'word'
        control_page = [] if count == 12 else [
            {'type': 'marker-region', 'version': 2, 'marker': 'TableCite', 'occurrence': 1, 'page': 1, 'rect': [60, 60, 552, 760]}]
        add(name, 'notes', ('Table row on body line 31 citing a twelve-line keep-lines note that does not fit below it; the row moves to the note\'s page (Word-adjudicated)' if count == 12 else
                           'Control for Docxodus #1217: the table row and its two-line kept note fit together on page 1'),
            texts, lead_xml + table_xml + after_xml, sect=note_section, styles_xml=ledger_styles, footnote_list=[(1, a_xml)],
            assertions=[{'type': 'same-page', 'version': 1, 'markers': ['TableKeepNote001', f'TableKeepNote{count:03d}']},
                        {'type': 'marker-region', 'version': 2, 'marker': 'TableLead30', 'occurrence': 1, 'page': 1, 'rect': [60, 60, 552, 760]}, pairing] + control_page)
    # Original decoration pairs for Docxodus #1220. Raster measurements, rather than text
    # inventories, distinguish line count, pattern and color; each reproducer has a simple control.
    decoration_styles = f'<w:styles xmlns:w="{W}"><w:docDefaults><w:rPrDefault><w:rPr><w:rFonts w:ascii="{FONT}" w:hAnsi="{FONT}"/><w:color w:val="000000"/><w:sz w:val="40"/></w:rPr></w:rPrDefault><w:pPrDefault><w:pPr><w:widowControl/><w:spacing w:after="120"/></w:pPr></w:pPrDefault></w:docDefaults></w:styles>'
    decoration_pairs = [
        ('double-underline', '<w:u w:val="double"/>', '<w:u w:val="single"/>'),
        ('double-strike', '<w:dstrike/>', '<w:strike/>'),
        ('underline-and-strike', '<w:strike/><w:u w:val="single"/>', '<w:u w:val="single"/>'),
        ('dotted-blue-underline', '<w:u w:val="dotted" w:color="0000FF"/>', '<w:u w:val="single" w:color="0000FF"/>'),
    ]
    for label, repro, control in decoration_pairs:
        for suffix, properties in [('', repro), ('-control', control)]:
            texts = ['CedarRule The archive crew labels each cedar tray.',
                     'PlainRule The next tray awaits inspection.']
            body = para(runs=run(texts[0], properties)) + para(texts[1])
            add('decoration-' + label + suffix, 'paragraphs',
                label.replace('-', ' ').title() + (' simpler control' if suffix else ' reproduction (Docxodus #1220)'),
                texts, body, styles_xml=decoration_styles)
    # Word-style revision bars use the text column as their origin, including zero indent.
    change_bar_styles = f'<w:styles xmlns:w="{W}"><w:docDefaults><w:rPrDefault><w:rPr><w:rFonts w:ascii="{FONT}" w:hAnsi="{FONT}"/><w:color w:val="000000"/><w:sz w:val="22"/></w:rPr></w:rPrDefault></w:docDefaults></w:styles>'
    for case_id, indent in [('revision-change-bar-zero-indent', 0), ('revision-change-bar-indented-control', 720)]:
        original, inserted = 'CedarBar The crew ', 'updates the cedar ledger.'
        insertion = '<w:ins w:id="1" w:author="Cedar Reviewer" w:date="2026-09-10T12:00:00Z">' + run(inserted) + '</w:ins>'
        body = para(props=f'<w:ind w:left="{indent}"/>', runs=run(original) + insertion)
        add(case_id, 'paragraphs', 'Word-style revision bar with ' + ('zero indent (Docxodus #1221)' if indent == 0 else 'half-inch indent control'),
            [original + inserted], body, styles_xml=change_bar_styles)
        cases[-1]['profile'] = {'review': 'markup', 'comments': 'hidden', 'markupPresentation': 'word'}
    # The bold-only revision inherits its font/size; the control states the same values explicitly.
    format_styles = f'<w:styles xmlns:w="{W}"><w:docDefaults><w:rPrDefault><w:rPr><w:rFonts w:ascii="{FONT}" w:hAnsi="{FONT}"/><w:sz w:val="24"/></w:rPr></w:rPrDefault></w:docDefaults></w:styles>'
    fonts = f'<w:rFonts w:ascii="{FONT}" w:hAnsi="{FONT}"/>'
    size = '<w:sz w:val="24"/>'
    for case_id, explicit in [('revision-label-inherited-font', False), ('revision-label-explicit-font-control', True)]:
        text = 'FormatLabel The cedar ledger is ready.'
        current = fonts + '<w:b/>' + size if explicit else '<w:b/>'
        previous = fonts + size if explicit else ''
        revision = '<w:rPrChange w:id="1" w:author="Cedar Reviewer" w:date="2026-09-10T12:00:00Z"><w:rPr>' + previous + '</w:rPr></w:rPrChange>'
        add(case_id, 'paragraphs', 'Bold-only formatting revision with ' + ('explicit matching font and size control' if explicit else 'inherited font and size (Docxodus #1222)'),
            [text], para(runs=run(text, current + revision)), styles_xml=format_styles)
        cases[-1]['profile'] = {'review': 'markup', 'comments': 'hidden'}
        cases[-1]['htmlAssertions'] = [{'type': 'marker-attribute', 'version': 1, 'marker': 'FormatLabel', 'attribute': 'title', 'equals': 'Bold added'}]
    # Docxodus #1271: one 10pt footnote line whose only run carries a pending formatting revision,
    # measured in markup view, and a control without the w:rPrChange. Docxodus underlines the
    # revised run with a border that hung below the note band, and its export refused the
    # document as clipped. Both notes must appear in full in the footnote area of page 1.
    note_run_props = f'<w:rFonts w:ascii="{FONT}" w:hAnsi="{FONT}"/><w:sz w:val="20"/>'
    for case_id, revised in [('notes-format-revision-markup', True), ('notes-format-revision-markup-control', False)]:
        cite_text, note_text = 'NoteCite Receiver maintenance', 'NoteQuartz A spare quartz plate remains in the cabinet.'
        revision = '<w:rPrChange w:id="31" w:author="Cedar Reviewer" w:date="2026-09-12T10:00:00Z"><w:rPr><w:i/></w:rPr></w:rPrChange>' if revised else ''
        note_xml = para(props='<w:spacing w:after="0" w:line="240" w:lineRule="auto"/>',
                        runs=f'<w:r><w:rPr>{note_run_props}<w:vertAlign w:val="superscript"/></w:rPr><w:footnoteRef/></w:r>' + run(' ' + note_text, note_run_props + revision))
        body = para(runs=run(cite_text) + '<w:r><w:rPr><w:vertAlign w:val="superscript"/></w:rPr><w:footnoteReference w:id="1"/></w:r>')
        add(case_id, 'notes', ('One-line footnote whose run carries a formatting revision, in markup view (Docxodus #1271)' if revised else
                               'Control: the same one-line footnote without the formatting revision, in markup view'),
            [cite_text, '1', '1', note_text], body, notes=('footnote', note_text), notes_xml=note_xml,
            assertions=[{'type': 'marker-region', 'version': 1, 'marker': 'NoteQuartz', 'occurrence': 1, 'page': 1, 'rect': [60, 650, 552, 750]},
                        {'type': 'same-page', 'version': 1, 'markers': ['NoteCite', 'NoteQuartz']}])
        cases[-1]['profile'] = {'review': 'markup', 'comments': 'hidden'}
    # Original numbered heading with a hidden paragraph mark, and visible-mark control.
    mark_styles = f'<w:styles xmlns:w="{W}"><w:docDefaults><w:rPrDefault><w:rPr><w:rFonts w:ascii="{FONT}" w:hAnsi="{FONT}"/><w:sz w:val="24"/></w:rPr></w:rPrDefault></w:docDefaults><w:style w:type="paragraph" w:default="1" w:styleId="Normal"><w:name w:val="Normal"/></w:style><w:style w:type="paragraph" w:styleId="Heading2"><w:name w:val="heading 2"/><w:basedOn w:val="Normal"/><w:pPr><w:outlineLvl w:val="1"/></w:pPr><w:rPr><w:b/></w:rPr></w:style></w:styles>'
    mark_numbering = f'<w:numbering xmlns:w="{W}"><w:abstractNum w:abstractNumId="1"><w:multiLevelType w:val="singleLevel"/><w:lvl w:ilvl="0"><w:start w:val="1"/><w:numFmt w:val="decimal"/><w:suff w:val="space"/><w:lvlText w:val="%1."/></w:lvl></w:abstractNum><w:num w:numId="1"><w:abstractNumId w:val="1"/></w:num></w:numbering>'
    for case_id, hidden in [('paragraph-mark-hidden-numbered-heading', True), ('paragraph-mark-visible-numbered-control', False)]:
        heading, following = 'CedarHeading.', 'CedarBody Return the archive folder before dusk.'
        props = '<w:pStyle w:val="Heading2"/><w:numPr><w:ilvl w:val="0"/><w:numId w:val="1"/></w:numPr><w:rPr><w:vanish w:val="' + ('1' if hidden else '0') + '"/></w:rPr>'
        add(case_id, 'paragraphs', 'Numbered heading with ' + ('hidden paragraph mark (Docxodus #1223)' if hidden else 'explicitly visible paragraph mark control'),
            ['1.', heading, following], para(heading, props) + para(' ' + following), styles_xml=mark_styles, numbering_xml=mark_numbering,
            assertions=[{'type': 'marker-reference-position', 'version': 1, 'marker': marker, 'tolerancePt': 0.5} for marker in ('CedarHeading.', 'CedarBody')])
    # Docxodus #1294: three run-in sections, each a heading whose hidden paragraph mark joins it to
    # the body paragraph after it. The heading carries keepNext and keepLines; the closing body
    # paragraph keeps its lines but not its block with the next one. Each section is three lines (the
    # heading shares the first) and 26 lead lines leave room for exactly two. The layout asserted is
    # the one Docxodus #1294 specifies: the closing paragraph's properties govern the joined block, so
    # two sections stay on page 1 and the third starts page 2. LibreOffice 25.8.7.3 applies the
    # heading's keepNext to the block and chains all three onto page 2; Word adjudication is pending.
    # The control gives the headings no keep properties, so the same split holds under either reading.
    run_in_lead = [f'AlderLead{i:02d} register retained.' for i in range(1, 27)]
    run_in_names = ['RunInAlder', 'RunInBirch', 'RunInCedar']
    for case_id, trigger in [('paragraph-mark-hidden-run-in-keep', True), ('paragraph-mark-hidden-run-in-keep-control', False)]:
        heading_keep = '<w:keepNext/><w:keepLines/>' if trigger else ''
        body = para(props=line_properties, runs='<w:r><w:br/></w:r>'.join(run(t) for t in run_in_lead))
        texts = list(run_in_lead)
        for name in run_in_names:
            lines = [f' {name}Body{i} clause text retained.' for i in range(1, 4)]
            body += para(f'{name}.', heading_keep + line_properties + '<w:rPr><w:b/><w:vanish/></w:rPr>')
            body += para(props='<w:keepLines/>' + line_properties, runs='<w:r><w:br/></w:r>'.join(run(t) for t in lines))
            texts += [f'{name}.'] + lines
        body += para('RunInClose', line_properties)
        add(case_id, 'paragraphs',
            'Run-in sections joined by hidden paragraph marks; ' + ('headings carry keepNext and keepLines, the closing paragraphs govern the block (behaviour specified by Docxodus #1294)'
                                                                       if trigger else 'headings without keep properties (control)'),
            texts + ['RunInClose'], body,
            assertions=[{'type': 'marker-region', 'version': 2, 'marker': marker, 'occurrence': 1,
                         'page': page, 'rect': [72, 60, 540, 720]}
                        for marker, page in [('RunInAlder.', 1), ('RunInBirchBody3', 1), ('RunInCedar.', 2)]])
    # Original manual labels with a hanging indent and two stops, plus a narrow left-tab control.
    tab_styles = f'<w:styles xmlns:w="{W}"><w:docDefaults><w:rPrDefault><w:rPr><w:rFonts w:ascii="{FONT}" w:hAnsi="{FONT}"/><w:sz w:val="24"/></w:rPr></w:rPrDefault></w:docDefaults></w:styles>'
    tab_entries = [('3.2.', 'CedarTitle01 Sample inventory', '7'),
                   ('3.12.', 'CedarTitle02 Storage schedule', '18'),
                   ('3.13.', 'CedarTitle03 Map register', '104')]
    for case_id, control in [('tabs-hanging-manual-labels', False), ('tabs-left-narrow-label-control', True)]:
        entries = tab_entries[:1] if control else tab_entries
        texts, body, markers = [], '', []
        for label, title, page in entries:
            stops = '<w:tab w:val="left" w:pos="1800"/>'
            if not control: stops += '<w:tab w:val="right" w:leader="dot" w:pos="9000"/>'
            props = '<w:tabs>' + stops + '</w:tabs><w:spacing w:after="0" w:line="240" w:lineRule="exact"/><w:ind w:left="1800" w:hanging="720"/>'
            content = run(label) + '<w:r><w:tab/></w:r>' + run(title + ' ')
            if not control: content += '<w:r><w:tab/></w:r>' + run(' ' + page)
            body += para(props=props, runs=content)
            texts += [label, title] + ([] if control else [page])
            markers += [title.split()[0]] + ([] if control else [page])
        add(case_id, 'paragraphs', 'Narrow manual label with a single left title tab control' if control else
            'Three manual labels with hanging indentation, a left title stop and right page-number stop with dot leader (Docxodus #1224)',
            texts, body, styles_xml=tab_styles,
            assertions=[{'type': 'marker-reference-position', 'version': 1, 'marker': marker,
                         'tolerancePt': 0.5} for marker in markers])
        if not control: cases[-1]['pdfTextNormalization'] = 'isolated-dot-leaders-v1'
    # Docxodus #1269: one paragraph whose three tabs fall on automatic stops, under a 12-twip or a
    # zero w:defaultTabStop, and a 720-twip control; the cases differ only in that value. The lead text
    # runs past 1,200 twips, the hundredth 12-twip stop. A space before each tab keeps the words
    # separate in PDF text extraction when a 12-twip stop leaves almost no gap.
    interval_runs = run('TabLead observatory inventory ') + '<w:r><w:tab/></w:r>' + run('TabNorth ') + '<w:r><w:tab/></w:r>' + run('TabEast ') + '<w:r><w:tab/></w:r>' + run('TabSouth ') + run('Copper lens.')
    interval_texts = ['TabLead observatory inventory', 'TabNorth', 'TabEast', 'TabSouth', 'Copper lens.']
    # A correct 12-twip tab advances under 0.6pt, so position cannot tell it from a dropped one; that
    # case catches a conversion failure and a half-inch fallback: each word must end before it would
    # on the half-inch grid, and start no more than 3pt left of the reference. A zero interval has no
    # automatic stops: Word for the web gives each tab no width (docs/results/default-tab-interval-word.md),
    # while LibreOffice uses its 1.25cm default. The Word-adjudicated zero case requires each word to
    # start no more than 3pt left of its zero-width position and at least 4pt before LibreOffice's
    # 1.25cm stop (half-inch stops lie further right). Where on the fine grid, or how close to the
    # preceding word, a word lands depends on the renderer's text measurement, which the raster score
    # measures. The control follows the reference.
    def interval_assertions(interval):
        if interval == 720:
            return [{'type': 'marker-reference-position', 'version': 1, 'marker': marker, 'tolerancePt': 0.5}
                    for marker in ('TabNorth', 'TabEast', 'TabSouth')]
        if interval == 12:
            return [{'type': 'marker-region', 'version': 2, 'marker': marker, 'occurrence': 1, 'page': 1, 'rect': [left, 60, right, 100]}
                    for marker, left, right in [('TabNorth', 223, 297), ('TabEast', 273, 362), ('TabSouth', 316, 441)]]
        return [{'type': 'marker-region', 'version': 2, 'marker': marker, 'occurrence': 1, 'page': 1, 'rect': [left, 60, right, 100], 'adjudicated': 'word'}
                for marker, left, right in [('TabNorth', 223, 292), ('TabEast', 273, 355), ('TabSouth', 316, 433)]]
    for case_id, interval, description in [
            ('tabs-default-interval-12', 12, 'Three tabs on automatic stops with a 12-twip default tab interval (Docxodus #1269)'),
            ('tabs-default-interval-0', 0, 'Three tabs on automatic stops with a zero default tab interval (Docxodus #1269)'),
            ('tabs-default-interval-720-control', 720, 'Three tabs on automatic stops with the half-inch default tab interval (control)')]:
        add(case_id, 'paragraphs', description, interval_texts,
            para(props='<w:spacing w:after="0" w:line="240" w:lineRule="exact"/>', runs=interval_runs), styles_xml=tab_styles,
            extra_parts={'word/settings.xml': f'<w:settings xmlns:w="{W}"><w:defaultTabStop w:val="{interval}"/>{SETTINGS_BODY}</w:settings>'},
            assertions=interval_assertions(interval))
    # #1275: leader lines whose right stop lies inside the right indent, and leader lines whose
    # entries carry inert markup (empty bookmark, non-breaking hyphen, underlined or struck tab
    # runs). Both share one plain control with neither.
    lead_entries = [('2.1.', 'AlderTitle01 Quarry access roads', '3'),
                    ('2.2.', 'AlderTitle02 Spillway', '12'),
                    ('2.3.', 'AlderTitle03 Culvert inspection and annual load ratings', '27'),
                    ('2.4.', 'AlderTitle04 Riprap', '140')]
    for case_id, kind in [('tabs-right-stop-in-right-indent', 'indent'),
                          ('tabs-right-stop-inline-markup', 'markup'),
                          ('tabs-right-stop-plain-control', 'control')]:
        texts, body, markers = [], '', []
        for i, (label, title, page) in enumerate(lead_entries):
            right = ' w:right="864"' if kind == 'indent' else ''
            props = ('<w:tabs><w:tab w:val="left" w:pos="1296"/><w:tab w:val="right" w:leader="dot" w:pos="9360"/></w:tabs>'
                     '<w:spacing w:after="0" w:line="240" w:lineRule="exact"/>'
                     f'<w:ind w:left="1296"{right} w:hanging="648"/>')
            tab_props = ''
            content = run(label)
            if kind == 'markup':
                tab_props = {2: '<w:u w:val="single"/>', 3: '<w:strike/>'}.get(i, '')
                if i == 0:
                    content = f'<w:bookmarkStart w:id="{i}" w:name="_AlderEntry{i}"/><w:bookmarkEnd w:id="{i}"/>' + content
            tab = f'<w:r><w:rPr>{tab_props}</w:rPr><w:tab/></w:r>'
            content += tab + run(title)
            if kind == 'markup' and i == 1:
                content += '<w:r><w:noBreakHyphen/></w:r>' + run('West')
                title += '-West'
            content += run(' ') + tab + run(' ' + page)
            body += para(props=props, runs=content)
            texts += [label, title, page]
            markers += [title.split()[0], page]
        add(case_id, 'paragraphs', {
            'indent': 'Four leader lines whose right page-number stop lies inside an 864-twip right indent (Docxodus #1275)',
            'markup': 'Four leader lines with an empty bookmark, a non-breaking hyphen, an underlined and a struck tab run (Docxodus #1275)',
            'control': 'Four plain leader lines with no right indent and no inline markup (control)'}[kind],
            texts, body, styles_xml=tab_styles,
            assertions=[{'type': 'marker-reference-position', 'version': 1, 'marker': marker,
                         'tolerancePt': 0.5} for marker in markers])
        cases[-1]['pdfTextNormalization'] = 'isolated-dot-leaders-v1'
    # #1285: four more leader-line shapes, each with an 864-twip right indent as above. Every
    # reproducer has a control that differs from it only in the trigger, except the wrapped titles,
    # whose control is tabs-right-stop-in-right-indent (the same entries with titles that fit).
    def leader_case(case_id, description, entries, stops, number_runs=None, wrap=None, target_pages=False):
        texts, body, markers = [], '', []
        for i, (label, title, page, second) in enumerate(entries):
            props = (f'<w:tabs>{stops(i)}</w:tabs><w:spacing w:after="0" w:line="240" w:lineRule="exact"/>'
                     '<w:ind w:left="1296" w:right="864" w:hanging="648"/>')
            content = run(label) + '<w:r><w:tab/></w:r>' + run(title + ' ') + '<w:r><w:tab/></w:r>'
            content += number_runs(i, page) if number_runs else run(' ' + page)
            if second: content += '<w:r><w:tab/></w:r>' + run(second)
            body += para(props=props, runs=wrap(i, content) if wrap else content)
            texts += [label, title, page] + ([second] if second else [])
            markers += [title.split()[0], title.split()[-1], page] + ([second] if second else [])
        for i in range(len(entries) if target_pages else 0):
            target = f'BirchTarget{i + 1:02d}'
            body += para(props='<w:pageBreakBefore/>', runs=f'<w:bookmarkStart w:id="{20 + i}" w:name="_Birch{i}"/>' + run(target) + f'<w:bookmarkEnd w:id="{20 + i}"/>')
            texts.append(target)
        add(case_id, 'paragraphs', description, texts, body, styles_xml=tab_styles,
            assertions=[{'type': 'marker-reference-position', 'version': 1, 'marker': marker,
                         'tolerancePt': 0.5} for marker in dict.fromkeys(markers)])
        cases[-1]['pdfTextNormalization'] = 'isolated-dot-leaders-v1'
    leader_stops = lambda i: '<w:tab w:val="left" w:pos="1296"/><w:tab w:val="right" w:leader="dot" w:pos="9360"/>'
    birch = [('2.1.', 'BirchTitle01 Quarry access roads', '2', None), ('2.2.', 'BirchTitle02 Spillway', '3', None),
             ('2.3.', 'BirchTitle03 Culvert inspection and annual load ratings', '4', None), ('2.4.', 'BirchTitle04 Riprap', '5', None)]
    # LibreOffice recomputes the field's result, so the space before it is a run of its own.
    pageref = lambda i, page: run(' ') + ('<w:r><w:fldChar w:fldCharType="begin"/></w:r>'
                               f'<w:r><w:instrText xml:space="preserve"> PAGEREF _Birch{i} \\h </w:instrText></w:r>'
                               '<w:r><w:fldChar w:fldCharType="separate"/></w:r>' + run(page) +
                               '<w:r><w:fldChar w:fldCharType="end"/></w:r>')
    leader_case('tabs-right-stop-pageref-field', 'Four leader lines whose page numbers are PAGEREF complex fields to bookmarks on pages 2-5 (Docxodus #1285)',
                birch, leader_stops, number_runs=pageref, target_pages=True)
    leader_case('tabs-right-stop-pageref-control', 'The same four leader lines with plain-text page numbers (control)',
                birch, leader_stops, number_runs=lambda i, page: run(' ') + run(page), target_pages=True)
    leader_case('tabs-right-stop-wrapped-title', 'Four leader lines whose titles wrap past the right indent, the last to three lines (Docxodus #1285)',
                [('2.1.', 'CedarTitle01 Culvert inspection, annual load ratings and scour monitoring for the northern spillway approach', '27', None),
                 ('2.2.', 'CedarTitle02 Quarry access roads, haul route maintenance and dust suppression along the eastern boundary', '31', None),
                 ('2.3.', 'CedarTitle03 Riprap placement, toe protection and settlement surveys at the downstream face of the main embankment and the auxiliary outlet', '140', None),
                 ('2.4.', 'CedarTitle04 Spillway gates', '152', None)], leader_stops)
    # The first right stop (8800) lies inside the right indent; the next is a right stop at the
    # column edge or a left stop at 8900. The control moves both before the line end (8496).
    elm = [('2.1.', 'ElmTitle01 Spillway', '12', '34'), ('2.2.', 'ElmTitle02 Riprap', '56', '78'),
           ('2.3.', 'ElmTitle03 Culverts', '90', 'Ra'), ('2.4.', 'ElmTitle04 Outlets', '91', 'Rb')]
    def second_stops(first, right_second, left_second):
        return lambda i: (f'<w:tab w:val="left" w:pos="1296"/><w:tab w:val="right" w:leader="dot" w:pos="{first}"/>' +
                          (f'<w:tab w:val="right" w:pos="{right_second}"/>' if i < 2 else f'<w:tab w:val="left" w:pos="{left_second}"/>'))
    leader_case('tabs-right-stop-second-stop-in-indent', 'Four leader lines with a second stop after a right stop inside the right indent (Docxodus #1285)',
                elm, second_stops(8800, 9360, 8900))
    leader_case('tabs-right-stop-second-stop-control', 'The same four leader lines with both stops before the line end (control)',
                elm, second_stops(8000, 8400, 8100))
    fir = [('2.1.', 'FirTitle01 Quarry access roads', '3', None), ('2.2.', 'FirTitle02 Spillway', '12', None),
           ('2.3.', 'FirTitle03 Culvert inspection and annual load ratings', '27', None), ('2.4.', 'FirTitle04 Riprap', '140', None)]
    linked = lambda bookmark: lambda i, content: (
        f'<w:hyperlink w:anchor="_FirTarget{i}">' +
        (f'<w:bookmarkStart w:id="{30 + i}" w:name="_FirEntry{i}"/><w:bookmarkEnd w:id="{30 + i}"/>' if bookmark else '') +
        content + '</w:hyperlink>')
    leader_case('tabs-right-stop-linked-bookmark', 'Four linked leader lines, each with its bookmark inside the link (Docxodus #1285)',
                fir, leader_stops, wrap=linked(True))
    leader_case('tabs-right-stop-linked-control', 'The same four linked leader lines without bookmarks (control)',
                fir, leader_stops, wrap=linked(False))
    # Completion review: a short suffix can remain beside the overhanging stop, but a long one
    # must wrap into the column instead of being forced past the page in one no-wrap box.
    for long_tail in (False, True):
        suffix = ' '.join(f'TailWord{i:02}' for i in range(24)) if long_tail else 'Oak'
        props = ('<w:tabs><w:tab w:val="left" w:pos="1296"/><w:tab w:val="right" w:pos="8800"/>'
                 '<w:tab w:val="left" w:pos="8900"/></w:tabs><w:spacing w:after="0" w:line="240" w:lineRule="exact"/>'
                 '<w:ind w:left="1296" w:right="864" w:hanging="648"/>')
        content = (run('2.1.') + '<w:r><w:tab/></w:r>' + run('Spillway ') + '<w:r><w:tab/></w:r>'
                   + run(' 12 ') + '<w:r><w:tab/></w:r>' + run(suffix))
        add('tabs-right-stop-' + ('long-tail' if long_tail else 'short-tail-control'), 'paragraphs',
            'Long text after an overhanging right stop and a final left tab stays inside the column (Docxodus #1285)' if long_tail else
            'A short suffix after the same stops stays beside them (control)',
            ['2.1.', 'Spillway', '12', suffix], para(props=props, runs=content), styles_xml=tab_styles,
            assertions=[{'type': 'marker-region', 'version': 2, 'marker': 'TailWord23' if long_tail else 'Oak',
                         'occurrence': 1, 'page': 1, 'rect': [72, 72, 540, 200] if long_tail else [515, 70, 540, 85]}])
    # Original page-anchored footer frame and otherwise identical ordinary-flow control.
    frame_styles = f'<w:styles xmlns:w="{W}"><w:docDefaults><w:rPrDefault><w:rPr><w:rFonts w:ascii="{FONT}" w:hAnsi="{FONT}"/><w:sz w:val="24"/></w:rPr></w:rPrDefault><w:pPrDefault><w:pPr><w:spacing w:after="0" w:line="240" w:lineRule="exact"/></w:pPr></w:pPrDefault></w:docDefaults></w:styles>'
    frame_section = section().replace('<w:sectPr>', '<w:sectPr><w:footerReference w:type="default" r:id="rStory"/>')
    for case_id, framed in [('footer-paragraph-text-frame', True), ('footer-paragraph-flow-control', False)]:
        body_text, frame_text, centered = 'CedarFrameBody Keep the archive tray clear.', 'CedarFrame01 Archive ledger.', 'CedarSheet01 Page control.'
        properties = '<w:framePr w:w="10080" w:hAnchor="page" w:vAnchor="text" w:x="840" w:y="20" w:wrap="auto"/>' if framed else ''
        footer = para(frame_text, properties) + para(centered, '<w:jc w:val="center"/>')
        add(case_id, 'paragraphs', 'Footer paragraph with a page-anchored text frame (Docxodus #1225)' if framed else
            'Identical footer paragraphs without frame properties, preserving ordinary flow',
            [body_text, frame_text, centered], para(body_text), sect=frame_section,
            styles_xml=frame_styles, story=('footer', footer),
            assertions=[{'type': 'marker-reference-position', 'version': 1, 'marker': marker,
                         'tolerancePt': 0.5} for marker in ('CedarFrameBody', 'CedarFrame01', 'CedarSheet01')])
    # A margin comment that exceeds its HTML viewport, and the same short-note control.
    # PDFs deliberately hide comments; interactive readability is measured in delivered HTML.
    comment_styles = f'<w:styles xmlns:w="{W}"><w:docDefaults><w:rPrDefault><w:rPr><w:rFonts w:ascii="{FONT}" w:hAnsi="{FONT}"/><w:color w:val="000000"/><w:sz w:val="22"/></w:rPr></w:rPrDefault><w:pPrDefault><w:pPr><w:widowControl/><w:spacing w:after="120" w:line="276" w:lineRule="auto"/></w:pPr></w:pPrDefault></w:docDefaults></w:styles>'
    for case_id, count in [('comments-long-scrollable-margin', 240), ('comments-short-margin-control', 8)]:
        body_text = 'CedarCommentBody The archive crew checks the cedar ledger.'
        tokens = [f'CedarNote{i:03d}' for i in range(count)]
        comment = ('<w:comment w:id="0" w:author="Cedar Reviewer" w:initials="CR" w:date="2026-09-10T12:00:00Z">'
                   + para(' '.join(tokens)) + '</w:comment>')
        body = para(runs='<w:commentRangeStart w:id="0"/>' + run(body_text)
                    + '<w:commentRangeEnd w:id="0"/><w:r><w:commentReference w:id="0"/></w:r>')
        add(case_id, 'paragraphs', 'A 240-token margin comment extending beyond its HTML viewport (Docxodus #1226)' if count == 240 else
            'The same comment graph with an eight-token note that fits without scrolling',
            [body_text], body, styles_xml=comment_styles, comments_xml=comment)
        cases[-1]['htmlProfile'] = {'review': 'final', 'comments': 'margin'}
        cases[-1]['htmlAssertions'] = [{'type': 'marker-readable', 'version': 1, 'marker': tokens[-1], 'tokens': tokens}]
    # A three-level thread and three flat notes, with identical body and comment text.
    for case_id, threaded in [('comments-nested-reply-size', True), ('comments-flat-note-size-control', False)]:
        ids = ['00000010', '00000020', '00000030']
        body_text = 'CedarThreadBody The archive crew checks the cedar tray.'
        body = para(runs='<w:commentRangeStart w:id="0"/>' + run(body_text) + '<w:commentRangeEnd w:id="0"/>'
                    + ''.join(f'<w:r><w:commentReference w:id="{i}"/></w:r>' for i in range(3)))
        comments = ''.join(f'<w:comment w:id="{i}" w:author="Cedar ArchiveReviewerwithalongunbrokentoken" w:date="2026-09-10T12:00:00Z">'
                           + f'<w:p xmlns:w14="http://schemas.microsoft.com/office/word/2010/wordml" w14:paraId="{pid}">'
                           + run(f'CedarThread{i} Check the tray.') + '</w:p></w:comment>' for i, pid in enumerate(ids))
        topology = '<w15:commentsEx xmlns:w15="http://schemas.microsoft.com/office/word/2012/wordml">' + ''.join(
            f'<w15:commentEx w15:paraId="{pid}"' + (f' w15:paraIdParent="{ids[i - 1]}"' if threaded and i else '') + '/>'
            for i, pid in enumerate(ids)) + '</w15:commentsEx>'
        add(case_id, 'paragraphs', 'Root, reply and nested reply with a long author (Docxodus #1227)' if threaded else
            'The same three comment bodies and authors without parent relationships',
            [body_text], body, sect=section().replace('w:right="1440"', 'w:right="2880"'),
            styles_xml=comment_styles, comments_xml=comments, comments_extended_xml=topology)
        cases[-1]['htmlProfile'] = {'review': 'final', 'comments': 'margin'}
        cases[-1]['htmlAssertions'] = [{'type': 'marker-computed-style', 'version': 1, 'marker': f'CedarThread{i}',
                                       'property': 'font-size', 'equals': '13.6px'} for i in range(3)]
    # Header containment is isolated from nesting: one long author and a short-author control.
    for case_id, author in [('comments-long-author-header', 'CedarArchivistwithalongunbrokentoken'),
                            ('comments-short-author-header-control', 'Cy')]:
        body_text = 'CedarHeaderBody The archive crew checks the tray.'
        body = para(runs='<w:commentRangeStart w:id="0"/>' + run(body_text)
                    + '<w:commentRangeEnd w:id="0"/><w:r><w:commentReference w:id="0"/></w:r>')
        # The literal trailing space separates the author's marker from adjacent date text in HTML.
        comment = f'<w:comment w:id="0" w:author="{author} " w:date="2026-09-10T12:00:00Z">' + para('CedarHeaderNote Review the tray.') + '</w:comment>'
        add(case_id, 'paragraphs', 'A long unbroken author in a one-inch review margin (Docxodus #1227)' if len(author) > 2 else
            'The same note and margin with a short author whose header fits',
            [body_text], body, styles_xml=comment_styles, comments_xml=comment)
        cases[-1]['htmlProfile'] = {'review': 'final', 'comments': 'margin'}
        cases[-1]['htmlAssertions'] = [{'type': 'marker-computed-style', 'version': 1, 'marker': author,
                                       'property': 'font-size', 'equals': '12.24px'}]
    # Original durable UTC timestamp and legacy-only control. PDF comments stay hidden;
    # the inline HTML attribute independently measures the instant, without caption formatting.
    date = '2027-01-02T04:30:00Z'
    cid = 'http://schemas.microsoft.com/office/word/2016/wordml/cid'
    cex = 'http://schemas.microsoft.com/office/word/2018/wordml/cex'
    w14 = 'http://schemas.microsoft.com/office/word/2010/wordml'
    for modern in [True, False]:
        case_id = 'comments-durable-utc-timestamp' if modern else 'comments-legacy-utc-control'
        anchor = 'BirchDateAnchor The crew verifies the timestamp.'
        body = para(runs='<w:commentRangeStart w:id="4"/>' + run(anchor) +
                    '<w:commentRangeEnd w:id="4"/><w:r><w:commentReference w:id="4"/></w:r>')
        stamp = '2027-01-01T23:30:00Z' if modern else date
        comment = (f'<w:comment w:id="4" w:author="Birch Reviewer" w:date="{stamp}">'
                   f'<w:p xmlns:w14="{w14}" xmlns:mc="http://schemas.openxmlformats.org/markup-compatibility/2006" '
                   'mc:Ignorable="w14" w14:paraId="00DD00DD">' + run('BirchDateNote Check the clock.') + '</w:p></w:comment>')
        ids = f'<c:commentsIds xmlns:c="{cid}"><c:commentId c:paraId="00DD00DD" c:durableId="03CC03CC"/></c:commentsIds>'
        extensible = f'<e:commentsExtensible xmlns:e="{cex}"><e:commentExtensible e:durableId="03CC03CC" e:dateUtc="{date}"/></e:commentsExtensible>'
        add(case_id, 'paragraphs', 'Modern durable timestamp overrides legacy date (Docxodus #1228)' if modern else
            'The same effective timestamp supplied only in the legacy attribute', [anchor], body,
            styles_xml=comment_styles, comments_xml=comment, comments_ids_xml=ids if modern else None,
            comments_extensible_xml=extensible if modern else None)
        cases[-1]['htmlProfile'] = {'review': 'final', 'comments': 'inline'}
        cases[-1]['htmlAssertions'] = [{'type': 'marker-attribute', 'version': 1,
            'marker': 'BirchDateAnchor', 'attribute': 'data-date', 'equals': date}]
    # The year reproduction is paired with an authored year token, which is already
    # readable without generated date captions. Both use the same margin font contract.
    for authored in [False, True]:
        anchor = 'BirchYearAnchor The crew verifies the calendar.'
        body = para(runs='<w:commentRangeStart w:id="4"/>' + run(anchor) +
                    '<w:commentRangeEnd w:id="4"/><w:r><w:commentReference w:id="4"/></w:r>')
        note = 'BirchYearNote YearProof2027' if authored else 'BirchYearNote Check the calendar.'
        comment = f'<w:comment w:id="4" w:author="Birch Reviewer" w:date="{date}">' + para(note) + '</w:comment>'
        add('comments-authored-year-control' if authored else 'comments-margin-year', 'paragraphs',
            'An authored year token is readable independently of generated captions' if authored else
            'Margin date must include its calendar year (Docxodus #1228)', [anchor], body,
            styles_xml=comment_styles, comments_xml=comment)
        cases[-1]['htmlProfile'] = {'review': 'final', 'comments': 'margin'}
        marker = 'YearProof2027' if authored else '2027'
        cases[-1]['htmlAssertions'] = [
            {'type': 'marker-attribute', 'version': 1, 'marker': marker, 'attribute': 'data-date', 'equals': date},
            {'type': 'marker-readable', 'version': 1, 'marker': marker, 'tokens': ['BirchYearNote', marker] if authored else ['Jan', '2,', marker]}]
    # Independent original comment return link and ordinary body bookmark control.
    for comments in [True, False]:
        text = ['Juniper navigation anchor.', 'Juniper bookmark destination.', 'JuniperBodyReturn']
        start = '<w:commentRangeStart w:id="4"/>' if comments else ''
        end = '<w:commentRangeEnd w:id="4"/><w:r><w:commentReference w:id="4"/></w:r>' if comments else ''
        body = para(runs=start + run(text[0]) + end)
        body += para(runs='<w:bookmarkStart w:id="31" w:name="JuniperDestination"/>' + run(text[1]) + '<w:bookmarkEnd w:id="31"/>')
        body += para(runs='<w:hyperlink w:anchor="JuniperDestination">' + run(text[2]) + '</w:hyperlink>')
        comment = '<w:comment w:id="4" w:author="">' + para('JuniperNote Return to the marked words.') + '</w:comment>'
        add('comments-paginated-return-link' if comments else 'comments-body-bookmark-return-control',
            'paragraphs', 'A paginated margin note returns to its unique rendered body reference (Docxodus #1229)' if comments else
            'An ordinary body bookmark link stays active without repeated comment copies', text, body,
            styles_xml=comment_styles, comments_xml=comment if comments else None)
        cases[-1]['htmlProfile'] = {'review': 'final', 'comments': 'margin'}
        cases[-1]['htmlAssertions'] = ([
            {'type': 'marker-attribute', 'version': 1, 'marker': '↩', 'attribute': 'href', 'equals': '#comment-ref-4'},
            {'type': 'marker-attribute', 'version': 1, 'marker': '[4]', 'attribute': 'id', 'equals': 'comment-ref-4'}] if comments else [
            {'type': 'marker-attribute', 'version': 1, 'marker': 'JuniperBodyReturn', 'attribute': 'href', 'equals': '#JuniperDestination'}])
    # Same original DOCX bytes; only delivered HTML stylesheet selectors differ.
    for child in [True, False]:
        text = ['PineCssNode Cascade proof.', 'PinePlainNode Unchanged body.']
        add('html-css-child-selector' if child else 'html-css-descendant-control', 'paragraphs',
            'A CSS child selector must survive XML serialization (Docxodus #1230)' if child else
            'A descendant selector supplies the same style without a raw greater-than character',
            text, para(runs='<w:commentRangeStart w:id="4"/>' + run(text[0]) +
                '<w:commentRangeEnd w:id="4"/><w:r><w:commentReference w:id="4"/></w:r>') + para(text[1]),
            styles_xml=comment_styles,
            comments_xml='<w:comment w:id="4" w:author="">' + para('Fir') + '</w:comment>')
        selector = 'div > p' if child else 'div p'
        cases[-1]['htmlProfile'] = {'review': 'final', 'comments': 'margin',
            'additionalCss': selector + ' {font-size:32px !important;line-height:1.5 !important;}'}
        cases[-1]['htmlAssertions'] = [{'type': 'marker-computed-style', 'version': 1,
            'marker': 'Fir', 'property': 'font-size', 'equals': '32px'}]
    # The reference is an independently authored composite. Candidates must build their own
    # composite from the source pair, so rendering a pre-fixed package cannot mask a merge defect.
    defaults = (f'<w:docDefaults><w:rPrDefault><w:rPr><w:rFonts w:ascii="{FONT}" w:hAnsi="{FONT}"/>'
                '<w:sz w:val="22"/></w:rPr></w:rPrDefault><w:pPrDefault><w:pPr>'
                '<w:spacing w:after="120" w:line="280" w:lineRule="exact"/></w:pPr></w:pPrDefault></w:docDefaults>')
    paragraph_style = ('<w:style w:type="paragraph" w:styleId="Shared"><w:name w:val="Body blue"/>'
                       '<w:rPr><w:color w:val="0000C0"/></w:rPr></w:style>')
    def character_style(style_id):
        return (f'<w:style w:type="character" w:styleId="{style_id}"><w:name w:val="Emphasis red"/>'
                '<w:rPr><w:b/><w:color w:val="C00000"/><w:sz w:val="32"/></w:rPr></w:style>')
    def style_part(styles):
        return f'<w:styles xmlns:w="{W}">{defaults}{styles}</w:styles>'
    first = para('AlderBuild The blue source.', '<w:pStyle w:val="Shared"/>')
    for collision in [True, False]:
        cid = 'builder-cross-type-style' if collision else 'builder-distinct-style-control'
        incoming_id = 'Shared' if collision else 'Separate'
        second = para(runs=run('BirchBuild The red source.', f'<w:rStyle w:val="{incoming_id}"/>'))
        sources = []
        for suffix, body, styles in [('first', first, paragraph_style), ('second', second, character_style(incoming_id))]:
            path = ROOT / 'fixtures' / 'build' / (cid + '-' + suffix + '.docx')
            package(path, body, styles_xml=style_part(styles))
            sources.append({'path': path.relative_to(ROOT).as_posix(), 'sha256': hashlib.sha256(path.read_bytes()).hexdigest()})
        expected_second = para(runs=run('BirchBuild The red source.', '<w:rStyle w:val="Separate"/>'))
        add(cid, 'paragraphs',
            'Build two sources whose paragraph and character styles share an ID (Docxodus #1186)' if collision else
            'Build the same sources with distinct style IDs',
            ['AlderBuild The blue source.', 'BirchBuild The red source.'], first + expected_second,
            styles_xml=style_part(paragraph_style + character_style('Separate')),
            assertions=[{'type': 'same-page', 'version': 1, 'markers': ['AlderBuild', 'BirchBuild']}])
        cases[-1]['preparation'] = {'operation': 'build', 'inputs': sources}
    # Original repeated-story cards: the unbordered pair differs only in w:pBdr.
    # Share these generated bytes with native and WASM tests in the renderer repository.
    border = '<w:pBdr>' + ''.join(f'<w:{side} w:val="single" w:sz="6" w:space="4" w:color="246B7D"/>'
        for side in ('top', 'left', 'bottom', 'right')) + '</w:pBdr>'
    for kind in ('footnote', 'endnote'):
        for bordered in (True, False):
            texts = []
            def card(prefix, note=False):
                result = ''
                for index, suffix in enumerate(('One', 'Two', 'Plain')):
                    text = prefix + suffix
                    texts.append(text)
                    marker = f'<w:r><w:rPr><w:vertAlign w:val="superscript"/></w:rPr><w:{kind}Ref/></w:r>' + run(' ') if note and index == 0 else ''
                    props = (border if bordered and index < 2 else '') + '<w:spacing w:after="0" w:line="280" w:lineRule="exact"/>'
                    result += para(props=props, runs=marker + run(text))
                return result
            body = card('CedarBody')
            header, footer, note = card('CedarHeader'), card('CedarFooter'), card('CedarNote', True)
            anchor = f'<w:r><w:rPr><w:vertAlign w:val="superscript"/></w:rPr><w:{kind}Reference w:id="1"/></w:r>'
            body = body.replace(run('CedarBodyPlain'), run('CedarBodyPlain ') + anchor)
            marker = '1' if kind == 'footnote' else 'i'
            texts.extend([marker, marker])
            sect = section().replace('<w:sectPr>', '<w:sectPr><w:headerReference w:type="default" r:id="rStory"/><w:footerReference w:type="default" r:id="rStory1"/>')
            sect = sect.replace('w:top="1440"', 'w:top="2160"').replace('w:bottom="1440"', 'w:bottom="2160"')
            add('paragraphs-story-borders-' + kind + ('' if bordered else '-control'), 'notes',
                'Grouped paragraph borders in body, header, footer and ' + kind + ' (Docxodus #1203)' if bordered else
                'The same story paragraphs without borders', texts, body, sect=sect,
                stories=[('header', header), ('footer', footer)], notes=(kind, ''), notes_xml=note,
                assertions=[{'type': 'same-page', 'version': 1, 'markers': ['CedarBodyOne', 'CedarHeaderOne', 'CedarFooterOne', 'CedarNoteOne']}])
    for wrapped in (True, False):
        cid = 'compare-inline-customxml' if wrapped else 'compare-inline-hyperlink-control'
        def compared_body(word):
            return (para(runs=run('MapleBefore ') + custom_xml_link(run(word), wrapped) + run(' MapleAfter'))
                    + para(runs='<w:bookmarkStart w:id="91" w:name="BirchTarget"/>' + run('BirchTarget.') + '<w:bookmarkEnd w:id="91"/>'))
        sources = []
        for side, word in [('left', 'OakOpened'), ('right', 'OakClosed')]:
            path = ROOT / 'fixtures' / 'compare' / (cid + '-' + side + '.docx')
            package(path, compared_body(word))
            sources.append({'path': path.relative_to(ROOT).as_posix(), 'sha256': hashlib.sha256(path.read_bytes()).hexdigest()})
        for review, word in [('final', 'OakClosed'), ('original', 'OakOpened')]:
            add(cid + '-' + review, 'paragraphs',
                'Compare changed inline custom XML inside a hyperlink (Docxodus #1188)' if wrapped else
                'Compare the same text inside a plain hyperlink',
                ['MapleBefore', word, 'MapleAfter', 'BirchTarget.'], compared_body(word))
            cases[-1]['profile']['review'] = review
            cases[-1]['preparation'] = {'operation': 'compare', 'inputs': sources}
    # Boundary markers are invisible in PDF: these cases verify both resolved views retain table content.
    # The companion redline cases independently check marker identity, placement and reviewer attribution.
    for operation, level in [('compare', 'tbl'), ('consolidate', 'tr'), ('consolidate', 'p')]:
        cid = 'boundary-bookmark-' + operation + '-' + ('paragraph-control' if level == 'p' else level)
        def boundary_body(marked, edited):
            start = '<w:bookmarkStart w:id="73" w:name="HazelBoundary"/>' if marked and level != 'p' else ''
            end = '<w:bookmarkEnd w:id="73"/>' if marked and level != 'p' else ''
            value = 'Hazel lower revised' if edited else 'Hazel lower'
            content = table([[cell('Hazel upper'), cell('Birch upper')], [cell(value), cell('Birch lower')]])
            if level == 'tbl':
                content = content.replace('</w:tr><w:tr>', '</w:tr>' + start + '<w:tr>', 1).replace('</w:tbl>', end + '</w:tbl>')
            elif level == 'tr':
                content = content.replace('</w:tc><w:tc>', '</w:tc>' + start + '<w:tc>', 1).replace('</w:tc></w:tr>', '</w:tc>' + end + '</w:tr>', 1)
            else:
                content = content.replace(run('Birch upper'), start + run('Birch upper' + (' checked' if marked else '')) + end, 1)
            return para('Hazel boundary ledger') + content + para('Ledger complete')
        sources = []
        variants = [(False, False), (True, False)] + ([(False, True)] if operation == 'consolidate' else [])
        for index, (marked, edited) in enumerate(variants):
            path = ROOT / 'fixtures' / 'compare' / (cid + '-' + str(index) + '.docx')
            package(path, boundary_body(marked, edited))
            sources.append({'path': path.relative_to(ROOT).as_posix(), 'sha256': hashlib.sha256(path.read_bytes()).hexdigest()})
        for review in ('final', 'original'):
            edited = review == 'final' and operation == 'consolidate'
            add(cid + '-' + review, 'tables',
                operation.title() + (' independent plain-text edits (control)' if level == 'p' else
                    ' a bookmark between ' + {'tbl': 'rows', 'tr': 'cells'}[level]) + ' (Docxodus #1190)',
                ['Hazel boundary ledger', 'Hazel upper', 'Birch upper' + (' checked' if level == 'p' and review == 'final' else ''), 'Hazel lower' + (' revised' if edited else ''), 'Birch lower', 'Ledger complete'],
                boundary_body(review == 'final', edited))
            cases[-1]['profile']['review'] = review
            cases[-1]['preparation'] = {'operation': operation, 'inputs': sources}

    for case in comment_view_cases() + duplicate_comment_cases() + consolidated_field_cases() + comment_identity_cases() + bookmark_boundary_cases() + removed_comment_cases() + note_insertion_cases() + bookmark_reviewer_cases() + bookmark_conflict_cases():
        sources = []
        for i, document in enumerate(case['sources']):
            path = ROOT / 'fixtures' / case.get('directory', 'comment-views') / (case['id'] + f'-{i}.docx')
            package(path, **document)
            sources.append({'path': path.relative_to(ROOT).as_posix(), 'sha256': hashlib.sha256(path.read_bytes()).hexdigest()})
        for review, document in zip(('final', 'original'), case['expected']):
            import xml.etree.ElementTree as ET
            content = document['body'] + ''.join(xml for _, xml in document.get('footnote_list', []))
            root = ET.fromstring(f'<w:body xmlns:w="{W}">' + content + '</w:body>')
            texts = [e.text or '' for e in root.iter('{' + W + '}t')]
            texts += [str(i) for i, _ in document.get('footnote_list', []) for _ in range(2)]
            if case.get('directory') == 'field-views' and not case['control']:
                texts = ['1' if text == '7' else text for text in texts]  # PAGE recalculates on this one-page document.
            add(case['id'] + '-' + review, case.get('category', 'paragraphs'),
                ('Control for ' if case['control'] else 'Reproduce ') + f"Docxodus #{case['issue']} " + case.get('description', 'comment views'),
                texts, **document)
            cases[-1]['profile']['review'] = review
            cases[-1]['preparation'] = {'operation': case['operation'], 'inputs': sources}
    lead = [f'MapleLead{i:02d} register retained.' for i in range(1, 16)]
    following = [f'BirchLine{i:02d} inventory retained.' for i in range(1, 21)]
    for kept in (False, True):
        body = para(props=line_properties, runs='<w:r><w:br/></w:r>'.join(run(t) for t in lead))
        body += para('CedarHeading', line_properties + '<w:keepNext/>')
        body += para(props=line_properties + ('<w:keepLines/>' if kept else ''),
                     runs='<w:r><w:br/></w:r>'.join(run(t) for t in following))
        body += para('WillowClose', line_properties)
        add('paragraph-keep-next-' + ('kept-control' if kept else 'fragment'), 'paragraphs',
            'Keep a heading with a ' + ('whole kept paragraph (control)' if kept else 'valid first fragment of a splittable paragraph') + ' (Docxodus #1182)',
            lead + ['CedarHeading'] + following + ['WillowClose'], body,
            assertions=[{'type': 'marker-region', 'version': 2, 'marker': 'CedarHeading', 'occurrence': 1,
                         'page': 2 if kept else 1, 'rect': [72, 60, 540, 720]},
                        {'type': 'same-page', 'version': 1, 'markers': ['CedarHeading', 'BirchLine01']},
                        {'type': 'marker-region', 'version': 2, 'marker': 'BirchLine20', 'occurrence': 1,
                         'page': 2, 'rect': [72, 60, 540, 720]}])
    # The row hides Birch and Cedar wholly. A PDF may omit them or retain complete words, but
    # letters cut out by the enclosing header band are not valid optional tokens.
    for control in (False, True):
        names = ['HdrAlder', 'HdrBirch', 'HdrCedar']
        header_table = exact_table([exact_row(300, [''.join(para(t, exact(300)) for t in names),
                                            para('HdrValue', exact(300))])])
        sect = section().replace('<w:sectPr>', '<w:sectPr><w:headerReference w:type="default" r:id="rStory"/>')
        if control: sect = sect.replace('w:top="1440"', 'w:top="2160"')
        add('tables-exact-row-header-' + ('wide-control' if control else 'band-clip'), 'tables',
            'Exact 15pt header row with two hidden paragraphs under a ' + ('72pt control' if control else '36pt clipping')
            + ' header band (Docxodus #1200)', ['HdrAlder', 'HdrValue', 'BodyWillow'],
            para('BodyWillow', exact(300)), sect=sect, story=('header', header_table + para('', exact(300))),
            assertions=[{'type': 'same-page', 'version': 1, 'markers': ['HdrAlder', 'HdrValue', 'BodyWillow']}])
        cases[-1]['clippedTokens'] = {'HdrBirch': 1, 'HdrCedar': 1}
    # core-v52: table placement measured in Word for the web (Docxodus #1219, #1244). Times New
    # Roman throughout, so a Word capture keeps the declared family and is eligible as a reference.
    tnr = 'Times New Roman'
    tnr_styles = (f'<w:styles xmlns:w="{W}"><w:docDefaults><w:rPrDefault><w:rPr><w:rFonts w:ascii="{tnr}" w:hAnsi="{tnr}" w:cs="{tnr}"/>'
                  '<w:sz w:val="22"/></w:rPr></w:rPrDefault><w:pPrDefault><w:pPr><w:spacing w:before="0" w:after="0" w:line="320" w:lineRule="exact"/>'
                  '</w:pPr></w:pPrDefault></w:docDefaults><w:style w:type="paragraph" w:default="1" w:styleId="Normal"><w:name w:val="Normal"/></w:style></w:styles>')
    placement_sect = section().replace('w:footer="720"', 'w:footer="720" w:gutter="0"')
    def placement_table(texts, props='', borders=True, margins=True):
        edge = ('<w:tblBorders>' + ''.join(f'<w:{side} w:val="single" w:sz="8" w:color="000000"/>' for side in ('top', 'left', 'bottom', 'right', 'insideV')) + '</w:tblBorders>') if borders else ''
        mar = '<w:tblCellMar><w:top w:w="0" w:type="dxa"/><w:left w:w="108" w:type="dxa"/><w:bottom w:w="0" w:type="dxa"/><w:right w:w="108" w:type="dxa"/></w:tblCellMar>' if margins else ''
        cells = ''.join(f'<w:tc><w:tcPr><w:tcW w:w="2500" w:type="dxa"/></w:tcPr>{para(t)}</w:tc>' for t in texts)
        return (f'<w:tbl><w:tblPr><w:tblW w:w="5000" w:type="dxa"/>{props}{edge}<w:tblLayout w:type="fixed"/>{mar}</w:tblPr>'
                '<w:tblGrid><w:gridCol w:w="2500"/><w:gridCol w:w="2500"/></w:tblGrid>'
                f'<w:tr><w:trPr><w:trHeight w:val="360" w:hRule="atLeast"/></w:trPr>{cells}</w:tr></w:tbl>')
    # Word's own "Normal Table" shape: the document's default table style states a zero indent and
    # 108-twip side margins, and applies to every table that names no style.
    tnr_default_table_styles = tnr_styles.replace('</w:styles>',
        '<w:style w:type="table" w:default="1" w:styleId="TableNormal"><w:name w:val="Normal Table"/><w:uiPriority w:val="99"/>'
        '<w:semiHidden/><w:unhideWhenUsed/><w:tblPr><w:tblInd w:w="0" w:type="dxa"/><w:tblCellMar><w:top w:w="0" w:type="dxa"/>'
        '<w:left w:w="108" w:type="dxa"/><w:bottom w:w="0" w:type="dxa"/><w:right w:w="108" w:type="dxa"/></w:tblCellMar></w:tblPr></w:style></w:styles>')
    def placement(case_id, description, before, tables, compat='15', before_props='', styles=None):
        texts = [before] + [t for row in tables for t in row[0]] + ['PlacementAfter The register continues below.']
        body = para(before, before_props) + ''.join(placement_table(*row) for row in tables) + para(texts[-1])
        markers = [t.split()[0] for t in texts]
        settings = f'<w:settings xmlns:w="{W}">' + SETTINGS_BODY.replace('w:val="15"', f'w:val="{compat}"') + '</w:settings>'
        add(case_id, 'tables', description + ' (Docxodus #1219, #1244)', texts, body, sect=placement_sect,
            styles_xml=styles or tnr_styles, font=tnr, extra_parts={'word/settings.xml': settings},
            assertions=[{'type': 'marker-reference-position', 'version': 1, 'marker': m, 'tolerancePt': 0.5} for m in markers])
    before = 'PlacementBefore The register opens above the table.'
    # #1219: with no w:tblCellMar and no table style the left cell margin is zero; the control states 108.
    placement('tables-cell-margin-absent-times-new-roman', 'Bordered table with no cell margins declared anywhere',
              before, [(['MarginLeft Ledger cell.', 'MarginRight Entry cell.'], '', True, False)])
    placement('tables-cell-margin-explicit-times-new-roman', 'Control: the same table declaring 108-twip left and right cell margins',
              before, [(['MarginLeft Ledger cell.', 'MarginRight Entry cell.'], '', True, True)])
    # #1219: before compatibility mode 15 a stated w:tblInd places the first cell's text at the indent.
    for mode in ('14', '15'):
        for indent in ('stated', 'absent'):
            props = '<w:tblInd w:w="0" w:type="dxa"/>' if indent == 'stated' else ''
            placement(f'tables-indent-mode-{mode}-{indent}-times-new-roman',
                      f'Compatibility mode {mode}; table indent {"stated as zero" if indent == "stated" else "absent"}',
                      before, [(['IndentLeft Ledger cell.', 'IndentRight Entry cell.'], props, True, True)], compat=mode)
    for mode in ('14', '15'):
        placement(f'tables-indent-mode-{mode}-default-style-times-new-roman',
                  f'Compatibility mode {mode}; the table names no style and inherits the default table style',
                  before, [(['IndentLeft Ledger cell.', 'IndentRight Entry cell.'], '', True, False)], compat=mode,
                  styles=tnr_default_table_styles)
    # #1244: Word adds no space between a paragraph and a following table beyond the paragraph's own spacing.
    for after in ('0', '240'):
        for borders in (False, True):
            placement(f'tables-boundary-after-{after}-{"bordered" if borders else "borderless"}-times-new-roman',
                      f'Paragraph with {after}-twip after-spacing followed by a {"bordered" if borders else "borderless"} table',
                      before, [(['BoundaryLeft Ledger cell.', 'BoundaryRight Entry cell.'], '', borders, True)],
                      before_props=f'<w:spacing w:after="{after}"/>')
    placement('tables-boundary-adjacent-times-new-roman', 'Two tables with no paragraph between them',
              before, [(['FirstLeft Ledger cell.', 'FirstRight Entry cell.'], '', False, True),
                       (['SecondLeft Ledger cell.', 'SecondRight Entry cell.'], '', True, True)])
    # core-v52: six further table-placement probes for Docxodus #1219, captured in Word for the web from
    # content-identical inputs (same document, styles and settings parts; see the results doc).
    def probe_para(t):
        return f'<w:p><w:pPr><w:spacing w:after="0"/></w:pPr><w:r><w:t xml:space="preserve">{t}</w:t></w:r></w:p>'
    probe_borders = '<w:tblBorders>' + ''.join(f'<w:{side} w:val="single" w:sz="8" w:color="000000"/>' for side in ('top', 'left', 'bottom', 'right', 'insideH', 'insideV')) + '</w:tblBorders>'
    probe_margins = '<w:tblCellMar><w:top w:w="0" w:type="dxa"/><w:left w:w="108" w:type="dxa"/><w:bottom w:w="0" w:type="dxa"/><w:right w:w="108" w:type="dxa"/></w:tblCellMar>'
    def probe_table(cells, props='', width='<w:tblW w:w="5000" w:type="dxa"/>', grid=None, before=None):
        grid = grid or [5000 // len(cells)] * len(cells)
        gb = f'<w:gridBefore w:val="1"/><w:wBefore w:w="{before}" w:type="dxa"/>' if before else ''
        cols = ([before] if before else []) + grid
        tcs = ''.join(f'<w:tc><w:tcPr><w:tcW w:w="{w}" w:type="dxa"/></w:tcPr>{c}</w:tc>' for c, w in zip(cells, grid))
        head = (props + width) if props.startswith('<w:tblStyle') else (width + props)
        return (f'<w:tbl><w:tblPr>{head}{probe_borders}<w:tblLayout w:type="fixed"/></w:tblPr><w:tblGrid>'
                + ''.join(f'<w:gridCol w:w="{x}"/>' for x in cols) + f'</w:tblGrid><w:tr><w:trPr>{gb}<w:trHeight w:val="360" w:hRule="atLeast"/></w:trPr>{tcs}</w:tr></w:tbl>')
    def probe_styles(default=True, extra=''):
        out = (f'<w:styles xmlns:w="{W}"><w:docDefaults><w:rPrDefault><w:rPr><w:rFonts w:ascii="{tnr}" w:hAnsi="{tnr}" w:cs="{tnr}"/><w:sz w:val="22"/></w:rPr></w:rPrDefault>'
               '<w:pPrDefault><w:pPr><w:spacing w:before="0" w:after="0" w:line="320" w:lineRule="exact"/></w:pPr></w:pPrDefault></w:docDefaults>'
               '<w:style w:type="paragraph" w:default="1" w:styleId="Normal"><w:name w:val="Normal"/></w:style>')
        if default:
            out += f'<w:style w:type="table" w:default="1" w:styleId="TableNormal"><w:name w:val="Normal Table"/><w:tblPr><w:tblInd w:w="0" w:type="dxa"/>{probe_margins}</w:tblPr></w:style>'
        return out + extra + '</w:styles>'
    probe_sect = '<w:sectPr><w:pgSz w:w="12240" w:h="15840"/><w:pgMar w:top="1440" w:right="1440" w:bottom="1440" w:left="1440" w:header="720" w:footer="720" w:gutter="0"/></w:sectPr>'
    probe_control = lambda label: probe_para(label + 'Before control paragraph.') + probe_table([probe_para(label + 'Cell control table.')])
    probe_grid = '<w:style w:type="table" w:styleId="Grid"><w:name w:val="Grid"/><w:tblPr>' + probe_borders + '</w:tblPr></w:style>'
    probes = [
        ('centred-default-style', 'Mode 14: a centred table beside a left-aligned control, both inheriting the default table style', '14',
         probe_control('Alpha') + probe_para('BravoBefore centred table.') + probe_table([probe_para('BravoCell centred table.')], props='<w:jc w:val="center"/>'), probe_styles()),
        ('nested-default-style', 'Mode 14: a table nested in a cell of a table inheriting the default table style', '14',
         probe_control('Alpha') + probe_para('BravoBefore outer table.') + probe_table([probe_para('BravoCell outer cell.') + probe_table([probe_para('CharlieCell nested table.')], width='<w:tblW w:w="3000" w:type="dxa"/>') + probe_para('')]), probe_styles()),
        ('named-style-no-margins-mode-14', 'Mode 14: a table naming a style that states neither an indent nor cell margins', '14',
         probe_para('AlphaBefore named style without cell margins.') + probe_table([probe_para('AlphaCell named style.')], props='<w:tblStyle w:val="Grid"/>'), probe_styles(False, probe_grid)),
        ('named-style-no-margins-mode-15', 'Mode 15: a table naming a style that states neither an indent nor cell margins', '15',
         probe_para('AlphaBefore named style without cell margins.') + probe_table([probe_para('AlphaCell named style.')], props='<w:tblStyle w:val="Grid"/>'), probe_styles(False, probe_grid)),
        ('grid-before-default-style', 'Mode 14: a first row that starts one grid column in (w:gridBefore)', '14',
         probe_control('Alpha') + probe_para('BravoBefore first row starts one column in.') + probe_table([probe_para('BravoCell after gridBefore.')], grid=[4000], before=1000), probe_styles()),
        ('pct-100-default-style', 'Mode 14: a table 100% of the text width', '14',
         probe_control('Alpha') + probe_para('BravoBefore full-width table.') + probe_table([probe_para('BravoCell full width.')], width='<w:tblW w:w="5000" w:type="pct"/>'), probe_styles()),
    ]
    for name, description, mode, body, styles_xml in probes:
        texts = [t for t in re.findall(r'<w:t xml:space="preserve">([^<]*)</w:t>', body + probe_para('ProbeAfter end of document.')) if t]
        markers = [t.split()[0] for t in texts]
        settings = f'<w:settings xmlns:w="{W}"><w:compat><w:compatSetting w:name="compatibilityMode" w:uri="http://schemas.microsoft.com/office/word" w:val="{mode}"/></w:compat></w:settings>'
        add(f'tables-legacy-{name}-times-new-roman', 'tables', description + ' (Docxodus #1219)', texts,
            body + probe_para('ProbeAfter end of document.'), sect=probe_sect, styles_xml=styles_xml, font=tnr,
            extra_parts={'word/settings.xml': settings},
            assertions=[{'type': 'marker-reference-position', 'version': 1, 'marker': m, 'tolerancePt': 0.5} for m in markers])
    # Original adjacent-table property cases for Docxodus #1341. The separator controls
    # carry the same table declarations; only a real paragraph makes them nonadjacent.
    def harbor_table(text, second):
        width = 6000 if second else 4800
        border = ('<w:tblBorders>' + ''.join('<w:' + side + ' w:val="single" w:sz="8" w:color="246B7D"/>'
                  for side in ('top', 'left', 'bottom', 'right')) + '</w:tblBorders>') if second else ''
        return ('<w:tbl><w:tblPr><w:tblW w:w="' + str(width) + '" w:type="dxa"/>' + border
                + '<w:tblLayout w:type="fixed"/><w:tblCellMar><w:left w:w="' + ('720' if second else '0')
                + '" w:type="dxa"/><w:right w:w="180" w:type="dxa"/></w:tblCellMar></w:tblPr>'
                + '<w:tblGrid><w:gridCol w:w="' + str(width) + '"/></w:tblGrid><w:tr><w:tc><w:tcPr>'
                + '<w:tcW w:w="' + str(width) + '" w:type="dxa"/></w:tcPr>' + para(text) + '</w:tc></w:tr></w:tbl>')
    harbor_styles = (f'<w:styles xmlns:w="{W}"><w:docDefaults><w:rPrDefault><w:rPr>'
                     f'<w:rFonts w:ascii="{FONT}" w:hAnsi="{FONT}"/><w:sz w:val="22"/></w:rPr></w:rPrDefault>'
                     '<w:pPrDefault><w:pPr><w:spacing w:before="0" w:after="0" w:line="320" w:lineRule="exact"/>'
                     '</w:pPr></w:pPrDefault></w:docDefaults><w:style w:type="paragraph" w:default="1" w:styleId="Normal">'
                     '<w:name w:val="Normal"/></w:style></w:styles>')
    for review in ('final', 'original'):
        for control in (False, True):
            body = (para('EstuaryEntry') + harbor_table('CanalPier', False) + (para('') if control else '')
                    + harbor_table('InlandPier', True) + para('EstuaryExit'))
            add('tables-adjacent-properties-' + review + ('-control' if control else ''), 'tables',
                'Independent borders, widths and margins of ' + ('separated control' if control else 'adjacent')
                + ' tables under the ' + review + ' review profile (Docxodus #1341)',
                ['EstuaryEntry', 'CanalPier', 'InlandPier', 'EstuaryExit'], body, styles_xml=harbor_styles,
                assertions=[{'type': 'same-page', 'version': 1,
                             'markers': ['EstuaryEntry', 'CanalPier', 'InlandPier', 'EstuaryExit']}])
            cases[-1]['profile']['review'] = review
    # Original literal-text tabs and explicit-tab controls for Docxodus #1353.
    estuary_styles = (f'<w:styles xmlns:w="{W}"><w:docDefaults><w:rPrDefault><w:rPr>'
                     f'<w:rFonts w:ascii="{FONT}" w:hAnsi="{FONT}"/><w:sz w:val="22"/></w:rPr></w:rPrDefault>'
                     '<w:pPrDefault><w:pPr><w:spacing w:before="0" w:after="0" w:line="320" w:lineRule="exact"/>'
                     '</w:pPr></w:pPrDefault></w:docDefaults><w:style w:type="paragraph" w:default="1" w:styleId="Normal">'
                     '<w:name w:val="Normal"/></w:style></w:styles>')
    for kind in ('body', 'header', 'footer', 'multiple'):
        for literal in (True, False):
            props = '<w:rPr><w:b/><w:color w:val="225588"/></w:rPr>'
            if kind == 'multiple':
                content = ('<w:r>' + props + ('<w:t xml:space="preserve">North&#9;&#9; EstuaryMark</w:t>' if literal else
                           '<w:t>North</w:t><w:tab/><w:tab/><w:t xml:space="preserve"> EstuaryMark</w:t>') + '</w:r>')
            else:
                content = ('<w:r><w:t/></w:r><w:r>' + props +
                           ('<w:t xml:space="preserve">&#9;</w:t>' if literal else '<w:tab/>') +
                           '</w:r><w:r>' + props + '<w:t xml:space="preserve"> EstuaryMark</w:t></w:r>')
            stops = ('<w:tab w:val="left" w:pos="2400"/>' if kind == 'multiple' else '')
            tab_paragraph = ('<w:p><w:pPr><w:tabs>' + stops + '<w:tab w:val="right" w:pos="9360" w:leader="dot"/>'
                             '</w:tabs></w:pPr>' + content + '</w:p>')
            story = kind if kind in ('header', 'footer') else None
            sect = section()
            if story:
                sect = sect.replace('<w:sectPr>', '<w:sectPr><w:' + story + 'Reference w:type="default" r:id="rStory"/>')
            body = para('EstuaryBody') if story else tab_paragraph + para('EstuaryEnd')
            texts = ['EstuaryBody', 'EstuaryMark'] if story else (['North'] if kind == 'multiple' else []) + ['EstuaryMark', 'EstuaryEnd']
            add('tabs-literal-text-' + kind + ('' if literal else '-control'), 'paragraphs',
                ('Literal text tab' if literal else 'Explicit tab control') + ' in ' + kind + ' content (Docxodus #1353)',
                texts, body, sect=sect, story=(story, tab_paragraph) if story else None, styles_xml=estuary_styles,
                assertions=[{'type': 'marker-region', 'version': 2, 'marker': 'EstuaryMark', 'occurrence': 1,
                             'page': 1, 'rect': [400, 20, 552, 780]},
                            {'type': 'same-page', 'version': 1, 'markers': ['EstuaryMark', 'EstuaryBody' if story else 'EstuaryEnd']}])
            cases[-1]['pdfTextNormalization'] = 'isolated-dot-leaders-v1'
    for variant in ('literal', 'explicit', 'control'):
        tag = 't' if variant == 'control' else 'delText'
        def marked_text(value):
            return '<w:' + tag + ' xml:space="preserve">' + value + '</w:' + tag + '>'
        content = ('<w:r><w:rPr><w:b/><w:color w:val="225588"/></w:rPr>' +
                   (marked_text('North &#9; EstuaryMark') if variant == 'literal' else
                    marked_text('North ') + '<w:tab/>' + marked_text(' EstuaryMark')) + '</w:r>')
        if variant != 'control':
            content = '<w:del w:id="7" w:author="Estuary reviewer" w:date="2026-01-01T00:00:00Z">' + content + '</w:del>'
        body = ('<w:p><w:pPr><w:tabs><w:tab w:val="right" w:pos="9360" w:leader="dot"/></w:tabs></w:pPr>'
                + content + '</w:p>' + para('EstuaryEnd'))
        add('tabs-literal-text-deleted' + ('' if variant == 'literal' else '-' + variant), 'paragraphs',
            {'literal': 'Literal tab in visible deleted text', 'explicit': 'Explicit tab in visible deleted text',
             'control': 'Untracked explicit-tab control for visible deletion layout'}[variant] + ' (Docxodus #1353)',
            ['North', 'EstuaryMark', 'EstuaryEnd'], body, styles_xml=estuary_styles,
            assertions=[{'type': 'marker-region', 'version': 2, 'marker': 'EstuaryMark', 'occurrence': 1,
                         'page': 1, 'rect': [400, 20, 552, 780]},
                        {'type': 'same-page', 'version': 1, 'markers': ['EstuaryMark', 'EstuaryEnd']}])
        cases[-1]['profile']['review'] = 'markup'
        cases[-1]['pdfTextNormalization'] = 'isolated-dot-leaders-v1'
    # A comment anchored in a footer or a footnote must render like a body comment (Docxodus #1310).
    # The three cases share one document; only the story holding the commented words differs, and
    # the body control holds it in the body. PDFs hide comments, as everywhere in this suite; the
    # margin-profile HTML companion requires the note itself to be readable. The comment is a range
    # with no w:commentReference run: LibreOffice 25.8.7.3 refuses to open a package whose footer or
    # footnote holds one ("source file could not be loaded"), which would leave the reference
    # track without a PDF. The range alone still selects the note in every story.
    story_styles = comment_styles
    story_section = section().replace('<w:sectPr>', '<w:sectPr><w:footerReference w:type="default" r:id="rStory"/>')
    def story_commented(text, commented):
        return ('<w:commentRangeStart w:id="5"/>' + run(text) + '<w:commentRangeEnd w:id="5"/>') if commented else run(text)
    story_text = ['OakBodyLine The survey crew checks the oak ledger.', 'OakFooterLine Ledger copy.',
                  'OakNoteLine Counted twice.']
    for case_id, story, description, mixed in [
            ('comments-footer-story-margin', 'footer', 'A comment anchored in footer text (Docxodus #1310)', False),
            ('comments-footnote-story-margin', 'footnote', 'A comment anchored in footnote text (Docxodus #1310)', False),
            ('comments-body-story-control', 'body', 'The same document with the comment anchored in the body', False),
            ('comments-footer-story-mixed-reference', 'footer', 'A footer range beside a real body comment reference', True),
            ('comments-body-story-mixed-reference-control', 'body', 'Body references control for the mixed footer range', True)]:
        body = para(runs=story_commented(story_text[0], story == 'body') + '<w:r><w:footnoteReference w:id="1"/></w:r>'
                    + (comment_view_mark('Reference', 5) if mixed and story == 'body' else '')
                    + (comment_view_mark('Reference', 6) if mixed else ''))
        footer = para(runs=story_commented(story_text[1], story == 'footer'))
        note = para(runs='<w:r><w:footnoteRef/></w:r>' + run(' ') + story_commented(story_text[2], story == 'footnote'))
        comment = '<w:comment w:id="5" w:author="Oak Reviewer" w:date="2026-10-01T12:00:00Z">' + para('Check OakStoryNote') + '</w:comment>'
        if mixed: comment += comment_view_note(6, 'Review OakBodyPoint')
        add(case_id, 'paragraphs', description, story_text + ['1', '1'], body, sect=story_section,
            notes=('footnote', ''), notes_xml=note, styles_xml=story_styles, story=('footer', footer),
            comments_xml=comment)
        cases[-1]['htmlProfile'] = {'review': 'final', 'comments': 'margin'}
        cases[-1]['htmlAssertions'] = [{'type': 'marker-readable', 'version': 1, 'marker': 'OakStoryNote',
                                       'tokens': ['Check', 'OakStoryNote']}]
        if mixed: cases[-1]['htmlAssertions'].append({'type': 'marker-readable', 'version': 1, 'marker': 'OakBodyPoint',
                                                    'tokens': ['Review', 'OakBodyPoint']})
    # core-v66: reuse the original row-geometry helpers and unpublished #1202 cases.
    # A 300 x 160pt card with 10pt margins: a 140pt body band that a short table row overfills.
    rg_card = ('<w:sectPr><w:pgSz w:w="6000" w:h="3200"/><w:pgMar w:top="200" w:right="200" w:bottom="200" w:left="200" '
               'w:header="0" w:footer="0" w:gutter="0"/></w:sectPr>')
    # #1202: rows and bordered paragraphs taller than the 140pt body band of a 160pt card.
    def card_lines(prefix, count):
        return [f'{prefix}{i:02d}' for i in range(1, count + 1)]
    def card_paras(words):
        return ''.join(para(w, exact(300)) for w in words)
    for case_id, height, description in [('tables-row-exact-taller-than-page-times-new-roman', 8000, 'An exact 400pt row taller than the page'),
                                         ('tables-row-exact-taller-than-page-control-times-new-roman', 2000, 'Control: an exact 100pt row that fits the page')]:
        words = card_lines('Cedar', 8)
        # The 100pt control row hides its eighth line; the 400pt row shows all eight.
        hidden = {'Cedar08': 1} if height < 2400 else None
        texts = ['CedarBefore'] + [w for w in words if not hidden or w not in hidden] + ['CedarAfter']
        body = para('CedarBefore', exact(300)) + rg_table([rg_row([rg_cell(card_paras(words), 5400)], height)], [5400], True, no_margins) + para('CedarAfter', exact(300))
        rg_add(case_id, description + ' after a paragraph on a 300 x 160pt card (Docxodus #1202)', texts, body, sect=rg_card, clipped=hidden)
    words = card_lines('Maple', 8)
    texts = ['MapleBefore'] + words + ['Willow01', 'Willow02', 'MapleAfter']
    body = (para('MapleBefore', exact(300)) + rg_table([rg_row([rg_cell(card_paras(words), 5400)], 8000, header=True),
                                                        rg_row([rg_cell(card_paras(['Willow01']), 5400)]), rg_row([rg_cell(card_paras(['Willow02']), 5400)])],
                                                       [5400], True, no_margins) + para('MapleAfter', exact(300)))
    rg_add('tables-header-row-taller-than-page-times-new-roman', 'An exact 400pt header row above two body rows on a 300 x 160pt card (Docxodus #1202)', texts, body, sect=rg_card)
    words = card_lines('Inner', 8)
    texts = ['OuterBefore', 'OuterHead'] + words + ['OuterTail', 'OuterAfter']
    inner = rg_table([rg_row([rg_cell(card_paras(words), 5000)], 8000)], [5000], True, no_margins)
    body = (para('OuterBefore', exact(300)) + rg_table([rg_row([rg_cell(para('OuterHead', exact(300)) + inner + para('OuterTail', exact(300)), 5400)])],
                                                       [5400], True, no_margins) + para('OuterAfter', exact(300)))
    rg_add('tables-nested-row-taller-than-page-times-new-roman', 'A nested table whose exact 400pt row is taller than a 300 x 160pt card (Docxodus #1202)', texts, body, sect=rg_card)
    box = '<w:pBdr>' + ''.join(f'<w:{s} w:val="single" w:sz="8" w:space="0" w:color="000000"/>' for s in ('top', 'left', 'bottom', 'right')) + '</w:pBdr>'
    words = card_lines('Hazel', 28)
    body = (para('HazelBefore', exact(300)) + para(props=exact(300).replace('<w:spacing', box + '<w:spacing'), runs='<w:r><w:br/></w:r>'.join(run(w) for w in words)) + para('HazelAfter', exact(300)))
    rg_add('paragraphs-border-taller-than-page-times-new-roman', 'A bordered 28-line paragraph taller than a 300 x 160pt card (Docxodus #1202)',
           ['HazelBefore'] + words + ['HazelAfter'], body, sect=rg_card)
    words = card_lines('Larch', 28)
    body = para('LarchBefore', exact(300)) + ''.join(para(w, exact(300).replace('<w:spacing', box + '<w:spacing')) for w in words) + para('LarchAfter', exact(300))
    rg_add('paragraphs-border-group-taller-than-page-times-new-roman', 'Twenty-eight paragraphs sharing one border, taller than a 300 x 160pt card (Docxodus #1202)',
           ['LarchBefore'] + words + ['LarchAfter'], body, sect=rg_card)
    # New paper-edge probes use strict visible inventories: Cedar11/12 are not optional tokens.
    def rg_page_case(case_id, description, body, page_words, story=None):
        totals = Counter(w for words in page_words for w in words)
        assertions = []
        for page, words in enumerate(page_words, 1):
            for word in words:
                # Region markers must be unique; repeated footer words stay in the complete inventory.
                if totals[word] != 1: continue
                assertions.append({'type': 'marker-region', 'version': 2, 'marker': word,
                    'occurrence': 1, 'page': page, 'rect': [0, 0, 300, 161], 'adjudicated': 'word'})
        add(case_id, 'tables', description + ' (Docxodus #1202)', [w for words in page_words for w in words],
            body, sect=rg_card.replace('<w:sectPr>', '<w:sectPr><w:footerReference w:type="default" r:id="rStory"/>') if story else rg_card,
            styles_xml=rg_styles, font=rg_font, story=story, assertions=assertions)
    for suffix, footer, wrapped in [('lines', False, False), ('footer', True, False), ('soft-wrap', False, True)]:
        words = card_lines('Cedar', 12)
        width = 900 if wrapped else 5400
        content = para(' '.join(words), exact(300)) if wrapped else card_paras(words)
        body = (para('CedarBefore', exact(300)) + rg_table([rg_row([rg_cell(content, width)], 8000)],
                [width], True, no_margins) + para('CedarAfter', exact(300)))
        pages = [['CedarBefore'], words[:10], ['CedarAfter']]
        if footer: pages = [p + ['FooterProbe'] for p in pages]
        rg_page_case('tables-row-exact-paper-edge-' + suffix + '-times-new-roman',
            'An exact 400pt row with twelve ' + ('soft-wrapped words' if wrapped else 'paragraphs')
            + (' and a footer' if footer else ''), body, pages,
            ('footer', para('FooterProbe', exact(300))) if footer else None)
    for suffix, height, header in [('two-hundred', 4000, True), ('no-header', 8000, False)]:
        words = card_lines('Maple', 8)
        body = (para('MapleBefore', exact(300)) + rg_table([rg_row([rg_cell(card_paras(words), 5400)], height, header=header),
                rg_row([rg_cell(para('Willow01', exact(300)), 5400)]), rg_row([rg_cell(para('Willow02', exact(300)), 5400)])],
                [5400], True, no_margins) + para('MapleAfter', exact(300)))
        pages = [['MapleBefore'], words, ['Willow01', 'Willow02']]
        if header: pages.append(['MapleAfter'])
        else: pages[-1].append('MapleAfter')
        rg_page_case('tables-row-oversized-' + suffix + '-times-new-roman',
            'An oversized ' + ('200pt exact header' if header else '400pt first row without a header')
            + ' followed by two body rows', body, pages)
    # A missing serialized final paragraph still consumes a normal line in native Word.
    for suffix, header in [('exact-row', False), ('header-row', True)]:
        rows = [rg_row([rg_cell(para('AlderEnd', exact(300)), 5400)], 8000, header=header)]
        if header: rows.append(rg_row([rg_cell(para('BirchEnd', exact(300)), 5400)]))
        rg_page_case('tables-final-' + suffix + '-blank-page-times-new-roman',
            'A table-ending exact 400pt ' + ('header' if header else 'row') + ' with Word required final paragraph',
            rg_table(rows, [5400], True, no_margins),
            [['AlderEnd'], ['BirchEnd'], []] if header else [['AlderEnd'], []])
    rg_word = {'paragraphs-border-group-taller-than-page-times-new-roman': {'Larch09': [2, 10.0, 12.2, 47.01, 24.4], 'Larch10': [2, 10.0, 27.23, 47.01, 39.43], 'Larch11': [2, 10.0, 42.25, 47.01, 54.45], 'Larch12': [2, 10.0, 57.28, 47.01, 69.48], 'Larch13': [2, 10.0, 72.3, 47.01, 84.51], 'Larch14': [2, 10.0, 87.33, 47.01, 99.53], 'Larch15': [2, 10.0, 102.35, 47.01, 114.56], 'Larch16': [2, 10.0, 117.38, 47.01, 129.58], 'Larch17': [2, 10.0, 132.4, 47.01, 144.61], 'Larch18': [3, 10.0, 12.2, 47.01, 24.4], 'Larch19': [3, 10.0, 27.23, 47.01, 39.43], 'Larch20': [3, 10.0, 42.25, 47.01, 54.45], 'Larch21': [3, 10.0, 57.28, 47.01, 69.48], 'Larch22': [3, 10.0, 72.3, 47.01, 84.51], 'Larch23': [3, 10.0, 87.33, 47.01, 99.53], 'Larch24': [3, 10.0, 102.35, 47.01, 114.56], 'Larch25': [3, 10.0, 117.38, 47.01, 129.58], 'Larch26': [3, 10.0, 132.4, 47.01, 144.61], 'Larch27': [4, 10.0, 12.2, 47.01, 24.4], 'Larch28': [4, 10.0, 27.23, 47.01, 39.43], 'LarchAfter': [4, 10.0, 43.25, 58.87, 55.45]}, 'paragraphs-border-taller-than-page-times-new-roman': {'Hazel09': [2, 10.0, 12.2, 46.76, 24.4], 'Hazel10': [2, 10.0, 27.23, 46.76, 39.43], 'Hazel11': [2, 10.0, 42.25, 46.76, 54.45], 'Hazel12': [2, 10.0, 57.28, 46.76, 69.48], 'Hazel13': [2, 10.0, 72.3, 46.76, 84.51], 'Hazel14': [2, 10.0, 87.33, 46.76, 99.53], 'Hazel15': [2, 10.0, 102.35, 46.76, 114.56], 'Hazel16': [2, 10.0, 117.38, 46.76, 129.58], 'Hazel17': [2, 10.0, 132.4, 46.76, 144.61], 'Hazel18': [3, 10.0, 12.2, 46.76, 24.4], 'Hazel19': [3, 10.0, 27.23, 46.76, 39.43], 'Hazel20': [3, 10.0, 42.25, 46.76, 54.45], 'Hazel21': [3, 10.0, 57.28, 46.76, 69.48], 'Hazel22': [3, 10.0, 72.3, 46.76, 84.51], 'Hazel23': [3, 10.0, 87.33, 46.76, 99.53], 'Hazel24': [3, 10.0, 102.35, 46.76, 114.56], 'Hazel25': [3, 10.0, 117.38, 46.76, 129.58], 'Hazel26': [3, 10.0, 132.4, 46.76, 144.61], 'Hazel27': [4, 10.0, 12.2, 46.76, 24.4], 'Hazel28': [4, 10.0, 27.23, 46.76, 39.43], 'HazelAfter': [4, 10.0, 43.25, 58.88, 55.45]}, 'tables-nested-row-taller-than-page-times-new-roman': {'Inner01': [2, 12.0, 14.23, 46.24, 26.43], 'Inner02': [2, 12.0, 29.23, 46.24, 41.43], 'Inner03': [2, 12.0, 44.25, 46.24, 56.45], 'Inner04': [2, 12.0, 59.28, 46.24, 71.48], 'Inner05': [2, 12.0, 74.3, 46.24, 86.51], 'Inner06': [2, 12.0, 89.33, 46.24, 101.53], 'Inner07': [2, 12.0, 104.35, 46.24, 116.56], 'Inner08': [2, 12.0, 119.38, 46.24, 131.58], 'OuterAfter': [3, 10.0, 29.23, 58.37, 41.43], 'OuterTail': [3, 11.0, 13.2, 54.03, 25.4]}, 'tables-header-row-taller-than-page-times-new-roman': {'MapleAfter': [4, 10.0, 12.196725, 61.387525, 24.4014]}}
    for case in cases:
        boxes = rg_word.get(case['id'])
        if boxes:
            case['assertions'] = [a if a.get('marker') not in boxes else
                {'type': 'marker-region', 'version': 2, 'marker': a['marker'], 'occurrence': 1,
                 'page': boxes[a['marker']][0], 'rect': [boxes[a['marker']][1]-1, boxes[a['marker']][2]-1,
                 boxes[a['marker']][3]+1, boxes[a['marker']][4]+1], 'tolerancePt': 0.0001, 'adjudicated': 'word'}
                for a in case['assertions']]
            case['version'] = 2
    for cid, description, parts, pages, references in kept_note_flow_cases():
        # Literal text plus the semantic note number supplies the complete inventory.
        # The number touches its note's first word; body reference numbers are separate.
        # These assert page membership within the source paper, not exact baselines or
        # margin-edge rounding. Unaligned coordinates and rasters remain measured as usual.
        add(cid, 'notes', description, list(pages) + references, '',
            font='Times New Roman', literal_parts=parts,
            assertions=[{'type': 'marker-region', 'version': 2, 'marker': marker,
                         'occurrence': 1, 'page': page, 'rect': [0, 0, 400, 320],
                         'adjudicated': 'word'} for marker, page in pages.items()])
    for cid, description, parts, shape, count, variant, mode in kept_note_paragraph_inputs():
        if shape == 'short':
            first = (17 if count == 19 and variant != 'widow-off' else 18)
            if mode == 15:
                pages = {'SpruceCite01': 1, 'SpruceTail01': 1}
                note_pages = [2] * 19 + [3] * 2
            else:
                pages = {'SpruceCite01': 1, 'SpruceTail01': 2}
                note_pages = [1] * first + [2] * (count - first)
            pages.update({('1' if i == 1 else '') + f'SpruceNoteLine{i:02d}': page
                          for i, page in enumerate(note_pages, 1)})
            text = list(pages) + ['1']
            paper = [0, 0, 400, 320]
        else:
            cite = variant
            citation_page = 1 if cite == 1 else 2
            if mode == 15:
                body_pages = [1] * (cite - 1) + [citation_page] * (31 - cite)
                note_pages = [citation_page + 1] * 55 + [citation_page + 2] * 55 + [citation_page + 3] * 10
            else:
                body_pages = [1] * (cite - 1) + [citation_page] + [citation_page + 2] * (30 - cite)
                note_pages = [citation_page] * 53 + [citation_page + 1] * 55 + [citation_page + 2] * 12
            pages = {f'SpruceBody{i:02d}': page for i, page in enumerate(body_pages, 1)}
            pages.update({f'SpruceLongNote{i:03d}': page for i, page in enumerate(note_pages, 1)})
            text = list(pages) + ['1', '1']
            paper = [0, 0, 612, 792]
        add(cid, 'notes', description, text, '', font='Times New Roman', literal_parts=parts,
            assertions=[{'type': 'marker-region', 'version': 2, 'marker': marker,
                         'occurrence': 1, 'page': page, 'rect': paper, 'adjudicated': 'word'}
                        for marker, page in pages.items()])
    for cid, size, parts, text in justification_line_inputs():
        add(cid, 'paragraphs',
            f'Word held-out justified prose at {size}pt with repeated spaces, indents and final-line boundaries (Docxodus #1124)',
            text, '', font='Times New Roman', literal_parts=parts)
    for cid, description, parts, text, fonts in native_precision_inputs():
        add(cid, 'paragraphs', description, text, '', font=fonts[0], literal_parts=parts)
        cases[-1]['fonts'] = fonts
    # Docxodus #1384: packages the Open XML SDK refuses at open, which the render entry must still read.
    # A plain paragraph names the shape; the hyperlink text is ordinary black text, as LibreOffice draws it.
    for shape in PACKAGE_SHAPES:
        extras = package_shape(shape)
        texts = ['PackageShape intro: the notice terms below apply to every order.',
                 'Send notices to the notice desk.', 'Closing line remains unchanged.']
        body = (para(texts[0]) + para(runs=run('Send notices to ') + f'<w:hyperlink r:id="{extras["link"]}" w:history="1">'
                + run('the notice desk') + '</w:hyperlink>' + run('.')) + para(texts[2]))
        add('package-' + shape, 'paragraphs',
            {'typed-parts-control': 'Control: a ttf-typed embedded-font part, a glossary with its own Override and a hyperlink under its own id (Docxodus #1384)',
             'untyped-font': 'An embedded-font part no Default or Override types, which the Open XML SDK refuses at open (Docxodus #1384)',
             'generic-glossary': 'A glossary document typed only as application/xml, which the Open XML SDK refuses at open (Docxodus #1384)',
             'shared-relationship-id': "An external hyperlink reusing the settings relationship's id, which the Open XML SDK refuses at open (Docxodus #1384)"}[shape],
            texts, body, extra_parts=extras['parts'], relations_extra=extras['relations'], content_types_extra=extras['content_types'])
        cases[-1]['rights']['assets'] = ('All text is generated here; no images. word/fonts/ExampleSans-regular.ttf holds the '
                                         'placeholder bytes declared in bench/common.py, which are not a font program')
    # Docxodus #1410: all inputs are small and schema-valid; nested native containers made
    # the renderer's old recursive coalescing exceed its existing conversion deadline.
    inline_styles = (f'<w:styles xmlns:w="{W}"><w:docDefaults><w:rPrDefault><w:rPr>'
                     f'<w:rFonts w:ascii="{FONT}" w:hAnsi="{FONT}" w:eastAsia="{FONT}" w:cs="{FONT}"/>'
                     '<w:color w:val="000000"/><w:sz w:val="22"/></w:rPr></w:rPrDefault>'
                     '<w:pPrDefault><w:pPr><w:widowControl/><w:spacing w:after="120" w:line="276" w:lineRule="auto"/>'
                     '</w:pPr></w:pPrDefault></w:docDefaults><w:style w:type="paragraph" w:default="1" w:styleId="Normal">'
                     '<w:name w:val="Normal"/></w:style></w:styles>')
    for shape in ('hyperlink', 'field', 'mixed'):
        text = 'Cedar ' + shape + ' wrapper proof.'
        for control in (False, True):
            content = run(text)
            for i in range(0 if control else 64):
                kind = ('hyperlink', 'customXml', 'sdt')[i % 3] if shape == 'mixed' else shape
                if kind == 'hyperlink':
                    content = '<w:hyperlink w:anchor="CedarTarget">' + content + '</w:hyperlink>'
                elif kind == 'field':
                    content = '<w:fldSimple w:instr=" QUOTE &quot;' + text + '&quot; ">' + content + '</w:fldSimple>'
                elif kind == 'customXml':
                    content = '<w:customXml w:element="clause">' + content + '</w:customXml>'
                else:
                    content = '<w:sdt><w:sdtPr><w:id w:val="' + str(i + 1) + '"/></w:sdtPr><w:sdtContent>' + content + '</w:sdtContent></w:sdt>'
            add('nested-inline-' + shape + ('-control' if control else ''), 'paragraphs',
                ('Flat text control for ' if control else 'Sixty-four nested ') + shape +
                ' inline wrappers; public render must finish under the existing conversion deadline (Docxodus #1410)',
                [text], para(runs=content), styles_xml=inline_styles)
    export_reliability_cases(add)
    export_inline_context_cases(add, cases)
    export_story_context_cases(add, cases)
    # Docxodus #1424: Firefox clamps oversized font probes, collapsing natural line heights.
    # Explicit line heights are the control; all words and layout are authored here.
    for control in (False, True):
        texts = ['Pine heading first', 'Pine heading second', 'Pine body first', 'Pine body second',
                 'Pine table first', 'Pine table second', 'Pine closing line']
        def pine_line(words, size):
            spacing = f'w:line="{size * 30}" w:lineRule="exact"' if control else 'w:line="240" w:lineRule="auto"'
            content = '<w:r><w:br/></w:r>'.join(run(word, f'<w:sz w:val="{size * 2}"/>') for word in words)
            return para(props=f'<w:spacing w:after="0" {spacing}/>', runs=content)
        body = pine_line(texts[:2], 34) + pine_line(texts[2:4], 14)
        body += ('<w:tbl><w:tblPr><w:tblW w:w="6000" w:type="dxa"/></w:tblPr>'
                 '<w:tblGrid><w:gridCol w:w="6000"/></w:tblGrid><w:tr><w:tc>'
                 '<w:tcPr><w:tcW w:w="6000" w:type="dxa"/></w:tcPr>'
                 + pine_line(texts[4:6], 14) + '</w:tc></w:tr></w:tbl>')
        body += pine_line(texts[6:], 14)
        add('paragraph-firefox-' + ('exact-lines-control' if control else 'natural-lines'), 'paragraphs',
            ('Explicit-height control' if control else 'Natural-height heading, body and table lines') +
            ' for Firefox paginated overlap (Docxodus #1424)', texts, body, styles_xml=inline_styles)
    # Docxodus #1485: reserved endnote definitions with positive ids are not numbered notes.
    for kind in ('continuationNotice', 'separator', 'continuationSeparator', 'normal'):
        cited = kind == 'normal'
        text = 'Cedar register has one body paragraph.'
        note = 'Cedar cited note.' if cited else 'RESERVED NOTICE MUST STAY HIDDEN'
        body = para(runs=run(text) + ('<w:r><w:endnoteReference w:id="2"/></w:r>' if cited else ''))
        content = para(runs=('<w:r><w:endnoteRef/></w:r>' if cited else '') + run(' ' + note))
        notes = (f'<w:endnotes xmlns:w="{W}"><w:endnote w:type="{kind}" w:id="2">'
                 + content + '</w:endnote></w:endnotes>')
        add('notes-reserved-' + kind.lower(), 'notes',
            ('Cited ordinary endnote control' if cited else 'Uncited ' + kind + ' with positive id')
            + ' (Docxodus #1485)', [text] + (['i', 'i', note] if cited else []), body,
            notes=('endnote', note), styles_xml=textbox_styles, extra_parts={'word/endnotes.xml': notes})
    # Docxodus #1489: the merged interval is unchanged when the preceding physical cells differ.
    for shape in ('aligned-control', 'shifted', 'grid-before', 'starter-grid-before', 'multi-column'):
        span = 2 if shape == 'multi-column' else 1
        def grid_cell(text, width=1, merge=None):
            props = f'<w:tcW w:w="{1800 * width}" w:type="dxa"/>'
            if width > 1:
                props += f'<w:gridSpan w:val="{width}"/>'
            if merge:
                props += '<w:vMerge' + (' w:val="restart"' if merge == 'restart' else '') + '/>'
            return cell(text, props + '<w:vAlign w:val="center"/>')
        first = ('' if shape == 'starter-grid-before' else
                 grid_cell('TopLeft') + grid_cell('TopRight') if shape == 'aligned-control'
                 else grid_cell('TopLeft TopRight', 2)) + grid_cell('MergedLabel', span, 'restart')
        second = ('' if shape == 'grid-before' else grid_cell('BottomLeft') + grid_cell('BottomRight'))
        second += grid_cell('', span, 'continue')
        omitted_prefix = '<w:trPr><w:gridBefore w:val="2"/></w:trPr>'
        first_props = omitted_prefix if shape == 'starter-grid-before' else ''
        second_props = omitted_prefix if shape == 'grid-before' else ''
        borders = '<w:tblBorders>' + ''.join(f'<w:{side} w:val="single" w:sz="8" w:color="000000"/>'
                   for side in ('top', 'left', 'bottom', 'right', 'insideH', 'insideV')) + '</w:tblBorders>'
        body = ('<w:tbl><w:tblPr><w:tblW w:w="' + str(1800 * (2 + span)) + '" w:type="dxa"/>'
                + borders + '<w:tblLayout w:type="fixed"/></w:tblPr><w:tblGrid>'
                + '<w:gridCol w:w="1800"/>' * (2 + span) + '</w:tblGrid><w:tr>' + first_props + first
                + '</w:tr><w:tr>' + second_props + second + '</w:tr></w:tbl>' + para('AfterTable'))
        texts = ['MergedLabel AfterTable']
        if shape != 'starter-grid-before':
            texts.append('TopLeft TopRight')
        if shape != 'grid-before':
            texts.append('BottomLeft BottomRight')
        assertions = [{'type': 'marker-region', 'version': 2, 'marker': 'MergedLabel',
                       'occurrence': 1, 'page': 1, 'rect': [245, 60, 440, 150]}]
        if shape in ('grid-before', 'starter-grid-before'):
            assertions[0]['rect'] = [245, 80, 440, 102]
            assertions.append({'type': 'marker-region', 'version': 2, 'marker': 'AfterTable',
                               'occurrence': 1, 'page': 1, 'rect': [65, 110, 160, 135]})
        if shape == 'starter-grid-before':
            assertions.append({'type': 'marker-region', 'version': 2, 'marker': 'BottomLeft',
                               'occurrence': 1, 'page': 1, 'rect': [65, 90, 160, 112]})
        add('tables-merge-grid-' + shape, 'tables',
            'Vertical merge follows the same logical grid interval: ' + shape + ' (Docxodus #1489)',
            texts, body, styles_xml=textbox_styles, assertions=assertions)
        cases[-1]['htmlAssertions'] = [{'type': 'marker-attribute', 'version': 1,
            'marker': 'MergedLabel', 'attribute': 'rowspan', 'equals': '2'}]
    # Flattened endnotes must keep their paragraph font instead of the HTML section's 12pt default.
    for control in (False, True):
        size = 24 if control else 22
        styles = (f'<w:styles xmlns:w="{W}"><w:docDefaults><w:rPrDefault><w:rPr>'
                  f'<w:rFonts w:ascii="{FONT}" w:hAnsi="{FONT}"/><w:sz w:val="{size}"/>'
                  '</w:rPr></w:rPrDefault><w:pPrDefault><w:pPr>'
                  '<w:spacing w:after="120" w:line="276" w:lineRule="auto"/>'
                  '</w:pPr></w:pPrDefault></w:docDefaults><w:style w:type="paragraph" w:default="1" w:styleId="Normal">'
                  '<w:name w:val="Normal"/></w:style></w:styles>')
        first, last = 'Willow citation records the note.', 'Willow route remains open.'
        note = 'FontNote Willow ledger keeps the original paragraph size.'
        body = (para(runs=run(first + ' ') + '<w:r><w:rPr><w:vertAlign w:val="superscript"/></w:rPr>'
                     '<w:endnoteReference w:id="1"/></w:r>') + para(last))
        # The 12pt control is unchanged by the repair; its existing 0.65pt provider
        # difference uses an absolute region. The 11pt reproducer retains the
        # historical endnote oracle's strict half-point reference comparison.
        assertion = ({'type': 'marker-region', 'version': 2, 'marker': 'FontNote', 'occurrence': 1,
                      'page': 1, 'rect': [78, 121, 125, 135.5]} if control else
                     {'type': 'marker-reference-position', 'version': 1, 'marker': 'FontNote', 'tolerancePt': 0.5})
        add('notes-endnote-font-' + ('12pt-control' if control else '11pt'), 'notes',
            ('Section-sized paragraph control' if control else 'Class-defined 11pt paragraph flattened from endnote ancestors')
            + ' for endnote baseline fidelity', [first, 'i', last, 'i', note], body,
            notes=('endnote', note), styles_xml=styles,
            assertions=[assertion])
    # Docxodus #1480: legacy form metadata supplies visible state without a cached result.
    def legacy_field(name, instruction, properties, cached=''):
        return ('<w:r><w:fldChar w:fldCharType="begin"><w:ffData>'
                f'<w:name w:val="{name}"/>{properties}</w:ffData></w:fldChar></w:r>'
                f'<w:r><w:instrText xml:space="preserve"> {instruction} </w:instrText></w:r>'
                '<w:r><w:fldChar w:fldCharType="separate"/></w:r>' + run(cached)
                + '<w:r><w:fldChar w:fldCharType="end"/></w:r>')
    for control in (False, True):
        texts, body, checks = [], '', []
        for letter, default, selected, size in [('A', '0', None, None), ('B', '1', None, None),
                                                ('C', '1', '0', 20), ('D', '0', '1', 28)]:
            checked = (selected if selected is not None else default) == '1'
            label = 'Checked' if checked else 'Unchecked'
            if control:
                field = legacy_field('ElmCheck' + letter, 'FORMTEXT',
                                     f'<w:textInput><w:default w:val="{label}"/></w:textInput>', label)
            else:
                properties = '<w:sizeAuto/>' if size is None else f'<w:size w:val="{size}"/>'
                properties += f'<w:default w:val="{default}"/>'
                if selected is not None: properties += f'<w:checked w:val="{selected}"/>'
                field = legacy_field('ElmCheck' + letter, 'FORMCHECKBOX', '<w:checkBox>' + properties + '</w:checkBox>')
                checks.append({'type': 'named-checkbox', 'version': 1, 'marker': 'ElmCheck' + letter, 'checked': checked,
                               'sizePt': size / 2 if size else 11, 'caption': 'Latch' + letter})
            texts += ['Latch' + letter, 'End' + letter] + ([label] if control else [])
            body += para(props='<w:spacing w:before="0" w:after="120" w:line="480" w:lineRule="exact"/>',
                         runs=run('Latch' + letter + ' ') + field + run(' End' + letter))
        add('fields-legacy-checkbox-' + ('text-control' if control else 'states'), 'paragraphs',
            ('Cached text-field state captions control' if control else 'Four checkbox states with explicit overrides and fixed/automatic sizes')
            + ' (Docxodus #1480)', texts, body, styles_xml=inline_styles)
        if checks: cases[-1]['htmlAssertions'] = checks
    for control in (False, True):
        long_value = ' '.join(['Copper bin'] * 5)
        def dropdown(name, selected, default, long=False):
            choices = ['Amber rack', long_value if long else 'Copper bin']
            value = choices[int(selected if selected is not None else default)]
            properties = ('' if selected is None else f'<w:result w:val="{selected}"/>')
            properties += f'<w:default w:val="{default}"/>'
            properties += ''.join(f'<w:listEntry w:val="{choice}"/>' for choice in choices)
            return legacy_field(name, 'FORMDROPDOWN', '<w:ddList>' + properties + '</w:ddList>', value if control else '')
        body = para(props='<w:tabs><w:tab w:val="left" w:pos="2880"/></w:tabs>',
                    runs=run('Route ') + dropdown('ElmRoute', '1', '0', True) + '<w:r><w:tab/></w:r>' + run('RouteTail'))
        body += para('Elm closing record.')
        header = para(runs=run('HeaderRack ') + dropdown('ElmHeader', None, '0'))
        footer = para(runs=run('FooterRack ') + dropdown('ElmFooter', '1', '0'))
        sect = section().replace('<w:sectPr>', '<w:sectPr><w:headerReference w:type="default" r:id="rStory"/>'
                                '<w:footerReference w:type="default" r:id="rStory1"/>')
        add('fields-legacy-dropdown-' + ('cached-control' if control else 'metadata'), 'paragraphs',
            ('Matching cached values control' if control else 'Metadata-only selection before a tab, plus header default and footer selection')
            + ' (Docxodus #1480)', ['Route', long_value, 'RouteTail', 'Elm closing record.',
                                  'HeaderRack Amber rack', 'FooterRack Copper bin'], body, sect,
            stories=[('header', header), ('footer', footer)], styles_xml=inline_styles,
            assertions=[{'type': 'marker-region', 'version': 2, 'marker': 'RouteTail', 'occurrence': 1,
                         'page': 1, 'rect': [350, 71, 446, 87]}])
    # Docxodus #1481: deterministic properties and page-owned running headings.
    def document_field(instruction, cached='', simple=False):
        if simple:
            attribute = escape(instruction, {'"': '&quot;'})
            return f'<w:fldSimple w:instr="{attribute}">' + run(cached) + '</w:fldSimple>'
        return ('<w:r><w:fldChar w:fldCharType="begin"/></w:r>'
                f'<w:r><w:instrText xml:space="preserve"> {escape(instruction)} </w:instrText></w:r>'
                '<w:r><w:fldChar w:fldCharType="separate"/></w:r>' + run(cached)
                + '<w:r><w:fldChar w:fldCharType="end"/></w:r>')
    field_styles = inline_styles.replace('<w:spacing w:after="120" w:line="276" w:lineRule="auto"/>',
        '<w:spacing w:before="0" w:after="0" w:line="280" w:lineRule="exact"/>')
    field_section = section().replace('<w:sectPr>', '<w:sectPr><w:headerReference w:type="default" r:id="rStory"/>'
                                     '<w:footerReference w:type="default" r:id="rStory1"/>')
    property_title = 'Juniper equipment register'
    core_parts = {
        'docProps/core.xml': '<cp:coreProperties xmlns:cp="http://schemas.openxmlformats.org/package/2006/metadata/core-properties" '
                            'xmlns:dc="http://purl.org/dc/elements/1.1/"><dc:title>' + property_title + '</dc:title></cp:coreProperties>',
        '_rels/.rels': '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
                      f'<Relationship Id="rDocument" Type="{R}/officeDocument" Target="word/document.xml"/>'
                      '<Relationship Id="rCore" Type="http://schemas.openxmlformats.org/package/2006/relationships/metadata/core-properties" '
                      'Target="docProps/core.xml"/></Relationships>',
    }
    for control in (False, True):
        cached = property_title if control else ''
        def property_story(label, simple_title):
            return (para(runs=run(label + 'Title:') + document_field('TITLE', cached, simple_title))
                    + para(runs=run(label + 'Property:') + document_field('DOCPROPERTY Title', cached, not simple_title)))
        texts = [label + kind + ':' + property_title for label in ('Body', 'Header', 'Footer') for kind in ('Title', 'Property')]
        add('fields-property-' + ('cached-control' if control else 'uncached'), 'paragraphs',
            ('Matching property caches control' if control else 'Uncached TITLE and DOCPROPERTY Title in simple/complex body and running stories')
            + ' (Docxodus #1481)', texts, property_story('Body', True), field_section,
            styles_xml=field_styles, stories=[('header', property_story('Header', False)), ('footer', property_story('Footer', True))],
            extra_parts=core_parts, content_types_extra='<Override PartName="/docProps/core.xml" ContentType="application/vnd.openxmlformats-package.core-properties+xml"/>',
            assertions=[{'type': 'marker-region', 'marker': label + 'Title:Juniper', 'occurrence': 1, 'page': 1,
                         'rect': [60, top, 540, bottom]} for label, top, bottom in [('Header', 25, 70), ('Body', 70, 115), ('Footer', 720, 770)]])
    heading_styles = field_styles.replace('</w:styles>',
        '<w:style w:type="paragraph" w:customStyle="1" w:styleId="JuniperChapter"><w:name w:val="Juniper Chapter"/>'
        '<w:basedOn w:val="Normal"/><w:pPr><w:keepNext/></w:pPr><w:rPr><w:b/><w:sz w:val="28"/></w:rPr></w:style></w:styles>')
    for shape in ('uncached', 'stale-cache', 'constant-control'):
        second = 'ALDER SECTION' if shape == 'constant-control' else 'BIRCH SECTION'
        cached = '' if shape == 'uncached' else 'ALDER SECTION'
        body = para('ALDER SECTION', '<w:pStyle w:val="JuniperChapter"/>') + para('JuniperFirstBody')
        body += para(second, '<w:pStyle w:val="JuniperChapter"/><w:pageBreakBefore/>') + para('JuniperSecondBody')
        stories = [(kind, para(runs=run(label) + document_field('PAGE', '1', True) + run(':')
                                  + document_field('STYLEREF "Juniper Chapter"', cached, simple)))
                   for kind, label, simple in [('header', 'Running', False), ('footer', 'Closing', True)]]
        texts = ['ALDER SECTION', 'JuniperFirstBody', second, 'JuniperSecondBody',
                 'Running1:ALDER SECTION', 'Closing1:ALDER SECTION', 'Running2:' + second, 'Closing2:' + second]
        # PAGE makes each printed field copy uniquely addressable without ambiguous repeated markers.
        assertions = []
        for page, marker, body_marker in [(1, 'ALDER', 'JuniperFirstBody'), (2, second.split()[0], 'JuniperSecondBody')]:
            assertions.extend({'type': 'marker-region', 'marker': f'{label}{page}:{marker}', 'occurrence': 1, 'page': page,
                               'rect': [60, top, 540, bottom]} for label, top, bottom in [('Running', 25, 60), ('Closing', 730, 770)])
            assertions.append({'type': 'marker-region', 'marker': body_marker, 'occurrence': 1, 'page': page,
                               'rect': [60, 80, 540, 120]})
        add('fields-styleref-' + shape, 'paragraphs', 'Two-page paragraph-style running heading: ' + shape + ' (Docxodus #1481)',
            texts, body, field_section, styles_xml=heading_styles, stories=stories, assertions=assertions)
    long_heading = 'JUNIPER calibration record contains the detailed equipment inspection schedule for the northern laboratory and storage room'
    small_section = ('<w:sectPr><w:headerReference w:type="default" r:id="rStory"/>'
                     '<w:footerReference w:type="default" r:id="rStory1"/>'
                     '<w:pgSz w:w="4560" w:h="4800"/><w:pgMar w:top="480" w:right="480" w:bottom="480" '
                     'w:left="480" w:header="100" w:footer="100" w:gutter="0"/></w:sectPr>')
    for control in (False, True):
        first = long_heading if control else 'ALDER SECTION'
        body = para(first, '<w:pStyle w:val="JuniperChapter"/>') + para('JuniperWrapFirst')
        body += para(long_heading, '<w:pStyle w:val="JuniperChapter"/><w:pageBreakBefore/>')
        rows = [f'JuniperWrapRow{i}' for i in range(1, 8)]
        body += ''.join(para(row) for row in rows) + para('JuniperWrapTail')
        header = para(runs=run('Running') + document_field('PAGE', '1', True) + run(':')
                      + document_field('STYLEREF "Juniper Chapter"', first))
        footer = para(runs=run('Closing') + document_field('PAGE', '1', True))
        texts = [first, 'JuniperWrapFirst', long_heading, *rows, 'JuniperWrapTail',
                 'Running1:' + first, 'Running2:' + long_heading, 'Running3:' + long_heading,
                 'Closing1', 'Closing2', 'Closing3']
        add('fields-styleref-wrapping' + ('-control' if control else ''), 'paragraphs',
            ('Constant long-heading cache control' if control else 'Long page-two heading expands its running band and carries the body tail to page three')
            + ' (Docxodus #1481)', texts, body, small_section, styles_xml=heading_styles,
            stories=[('header', header), ('footer', footer)], assertions=[
                {'type': 'marker-region', 'marker': 'Running2:JUNIPER', 'occurrence': 1, 'page': 2, 'rect': [20, 2, 210, 75]},
                {'type': 'marker-region', 'marker': 'Running3:JUNIPER', 'occurrence': 1, 'page': 3, 'rect': [20, 2, 210, 75]},
                {'type': 'marker-region', 'marker': 'JuniperWrapTail', 'occurrence': 1, 'page': 3, 'rect': [20, 60, 210, 150]}])
    # Docxodus #1482: independent original Maple labels in body/header VML groups.
    placement = 'position:absolute;z-index:1;mso-position-horizontal-relative:page;mso-position-vertical-relative:page;'
    def maple_box(label, frame):
        return (f'<v:shape id="{label}" style="{frame}" stroked="f"><v:textbox inset="0,0,0,0">'
                '<w:txbxContent>' + para(label) + '</w:txbxContent></v:textbox></v:shape>')
    for header in (False, True):
        for kind in ('group', 'nested', 'separate-control'):
            if kind == 'separate-control':
                maple_drawing = ''.join('<w:pict xmlns:v="urn:schemas-microsoft-com:vml">'
                    + maple_box(label, placement + f'margin-left:{x}pt;margin-top:{y}pt;width:120pt;height:28.8pt')
                    + '</w:pict>' for label, x, y in [('MapleNorthLabel', 84, 132), ('MapleSouthLabel', 228, 180)])
            else:
                north = maple_box('MapleNorthLabel', 'position:absolute;left:20;top:40;width:250;height:60')
                south = maple_box('MapleSouthLabel', 'position:absolute;left:320;top:140;width:250;height:60')
                if kind == 'nested':
                    south = ('<v:group style="position:absolute;left:320;top:140;width:250;height:120" '
                             'coordorigin="10,20" coordsize="250,120">'
                             + maple_box('MapleSouthLabel', 'position:absolute;left:10;top:20;width:250;height:60') + '</v:group>')
                maple_drawing = ('<w:pict xmlns:v="urn:schemas-microsoft-com:vml"><v:group id="MaplePair" style="'
                           + placement + 'margin-left:84pt;margin-top:132pt;width:288pt;height:144pt" '
                           'coordorigin="20,40" coordsize="600,300">' + north + south + '</v:group></w:pict>')
            carrier = para(runs='<w:r>' + maple_drawing + '</w:r>')
            sect = section().replace('<w:sectPr>', '<w:sectPr><w:headerReference w:type="default" r:id="rStory"/>') if header else section()
            add('textboxes-vml-' + ('header-' if header else 'body-') + kind, 'paragraphs',
                ('Separate page-anchored textbox control' if kind == 'separate-control' else 'Independent sibling textboxes in a ' + kind + ' VML coordinate space')
                + (' in the header' if header else ' in the body') + ' (Docxodus #1482)',
                ['MapleRegisterReceipt', 'MapleNorthLabel', 'MapleSouthLabel'],
                para('MapleRegisterReceipt') + ('' if header else carrier), sect,
                story=('header', carrier) if header else None, styles_xml=field_styles,
                assertions=[{'type': 'marker-region', 'marker': label, 'occurrence': 1, 'page': 1,
                             'rect': [x - 1, y - 1, x + 125, y + 26]}
                            for label, x, y in [('MapleNorthLabel', 84, 132), ('MapleSouthLabel', 228, 180)]]
                    + ([] if kind == 'separate-control' else [
                        {'type': 'marker-reference-position', 'version': 1, 'marker': label, 'tolerancePt': 0.75}
                        for label in ['MapleNorthLabel', 'MapleSouthLabel']]))
    # Docxodus #1483: original Larch nursery labels, authored independently of renderer tests.
    ruby_styles = inline_styles.replace('<w:spacing w:after="120" w:line="276" w:lineRule="auto"/>',
        '<w:spacing w:before="0" w:after="0" w:line="240" w:lineRule="auto"/>').replace('w:sz w:val="24"', 'w:sz w:val="22"')
    ruby_section = ('<w:sectPr><w:pgSz w:w="6000" w:h="4800"/><w:pgMar w:top="600" w:right="600" '
                    'w:bottom="600" w:left="600" w:header="300" w:footer="300" w:gutter="0"/></w:sectPr>')
    for shape in ('center', 'multiple-base', 'long', 'plain-control', 'long-plain-control'):
        control, long = 'control' in shape, shape.startswith('long')
        base = run('LA', '<w:b/>') + run('RCH') if shape == 'multiple-base' else run('LARCH')
        # LibreOffice ignores hps without a matching run size and drops all but the last rt
        # run. Keep this reference-compatible guide explicit; core export tests cover both.
        guide = run('needle', '<w:sz w:val="12"/><w:szCs w:val="12"/>')
        pair = run('LARCH needle') if control else ('<w:r><w:ruby><w:rubyPr><w:rubyAlign w:val="center"/>'
            '<w:hps w:val="12"/><w:hpsRaise w:val="22"/><w:hpsBaseText w:val="22"/><w:lid w:val="en-US"/>'
            '</w:rubyPr><w:rt>' + guide + '</w:rt><w:rubyBase>' + base + '</w:rubyBase></w:ruby></w:r>')
        labels = [f'Nursery{i:03d}' for i in range(150)]
        before, after = (' '.join(labels[:40]), ' '.join(labels[40:])) if long else ('LarchOpening', 'LarchClosing')
        content = para(runs=run(before + ' ') + pair + run(' ' + after)) + para('LarchReceipt')
        assertions = [{'type': 'same-page', 'version': 1, 'markers': ['LARCH', 'needle']}]
        if not control:
            # Word centers the guide over the complete multi-run base; LibreOffice places it
            # at the first run's left edge. Its guide x-position is diagnostic for that case.
            assertions += [{'type': 'marker-reference-position', 'version': 1, 'marker': marker, 'tolerancePt': 1.25}
                           for marker in (('LARCH',) if shape == 'multiple-base' else ('LARCH', 'needle'))]
            if shape == 'multiple-base':
                assertions.append({'type': 'marker-region', 'marker': 'needle', 'occurrence': 1,
                                   'page': 1, 'rect': [94, 29, 126, 38]})
        add('ruby-' + shape, 'paragraphs', 'Phonetic guide retains its base and reading: ' + shape + ' (Docxodus #1483)',
            [before, 'LARCH', 'needle', after, 'LarchReceipt'], content, ruby_section, styles_xml=ruby_styles, assertions=assertions)
    # Docxodus #1484: independent Poplar graphics and source pixels, without renderer fixtures.
    assets = static_image_assets()
    for kind, header in [(kind, header) for kind in ('png', 'tiff', 'wmf') for header in (False, True)] + [
            (kind, False) for kind in ('wide-wmf', 'tall-wmf', 'group-wmf', 'anisotropic-wmf')]:
        extension = kind.split('-')[-1]
        width, height = (192 if kind in ('wide-wmf', 'group-wmf') else 96), (144 if kind == 'tall-wmf' else 72)
        x, y = 36, 18 if header else 108
        namespace = f'xmlns:v="urn:schemas-microsoft-com:vml" xmlns:r="{R}"'
        placement = f'position:absolute;margin-left:{x}pt;margin-top:{y}pt;mso-position-horizontal-relative:page;mso-position-vertical-relative:page;'
        if kind == 'group-wmf':
            image = (f'<v:group {namespace} id="PoplarGroup" style="{placement}width:{width}pt;height:{height}pt" coordsize="128,96">'
                     '<v:shape id="PoplarImage" style="left:0;top:0;width:128;height:96"><v:imagedata r:id="rPoplar"/></v:shape></v:group>')
        else:
            image = (f'<v:shape {namespace} id="PoplarImage" style="{placement}width:{width}pt;height:{height}pt">'
                     '<v:imagedata r:id="rPoplar"/></v:shape>')
        carrier = para(runs='<w:r><w:pict>' + image + '</w:pict></w:r>')
        extras = {'word/media/poplar.' + extension: assets.get(kind, assets[extension])}
        relation = ('rPoplar', 'image', 'media/poplar.' + extension)
        if header:
            extras['word/_rels/header1.xml.rels'] = ('<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
                f'<Relationship Id="rPoplar" Type="{R}/image" Target="{relation[2]}"/></Relationships>')
        sect = ('<w:sectPr>' + ('<w:headerReference w:type="default" r:id="rStory"/>' if header else '')
                + '<w:pgSz w:w="12240" w:h="15840"/><w:pgMar w:top="2160" w:right="720" w:bottom="720" '
                'w:left="720" w:header="360" w:footer="360"/></w:sectPr>')
        assertions = [{'type': 'color-reference-geometry', 'version': 1, 'page': 1, 'rgb': rgb,
                       'tolerancePt': 1.5, 'coverageTolerance': 0.08} for rgb in ([48, 96, 160], [160, 64, 96])]
        if extension == 'wmf':
            # Native Word diagnostics establish endpoint exclusion and whole-paint scaling.
            # Derive expectations from this original artwork and its authored placement;
            # no renderer output supplies these bounds or paint areas.
            window_width = 256 if kind == 'anisotropic-wmf' else 128
            dx, dy = window_width // 128, 1
            sx, sy = width / window_width, height / 96
            rx, ry = (46 - dx) / 2, (46 - dy) / 2
            ellipse_perimeter = math.pi * (3 * (rx + ry) - math.sqrt((3 * rx + ry) * (rx + 3 * ry)))
            for declaration, bounds, area in zip(assertions,
                    ([8, 10, 56 - dx, 86 - dy], [70, 18, 120 - dx, 68 - dy]),
                    (8 * (44 - dx + 72 - dy), 4 * ellipse_perimeter)):
                declaration.update(type='color-geometry', adjudicated='word',
                    boundsPt=[x + bounds[0] * sx, y + bounds[1] * sy, x + bounds[2] * sx, y + bounds[3] * sy],
                    coverage=area * sx * sy / (.75 * .75))
        add('images-static-' + ('header-' if header else 'body-') + kind, 'images',
            'Original Poplar image retains paint and mapped outlines: ' + kind + (' in header' if header else ' in body') + ' (Docxodus #1484)',
            ['PoplarReceipt'], ('' if header else carrier) + para('PoplarReceipt', '<w:spacing w:before="3120"/>'), sect,
            story=('header', carrier) if header else None, extra_parts=extras, styles_xml=inline_styles,
            relations_extra=[] if header else [relation], content_types_extra='' if extension == 'png' else
                f'<Default Extension="{extension}" ContentType="image/{"x-wmf" if extension == "wmf" else extension}"/>',
            assertions=assertions)
    # Docxodus #1486: independent Hemlock labels on exact 12 pt lines. Fixed line
    # lengths isolate section geometry from native engines' different word wrapping.
    margin_styles = ruby_styles.replace('w:lineRule="auto"', 'w:lineRule="exact"')
    for change, spill in [(kind, False) for kind in ('same', 'next', 'paper-next', 'left', 'right', 'top', 'bottom')] + [
            (kind, True) for kind in ('same', 'left', 'right', 'top', 'bottom')]:
        def margin_section(second):
            kind = 'nextPage' if not second or change in ('next', 'paper-next') else 'continuous'
            paper = 14400 if second and change == 'paper-next' else 12240
            margins = ' '.join(f'w:{side}="{2880 if second and change == side else 1440}"'
                               for side in ('top', 'right', 'bottom', 'left'))
            return (f'<w:sectPr><w:type w:val="{kind}"/><w:pgSz w:w="{paper}" w:h="15840"/>'
                    f'<w:pgMar {margins} w:header="720" w:footer="720"/></w:sectPr>')
        labels = [f'HemlockLine{i:03d}' for i in range(120)] if spill else ['HemlockArrival', 'HemlockEdge']
        edges = (1, 54, 108) if spill else (1,)
        body = para('HemlockOpening', margin_section(False))
        body += ''.join(para(label, '<w:jc w:val="right"/>' if index in edges else '')
                        for index, label in enumerate(labels))
        left = 144 if change == 'left' else 72
        right = 468 if change == 'right' else 648 if change == 'paper-next' else 540
        def marker(label, page, top, first=False, edge=False):
            # Independent Liberation Serif hmtx advances, 2048 units/em at 11 pt.
            # The 0.75 pt bounds admit native rounding, not a displaced text column.
            advance = {'HemlockOpening': 14560, 'HemlockArrival': 13421,
                       'HemlockEdge': 11715}.get(label, 14332) * 11 / 2048
            start = right - advance if edge else 72 if first else left
            assertion = {'type': 'marker-region', 'marker': label, 'occurrence': 1,
                         'page': page, 'rect': [start - .75, top - 2, start + advance + .75, top + 14]}
            if change in ('left', 'right', 'top', 'bottom'):
                # Native Word establishes immediate horizontal geometry and delayed
                # vertical geometry. LO is retained as a scored visual comparison.
                assertion['adjudicated'] = 'word'
            return assertion
        assertions = [marker('HemlockOpening', 1, 72, True)]
        if spill:
            next_top = 144 if change == 'top' else 72
            next_count = 48 if change in ('top', 'bottom') else 54
            assertions += [marker(labels[0], 1, 84), marker(labels[52], 1, 708),
                           marker(labels[53], 2, next_top), marker(labels[100], 2, next_top + 47 * 12),
                           marker(labels[53 + next_count], 3, next_top), marker(labels[1], 1, 96, edge=True),
                           marker(labels[54], 2, next_top + 12, edge=True),
                           marker(labels[108], 3, next_top + (55 - next_count) * 12, edge=True)]
        else:
            separate = change in ('next', 'paper-next')
            assertions.append(marker(labels[0], 2 if separate else 1, 72 if separate else 84))
            assertions.append(marker(labels[1], 2 if separate else 1, 84 if separate else 96, edge=True))
        control = '-control' if change in ('same', 'next', 'paper-next') else ''
        add('sections-margins-' + change + ('-spill' if spill else '') + control, 'sections',
            'Hemlock continuous section margins: ' + change + (' across three pages' if spill else ' short flow')
            + ' (Docxodus #1486)', ['HemlockOpening', *labels], body, margin_section(True),
            styles_xml=margin_styles, assertions=assertions)
    # Docxodus #1493: a zero-line-height source marker inherits a font revision.
    # Fractional separator heights used to make nested decoration look like clipped text.
    for name, size, revised, source_marker in [
            ('11pt', 22, True, True), ('11pt5', 23, True, True),
            ('12pt-control', 24, True, True), ('12pt5', 25, True, True),
            ('plain-control', 22, False, True), ('generated-control', 22, True, False)]:
        revision = ('<w:rPrChange w:id="41" w:author="Fir Reviewer" w:date="2026-10-30T10:00:00Z">'
                    '<w:rPr><w:rFonts w:ascii="Arial" w:hAnsi="Arial"/></w:rPr></w:rPrChange>') if revised else ''
        styles = (f'<w:styles xmlns:w="{W}"><w:docDefaults><w:rPrDefault><w:rPr>'
                  '<w:rFonts w:ascii="Times New Roman" w:hAnsi="Times New Roman"/><w:sz w:val="24"/>'
                  '</w:rPr></w:rPrDefault></w:docDefaults><w:style w:type="paragraph" w:styleId="FirNote">'
                  '<w:name w:val="Fir Note"/><w:rPr><w:rFonts w:ascii="Times New Roman" w:hAnsi="Times New Roman"/>'
                  '<w:sz w:val="20"/>' + revision + '</w:rPr></w:style></w:styles>')
        separator_font = f'<w:rPr><w:rFonts w:ascii="Arial" w:hAnsi="Arial"/><w:sz w:val="{size}"/></w:rPr>'
        marker = '<w:r><w:rPr><w:vertAlign w:val="superscript"/></w:rPr><w:footnoteRef/></w:r>' if source_marker else ''
        note_text, cite_text = 'FirNote The eastern shelf holds the spare slate.', 'FirCite The inventory cites one note.'
        note = para(props='<w:pStyle w:val="FirNote"/><w:spacing w:after="0" w:line="240" w:lineRule="auto"/>',
                    runs=marker + run(' ' + note_text))
        notes = (f'<w:footnotes xmlns:w="{W}"><w:footnote w:type="separator" w:id="-1">'
                 '<w:p><w:pPr>' + separator_font + '</w:pPr><w:r>' + separator_font + '<w:separator/></w:r></w:p></w:footnote>'
                 '<w:footnote w:type="continuationSeparator" w:id="0"><w:p><w:r><w:continuationSeparator/></w:r></w:p></w:footnote>'
                 '<w:footnote w:id="1">' + note + '</w:footnote></w:footnotes>')
        body = para(runs=run(cite_text) + '<w:r><w:footnoteReference w:id="1"/></w:r>')
        add('notes-marker-decoration-' + name, 'notes',
            'Inherited font revision on a source note marker with ' + name + ' separator (Docxodus #1493)',
            [cite_text, '1', '1', note_text], body, notes=('footnote', note_text),
            styles_xml=styles, extra_parts={'word/footnotes.xml': notes}, font='Times New Roman',
            assertions=[{'type': 'marker-region', 'marker': 'FirNote', 'occurrence': 1, 'page': 1,
                         'rect': [72, 700, 130, 724]},
                        {'type': 'same-page', 'version': 1, 'markers': ['FirCite', 'FirNote']}])
        cases[-1]['fonts'] = ['Times New Roman', 'Arial']
        cases[-1]['profile'] = {'review': 'markup', 'comments': 'hidden'}
    # Docxodus #1488: a long right-tab tail must wrap instead of becoming one atomic row.
    tab_styles = (f'<w:styles xmlns:w="{W}"><w:docDefaults><w:rPrDefault><w:rPr>'
                  f'<w:rFonts w:ascii="{FONT}" w:hAnsi="{FONT}"/><w:sz w:val="24"/>'
                  '</w:rPr></w:rPrDefault></w:docDefaults></w:styles>')
    long_tail = ' '.join(f'Wren{i:02d} The eastern store keeps every copper token beside the window.'
                         for i in range(1, 19)) + ' TAIL COMPLETE'
    for name, alignment, long_prefix, long_following, mixed, size in [
            ('right-long', 'right', False, True, False, 24),
            ('right-mixed', 'right', False, True, True, 24),
            ('left-control', 'left', False, True, False, 24),
            ('center-control', 'center', False, False, False, 24),
            ('long-prefix-control', 'right', True, False, False, 24),
            ('long-both-control', 'right', True, True, False, 24),
            ('short-control', 'right', False, False, False, 24),
            ('large-font', 'right', False, False, False, 72),
            ('expanded-spacing', 'right', False, False, False, 24),
            ('wide-glyphs', 'right', False, False, False, 24),
            ('multiple-pages', 'right', False, True, False, 24),
            ('vml-shape', 'right', False, True, False, 24),
            ('vml-rect', 'right', False, True, False, 24),
            ('vml-rect-short-control', 'right', False, False, False, 24),
            ('wrapped-near', 'right', False, False, False, 24),
            ('wrapped-prefix-23', 'right', False, False, False, 24),
            ('wrapped-short-control', 'right', False, False, False, 24)]:
        before = (long_tail if long_prefix else 'Item') + ' '
        after = ('Sizing words must remain visible through TAIL COMPLETE' if size == 72 else
                 long_tail if long_following else 'FINISH')
        # Single-letter inventory labels keep the raw PDF word contract unambiguous
        # when six-point tracking deliberately separates every glyph.
        after = {'expanded-spacing': ' '.join('ABCDEFGHIJKLMNOPQRSTUVWXYZ'),
                 'wide-glyphs': 'WWWW ' * 9 + 'TAIL COMPLETE',
                 'multiple-pages': ' '.join([long_tail] * 4)}.get(name, after)
        if name in ('long-both-control', 'multiple-pages'):
            after += ' LASTTAIL'
        if name.startswith('wrapped-'):
            before = ' '.join(['alpha'] * 23) + ' '
            after = ('END' if name == 'wrapped-short-control' else
                     'WWWW ' * (7 if name == 'wrapped-near' else 9) + 'TAIL COMPLETE')
        after = ' ' + after
        spacing = '<w:spacing w:val="120"/>' if name == 'expanded-spacing' else ''
        content = run(before) + '<w:r><w:tab/>'
        content += ('<w:t>' + after + '</w:t></w:r>' if mixed else
                    '</w:r>' + run(after, spacing + f'<w:sz w:val="{size}"/>'))
        leader = ' w:leader="dot"' if name in ('short-control', 'long-prefix-control') else ''
        body = para('Wren inventory') + para(
            props=f'<w:tabs><w:tab w:val="{alignment}" w:pos="8640"{leader}/></w:tabs>', runs=content)
        if name.startswith('vml-'):
            shape = 'shape' if name == 'vml-shape' else 'rect'
            body = ('<w:p><w:r><w:pict><v:' + shape + ' xmlns:v="urn:schemas-microsoft-com:vml" id="WrenBox" '
                    'stroked="f" style="position:absolute;z-index:1;mso-position-horizontal-relative:page;'
                    'mso-position-vertical-relative:page;margin-left:72pt;margin-top:100pt;width:468pt;height:500pt">'
                    '<v:textbox inset="0,0,0,0"><w:txbxContent>' + body + '</w:txbxContent></v:textbox></v:'
                    + shape + '></w:pict></w:r></w:p>')
        marker = after.split()[-1]
        add('tabs-wrapping-tail-' + name, 'paragraphs',
            'Right-tab following-text wrapping: ' + name + ' (Docxodus #1488)',
            ['Wren inventory', before, after], body, styles_xml=tab_styles,
            assertions=[{'type': 'marker-region', 'marker': marker,
                         'occurrence': 1,
                         'page': 'reference' if name == 'multiple-pages' else 1,
                         'rect': [72, 100, 540, 600] if name.startswith('vml-') else [72, 72, 540, 720]}])
        if name in ('short-control', 'wrapped-short-control'):
            cases[-1]['assertions'].append({'type': 'marker-reference-position', 'version': 1,
                                            'marker': marker, 'tolerancePt': 1.25})
        if leader:
            cases[-1]['pdfTextNormalization'] = 'isolated-dot-leaders-v1'
    # Primary PDFs compare unchanged body layout. Margin (#1490) and endnote (#1505)
    # companions must print every source word, including long paragraphs and replies.
    for name, count, notes, paragraphs, hidden in [
            ('single-30', 30, 1, False, False), ('single-900', 900, 1, False, False),
            ('paragraphs-30', 30, 1, True, False), ('many-notes', 2, 40, False, False),
            ('nested-replies', 120, 3, False, False), ('short-control', 3, 1, False, False),
            ('hidden-control', 900, 1, False, True)]:
        body_text = 'MapleBody Archive ledger.'
        body = para(runs='<w:commentRangeStart w:id="0"/>' + run(body_text) + '<w:commentRangeEnd w:id="0"/>'
                    + ''.join(f'<w:r><w:commentReference w:id="{i}"/></w:r>' for i in range(notes)))
        comments, source_words, topology = [], body_text.split(), None
        ids = [f'{i + 1:08X}' for i in range(notes)]
        for i in range(notes):
            lines = [f'M{i:02d}{j:03d} The cabinet keeps one blue folder for each route.' for j in range(count)]
            source_words.extend(' '.join(lines).split())
            content = ''.join(para(line) for line in lines) if paragraphs else para(' '.join(lines))
            content = content.replace('<w:p>', f'<w:p w14:paraId="{ids[i]}">', 1)
            comments.append(f'<w:comment xmlns:w14="http://schemas.microsoft.com/office/word/2010/wordml" '
                            f'w:id="{i}" w:author="Maple Reviewer" w:date="2026-10-31T12:00:00Z">{content}</w:comment>')
        if name == 'nested-replies':
            topology = '<w15:commentsEx xmlns:w15="http://schemas.microsoft.com/office/word/2012/wordml">' + ''.join(
                f'<w15:commentEx w15:paraId="{pid}"' + (f' w15:paraIdParent="{ids[i - 1]}"' if i else '') + '/>'
                for i, pid in enumerate(ids)) + '</w15:commentsEx>'
        profiles = ['hidden' if hidden else 'margin']
        if name in ('single-30', 'single-900', 'paragraphs-30', 'nested-replies', 'short-control'):
            profiles.append('endnotes')
        for profile in profiles:
            suffix = '-endnotes' if profile == 'endnotes' else ''
            issue = 1505 if suffix else 1490
            add('comments-complete-' + name + suffix, 'paragraphs',
                f'Complete {profile} PDF comments: ' + name.replace('-', ' ') + f' (Docxodus #{issue})',
                [body_text], body, styles_xml=comment_styles, comments_xml=''.join(comments), comments_extended_xml=topology)
            cases[-1]['pdfCompanion'] = {'profile': {'review': 'final', 'comments': profile},
                                         'pageSizePt': [612, 792],
                                         'requiredTokens': dict(sorted(Counter(body_text.split() if hidden else source_words).items()))}
            if hidden: cases[-1]['pdfCompanion']['exactInventory'] = True
    # #1491: a border wrapper must continue both beside the citation and on later pages.
    ash_styles = f'<w:styles xmlns:w="{W}"><w:docDefaults><w:rPrDefault><w:rPr><w:rFonts w:ascii="{FONT}" w:hAnsi="{FONT}"/><w:sz w:val="20"/></w:rPr></w:rPrDefault></w:docDefaults></w:styles>'
    ash_body = 'AshBody The archive has one note.'
    ash_marker = '<w:r><w:rPr><w:vertAlign w:val="superscript"/></w:rPr><w:footnoteRef/></w:r>' + run(' ')
    for name, count, border, paragraphs, flow in [
            ('box-70', 70, 'box', False, ''), ('bottom-70', 70, 'bottom', False, ''),
            ('box-100', 100, 'box', False, ''), ('bottom-100', 100, 'bottom', False, ''),
            ('plain-control', 70, '', False, ''), ('paragraphs-control', 70, '', True, ''),
            ('short-control', 3, 'box', False, ''),
            ('box-kept', 100, 'box', False, 'kept'), ('plain-kept-control', 100, '', False, 'kept'),
            ('box-heading', 100, 'box', False, 'heading'), ('plain-heading-control', 100, '', False, 'heading'),
            ('box-table', 100, 'box', False, 'table'), ('plain-table-control', 100, '', False, 'table')]:
        lines = [f'Ash{i:03d} The archive entry is complete.' for i in range(1, count + 1)]
        border_xml = ('<w:pBdr>' + ''.join(f'<w:{side} w:val="single" w:sz="8" w:space="2" w:color="2060A0"/>'
                      for side in (['top', 'left', 'bottom', 'right'] if border == 'box' else ['bottom'])) + '</w:pBdr>') if border else ''
        props = ('<w:keepLines/>' if flow == 'kept' else '') + '<w:widowControl w:val="0"/>' + border_xml + '<w:spacing w:before="0" w:after="0" w:line="320" w:lineRule="exact"/>'
        note = ''.join(para(props=props, runs=(ash_marker if i == 0 else '') + run(line)) for i, line in enumerate(lines)) if paragraphs else (
            para(props=props, runs=ash_marker + '<w:r><w:br/></w:r>'.join(run(line) for line in lines)))
        if flow == 'heading':
            note = para(props='<w:keepNext/>' + props, runs=ash_marker + run('KeepTitle')) + note.replace(ash_marker, '', 1)
            lines = ['KeepTitle'] + lines
        if flow == 'table':
            lead = 'AshLead Table entries follow.'
            note = para(props=props.replace(border_xml, '') if border_xml else props, runs=ash_marker + run(lead)) + '<w:tbl><w:tblPr><w:tblW w:w="8640" w:type="dxa"/><w:tblLayout w:type="fixed"/></w:tblPr><w:tblGrid><w:gridCol w:w="8640"/></w:tblGrid><w:tr><w:tc><w:tcPr><w:tcW w:w="8640" w:type="dxa"/></w:tcPr>' + note.replace(ash_marker, '', 1) + '</w:tc></w:tr></w:tbl><w:p/>'
            lines = [lead] + lines
        body = para(runs=run(ash_body) + '<w:r><w:rPr><w:vertAlign w:val="superscript"/></w:rPr><w:footnoteReference w:id="1"/></w:r>')
        add('notes-bordered-flow-' + name, 'notes',
            f'{count} original Ash footnote lines with {border or "no"} border and ' + ('separate paragraphs' if paragraphs else 'hard breaks') + (f', {flow} flow' if flow else '') + ' (Docxodus #1491)',
            [ash_body, '1', '1'] + lines, body, styles_xml=ash_styles, footnote_list=[(1, note)])
    # #1492: the box remains partly on paper; only its empty deleted mark is beyond the edge.
    linden_styles = f'<w:styles xmlns:w="{W}"><w:docDefaults><w:rPrDefault><w:rPr><w:rFonts w:ascii="{FONT}" w:hAnsi="{FONT}"/><w:sz w:val="20"/></w:rPr></w:rPrDefault></w:docDefaults></w:styles>'
    drawing_ns = ('xmlns:wps="http://schemas.microsoft.com/office/word/2010/wordprocessingShape" '
                  'xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main" '
                  'xmlns:wp="http://schemas.openxmlformats.org/drawingml/2006/wordprocessingDrawing"')
    def linden_theme(default, fit):
        color = '<a:srgbClr val="304050"/>'
        fill = '<a:solidFill>' + color + '</a:solidFill>'
        font = f'<a:latin typeface="{FONT}"/><a:ea typeface=""/><a:cs typeface=""/>'
        return ('<a:theme xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main" name="Linden">'
                '<a:themeElements><a:clrScheme name="Linden">' + ''.join(f'<a:{n}>{color}</a:{n}>' for n in
                ['dk1', 'lt1', 'dk2', 'lt2', 'accent1', 'accent2', 'accent3', 'accent4', 'accent5', 'accent6', 'hlink', 'folHlink']) +
                f'</a:clrScheme><a:fontScheme name="Linden"><a:majorFont>{font}</a:majorFont><a:minorFont>{font}</a:minorFont></a:fontScheme>'
                f'<a:fmtScheme name="Linden"><a:fillStyleLst>{fill * 3}</a:fillStyleLst><a:lnStyleLst>' +
                ('<a:ln>' + fill + '</a:ln>') * 3 + '</a:lnStyleLst><a:effectStyleLst>' +
                '<a:effectStyle><a:effectLst/></a:effectStyle>' * 3 + f'</a:effectStyleLst><a:bgFillStyleLst>{fill * 3}</a:bgFillStyleLst>'
                '</a:fmtScheme></a:themeElements><a:objectDefaults>' +
                (f'<a:{default}><a:spPr/><a:bodyPr>{fit}</a:bodyPr><a:lstStyle/></a:{default}>' if default else '') +
                '</a:objectDefaults></a:theme>')
    for name, local, default, inherited, top, story_kind in [
            ('edge-default', '', None, '', 748, None),
            ('edge-explicit-control', '<a:noAutofit/>', None, '', 748, None),
            ('onpage-default-control', '', None, '', 60, None),
            ('edge-text-default', '', 'txDef', '<a:noAutofit/>', 748, None),
            ('edge-line-default', '', 'lnDef', '<a:noAutofit/>', 748, None),
            ('edge-shape-default', '', 'spDef', '<a:noAutofit/>', 748, None),
            ('edge-empty-theme', '', '', '', 748, None),
            ('edge-local-over-theme-control', '<a:noAutofit/>', 'txDef', '<a:spAutoFit/>', 748, None),
            ('header-edge-default', '', None, '', 748, 'header'),
            ('footer-edge-text-default', '', 'txDef', '<a:noAutofit/>', 748, 'footer'),
            ('onpage-text-auto-control', '', 'txDef', '<a:spAutoFit/>', 60, None),
            ('onpage-text-shrink-control', '', 'txDef', '<a:normAutofit/>', 60, None)]:
        labels = ['LindenA', 'LindenB', 'LindenC']
        content = ''.join(para(t, '<w:spacing w:before="0" w:after="0" w:line="240" w:lineRule="exact"/>') for t in labels)
        deleted_mark = '<w:rPr><w:del w:id="31" w:author="Linden Reviewer" w:date="2026-10-31T12:00:00Z"/></w:rPr>' if top > 700 else ''
        content += f'<w:p><w:pPr><w:spacing w:before="280" w:after="0" w:line="240" w:lineRule="exact"/>{deleted_mark}</w:pPr></w:p>'
        fit_drawing = (f'<w:drawing {drawing_ns}><wp:anchor distT="0" distB="0" distL="0" distR="0" simplePos="0" relativeHeight="2" behindDoc="0" locked="0" layoutInCell="0" allowOverlap="1">'
                   '<wp:simplePos x="0" y="0"/><wp:positionH relativeFrom="page"><wp:posOffset>1066800</wp:posOffset></wp:positionH>'
                   f'<wp:positionV relativeFrom="page"><wp:posOffset>{top * 12700}</wp:posOffset></wp:positionV>'
                   '<wp:extent cx="2286000" cy="1219200"/><wp:wrapNone/><wp:docPr id="17" name="Linden window"/>'
                   '<a:graphic><a:graphicData uri="http://schemas.microsoft.com/office/word/2010/wordprocessingShape"><wps:wsp><wps:cNvSpPr txBox="1"/>'
                   '<wps:spPr><a:prstGeom prst="rect"><a:avLst/></a:prstGeom></wps:spPr>'
                   f'<wps:txbx><w:txbxContent>{content}</w:txbxContent></wps:txbx><wps:bodyPr>{local}</wps:bodyPr>'
                   '</wps:wsp></a:graphicData></a:graphic></wp:anchor></w:drawing>')
        host_text = 'LindenHost The register is complete.'
        host = para(runs=run(host_text) + '<w:r>' + fit_drawing + '</w:r>')
        theme = {} if default is None else {'word/theme.xml': linden_theme(default, inherited)}
        section_xml = section().replace('<w:sectPr>', f'<w:sectPr><w:{story_kind}Reference w:type="default" r:id="rStory"/>') if story_kind else section()
        body_text = 'LindenBody The running record is complete.'
        add('textbox-fit-' + name, 'paragraphs', 'Effective fixed textbox fit with ' + name.replace('-', ' ') + ' (Docxodus #1492)',
            ([body_text] if story_kind else []) + [host_text] + labels, para(body_text) if story_kind else host, section_xml,
            styles_xml=linden_styles, story=(story_kind, host) if story_kind else None, extra_parts=theme,
            relations_extra=[('rTheme', 'theme', 'theme.xml')] if theme else [],
            content_types_extra='<Override PartName="/word/theme.xml" ContentType="application/vnd.openxmlformats-officedocument.theme+xml"/>' if theme else '',
            assertions=[{'type': 'marker-region', 'marker': t, 'occurrence': 1, 'page': 1,
                         'rect': [78, top - 6, 210, min(791.9, top + 65)]} for t in labels])
        cases[-1]['profile'] = {'review': 'markup', 'comments': 'hidden'}
    # #1487: Word wraps beside inline frames where LibreOffice uses ordinary paragraph flow.
    # Both valid layouts must preserve every label without overprinting following text.
    aster_styles = (f'<w:styles xmlns:w="{W}"><w:docDefaults><w:rPrDefault><w:rPr>'
                    f'<w:rFonts w:ascii="{FONT}" w:hAnsi="{FONT}"/><w:sz w:val="22"/>'
                    '</w:rPr></w:rPrDefault><w:pPrDefault><w:pPr><w:spacing w:before="0" '
                    'w:after="0" w:line="240" w:lineRule="exact"/></w:pPr></w:pPrDefault></w:docDefaults></w:styles>')
    def aster_case(name, story_kind='body', mode='notBeside', filler=0, separate=False, overhang=False, body_table=False, edge_distance=False):
        normal, floating = mode == 'normal', mode == 'floating'
        count = 6 if overhang else 2
        labels = [f'AsterFrame{i + 1}' for i in range(count)]
        before = [f'AsterRow{i:03d}' for i in range(filler)] if filler else ['AsterBefore']
        compact = overhang
        width, offset = (1920, 0) if compact else (3600, 0 if edge_distance else 360)
        frame = '' if normal else (f'<w:framePr w:w="{width}" w:x="{offset}" w:hAnchor="text" w:vAnchor="text" '
            + ('w:y="0" w:wrap="none"' if floating else f'w:yAlign="inline" w:wrap="{mode}"')
            + (' w:h="800" w:hRule="exact"' if separate else '')
            + (' w:hSpace="120"' if edge_distance else '') + '/>')
        content = ''.join(para(text) for text in before) + para(labels[0], frame)
        if separate:
            content += para('AsterBetween')
        content += ''.join(para(label, frame) for label in labels[1:]) + para('AsterAfter')
        story_text = before + labels + (['AsterBetween'] if separate else []) + ['AsterAfter']
        running = story_kind in ('header', 'footer')
        body_text = [f'AsterBody{i}' for i in range(3)] if body_table else ['AsterBody']
        section_xml = section()
        if compact:
            section_xml = ('<w:sectPr><w:pgSz w:w="4800" w:h="3600"/><w:pgMar w:top="480" w:right="480" '
                           'w:bottom="480" w:left="480" w:header="100" w:footer="100"/></w:sectPr>')
        if running:
            section_xml = section_xml.replace('<w:sectPr>', f'<w:sectPr><w:{story_kind}Reference w:type="default" r:id="rStory"/>')
            if body_table:
                body = ('<w:tbl><w:tblPr><w:tblW w:w="3840" w:type="dxa"/><w:tblLayout w:type="fixed"/>'
                        '<w:tblCellMar>' + ''.join(f'<w:{side} w:w="0" w:type="dxa"/>' for side in ['top', 'left', 'bottom', 'right'])
                        + '</w:tblCellMar></w:tblPr><w:tblGrid><w:gridCol w:w="3840"/></w:tblGrid>'
                        + ''.join('<w:tr><w:trPr><w:trHeight w:val="480" w:hRule="exact"/></w:trPr><w:tc><w:tcPr>'
                            '<w:tcW w:w="3840" w:type="dxa"/></w:tcPr>' + para(text) + '</w:tc></w:tr>' for text in body_text)
                        + '</w:tbl>')
            else:
                body = para(body_text[0])
        elif story_kind == 'cell':
            body = ('<w:tbl><w:tblPr><w:tblW w:w="9360" w:type="dxa"/><w:tblCellMar>'
                    + ''.join(f'<w:{side} w:w="0" w:type="dxa"/>' for side in ['top', 'left', 'bottom', 'right'])
                    + '</w:tblCellMar></w:tblPr><w:tblGrid><w:gridCol w:w="9360"/></w:tblGrid><w:tr><w:tc>'
                    '<w:tcPr><w:tcW w:w="9360" w:type="dxa"/></w:tcPr>' + content + '</w:tc></w:tr></w:tbl>')
        else:
            body = content
        assertions = []
        # Repeated header labels are covered by the full count inventory; each body row is
        # unique and bounded to paper. The single-page counterpart checks every header label.
        if not body_table:
            targets = labels + ['AsterAfter'] + (['AsterBetween'] if separate else []) + (body_text if running else [])
            for label in targets:
                page = 2 if filler and label == 'AsterAfter' else 1
                low = 35 if story_kind == 'header' else (695 if separate else 707) if story_kind == 'footer' else 695 if filler else 71
                high = 781 if story_kind == 'footer' else 721 if filler else (97 if separate else 85) if story_kind == 'header' else 133 if separate else 121
                region = [23, 4, 217, 116] if compact else [71, low, 541, high]
                if label in body_text:
                    region = [23, 28, 217, 116] if compact else [71, 71, 541, 109 if separate else 97]
                if separate:
                    # The 180pt frame begins at x90; neither frame may pack beside the
                    # other. Following labels may use ordinary flow or start at x270.
                    region[2] = 151 if label in labels else 337
                if label == 'AsterAfter' and not floating and (normal or mode == 'notBeside' or story_kind == 'cell'):
                    y = 88 if compact else 71 if filler or story_kind == 'header' else 743 if story_kind == 'footer' else 107
                    if separate and story_kind != 'footer':
                        y += 12
                    region = [23 if compact else 71, y, 150 if compact else 180, y + 14]
                assertions.append({'type': 'marker-region', 'marker': label, 'occurrence': 1, 'page': page, 'rect': region})
            if not floating:
                pairs = [(label, 'AsterAfter') for label in labels]
                if separate:
                    pairs.extend((label, 'AsterBetween') for label in labels)
                if overhang:
                    pairs.extend((label, body_text[0]) for label in labels)
                assertions.extend({'type': 'non-overlapping-markers', 'version': 1, 'markers': list(pair), 'tolerancePt': 0.5} for pair in pairs)
        else:
            assertions = [{'type': 'marker-region', 'marker': label, 'occurrence': 1, 'page': 'reference',
                           # Six 12pt header lines require clearance before the table;
                           # ordinary-flow After adds one more line in LibreOffice.
                           'rect': [23, 112 if i == 1 else 88, 82, 138 if i == 1 else 114]}
                          for i, label in enumerate(body_text)]
        add('frames-inline-' + name, 'paragraphs', 'Inline paragraph frame ' + name.replace('-', ' ') + ' (Docxodus #1487)',
            (story_text * (2 if body_table else 1) + body_text) if running else story_text, body, section_xml,
            styles_xml=aster_styles, story=(story_kind, content) if running else None, assertions=assertions)
    for story_kind in ('body', 'header', 'footer', 'cell'):
        for mode in ('notBeside', 'around', 'normal', 'floating'):
            aster_case(story_kind + '-' + ('below' if mode == 'notBeside' else mode)
                       + ('-control' if mode in ('normal', 'floating') else ''), story_kind, mode)
    for normal in (False, True):
        aster_case('body-edge-distance' + ('-normal-control' if normal else ''), mode='normal' if normal else 'around', edge_distance=True)
        aster_case('page-end' + ('-normal-control' if normal else ''), mode='normal' if normal else 'notBeside', filler=52)
        for story_kind in ('body', 'header', 'footer'):
            aster_case(story_kind + '-separated' + ('-normal-control' if normal else ''), story_kind,
                       'normal' if normal else 'around', separate=True)
        aster_case('header-overhang' + ('-normal-control' if normal else ''), 'header', 'normal' if normal else 'around', overhang=True)
        aster_case('header-table-clearance' + ('-normal-control' if normal else ''), 'header', 'normal' if normal else 'around', overhang=True, body_table=True)
    # #1509: native Word uses both free intervals beside an interior inline frame.
    # These absolute regions bind candidates; LibreOffice's ordinary flow is not an oracle.
    for name, placement, mode in [
        ('center', 'w:hAnchor="text" w:xAlign="center"', 'around'),
        ('interior', 'w:hAnchor="text" w:x="2880"', 'around'),
        ('right', 'w:hAnchor="text" w:xAlign="right"', 'around'),
        ('page', 'w:hAnchor="page" w:x="240"', 'around'),
        ('below-control', 'w:hAnchor="text" w:xAlign="center"', 'notBeside'),
        ('none-control', 'w:hAnchor="text" w:xAlign="center"', 'none'),
        ('normal-control', '', 'normal'),
    ]:
        words = [f'SorrelTail{i:03d}' for i in range(16)]
        labels = ['SorrelBefore', 'SorrelFrameOne', 'SorrelFrameTwo']
        frame = '' if mode == 'normal' else (f'<w:framePr w:w="3600" {placement} '
            f'w:vAnchor="text" w:yAlign="inline" w:wrap="{mode}"/>')
        body = para(labels[0]) + ''.join(para(label, frame) for label in labels[1:]) + para(' '.join(words))
        left = 12 if name == 'page' else 360 if name == 'right' else 72 if mode == 'normal' else 216
        tail_left = 192 if name == 'page' else 72
        tail_top = 107 if mode in ('normal', 'notBeside') else 83
        regions = [(labels[0], 72, 71), (labels[1], left, 83), (labels[2], left, 95),
                   (words[0], tail_left, tail_top)]
        if name in ('center', 'interior'):
            regions.append((words[2], 396, 83))
        assertions = [{'type': 'marker-region', 'marker': label, 'occurrence': 1, 'page': 1,
                       'rect': [x - 1, y - 1, x + 90, y + 14], 'adjudicated': 'word'} for label, x, y in regions]
        add('frames-intervals-' + name, 'paragraphs', 'Inline frame line intervals: ' + name + ' (Docxodus #1509)',
            labels + words, body, styles_xml=aster_styles, assertions=assertions)
    # #1510: vSpace can reflow already placed text while the frame keeps its source paint.
    for mode in ('around', 'below', 'long', 'page-end'):
        for clearance in (4, 0):
            name = mode + ('' if clearance else '-zero-control')
            before = [f'SageBefore{i:02d}' for i in range(60)] if mode == 'long' else ['SageBefore']
            fillers = [f'SageFiller{i:03d}' for i in range(50)] if mode == 'page-end' else []
            labels = ['SageFrameFirst', 'SageFrameLast', 'SageAfter']
            frame = (f'<w:framePr w:w="3600" w:x="240" w:hAnchor="text" w:vAnchor="text" '
                     f'w:yAlign="inline" w:wrap="{"around" if mode == "around" else "notBeside"}" w:vSpace="{clearance * 20}"/>')
            body = ''.join(para(label) for label in fillers) + para(' '.join(before))
            body += ''.join(para(label, frame) for label in labels[:2]) + para(labels[2])
            frame_page = 2 if mode == 'page-end' and clearance else 1
            frame_y = 71 if frame_page == 2 else 683 if mode == 'page-end' else 179 if mode == 'long' else 83
            before_y = 671 if mode == 'page-end' else frame_y + 28 if clearance and mode != 'around' else frame_y - 12
            before_x = 264 if clearance and mode == 'around' else 267 if mode == 'long' else 72
            after_y = frame_y + (0 if mode == 'around' else 28 if frame_page == 2 else 40 if clearance else 24)
            regions = [(before[-1], 1, before_x, before_y), (labels[0], frame_page, 84, frame_y),
                       (labels[1], frame_page, 84, frame_y + 12), (labels[2], frame_page, 264 if mode == 'around' else 72, after_y)]
            assertions = [{'type': 'marker-region', 'marker': label, 'occurrence': 1, 'page': page,
                           'rect': [x - 1, y - 1, x + 90, y + 14], 'adjudicated': 'word'} for label, page, x, y in regions]
            add('frames-clearance-' + name, 'paragraphs', 'Inline frame vertical clearance: ' + name + ' (Docxodus #1510)',
                fillers + before + labels, body, styles_xml=aster_styles, assertions=assertions)
    # #1519: the same signed leading offsets in ordinary, bordered and cell paragraphs.
    for direction in ('ltr', 'rtl'):
        for name, indent in [('negative', -540), ('zero-control', 0), ('positive-control', 540)]:
            texts = ['LaurelPlain', 'LaurelLogical', 'LaurelFirst', 'LaurelHanging', 'LaurelBorder', 'LaurelCell']
            bidi = '<w:bidi/>' if direction == 'rtl' else ''
            base = bidi + f'<w:ind w:left="{indent}"/>'
            props = [base, bidi + f'<w:ind w:start="{indent}"/>',
                     bidi + f'<w:ind w:left="{indent}" w:firstLine="180"/>',
                     bidi + f'<w:ind w:left="{indent}" w:hanging="180"/>',
                     '<w:pBdr><w:top w:val="single" w:sz="8"/></w:pBdr>' + base]
            body = ''.join(para(text, prop) for text, prop in zip(texts, props))
            body += ('<w:tbl><w:tblPr><w:tblW w:w="9360" w:type="dxa"/>'
                     '<w:tblLayout w:type="fixed"/><w:tblCellMar><w:left w:w="0" w:type="dxa"/>'
                     '<w:right w:w="0" w:type="dxa"/></w:tblCellMar></w:tblPr>'
                     '<w:tblGrid><w:gridCol w:w="9360"/></w:tblGrid><w:tr><w:tc>'
                     '<w:tcPr><w:tcW w:w="9360" w:type="dxa"/></w:tcPr>'
                     + para(texts[-1], base) + '</w:tc></w:tr></w:tbl>')
            texts.append('LaurelImplicit')
            texts.append('LaurelContinuation')
            body += para(props='<w:pBdr><w:top w:val="single" w:sz="8"/></w:pBdr>'
                         + bidi + '<w:ind w:hanging="180"/>',
                         runs=run(texts[-2]) + '<w:r><w:br/></w:r>' + run(texts[-1]))
            add('paragraphs-signed-leading-' + direction + '-' + name, 'paragraphs',
                'Signed leading indent: ' + direction + ' ' + name + ' (Docxodus #1519)',
                texts, body, styles_xml=aster_styles,
                assertions=[{'type': 'marker-reference-position', 'version': 1,
                             'marker': text, 'tolerancePt': 0.5} for text in texts])
    # #1520: widow/orphan minima are independent of an entire-paragraph keep.
    widow_styles = (f'<w:styles xmlns:w="{W}"><w:docDefaults><w:rPrDefault><w:rPr>'
        f'<w:rFonts w:ascii="{FONT}" w:hAnsi="{FONT}"/><w:sz w:val="24"/></w:rPr></w:rPrDefault>'
        '<w:pPrDefault><w:pPr><w:widowControl w:val="0"/><w:spacing w:before="0" w:after="0" '
        'w:line="320" w:lineRule="exact"/></w:pPr></w:pPrDefault></w:docDefaults>'
        '<w:style w:type="paragraph" w:styleId="Stock"><w:name w:val="Stock"/>'
        '<w:pPr><w:widowControl/></w:pPr></w:style></w:styles>')
    widow_paper = ('<w:sectPr><w:pgSz w:w="6120" w:h="8000"/><w:pgMar w:top="1440" '
                   'w:right="720" w:bottom="1440" w:left="720" w:header="360" w:footer="360"/></w:sectPr>')
    for name, lead_count, first_count in [('direct', 10, 6), ('inherited', 10, 6),
            ('avoid-widow', 8, 7), ('off-control', 8, 8), ('keep-control', 10, 0), ('orphan-control', 15, 0)]:
        lead = [f'RosemaryLead{i:02d}' for i in range(1, lead_count + 1)]
        labels = [f'RosemaryStock{i:02d}' for i in range(1, 10)]
        props = '<w:pStyle w:val="Stock"/>' if name == 'inherited' else (
            ('<w:keepLines/>' if name == 'keep-control' else '')
            + f'<w:widowControl w:val="{0 if name == "off-control" else 1}"/>')
        body = para(runs='<w:r><w:br/></w:r>'.join(run(label) for label in lead))
        body += para(props=props, runs='<w:r><w:br/></w:r>'.join(run(label) for label in labels))
        pages = [1] * len(lead) + [1] * first_count + [2] * (9 - first_count)
        add('paragraphs-widow-minimum-' + name, 'paragraphs',
            'Widow line minimum: ' + name + ' (Docxodus #1520)', lead + labels, body,
            sect=widow_paper, styles_xml=widow_styles,
            assertions=[{'type': 'marker-region', 'marker': label, 'occurrence': 1,
                         'page': page, 'rect': [36, 60, 270, 336]}
                        for label, page in zip(lead + labels, pages)])
    # #1527: independent Willow sign panels exercise every member of a DrawingML group.
    willow_ns = (' xmlns:wps="http://schemas.microsoft.com/office/word/2010/wordprocessingShape"'
                 ' xmlns:wpg="http://schemas.microsoft.com/office/word/2010/wordprocessingGroup"')
    def willow_transform(x, y, width, height, children=''):
        return (f'<a:xfrm rot="0"><a:off x="{x * 12700}" y="{y * 12700}"/>'
                f'<a:ext cx="{width * 12700}" cy="{height * 12700}"/>{children}</a:xfrm>')
    def willow_box(text, x=0, y=0, width=100, height=30, inset=0):
        return ('<wps:wsp><wps:cNvSpPr txBox="1"/><wps:spPr>' + willow_transform(x, y, width, height)
                + '<a:prstGeom prst="rect"><a:avLst/></a:prstGeom><a:noFill/><a:ln><a:noFill/></a:ln>'
                '</wps:spPr><wps:txbx><w:txbxContent>' + para(text) + '</w:txbxContent></wps:txbx>'
                f'<wps:bodyPr lIns="{inset * 12700}" tIns="0" rIns="0" bIns="0"><a:noAutofit/></wps:bodyPr></wps:wsp>')
    def willow_group(members, nested=False, x=0, y=0, width=340, height=30,
                     child_x=0, child_y=0, child_width=340, child_height=30):
        tag = 'grpSp' if nested else 'wgp'
        coordinates = (f'<a:chOff x="{child_x * 12700}" y="{child_y * 12700}"/>'
                       f'<a:chExt cx="{child_width * 12700}" cy="{child_height * 12700}"/>')
        return (f'<wpg:{tag}><wpg:cNvGrpSpPr/><wpg:grpSpPr>'
                + willow_transform(x, y, width, height, coordinates)
                + f'</wpg:grpSpPr>{members}</wpg:{tag}>')
    def willow_drawing(payload, grouped=True, x=0, page=False, number=1):
        base = 'page' if page else 'column'
        vertical = 'page' if page else 'paragraph'
        uri = 'wordprocessingCanvas' if payload.startswith('<wpc:') else 'wordprocessingGroup' if grouped else 'wordprocessingShape'
        return ('<w:r><w:drawing xmlns:wp="http://schemas.openxmlformats.org/drawingml/2006/wordprocessingDrawing"'
                ' xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main"'
                ' xmlns:pic="http://schemas.openxmlformats.org/drawingml/2006/picture"'
                f' xmlns:r="{R}"{willow_ns}><wp:anchor distT="0" distB="0" distL="0" distR="0"'
                ' simplePos="0" relativeHeight="0" behindDoc="0" locked="0" layoutInCell="1" allowOverlap="1">'
                f'<wp:simplePos x="0" y="0"/><wp:positionH relativeFrom="{base}"><wp:posOffset>{x * 12700}</wp:posOffset></wp:positionH>'
                f'<wp:positionV relativeFrom="{vertical}"><wp:posOffset>{200 * 12700 if page else 0}</wp:posOffset></wp:positionV>'
                f'<wp:extent cx="{(340 if grouped else 100) * 12700}" cy="{30 * 12700}"/>'
                f'<wp:wrapNone/><wp:docPr id="{number}" name="Willow sign panel"/>'
                f'<a:graphic><a:graphicData uri="http://schemas.microsoft.com/office/word/2010/{uri}">{payload}'
                '</a:graphicData></a:graphic></wp:anchor></w:drawing></w:r>')
    willow_styles = (f'<w:styles xmlns:w="{W}"><w:docDefaults><w:rPrDefault><w:rPr>'
        f'<w:rFonts w:ascii="{FONT}" w:hAnsi="{FONT}"/><w:sz w:val="22"/></w:rPr></w:rPrDefault>'
        '<w:pPrDefault><w:pPr><w:widowControl w:val="0"/><w:spacing w:before="0" w:after="0" w:line="300" w:lineRule="exact"/>'
        '</w:pPr></w:pPrDefault></w:docDefaults></w:styles>')
    for kind in ('header', 'nested', 'scaled-inset', 'mixed-picture', 'mixed-shape', 'body',
                 'single-control', 'separate-control'):
        labels = ['WillowNorthPanel', 'WillowMiddlePanel', 'WillowEastPanel']
        if kind == 'single-control': labels = labels[:1]
        members = [willow_box(label, i * 120) for i, label in enumerate(labels)]
        if kind == 'nested':
            members[1] = willow_group(willow_box(labels[1], 10, 20, 200, 60), True,
                120, 0, 100, 30, 10, 20, 200, 60)
        if kind == 'scaled-inset':
            members = [willow_box(label, 20 + i * 240, 30, 200, 90, inset=2) for i, label in enumerate(labels)]
        extra = None
        if kind == 'mixed-picture':
            members.insert(1, '<pic:pic><pic:nvPicPr><pic:cNvPr id="9" name="Willow signal"/><pic:cNvPicPr/></pic:nvPicPr>'
                '<pic:blipFill><a:blip r:embed="rSignal"/><a:stretch><a:fillRect/></a:stretch></pic:blipFill><pic:spPr>'
                + willow_transform(105, 16, 10, 10) + '<a:prstGeom prst="rect"><a:avLst/></a:prstGeom></pic:spPr></pic:pic>')
            extra = {'word/_rels/header1.xml.rels': '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
                f'<Relationship Id="rSignal" Type="{R}/image" Target="media/willow.png"/></Relationships>',
                'word/media/willow.png': png(12, 12, lambda x, y: (20, 90, 150))}
        if kind == 'mixed-shape':
            members.insert(1, '<wps:wsp><wps:cNvSpPr/><wps:spPr>' + willow_transform(105, 16, 10, 10)
                + '<a:prstGeom prst="ellipse"><a:avLst/></a:prstGeom><a:solidFill><a:srgbClr val="145A96"/></a:solidFill>'
                '</wps:spPr><wps:bodyPr/></wps:wsp>')
        if kind.endswith('control'):
            willow_markup = ''.join(willow_drawing(willow_box(label), False, i * 120, number=i + 1) for i, label in enumerate(labels))
        else:
            group = willow_group(''.join(members), child_x=20, child_y=30, child_width=680, child_height=90) if kind == 'scaled-inset' else willow_group(''.join(members))
            willow_markup = willow_drawing(group, x=120 if kind == 'body' else 0, page=kind == 'body')
        header = kind != 'body'
        carrier = para(runs=willow_markup)
        paper = section().replace('<w:sectPr>', '<w:sectPr><w:headerReference w:type="default" r:id="rStory"/>') if header else section()
        add('textboxes-drawingml-group-' + kind, 'images', 'Independent DrawingML textbox stories: ' + kind + ' (Docxodus #1527)',
            ['WillowReceipt'] + labels, para('WillowReceipt') + ('' if header else carrier), paper,
            story=('header', carrier) if header else None, styles_xml=willow_styles, extra_parts=extra,
            assertions=[{'type': 'marker-reference-position', 'version': 1, 'marker': label, 'tolerancePt': 0.75} for label in labels]
                + ([{'type': 'color-reference-geometry', 'version': 1, 'page': 1, 'rgb': [20, 90, 150],
                     'tolerancePt': 1, 'coverageTolerance': 0.08}] if kind in ('mixed-picture', 'mixed-shape') else []))
    # #1561: a canvas owns every textbox, including groups in its coordinate space.
    for kind in ('siblings', 'nested', 'single-control'):
        labels = ['WillowNorthPanel', 'WillowMiddlePanel', 'WillowEastPanel']
        if kind == 'single-control':
            labels = labels[:1]
        members = [willow_box(label, i * 120) for i, label in enumerate(labels)]
        if kind == 'nested':
            members[1] = willow_group(willow_box(labels[1], 10, 20, 200, 60),
                x=120, width=100, height=30, child_x=10, child_y=20, child_width=200, child_height=60)
        canvas = ('<wpc:wpc xmlns:wpc="http://schemas.microsoft.com/office/word/2010/wordprocessingCanvas">'
                  + ''.join(members) + '</wpc:wpc>')
        add('textboxes-drawingml-canvas-' + kind, 'images',
            'Drawing canvas textbox ownership: ' + kind + ' (Docxodus #1561)',
            ['WillowReceipt'] + labels, para('WillowReceipt') + para(runs=willow_drawing(canvas, x=72, page=True)),
            section(), styles_xml=willow_styles,
            assertions=[{'type': 'marker-region', 'version': 2, 'marker': label, 'occurrence': 1,
                         'page': 1, 'rect': [72 + i * 120, 200, 172 + i * 120, 230]}
                        for i, label in enumerate(labels)])
    # #1045: native revision wrappers trigger LibreOffice's header-group import failure.
    for kind in ('inserted', 'deleted', 'plain-control', 'single-control'):
        labels = ['JuniperWest', 'JuniperCenter', 'JuniperEast']
        grouped = kind != 'single-control'
        if not grouped:
            labels = labels[:1]
        members = ''.join(willow_box(label, i * 120) for i, label in enumerate(labels))
        juniper_markup = willow_drawing(willow_group(members) if grouped else members, grouped=grouped)
        revision = 'del' if kind == 'deleted' else 'ins'
        if kind != 'plain-control':
            juniper_markup = (f'<w:{revision} w:id="7" w:author="Juniper Reviewer" w:date="2026-02-03T10:00:00Z">'
                       + juniper_markup + f'</w:{revision}>')
        paper = section().replace('<w:sectPr>', '<w:sectPr><w:headerReference w:type="default" r:id="rStory"/>')
        add('tracked-header-group-' + kind, 'images',
            'Native tracked header DrawingML import: ' + kind + ' (Docxodus #1045)',
            ['JuniperReceipt'] + labels, para('JuniperReceipt'), paper,
            story=('header', para(runs=juniper_markup)), styles_xml=willow_styles,
            assertions=[{'type': 'marker-reference-position', 'version': 1, 'marker': label, 'tolerancePt': 0.75}
                        for label in labels])
        cases[-1]['profile'].update(review='markup', markupPresentation='word')
    # #1522: original Alder cards distinguish declared subpixel rules and content widths.
    alder_font = 'Liberation Sans'
    alder_styles = (f'<w:styles xmlns:w="{W}"><w:docDefaults><w:rPrDefault><w:rPr>'
        f'<w:rFonts w:ascii="{alder_font}" w:hAnsi="{alder_font}"/><w:sz w:val="24"/></w:rPr></w:rPrDefault>'
        '<w:pPrDefault><w:pPr><w:widowControl w:val="0"/><w:spacing w:before="0" w:after="0" w:line="300" w:lineRule="exact"/>'
        '</w:pPr></w:pPrDefault></w:docDefaults>{}</w:styles>')
    def alder_edges(size, tag='tcBorders'):
        sides = ['top', 'left', 'bottom', 'right'] + (['insideH', 'insideV'] if tag == 'tblBorders' else [])
        return f'<w:{tag}>' + ''.join(f'<w:{side} w:val="single" w:sz="{size}" w:color="205080"/>'
                                     for side in sides) + f'</w:{tag}>'
    for kind, size in [('quarter', 2), ('half', 4), ('one', 8), ('style-quarter', 2),
                       ('merged-segments', 2), ('wrap-quarter', 2), ('wrap-one', 8),
                       ('no-border-control', 0), ('three-point-control', 24)]:
        style_border = kind == 'style-quarter'
        wrapping = kind.startswith('wrap-')
        labels = ['MMMMMMMMMM iii' if wrapping else 'AlderNorth', 'AlderSouth']
        def alder_cell(label, border_size=size, span=1):
            return ('<w:tc><w:tcPr>' + f'<w:tcW w:w="{2400 * span}" w:type="dxa"/>'
                + ('<w:gridSpan w:val="2"/>' if span == 2 else '')
                + (alder_edges(border_size) if border_size and not style_border else '')
                + '<w:tcMar>' + ''.join(f'<w:{side} w:w="90" w:type="dxa"/>' for side in ('top', 'left', 'bottom', 'right'))
                + '</w:tcMar></w:tcPr>' + para(runs=run(label, '<w:spacing w:val="-1"/>' if wrapping else '')) + '</w:tc>')
        rows = '<w:tr>' + alder_cell(labels[0]) + alder_cell(labels[1], 8 if kind == 'merged-segments' else size) + '</w:tr>'
        if kind == 'merged-segments':
            rows = '<w:tr>' + alder_cell('AlderMerged', span=2) + '</w:tr>' + rows
            labels.insert(0, 'AlderMerged')
        body = ('<w:tbl><w:tblPr>' + ('<w:tblStyle w:val="AlderGrid"/>' if style_border else '')
            + '<w:tblW w:w="4800" w:type="dxa"/><w:tblLayout w:type="fixed"/></w:tblPr>'
            '<w:tblGrid><w:gridCol w:w="2400"/><w:gridCol w:w="2400"/></w:tblGrid>' + rows + '</w:tbl>' + para('AlderReceipt'))
        extra_style = ('<w:style w:type="table" w:styleId="AlderGrid"><w:name w:val="Alder grid"/><w:tblPr>'
                       + alder_edges(size, 'tblBorders') + '</w:tblPr></w:style>') if style_border else ''
        assertions = ([{'type': 'color-reference-geometry', 'version': 1, 'page': 1, 'rgb': [32, 80, 128],
                        'tolerancePt': 1.5, 'coverageTolerance': .08}] if size else [])
        if size:
            assertions.append({'type': 'colored-rule-widths', 'version': 1, 'page': 1, 'rgb': [32, 80, 128],
                               'widthsPt': [.25, 1] if kind == 'merged-segments' else [size/8], 'tolerancePt': .01})
        if wrapping:
            # The final short word belongs on the first line, paired with the other cell's marker.
            assertions.append({'type': 'marker-region', 'marker': 'iii', 'occurrence': 1,
                               'page': 1, 'rect': [72, 72, 192, 72 + 4.5 + size/8 + 15]})
        add('tables-fractional-border-' + kind, 'tables', 'Declared table border widths and content bounds: ' + kind + ' (Docxodus #1522)',
            labels + ['AlderReceipt'], body, styles_xml=alder_styles.format(extra_style), font=alder_font, assertions=assertions)
    # #1523: original literal OOXML isolates the three requested display families. The
    # primary hidden-comment PDF retains a native layout control; independently inspected
    # HTML and PDF companions exercise the selected review policy without a Word claim.
    hazel_revision = 'w:author="Hazel Reviewer" w:date="2026-01-02T09:00:00Z"'
    hazel_styles = (f'<w:styles xmlns:w="{W}"><w:docDefaults><w:rPrDefault><w:rPr>'
        '<w:rFonts w:ascii="Liberation Sans" w:hAnsi="Liberation Sans"/><w:sz w:val="24"/>'
        '</w:rPr></w:rPrDefault><w:pPrDefault><w:pPr><w:spacing w:before="0" w:after="0" w:line="300" w:lineRule="exact"/>'
        '</w:pPr></w:pPrDefault></w:docDefaults></w:styles>')
    def hazel_case(kind, formatting=True, text=True, comments=True, default=False):
        has_format, has_comment, has_text = kind != 'comment-only', kind != 'format-only', kind == 'mixed'
        bold = run('HazelBold ', '<w:b/><w:color w:val="000000"/>'
            f'<w:rPrChange w:id="1" {hazel_revision}><w:rPr><w:color w:val="000000"/></w:rPr></w:rPrChange>')
        anchor = '<w:commentRangeStart w:id="0"/>' + run('HazelAnchor', '<w:color w:val="000000"/>')
        anchor += '<w:commentRangeEnd w:id="0"/><w:r><w:commentReference w:id="0"/></w:r>'
        note = f'<w:comment w:id="0" {hazel_revision} w:initials="HR">' + para('HazelNote') + '</w:comment>'
        old = f'<w:del w:id="2" {hazel_revision}><w:r><w:rPr><w:color w:val="000000"/></w:rPr><w:delText xml:space="preserve">HazelOld </w:delText></w:r></w:del>'
        new = f'<w:ins w:id="3" {hazel_revision}>' + run('HazelNew ', '<w:color w:val="000000"/>') + '</w:ins>'
        body = para(runs=(bold if has_format else '') + (old + new if has_text else '') + (anchor if has_comment else ''))
        primary_words = (['HazelBold'] if has_format else []) + (['HazelOld', 'HazelNew'] if has_text else []) + (['HazelAnchor'] if has_comment else [])
        suffix = 'default-control' if default else ('hide-formatting' if kind != 'mixed' else f'{int(formatting)}{int(text)}{int(comments)}')
        add('review-visibility-' + kind + '-' + suffix, 'paragraphs',
            f'Independent review display: {kind}, {suffix} (Docxodus #1523)', primary_words, body,
            styles_xml=hazel_styles, comments_xml=note if has_comment else None, font='Liberation Sans')
        profile = dict(review='markup', comments='margin', markupPresentation='word', commentColumnPlacement='balloons')
        if not default:
            profile['markupVisibility'] = dict(formatting=formatting, insertionsAndDeletions=text, comments=comments)
        shown = (['HazelBold'] if has_format else []) + (['HazelOld'] if has_text and text else [])
        shown += (['HazelNew'] if has_text else []) + (['HazelAnchor'] if has_comment else [])
        printed = shown + (['HazelNote'] if has_comment and comments else [])
        if has_format and formatting: printed += ['Formatted:']
        forbidden = (['HazelOld'] if has_text and not text else []) + (['HazelNote'] if has_comment and not comments else [])
        if has_format and not formatting: forbidden += ['Formatted:']
        case = cases[-1]
        if has_text: case['profile']['review'] = 'markup'
        case['pdfCompanion'] = dict(profile=profile, pageSizePt=[612, 792], requiredTokens=dict(Counter(printed)))
        if forbidden: case['pdfCompanion']['forbiddenTokens'] = forbidden
        case['htmlProfile'] = profile
        area = int(has_format and formatting or has_comment and comments)
        case['htmlAssertions'] = [dict(type='review-display', version=1, marker=shown[-1],
            requiredTokens=dict(Counter(printed)), forbiddenTokens=forbidden, expected=dict(
            formatBalloons=int(has_format and formatting), commentBalloons=int(has_comment and comments),
            insertions=int(has_text and text), deletions=int(has_text and text), areas=area, layers=area)),
            dict(type='marker-readable', version=1, marker=shown[-1], tokens=shown)]
    for kind in ('format-only', 'comment-format', 'comment-only'):
        hazel_case(kind, default=True)
        hazel_case(kind, formatting=False)
    for formatting in (False, True):
        for text in (False, True):
            for comments in (False, True):
                hazel_case('mixed', formatting, text, comments, default=formatting and text and comments)
    # #1521: complete hard-break inventories distinguish paragraph fragmentation from clipping.
    copper_styles = (f'<w:styles xmlns:w="{W}"><w:docDefaults><w:rPrDefault><w:rPr>'
        '<w:rFonts w:ascii="Liberation Sans" w:hAnsi="Liberation Sans"/><w:sz w:val="24"/>'
        '</w:rPr></w:rPrDefault><w:pPrDefault><w:pPr><w:widowControl w:val="0"/>'
        '<w:spacing w:before="0" w:after="0" w:line="300" w:lineRule="exact"/>'
        '</w:pPr></w:pPrDefault></w:docDefaults></w:styles>')
    copper_section = ('<w:sectPr><w:pgSz w:w="12240" w:h="9000"/>'
        '<w:pgMar w:top="1080" w:right="1080" w:bottom="1080" w:left="1080" w:header="480" w:footer="480"/></w:sectPr>')
    for tracked, anchored, count in [(False, False, 42), (False, True, 42), (True, False, 42),
                                     (True, True, 42), (False, False, 84), (True, True, 84)]:
        lines = [f'CopperRow{i:02d} carries a workshop token.' for i in range(1, count + 1)]
        content = willow_drawing(willow_box('CopperNote'), False, 378) if anchored else ''
        content += '<w:r><w:br/></w:r>'.join(run(line) for line in lines)
        if tracked:
            content = '<w:ins w:id="7" w:author="Copper Reviewer" w:date="2026-02-03T10:00:00Z">' + content + '</w:ins>'
        assertions = [dict(type='marker-region', marker=f'CopperRow{i + 1:02d}', occurrence=1,
                           page=i // 22 + 1, rect=[54, 54 + i % 22 * 15, 558, 69 + i % 22 * 15])
                      for i in range(count)]
        if anchored:
            assertions.append(dict(type='marker-region', marker='CopperNote', occurrence=1, page=1, rect=[432, 54, 532, 84]))
        add(f'paragraph-fragmentation-{count}-tracked-{int(tracked)}-anchor-{int(anchored)}', 'paragraphs',
            f'Complete {count}-line paragraph with tracked={tracked}, leading non-wrapping textbox={anchored} (Docxodus #1521)',
            lines + (['CopperNote'] if anchored else []), para(runs=content), copper_section,
            styles_xml=copper_styles, font='Liberation Sans', assertions=assertions,
            namespaces_extra=' xmlns:wps="http://schemas.microsoft.com/office/word/2010/wordprocessingShape"')
        cases[-1]['profile'].update(review='markup', markupPresentation='word')
    # #1524: exact spacing shares the modern bounded-space policy; legacy/left controls do not.
    text = 'Soft amber lamps guide seven quiet boats toward shore. The dock stays open until dawn.'
    exact_styles = (f'<w:styles xmlns:w="{W}"><w:docDefaults><w:rPrDefault><w:rPr>'
        '<w:rFonts w:ascii="Arial" w:hAnsi="Arial"/><w:sz w:val="24"/>'
        '</w:rPr></w:rPrDefault><w:pPrDefault><w:pPr><w:widowControl w:val="0"/>'
        '<w:spacing w:before="0" w:after="0" w:line="300" w:lineRule="exact"/>'
        '</w:pPr></w:pPrDefault></w:docDefaults></w:styles>')
    exact_section = ('<w:sectPr><w:pgSz w:w="7760" w:h="15840"/>'
        '<w:pgMar w:top="900" w:right="900" w:bottom="900" w:left="900" w:header="480" w:footer="480"/></w:sectPr>')
    for mode in (14, 15):
        for align in ('both', 'left'):
            add(f'exact-justification-mode-{mode}-{align}', 'paragraphs',
                f'298pt exact-spaced paragraph with compatibility mode {mode} and {align} alignment (Docxodus #1524)',
                [text], para(text, props=f'<w:jc w:val="{align}"/>'), exact_section,
                font='Arial', styles_xml=exact_styles,
                assertions=[dict(type='marker-region', version=2, marker='shore.', occurrence=1,
                    page=1, rect=[0, 45 if mode == 15 and align == 'both' else 60, 388,
                                 60 if mode == 15 and align == 'both' else 75], adjudicated='word')],
                extra_parts={'word/settings.xml': f'<w:settings xmlns:w="{W}"><w:compat><w:compatSetting '
                    f'w:name="compatibilityMode" w:uri="http://schemas.microsoft.com/office/word" w:val="{mode}"/></w:compat></w:settings>'})
    # Original Aspen inputs isolate literal text line endings from explicit break elements.
    for kind, ending in [('body-lf', '\n'), ('header-cr', '\r'), ('footer-crlf', '\r\n'),
                         ('deleted-lf', '&#10;'), ('spaces-control', ' '), ('break-control', '<w:br/>'),
                         ('encoded-cr-control', '&#13;'), ('encoded-crlf-control', '&#13;&#10;')]:
        tag = 'delText' if kind == 'deleted-lf' else 't'
        def aspen_text(value):
            return f'<w:{tag} xml:space="preserve">{value}</w:{tag}>'
        explicit = kind == 'break-control'
        has_break = explicit or kind.startswith('encoded-cr')
        content = ('<w:r>' + aspen_text('AspenLeading') + (ending if explicit else '')
                   + aspen_text(('' if explicit else ending) + ' AspenFollowing')
                   + (aspen_text(' AspenTail') if has_break else '<w:tab/>' + aspen_text('AspenTail')) + '</w:r>')
        if kind == 'deleted-lf':
            content = '<w:del w:id="11" w:author="Aspen reader" w:date="2026-01-01T00:00:00Z">' + content + '</w:del>'
        paragraph = para(props='<w:tabs><w:tab w:val="right" w:pos="9360"/></w:tabs>', runs=content)
        story = 'header' if kind.startswith('header') else 'footer' if kind.startswith('footer') else None
        sect = section()
        if story:
            sect = sect.replace('<w:sectPr>', f'<w:sectPr><w:{story}Reference w:type="default" r:id="rStory"/>')
        # A line is 16pt high. Encoded CRLF retains two leading 2.75pt spaces after the break.
        top = 88 if has_break else 36 if story == 'header' else 740 if story == 'footer' else 72
        left = 77 if kind == 'encoded-crlf-control' else 72 if has_break else 120
        add('text-line-endings-' + kind, 'paragraphs',
            'Literal line-ending normalization in ' + kind + ' (part of Docxodus #1564)',
            ['AspenLeading AspenFollowing AspenTail', 'AspenBody' if story else 'AspenEnd'],
            para('AspenBody') if story else paragraph + para('AspenEnd'), sect=sect,
            story=(story, paragraph) if story else None, styles_xml=estuary_styles,
            assertions=[{'type': 'marker-region', 'version': 2, 'marker': 'AspenFollowing', 'occurrence': 1,
                         'page': 1, 'rect': [left, top, 160 if has_break else 540, top + 16]},
                        {'type': 'same-page', 'version': 1, 'markers': ['AspenLeading', 'AspenFollowing', 'AspenTail']}])
        if not has_break:
            cases[-1]['assertions'].append({'type': 'marker-region', 'version': 2, 'marker': 'AspenTail',
                'occurrence': 1, 'page': 1, 'rect': [492, top, 541, top + 16], 'tolerancePt': 0.0001})
        if kind == 'deleted-lf':
            cases[-1]['profile']['review'] = 'markup'
    # Original Spruce ledgers cross the default observation budget after layout succeeds.
    spruce_styles = (f'<w:styles xmlns:w="{W}"><w:docDefaults><w:rPrDefault><w:rPr>'
        '<w:rFonts w:ascii="Liberation Serif" w:hAnsi="Liberation Serif"/><w:sz w:val="22"/>'
        '</w:rPr></w:rPrDefault><w:pPrDefault><w:pPr><w:widowControl w:val="0"/>'
        '<w:spacing w:before="0" w:after="0" w:line="240" w:lineRule="exact"/>'
        '</w:pPr></w:pPrDefault></w:docDefaults></w:styles>')
    for count in (3000, 6000):
        labels = [f'SpruceEntry{i:04d}' for i in range(1, count + 1)]
        add(f'font-observation-ledger-{count}', 'paragraphs',
            f'Complete {count}-paragraph ledger across the font-observation budget (part of Docxodus #1558)',
            labels, ''.join(para(label) for label in labels), styles_xml=spruce_styles,
            assertions=[dict(type='marker-region', version=2, marker=labels[0], occurrence=1,
                             page=1, rect=[0, 0, 612, 792]),
                        dict(type='marker-region', version=2, marker=labels[-1], occurrence=1,
                             page=(count - 1) // 54 + 1, rect=[0, 0, 612, 792])])
    table_remainder_cases(add)
    column_fragmentation_cases(add)
    page_break_paragraph_cases(add)
    authored_table_width_cases(add)
    block_content_height_cases(add)
    preset_polygon_cases(add)
    vml_line_cases(add)
    oversized_keep_next_cases(add)
    markup_paper_clip_cases(add, cases)
    resizing_offpaper_cases(add, cases)
    contextual_own_spacing_cases(add, cases)
    automatic_body_spacing_cases(add, cases)
    single_line_grid_cases(add, cases)
    empty_run_line_cases(add, cases)
    space_run_line_cases(add, cases)
    natural_minimum_line_cases(add, cases)
    minimum_owner_cases(add, cases)
    minimum_story_cases(add, cases)
    character_width_cases(add, cases)
    character_width_cases(add, cases, cell=True)
    running_character_width_cases(add, cases)
    footnote_character_width_cases(add, cases)
    manual_text_width_cases(add, cases)
    wordperfect_justification_cases(add, cases)
    small_minimum_line_cases(add, cases)
    mixed_minimum_line_cases(add, cases)
    line_content_cases(add, cases)
    fixed_pitch_boundary_cases(add, cases)
    paragraph_text_independence_cases(add, cases)
    grouped_paper_placement_cases(add, cases)
    floating_paragraph_cases(add, cases)
    custom_path_cases(add)
    plain_math_cases(add, cases)
    emf_image_cases(add)
    adjacent_text_span_cases(add)
    flow_story_inheritance_cases(add)
    font_table_class_cases(add)
    semantic_bullet_cases(add, cases)
    collection_font_cases(add)
    fractional_measure_cases(add)
    embedded_font_cases(add, cases)
    text_placement_cases(add, cases)
    last_line_leading_cases(add)
    tall_row_cases(add)
    markup_sheet_cases(add, cases)
    automatic_spacing_cases(add)
    compat_and_header_spacing_cases(add)
    section_mark_cases(add)
    at_least_and_tracked_grid_cases(add, cases)
    bordered_spacing_cases(add)
    bordered_box_cases(add)
    bordered_slab_cases(add)
    break_indent_cases(add)
    style_frame_direct_cases(add)
    missing_paragraph_default_cases(add)
    reply_width_cases(add, cases, comment_styles)
    note_page_foot_cases(add)
    unused_grid_column_cases(add)
    universal_measure_page_cases(add)
    strict_chart_part_cases(add)
    on_spelled_hidden_mark_cases(add)
    field_link_cases(add, cases)
    split_direction_mark_cases(add)
    story_field_link_cases(add, cases)
    nested_field_code_cases(add, cases)
    toc_field_page_number_cases(add, cases)
    toc_entry_own_format_cases(add, cases)
    link_note_reference_cases(add, cases)
    simple_field_complex_link_cases(add, cases)
    table_range_boundary_cases(add, cases)
    spaced_math_cases(add, cases)
    offpaper_content_cases(add, cases)
    inline_text_box_paragraph_cases(add, cases)
    registry = {'schema': 1, 'suite': {'id': 'core-v185', 'version': 185, 'cases': [c['id'] for c in cases]}, 'cases': cases}
    (ROOT / 'fixtures' / 'manifest.json').write_text(json.dumps(registry, indent=2) + '\n', newline='\n')
    return registry


if __name__ == '__main__':
    print(f'Authored {len(generate()["cases"])} deterministic fixtures')
