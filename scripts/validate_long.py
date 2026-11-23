"""Fresh synthetic long-document and rendering acceptance, never real research.

Requires requirements.txt and requirements-render.txt. Optional --package-path
uses an already installed local candidate instead of the development wrapper.
Only build/long-validation is generated; no original references are accessed.
"""
from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
from pathlib import Path

import pymupdf as fitz
from pypdf import PdfReader

import validate as v

ROOT = Path(__file__).resolve().parents[1]
TOKENS = ['LONG_AUTHOR_72BC', 'long72bc@example.invalid', 'LONG_INSTITUTE_72BC',
          'LONG_PROGRAMME_72BC', 'LONG_SUPERVISOR_72BC', 'LONG_KEYWORD_72BC',
          'LONG_ACK_72BC', 'LONG_DECLARATION_72BC']


def source(import_line):
    return import_line + r'''
#let paragraph = [This invented workshop arranges colored tokens into imaginary
  storage trays. Every tray label is generated solely for this typesetting test.
  No measurements describe people, institutions, or a real experiment. A caretaker
  moves one token at a time and records a fictional count. The exercise checks
  paragraph flow, pagination, references, and the behavior of long document sections.
  These sentences were written for this fixture rather than adapted from a paper.]
#let anonymous = sys.inputs.at("anonymous", default: "false") == "true"
#show: dissertation.with(
  config: (
    title: "A Fully Invented Workshop Manual for Arranging Colored Tokens Across Several Imaginary Storage Trays and Checking the Flow of a Long Academic Document",
    author: "LONG_AUTHOR_72BC", email: "long72bc@example.invalid",
    institution: "LONG_INSTITUTE_72BC", programme: "LONG_PROGRAMME_72BC",
    supervisor: "LONG_SUPERVISOR_72BC", keywords: ("LONG_KEYWORD_72BC",),
    submission-date: "24 November 2026", anonymous: anonymous,
    contents-depth: 4,
    frontmatter-order: ("abstract", "declaration", "acknowledgements"),
    bibliography-file: path("references.bib"),
  ),
  abstract: [#for i in range(14) { paragraph; parbreak() }],
  declaration: [LONG_DECLARATION_72BC. This is a fictional test marker, not a submission declaration.],
  acknowledgements: [LONG_ACK_72BC. Imaginary assistance only.
    #for i in range(8) { paragraph; parbreak() }],
  abbreviations: [
    / TQ: Token queue.
    / BT: Blue tray.
    / QC: Queue counter.
  ],
  symbols: [#table(columns: 2, table.header([Symbol], [Meaning]),
    [$n$], [Invented token count], [$q$], [Invented queue size], [$s$], [Illustrative score])],
  glossary: [
    / Tray: A fictional container used only in this test.
    / Token: An imaginary object with no research interpretation.
  ],
  appendices: [
    = Extra Token Schedule <appendix-a>
    #paragraph
    == Local Schedule
    #paragraph
    = Additional Tray Notes <appendix-b>
    #paragraph
    == Secondary Notes
    See @appendix-a, @eq-three and @long-table.
  ],
)

= Workshop Overview <overview>
#paragraph
Background citations demonstrate grouped references: @manning2008 @robertson1995.
#figure(rect(width: 75%, height: 32mm, fill: luma(93%)), kind: image,
  alt: "An original plain rectangle representing a fictional tray.",
  caption: [A deliberately long caption for an original native rectangle.
    It describes only an imaginary tray and tests wrapping in the figure list
    as well as under the figure. No source image or research result is reproduced.
    The rectangle has no meaning beyond demonstrating a stable caption layout.]) <long-figure>
$ s = n / (q + 1) $ <eq-one>
$ n = sum_(i=1)^5 i $ <eq-two>
$ q = sqrt(n^2 + 1) $ <eq-three>
See @long-figure, @eq-one, @eq-two and @eq-three.

= Detailed Token Index <token-index>
#for i in range(1, 73) {
  heading(level: 2)[Synthetic Item #i]
  [Each item is an invented layout checkpoint.]; parbreak()
  if i == 1 {
    heading(level: 3)[Nested Token Group]
    [A third-level checkpoint.]; parbreak()
    heading(level: 4)[Deep Token Detail]
    [A fourth-level checkpoint.]; parbreak()
  }
}

= Continuous Table Test <table-chapter>
#figure(
  table(columns: (1fr, 1fr, 2fr),
    table.header([Token row], [Tray], [Fictional annotation]),
    ..range(1, 131).map(i => ([Row #i], [Tray #i], [Invented layout-only record.])).flatten(),
  ),
  caption: [A long synthetic table with repeated semantic headers and 130 invented
    rows. The caption belongs above the table, and the table must continue without
    missing or duplicated records across page boundaries.],
) <long-table>

= Closing Workshop Notes <closing>
#paragraph
#figure(circle(radius: 14mm, fill: luma(90%)), kind: image,
  alt: "An original plain circle representing a fictional token.",
  caption: [An independently drawn synthetic token.]) <second-figure>
Additional citations are @manning2008 and @robertson1995.
See @overview, @token-index, @table-chapter, @long-table,
@second-figure and @appendix-b.
'''


def render(pdf, out):
    """Render every page and create numbered contact sheets for visual review."""
    doc = fitz.open(pdf)
    out.mkdir(exist_ok=True)
    outside = []
    for i, page in enumerate(doc):
        page.get_pixmap(matrix=fitz.Matrix(1.5, 1.5), alpha=False).save(out / f'page-{i+1:03}.png')
        for block in page.get_text('dict')['blocks']:
            for line in block.get('lines', []):
                for span in line['spans']:
                    r = fitz.Rect(span['bbox'])
                    if r.x0 < -1 or r.y0 < -1 or r.x1 > page.rect.width+1 or r.y1 > page.rect.height+1:
                        outside.append(i+1)
    v.check(not outside, f'Text outside page boxes: {outside}')
    sheets = []
    for start in range(0, len(doc), 12):
        canvas = fitz.open()
        sheet = canvas.new_page(width=630, height=1240)
        for j, i in enumerate(range(start, min(start+12, len(doc)))):
            x, y = (j % 3)*210, (j//3)*310
            sheet.insert_text((x+5,y+12), f'Physical {i+1} / label {doc[i].get_label() or "cover"}', fontsize=8)
            image_rect = fitz.Rect(x+4,y+18,x+206,y+305)
            sheet.insert_image(image_rect, filename=str(out/f'page-{i+1:03}.png'))
        name = out/f'contact-{start+1:03}.png'
        sheet.get_pixmap().save(name)
        sheets.append(str(name.relative_to(ROOT)))
    return {'pages_rendered':len(doc), 'off_page_text_spans':0, 'contact_sheets':sheets}


def run():
    parser = argparse.ArgumentParser()
    parser.add_argument('--package-path', type=Path)
    args = parser.parse_args()
    scope = 'package' if args.package_path else 'core'
    out = ROOT/'build/long-validation'/scope
    out.mkdir(parents=True, exist_ok=True)
    # This directory is a self-contained caller project, with its own bibliography.
    (out/'references.bib').write_bytes((ROOT/'references.bib').read_bytes())
    import_line = ('#import "@preview/quiet-quill:0.2.0": dissertation\n' if args.package_path
                   else '#import "../../../template.typ": dissertation\n')
    main = out/'main.typ'
    main.write_text(source(import_line), encoding='utf-8')

    def compile_(src, pdf, mode=False, failure=None):
        command = ['typst','compile','--root',str(out if args.package_path else ROOT),'--ignore-system-fonts',
                   '--creation-timestamp','0','--diagnostic-format','short']
        if args.package_path:
            command += ['--package-path',str(args.package_path)]
        if mode:
            command += ['--input','anonymous=true']
        p = subprocess.run(command+[str(src),str(pdf)],capture_output=True,text=True,encoding='utf-8')
        if failure:
            v.check(p.returncode != 0 and failure in p.stderr,p.stderr)
        else:
            v.check(p.returncode == 0 and not p.stderr.strip(),p.stderr)

    results = {'scope':scope,'typst':subprocess.check_output(['typst','--version'],text=True).strip(),
               'pymupdf':fitz.VersionBind,'python':sys.version.split()[0],'timestamp':'0','modes':{}}
    for mode in ('normal','anonymous'):
        pdf = out/(mode+'.pdf')
        repeat = out/(mode+'-repeat.pdf')
        compile_(main,pdf,mode=='anonymous');compile_(main,repeat,mode=='anonymous')
        v.check(v.digest(pdf)==v.digest(repeat),'Long repeat differs')
        reader = PdfReader(pdf)
        text = v.all_text(reader)
        texts = [p.extract_text().replace('\u00a0',' ') for p in reader.pages]
        start = next(i for i,t in enumerate(texts) if t.startswith('1 Workshop Overview'))
        toc = next(i for i,t in enumerate(texts) if t.startswith('Contents'))
        lof = next(i for i,t in enumerate(texts) if t.startswith('List of Figures'))
        v.check(lof-toc>=2,'Contents is shorter than two pages')
        v.check(sum('This invented workshop' in t for t in texts[1:toc])>=2,'Long front matter missing')
        for i in range(1,start):
            v.check(re.fullmatch('[ivxlcdm]+',reader.page_labels[i]) is not None,'Roman label missing')
            v.check(texts[i].rstrip().endswith('\n'+reader.page_labels[i]),'Roman footer differs')
        for i in range(start,len(texts)):
            v.check(reader.page_labels[i]==str(i-start+1),'Arabic label discontinuity')
            v.check(texts[i].rstrip().endswith('\n'+reader.page_labels[i]),'Arabic footer differs')
        for t in texts:
            v.check(len(t.strip())>10,'Unexpected blank page')
        for phrase in ('List of Abbreviations','List of Symbols','Glossary','2.1.1.1 Deep Token Detail',
                       'A Extra Token Schedule','B Additional Tray Notes','Manning','Robertson','Equation 3'):
            v.check(phrase in text,'Missing long feature '+phrase)
        rows = [int(n) for n in re.findall(r'\bRow\s+(\d+)\b',text)]
        v.check(rows==list(range(1,131)),'Long rows lost, repeated or reordered')
        table_pages = sum('Token row' in t for t in texts)
        v.check(table_pages>=3,'Table did not span enough pages')
        blob = text+'\n'.join(v.decoded_objects(reader))
        if mode=='anonymous':
            v.check(all(token not in blob for token in TOKENS),'Identity marker remains')
            v.check(not reader.metadata.get('/Author') and not reader.metadata.get('/Keywords'),'Anonymous metadata remains')
        else:
            v.check(all(token in blob for token in TOKENS),'Normal identity marker missing')
            v.check(text.index('Declaration\n')<text.index('Acknowledgements\n'),'Front order ignored')
        results['modes'][mode] = {'pages':len(texts),'contents_pages':lof-toc,
            'table_pages':table_pages,'rows':len(rows),'sha256':v.digest(pdf),'repeat_identical':True,
            'pdf_links':v.linked_pages(reader),'embedded_fonts':v.embedded_fonts(reader),
            'rendering':render(pdf,out/mode)}

    for index,bad in enumerate(('("abstract", "abstract", "declaration")','("abstract",)','"abstract"')):
        invalid=out/f'invalid-{index}.typ'
        invalid.write_text(import_line+'#show: dissertation.with(config: (title: "Test", author: "Test", frontmatter-order: '+bad+'))\n= Body\nTest.',encoding='utf-8')
        compile_(invalid,out/'invalid.pdf',failure='frontmatter-order must contain')
    empty=out/'empty.typ'
    empty.write_text(import_line+'#show: dissertation.with(config: (title: "Test", author: "Test", contents: false), abstract: none, abbreviations: [], symbols: none, glossary: [])\n= Body\nTest.',encoding='utf-8')
    compile_(empty,out/'empty.pdf')
    v.check(len(PdfReader(out/'empty.pdf').pages)==2,'Empty optional lists add pages')
    results.update(status='PASS',invalid_orders_rejected=3,empty_optionals_pages=2)
    (out/'results.json').write_text(json.dumps(results,indent=2),encoding='utf-8')
    print(json.dumps(results,indent=2))


if __name__=='__main__':
    run()
