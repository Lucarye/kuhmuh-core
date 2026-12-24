import io
import re
import zipfile
from xml.sax.saxutils import escape


def _excel_col_name(index: int) -> str:
    """Wandelt 1-basierte Spaltennummern in Excel-Spaltennamen um."""
    out = []
    current = int(index)
    while current > 0:
        current, remainder = divmod(current - 1, 26)
        out.append(chr(65 + remainder))
    return "".join(reversed(out))


def _xml_cell(cell_ref: str, value: object, style_id: int | None = None) -> str:
    """Erzeugt eine einzelne XLSX-Zelle mit Inline-String oder Zahl."""
    style_attr = f' s="{style_id}"' if style_id is not None else ""

    if isinstance(value, bool):
        value = "Ja" if value else "Nein"

    if isinstance(value, (int, float)) and not isinstance(value, bool):
        return f'<c r="{cell_ref}"{style_attr}><v>{value}</v></c>'

    # XML 1.0 verbietet Steuerzeichen auch in Discord-Anzeigenamen.
    safe = escape(re.sub(r"[\x00-\x08\x0b\x0c\x0e-\x1f\ud800-\udfff\ufffe\uffff]", "", str(value)))
    return f'<c r="{cell_ref}"{style_attr} t="inlineStr"><is><t xml:space="preserve">{safe}</t></is></c>'


def _xml_sheet(
    rows: list[list[object]],
    vertical_header_cols: set[int] | None = None,
    compact_cols: set[int] | None = None,
) -> str:
    """Erzeugt den XML-Inhalt für ein Worksheet."""
    vertical_header_cols = vertical_header_cols or set()
    compact_cols = compact_cols or set()

    cols_xml = ""
    if rows:
        col_defs = []
        for col_idx in range(1, len(rows[0]) + 1):
            width = 4 if col_idx in compact_cols else 22
            col_defs.append(
                f'<col min="{col_idx}" max="{col_idx}" width="{width}" customWidth="1"/>'
            )
        cols_xml = f"<cols>{''.join(col_defs)}</cols>"

    row_xml: list[str] = []
    for row_idx, row in enumerate(rows, start=1):
        row_attrs = f' r="{row_idx}"'
        if row_idx == 1 and vertical_header_cols:
            row_attrs += ' ht="120" customHeight="1"'

        cells = [
            _xml_cell(
                f"{_excel_col_name(col_idx)}{row_idx}",
                value,
                style_id=1 if row_idx == 1 and col_idx in vertical_header_cols else None,
            )
            for col_idx, value in enumerate(row, start=1)
        ]
        row_xml.append(f"<row{row_attrs}>{''.join(cells)}</row>")

    sheet_data = "".join(row_xml)
    return (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<worksheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main">'
        f"{cols_xml}"
        f"<sheetData>{sheet_data}</sheetData>"
        "</worksheet>"
    )


def build_workbook(sheets: list[tuple[str, list[list[object]], set[int], set[int]]]) -> bytes:
    """Erzeugt eine minimale XLSX-Datei mit mehreren Worksheets."""
    workbook_sheets = []
    workbook_rels = []
    content_types = [
        '<Override PartName="/xl/workbook.xml" '
        'ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet.main+xml"/>'
    ]

    for idx, (name, _rows, _vertical_header_cols, _compact_cols) in enumerate(sheets, start=1):
        safe_name = escape(name)
        workbook_sheets.append(f'<sheet name="{safe_name}" sheetId="{idx}" r:id="rId{idx}"/>')
        workbook_rels.append(
            "<Relationship "
            f'Id="rId{idx}" '
            'Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/worksheet" '
            f'Target="worksheets/sheet{idx}.xml"/>'
        )
        content_types.append(
            "<Override "
            f'PartName="/xl/worksheets/sheet{idx}.xml" '
            'ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.worksheet+xml"/>'
        )
    content_types.append(
        '<Override PartName="/xl/styles.xml" '
        'ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.styles+xml"/>'
    )

    workbook_xml = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        "<workbook "
        'xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main" '
        'xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships">'
        f"<sheets>{''.join(workbook_sheets)}</sheets>"
        "</workbook>"
    )

    workbook_rels_xml = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
        f"{''.join(workbook_rels)}"
        "<Relationship "
        f'Id="rId{len(sheets) + 1}" '
        'Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/styles" '
        'Target="styles.xml"/>'
        "</Relationships>"
    )

    root_rels_xml = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
        "<Relationship "
        'Id="rId1" '
        'Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" '
        'Target="xl/workbook.xml"/>'
        "</Relationships>"
    )

    content_types_xml = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
        '<Default Extension="rels" '
        'ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
        '<Default Extension="xml" ContentType="application/xml"/>'
        f"{''.join(content_types)}"
        "</Types>"
    )

    styles_xml = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<styleSheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main">'
        '<fonts count="1"><font><sz val="11"/><name val="Calibri"/></font></fonts>'
        '<fills count="1"><fill><patternFill patternType="none"/></fill></fills>'
        '<borders count="1"><border><left/><right/><top/><bottom/><diagonal/></border></borders>'
        '<cellStyleXfs count="1"><xf numFmtId="0" fontId="0" fillId="0" borderId="0"/></cellStyleXfs>'
        '<cellXfs count="2">'
        '<xf numFmtId="0" fontId="0" fillId="0" borderId="0" xfId="0"/>'
        '<xf numFmtId="0" fontId="0" fillId="0" borderId="0" xfId="0" applyAlignment="1">'
        '<alignment textRotation="90" horizontal="center" vertical="center" wrapText="1"/>'
        "</xf>"
        "</cellXfs>"
        '<cellStyles count="1"><cellStyle name="Normal" xfId="0" builtinId="0"/></cellStyles>'
        "</styleSheet>"
    )

    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        zf.writestr("[Content_Types].xml", content_types_xml)
        zf.writestr("_rels/.rels", root_rels_xml)
        zf.writestr("xl/workbook.xml", workbook_xml)
        zf.writestr("xl/_rels/workbook.xml.rels", workbook_rels_xml)
        zf.writestr("xl/styles.xml", styles_xml)
        for idx, (_name, rows, vertical_header_cols, compact_cols) in enumerate(sheets, start=1):
            zf.writestr(
                f"xl/worksheets/sheet{idx}.xml",
                _xml_sheet(rows, vertical_header_cols, compact_cols),
            )

    return buffer.getvalue()
