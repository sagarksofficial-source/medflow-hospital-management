"""Small dependency-free PDF and Excel exports for the demo."""
import io
import textwrap
import unicodedata
import zipfile
from xml.sax.saxutils import escape


def invoice(bill, paid):
    lines = [
        'MEDFLOW | INVOICE #' + str(bill['id']),
        'Patient: ' + bill['patient_name'],
        'Description: ' + bill['description'],
        f"Total: USD {bill['amount']:.2f}",
        f"Paid: USD {paid:.2f}",
        f"Balance: USD {max(0, bill['amount'] - paid):.2f}",
        'Status: ' + bill['status'],
        'Student demonstration',
    ]
    wrapped = [part for line in lines for part in textwrap.wrap(line, 76) or ['']]
    commands = ['BT /F1 12 Tf 50 780 Td 20 TL']
    for line in wrapped:
        plain = unicodedata.normalize('NFKD', line).encode('ascii', 'replace').decode('ascii')
        plain = plain.replace('\\','\\\\').replace('(','\\(').replace(')','\\)')
        commands.append('(' + plain + ') Tj T*')
    commands.append('ET')
    stream = '\n'.join(commands).encode('ascii')
    objects = [
        b'<< /Type /Catalog /Pages 2 0 R >>',
        b'<< /Type /Pages /Kids [3 0 R] /Count 1 >>',
        b'<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 842] /Resources << /Font << /F1 4 0 R >> >> /Contents 5 0 R >>',
        b'<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>',
        b'<< /Length ' + str(len(stream)).encode() + b' >>\nstream\n' + stream + b'\nendstream',
    ]
    out = bytearray(b'%PDF-1.4\n')
    offsets = [0]
    for index, obj in enumerate(objects, 1):
        offsets.append(len(out))
        out.extend(f'{index} 0 obj\n'.encode() + obj + b'\nendobj\n')
    start = len(out)
    out.extend(f'xref\n0 {len(offsets)}\n0000000000 65535 f \n'.encode())
    for offset in offsets[1:]:
        out.extend(f'{offset:010d} 00000 n \n'.encode())
    out.extend(f'trailer\n<< /Size {len(offsets)} /Root 1 0 R >>\nstartxref\n{start}\n%%EOF\n'.encode())
    return bytes(out)


def workbook(analytics, insights):
    rows = [['MedFlow report'], ['Monthly revenue', 'USD']]
    rows += [[r['month'], r['amount']] for r in analytics['revenue']]
    rows += [[], ['Department', 'Appointments']]
    rows += [[r['name'], r['count']] for r in analytics['departments']]
    rows += [[], ['Demand estimate date', 'Appointments']]
    rows += [[r['date'], r['estimate'] if r['estimate'] is not None else 'Insufficient history'] for r in insights['demand']]
    rows += [[], ['Inventory', 'Estimated days left']]
    rows += [[r['name'], r['days_left'] if r['days_left'] is not None else 'Insufficient history'] for r in insights['inventory']]
    xml_rows = []
    for row_number, row in enumerate(rows, 1):
        cells = []
        for column, value in enumerate(row):
            ref = chr(65 + column) + str(row_number)
            if isinstance(value, (int, float)):
                cells.append(f'<c r="{ref}"><v>{value}</v></c>')
            else:
                cells.append(f'<c r="{ref}" t="inlineStr"><is><t>{escape(str(value))}</t></is></c>')
        xml_rows.append(f'<row r="{row_number}">' + ''.join(cells) + '</row>')
    sheet = '<?xml version="1.0" encoding="UTF-8"?><worksheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main"><sheetData>' + ''.join(xml_rows) + '</sheetData></worksheet>'
    files = {
        '[Content_Types].xml': '<?xml version="1.0"?><Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types"><Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/><Default Extension="xml" ContentType="application/xml"/><Override PartName="/xl/workbook.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet.main+xml"/><Override PartName="/xl/worksheets/sheet1.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.worksheet+xml"/></Types>',
        '_rels/.rels': '<?xml version="1.0"?><Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships"><Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="xl/workbook.xml"/></Relationships>',
        'xl/workbook.xml': '<?xml version="1.0"?><workbook xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main" xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships"><sheets><sheet name="MedFlow" sheetId="1" r:id="rId1"/></sheets></workbook>',
        'xl/_rels/workbook.xml.rels': '<?xml version="1.0"?><Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships"><Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/worksheet" Target="worksheets/sheet1.xml"/></Relationships>',
        'xl/worksheets/sheet1.xml': sheet,
    }
    output = io.BytesIO()
    with zipfile.ZipFile(output, 'w', zipfile.ZIP_DEFLATED) as archive:
        for name, content in files.items():
            archive.writestr(name, content.encode('utf-8'))
    return output.getvalue()
