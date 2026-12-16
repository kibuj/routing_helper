from __future__ import annotations

import json
import sys
from pathlib import Path

from docx import Document


def paragraph_info(p, index: int) -> dict:
    pf = p.paragraph_format
    return {
        "index": index,
        "text": p.text,
        "style": p.style.name,
        "alignment": str(p.alignment),
        "left_indent": str(pf.left_indent),
        "right_indent": str(pf.right_indent),
        "first_line_indent": str(pf.first_line_indent),
        "space_before": str(pf.space_before),
        "space_after": str(pf.space_after),
        "line_spacing": str(pf.line_spacing),
        "runs": [
            {
                "text": r.text,
                "font": r.font.name,
                "size_pt": r.font.size.pt if r.font.size else None,
                "bold": r.bold,
                "italic": r.italic,
            }
            for r in p.runs
        ],
    }


def inspect(path: Path, limit: int) -> dict:
    doc = Document(path)
    sec = doc.sections[0]
    return {
        "path": str(path),
        "paragraphs": [paragraph_info(p, i) for i, p in enumerate(doc.paragraphs[:limit])],
        "section": {
            "page_width": str(sec.page_width),
            "page_height": str(sec.page_height),
            "top": str(sec.top_margin),
            "bottom": str(sec.bottom_margin),
            "left": str(sec.left_margin),
            "right": str(sec.right_margin),
            "header_distance": str(sec.header_distance),
            "footer_distance": str(sec.footer_distance),
            "different_first_page_header_footer": sec.different_first_page_header_footer,
        },
        "tables": len(doc.tables),
    }


if __name__ == "__main__":
    ref = Path(sys.argv[1])
    target = Path(sys.argv[2])
    output = Path(sys.argv[3])
    data = {"reference": inspect(ref, 25), "target": inspect(target, 25)}
    output.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
