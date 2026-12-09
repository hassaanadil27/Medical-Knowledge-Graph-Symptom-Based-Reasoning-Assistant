"""Create a simple, editable 8-slide PowerPoint for the project presentation."""

from __future__ import annotations

from html import escape
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile


OUT = Path(__file__).resolve().parents[1] / "Medical_KG_Assistant_Presentation.pptx"
W, H = 12_192_000, 6_858_000  # 13.333 x 7.5 inches, widescreen
NAVY = "101B2D"
PANEL = "1A2A42"
PANEL2 = "203550"
WHITE = "F5F7FB"
MUTED = "B7C4D6"
TEAL = "55D6C2"
GOLD = "F5C96A"
CORAL = "FF8F78"
FONT = "Aptos"


def emu(inches: float) -> int:
    return round(inches * 914400)


def esc(value: str) -> str:
    return escape(value, quote=False)


def shape_xml(idx: int, name: str, x: float, y: float, w: float, h: float,
              text: str = "", *, fill: str | None = None, color: str = WHITE,
              size: int = 1800, bold: bool = False, radius: bool = True,
              align: str = "l", valign: str = "ctr", margin: float = 0.16,
              line: str | None = None) -> str:
    geom = "roundRect" if radius else "rect"
    fill_xml = f'<a:solidFill><a:srgbClr val="{fill}"/></a:solidFill>' if fill else "<a:noFill/>"
    line_xml = (f'<a:ln w="12700"><a:solidFill><a:srgbClr val="{line}"/></a:solidFill></a:ln>'
                if line else '<a:ln><a:noFill/></a:ln>')
    paragraphs = []
    for line_text in text.split("\n"):
        paragraphs.append(
            f'<a:p><a:pPr algn="{align}"/><a:r><a:rPr lang="en-US" sz="{size}" '
            f'b="{1 if bold else 0}"><a:solidFill><a:srgbClr val="{color}"/></a:solidFill>'
            f'<a:latin typeface="{FONT}"/></a:rPr><a:t>{esc(line_text)}</a:t></a:r>'
            f'<a:endParaRPr lang="en-US" sz="{size}"/></a:p>'
        )
    return (
        f'<p:sp><p:nvSpPr><p:cNvPr id="{idx}" name="{esc(name)}"/><p:cNvSpPr/><p:nvPr/></p:nvSpPr>'
        f'<p:spPr><a:xfrm><a:off x="{emu(x)}" y="{emu(y)}"/><a:ext cx="{emu(w)}" cy="{emu(h)}"/></a:xfrm>'
        f'<a:prstGeom prst="{geom}"><a:avLst/></a:prstGeom>{fill_xml}{line_xml}</p:spPr>'
        f'<p:txBody><a:bodyPr wrap="square" anchor="{valign}" lIns="{emu(margin)}" rIns="{emu(margin)}" '
        f'tIns="{emu(margin)}" bIns="{emu(margin)}"/><a:lstStyle/>{"".join(paragraphs)}</p:txBody></p:sp>'
    )


def slide_xml(elements: list[str]) -> str:
    return f'''<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<p:sld xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main" xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships" xmlns:p="http://schemas.openxmlformats.org/presentationml/2006/main">
<p:cSld><p:bg><p:bgPr><a:solidFill><a:srgbClr val="{NAVY}"/></a:solidFill><a:effectLst/></p:bgPr></p:bg>
<p:spTree><p:nvGrpSpPr><p:cNvPr id="1" name=""/><p:cNvGrpSpPr/><p:nvPr/></p:nvGrpSpPr><p:grpSpPr><a:xfrm><a:off x="0" y="0"/><a:ext cx="0" cy="0"/><a:chOff x="0" y="0"/><a:chExt cx="0" cy="0"/></a:xfrm></p:grpSpPr>
{"".join(elements)}</p:spTree></p:cSld><p:clrMapOvr><a: masterClrMapping/></p:clrMapOvr></p:sld>'''.replace("<a: masterClrMapping/>", "<a:masterClrMapping/>")


def base_slide(title: str, section: str, number: int) -> list[str]:
    return [
        shape_xml(2, "Section", 0.68, 0.34, 4.0, 0.32, section.upper(), color=TEAL, size=1000, bold=True, margin=0),
        shape_xml(3, "Slide title", 0.68, 0.73, 11.5, 0.62, title, size=2850, bold=True, margin=0),
        shape_xml(4, "Footer", 0.72, 7.12, 11.8, 0.2,
                  f"MEDICAL KNOWLEDGE GRAPH ASSISTANT     •     EDUCATIONAL PROTOTYPE     •     {number:02d} / 08",
                  color="8FA1B7", size=850, margin=0),
    ]


def card(idx: int, x: float, y: float, w: float, h: float, title: str, body: str,
         accent: str = TEAL, body_size: int = 1650) -> list[str]:
    return [
        shape_xml(idx, f"{title} card", x, y, w, h, fill=PANEL, line="2B405C"),
        shape_xml(idx + 1, f"{title} heading", x + 0.22, y + 0.2, w - 0.44, 0.38,
                  title, color=accent, size=1700, bold=True, margin=0),
        shape_xml(idx + 2, f"{title} text", x + 0.22, y + 0.66, w - 0.44, h - 0.83,
                  body, color=WHITE, size=body_size, valign="t", margin=0),
    ]


slides: list[list[str]] = []

# 1 — Title
slides.append([
    shape_xml(2, "Accent", 0.78, 0.78, 0.15, 5.88, fill=TEAL),
    shape_xml(3, "Project type", 1.25, 1.14, 6.0, 0.36, "COURSE PROJECT  •  GROUP 3", color=TEAL, size=1250, bold=True, margin=0),
    shape_xml(4, "Title", 1.22, 1.85, 10.7, 1.9, "Medical Knowledge Graph\n& Symptom Reasoning Assistant", size=3300, bold=True, valign="t", margin=0),
    shape_xml(5, "Subtitle", 1.25, 4.13, 9.4, 0.74, "How we represent medical facts and explain possible matches", color=MUTED, size=1900, valign="t", margin=0),
    shape_xml(6, "Names", 1.25, 5.5, 9.4, 0.4, "Awais Khan  •  M Hassaan Adil", color=WHITE, size=1500, margin=0),
    shape_xml(7, "Disclaimer", 1.25, 6.32, 10.3, 0.45, "EDUCATIONAL PROTOTYPE  |  NOT A DIAGNOSTIC TOOL", fill=PANEL, color=GOLD, size=1200, bold=True, margin=0.12),
    shape_xml(8, "Page", 12.05, 7.12, 0.5, 0.2, "01 / 08", color="8FA1B7", size=850, margin=0),
])

# 2 — Problem
e = base_slide("Why build this?", "The problem", 2)
e += card(10, 0.72, 1.75, 5.78, 3.25, "Medical facts are connected",
          "One condition can have many symptoms.\nOne symptom can relate to many conditions.", TEAL, 1900)
e += card(20, 6.82, 1.75, 5.78, 3.25, "Results need an explanation",
          "A ranked result is hard to trust if we cannot see the facts and rules behind it.", GOLD, 1900)
e.append(shape_xml(30, "Takeaway", 1.25, 5.55, 10.8, 0.8,
                   "Our goal: make the knowledge and reasoning visible.", fill=PANEL2, color=WHITE, size=2100, bold=True, align="ctr"))
slides.append(e)

# 3 — Project overview
e = base_slide("What does the project do?", "The project", 3)
e += card(10, 0.72, 1.72, 3.82, 3.85, "1  Select",
          "A user chooses symptoms in the web app.", TEAL, 1900)
e += card(20, 4.76, 1.72, 3.82, 3.85, "2  Compare",
          "The system checks them against a medical knowledge graph and rules.", GOLD, 1800)
e += card(30, 8.8, 1.72, 3.82, 3.85, "3  Explain",
          "It shows possible matches, supporting facts, rules and sources.", CORAL, 1800)
e.append(shape_xml(40, "Scope", 1.3, 6.0, 10.7, 0.52,
                   "20 conditions  •  66 symptoms  •  1,720 RDF triples", color=MUTED, size=1600, align="ctr", margin=0))
slides.append(e)

# 4 — Knowledge representation
e = base_slide("Knowledge Representation: store facts as a graph", "KRR  •  knowledge representation", 4)
e.append(shape_xml(10, "Triple", 0.82, 1.75, 7.25, 1.0,
                   "Influenza     →     has symptom     →     Fever", fill=PANEL2, color=WHITE, size=2100, bold=True, align="ctr"))
e += card(20, 0.82, 3.08, 3.8, 2.45, "Subject", "Influenza\n(an entity)", TEAL, 1800)
e += card(30, 4.75, 3.08, 3.8, 2.45, "Relationship", "has symptom\n(the link)", GOLD, 1800)
e += card(40, 8.68, 3.08, 3.8, 2.45, "Object", "Fever\n(an entity)", CORAL, 1800)
e.append(shape_xml(50, "Data note", 0.95, 6.05, 11.25, 0.5,
                   "Facts are authored in JSON, then built into RDF / Turtle and loaded with RDFLib.", color=MUTED, size=1450, align="ctr", margin=0))
slides.append(e)

# 5 — Reasoning / KRR
e = base_slide("Reasoning: use rules to compare symptoms", "KRR  •  reasoning", 5)
e.append(shape_xml(10, "Rule", 0.85, 1.72, 11.6, 1.05,
                   "IF fever + cough + body aches are selected\nTHEN show influenza as a possible match", fill=PANEL2, color=WHITE, size=1900, bold=True, align="ctr"))
e += card(20, 0.85, 3.18, 5.55, 2.3, "Rule-based reasoning",
          "The engine checks named IF / THEN rules against selected symptoms.", TEAL, 1650)
e += card(30, 6.75, 3.18, 5.55, 2.3, "Match score",
          "It combines symptom overlap, rule support and a small risk-factor bonus.", GOLD, 1650)
e.append(shape_xml(40, "Score note", 1.1, 6.04, 11.1, 0.55,
                   "The score shows knowledge-base overlap. It is not a disease probability.", color=CORAL, size=1500, bold=True, align="ctr", margin=0))
slides.append(e)

# 6 — Workflow
e = base_slide("How a request moves through the system", "System flow", 6)
steps = [
    ("1  Symptoms", "User selects symptoms", TEAL),
    ("2  API", "FastAPI checks the request", GOLD),
    ("3  Graph + rules", "RDFLib reads facts; rules are evaluated", CORAL),
    ("4  Results", "Web page shows explained matches", TEAL),
]
for i, (head, body, accent) in enumerate(steps):
    x = 0.75 + i * 3.16
    e += card(10 + i * 10, x, 2.0, 2.9, 2.7, head, body, accent, 1600)
    if i < 3:
        e.append(shape_xml(60 + i, "Flow arrow", x + 2.93, 3.0, 0.35, 0.4, "→", color=TEAL, size=2300, bold=True, align="ctr", margin=0))
e.append(shape_xml(70, "Backend", 1.15, 5.42, 11.0, 0.65,
                   "Python  •  FastAPI  •  RDFLib  •  rules  •  JavaScript web interface", fill=PANEL2, color=WHITE, size=1600, align="ctr"))
slides.append(e)

# 7 — Explanations
e = base_slide("What does the user see?", "Explainable results", 7)
e += card(10, 0.78, 1.8, 3.85, 3.3, "Possible matches",
          "Results are ranked and labelled by match level.", TEAL, 1750)
e += card(20, 4.75, 1.8, 3.85, 3.3, "Why they appeared",
          "The app shows matching symptoms, fired rules and score details.", GOLD, 1700)
e += card(30, 8.72, 1.8, 3.85, 3.3, "Where facts came from",
          "Each condition links to public medical sources.", CORAL, 1750)
e.append(shape_xml(40, "Safety", 1.0, 5.6, 11.2, 0.78,
                   "Safety alerts are included. The app does not diagnose or prescribe.", fill=PANEL2, color=WHITE, size=1800, bold=True, align="ctr"))
slides.append(e)

# 8 — Close
e = base_slide("Key points to remember", "Wrap up", 8)
e += card(10, 0.78, 1.75, 5.7, 3.45, "KRR in this project",
          "Representation: medical facts in RDF triples.\n\nReasoning: rules compare selected symptoms with those facts.", TEAL, 1700)
e += card(20, 6.78, 1.75, 5.7, 3.45, "Our approach",
          "Transparent, source-linked and explainable.\n\nEducational only; not clinically validated.", GOLD, 1700)
e.append(shape_xml(30, "Thanks", 1.0, 5.8, 11.2, 0.65,
                   "Thank you  •  Questions?", color=WHITE, size=2400, bold=True, align="ctr", margin=0))
slides.append(e)


CONTENT_TYPES = '''<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">
<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>
<Default Extension="xml" ContentType="application/xml"/>
<Override PartName="/ppt/presentation.xml" ContentType="application/vnd.openxmlformats-officedocument.presentationml.presentation.main+xml"/>
<Override PartName="/ppt/slideMasters/slideMaster1.xml" ContentType="application/vnd.openxmlformats-officedocument.presentationml.slideMaster+xml"/>
<Override PartName="/ppt/slideLayouts/slideLayout1.xml" ContentType="application/vnd.openxmlformats-officedocument.presentationml.slideLayout+xml"/>
<Override PartName="/ppt/theme/theme1.xml" ContentType="application/vnd.openxmlformats-officedocument.theme+xml"/>
''' + "\n".join(f'<Override PartName="/ppt/slides/slide{i}.xml" ContentType="application/vnd.openxmlformats-officedocument.presentationml.slide+xml"/>' for i in range(1, 9)) + '''
</Types>'''

PRESENTATION = '''<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<p:presentation xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main" xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships" xmlns:p="http://schemas.openxmlformats.org/presentationml/2006/main"><p:sldMasterIdLst><p:sldMasterId id="2147483648" r:id="rId1"/></p:sldMasterIdLst><p:sldIdLst>''' + "".join(f'<p:sldId id="{255+i}" r:id="rId{i+1}"/>' for i in range(8)) + '''</p:sldIdLst><p:sldSz cx="12192000" cy="6858000" type="wide"/><p:notesSz cx="6858000" cy="9144000"/></p:presentation>'''

PRESENTATION_RELS = '''<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships"><Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/slideMaster" Target="slideMasters/slideMaster1.xml"/>''' + "".join(f'<Relationship Id="rId{i+1}" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/slide" Target="slides/slide{i+1}.xml"/>' for i in range(8)) + '''</Relationships>'''

MASTER = '''<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<p:sldMaster xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main" xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships" xmlns:p="http://schemas.openxmlformats.org/presentationml/2006/main"><p:cSld><p:spTree><p:nvGrpSpPr><p:cNvPr id="1" name=""/><p:cNvGrpSpPr/><p:nvPr/></p:nvGrpSpPr><p:grpSpPr><a:xfrm><a:off x="0" y="0"/><a:ext cx="0" cy="0"/><a:chOff x="0" y="0"/><a:chExt cx="0" cy="0"/></a:xfrm></p:grpSpPr></p:spTree></p:cSld><p:clrMap accent1="55D6C2" accent2="F5C96A" accent3="FF8F78" accent4="4472C4" accent5="70AD47" accent6="5B9BD5" bg1="FFFFFF" bg2="101B2D" tx1="000000" tx2="FFFFFF" hlink="0563C1" folHlink="954F72"/><p:sldLayoutIdLst><p:sldLayoutId id="1" r:id="rId1"/></p:sldLayoutIdLst><p:txStyles><p:titleStyle/><p:bodyStyle/><p:otherStyle/></p:txStyles></p:sldMaster>'''

LAYOUT = '''<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<p:sldLayout xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main" xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships" xmlns:p="http://schemas.openxmlformats.org/presentationml/2006/main" type="blank" preserve="1"><p:cSld name="Blank"><p:spTree><p:nvGrpSpPr><p:cNvPr id="1" name=""/><p:cNvGrpSpPr/><p:nvPr/></p:nvGrpSpPr><p:grpSpPr><a:xfrm><a:off x="0" y="0"/><a:ext cx="0" cy="0"/><a:chOff x="0" y="0"/><a:chExt cx="0" cy="0"/></a:xfrm></p:grpSpPr></p:spTree></p:cSld><p:clrMapOvr><a:masterClrMapping/></p:clrMapOvr></p:sldLayout>'''

THEME = '''<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<a:theme xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main" name="Medical Knowledge"><a:themeElements><a:clrScheme name="Medical"><a:dk1><a:srgbClr val="101B2D"/></a:dk1><a:lt1><a:srgbClr val="FFFFFF"/></a:lt1><a:dk2><a:srgbClr val="1A2A42"/></a:dk2><a:lt2><a:srgbClr val="F5F7FB"/></a:lt2><a:accent1><a:srgbClr val="55D6C2"/></a:accent1><a:accent2><a:srgbClr val="F5C96A"/></a:accent2><a:accent3><a:srgbClr val="FF8F78"/></a:accent3><a:accent4><a:srgbClr val="4472C4"/></a:accent4><a:accent5><a:srgbClr val="70AD47"/></a:accent5><a:accent6><a:srgbClr val="5B9BD5"/></a:accent6><a:hlink><a:srgbClr val="0563C1"/></a:hlink><a:folHlink><a:srgbClr val="954F72"/></a:folHlink></a:clrScheme><a:fontScheme name="Aptos"><a:majorFont><a:latin typeface="Aptos Display"/></a:majorFont><a:minorFont><a:latin typeface="Aptos"/></a:minorFont></a:fontScheme><a:fmtScheme name="Medical"><a:fillStyleLst><a:solidFill><a:schemeClr val="phClr"/></a:solidFill></a:fillStyleLst><a:lnStyleLst><a:ln w="6350"><a:solidFill><a:schemeClr val="phClr"/></a:solidFill></a:ln></a:lnStyleLst><a:effectStyleLst><a:effectStyle><a:effectLst/></a:effectStyle></a:effectStyleLst><a:bgFillStyleLst><a:solidFill><a:schemeClr val="phClr"/></a:solidFill></a:bgFillStyleLst></a:fmtScheme></a:themeElements></a:theme>'''

ROOT_RELS = '''<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships"><Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="ppt/presentation.xml"/><Relationship Id="rId2" Type="http://schemas.openxmlformats.org/package/2006/relationships/metadata/core-properties" Target="docProps/core.xml"/><Relationship Id="rId3" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/extended-properties" Target="docProps/app.xml"/></Relationships>'''


def main() -> None:
    with ZipFile(OUT, "w", ZIP_DEFLATED) as z:
        z.writestr("[Content_Types].xml", CONTENT_TYPES)
        z.writestr("_rels/.rels", ROOT_RELS)
        z.writestr("ppt/presentation.xml", PRESENTATION)
        z.writestr("ppt/_rels/presentation.xml.rels", PRESENTATION_RELS)
        z.writestr("ppt/slideMasters/slideMaster1.xml", MASTER)
        z.writestr("ppt/slideMasters/_rels/slideMaster1.xml.rels", '''<?xml version="1.0" encoding="UTF-8" standalone="yes"?><Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships"><Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/slideLayout" Target="../slideLayouts/slideLayout1.xml"/><Relationship Id="rId2" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/theme" Target="../theme/theme1.xml"/></Relationships>''')
        z.writestr("ppt/slideLayouts/slideLayout1.xml", LAYOUT)
        z.writestr("ppt/slideLayouts/_rels/slideLayout1.xml.rels", '''<?xml version="1.0" encoding="UTF-8" standalone="yes"?><Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships"><Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/slideMaster" Target="../slideMasters/slideMaster1.xml"/></Relationships>''')
        z.writestr("ppt/theme/theme1.xml", THEME)
        z.writestr("docProps/core.xml", '''<?xml version="1.0" encoding="UTF-8" standalone="yes"?><cp:coreProperties xmlns:cp="http://schemas.openxmlformats.org/package/2006/metadata/core-properties" xmlns:dc="http://purl.org/dc/elements/1.1/" xmlns:dcterms="http://purl.org/dc/terms/" xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"><dc:title>Medical Knowledge Graph and Symptom Reasoning Assistant</dc:title><dc:subject>Eight-slide course project presentation</dc:subject><dc:creator>Group 3</dc:creator></cp:coreProperties>''')
        z.writestr("docProps/app.xml", '''<?xml version="1.0" encoding="UTF-8" standalone="yes"?><Properties xmlns="http://schemas.openxmlformats.org/officeDocument/2006/extended-properties" xmlns:vt="http://schemas.openxmlformats.org/officeDocument/2006/docPropsVTypes"><Application>Microsoft PowerPoint</Application><PresentationFormat>On-screen Show (16:9)</PresentationFormat><Slides>8</Slides></Properties>''')
        for i, content in enumerate(slides, 1):
            z.writestr(f"ppt/slides/slide{i}.xml", slide_xml(content))
            z.writestr(f"ppt/slides/_rels/slide{i}.xml.rels", '''<?xml version="1.0" encoding="UTF-8" standalone="yes"?><Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships"><Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/slideLayout" Target="../slideLayouts/slideLayout1.xml"/></Relationships>''')
    print(f"Created {OUT}")


if __name__ == "__main__":
    main()
