# export_manager.py
import os
import io
from datetime import datetime
from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill, Alignment, Border, Side


HEADER_FILL = PatternFill(start_color="1a1a2e", end_color="1a1a2e", fill_type="solid")
HEADER_FONT = Font(bold=True, color="FFFFFF", size=12)
CENTER = Alignment(horizontal="center", vertical="center")
BORDER = Border(
    left=Side(style='thin'), right=Side(style='thin'),
    top=Side(style='thin'), bottom=Side(style='thin')
)


def style_header_row(ws, row_num, num_cols):
    for col in range(1, num_cols + 1):
        cell = ws.cell(row=row_num, column=col)
        cell.fill = HEADER_FILL
        cell.font = HEADER_FONT
        cell.alignment = CENTER
        cell.border = BORDER


def auto_size_columns(ws):
    for col in ws.columns:
        max_length = 0
        col_letter = col[0].column_letter
        for cell in col:
            try:
                if cell.value and len(str(cell.value)) > max_length:
                    max_length = len(str(cell.value))
            except:
                pass
        ws.column_dimensions[col_letter].width = min(max_length + 3, 40)


def export_customers(customers, crate_types):
    """Export customers list with what they owe"""
    wb = Workbook()
    ws = wb.active
    ws.title = "Customers"

    # Title
    ws['A1'] = "Drinks Depot - Customer List"
    ws['A1'].font = Font(bold=True, size=16)
    ws.merge_cells('A1:F1')
    ws['A2'] = f"Generated: {datetime.now().strftime('%d %b %Y, %H:%M')}"
    ws['A2'].font = Font(italic=True, color="666666")
    ws.merge_cells('A2:F2')

    # Headers
    headers = ["Name", "Phone", "Address", "Frequent",
               "Total Crates Owed", "Details"]
    for col_num, header in enumerate(headers, 1):
        ws.cell(row=4, column=col_num, value=header)
    style_header_row(ws, 4, len(headers))

    # Data
    for row_num, c in enumerate(customers, 5):
        owed = c.total_crates_owed()
        total_owed = sum(owed.values())
        details = ", ".join(
            f"{qty} × {crate_types[ct]['name']}" for ct, qty in owed.items()
        ) or "None"

        ws.cell(row=row_num, column=1, value=c.name)
        ws.cell(row=row_num, column=2, value=c.phone)
        ws.cell(row=row_num, column=3, value=c.address or '')
        ws.cell(row=row_num, column=4, value="Yes" if c.is_frequent else "No")
        ws.cell(row=row_num, column=5, value=total_owed)
        ws.cell(row=row_num, column=6, value=details)

        for col in range(1, 7):
            ws.cell(row=row_num, column=col).border = BORDER

    auto_size_columns(ws)

    # Save to memory buffer
    buffer = io.BytesIO()
    wb.save(buffer)
    buffer.seek(0)
    return buffer


def export_transactions(transactions, crate_types):
    """Export all transactions"""
    wb = Workbook()
    ws = wb.active
    ws.title = "Transactions"

    ws['A1'] = "Drinks Depot - Transactions Report"
    ws['A1'].font = Font(bold=True, size=16)
    ws.merge_cells('A1:F1')

    headers = ["Date", "Customer", "Type", "Crate", "Quantity", "Notes"]
    for col_num, header in enumerate(headers, 1):
        ws.cell(row=3, column=col_num, value=header)
    style_header_row(ws, 3, len(headers))

    for row_num, t in enumerate(transactions, 4):
        ws.cell(row=row_num, column=1, value=t.created_at.strftime('%d %b %Y %H:%M'))
        ws.cell(row=row_num, column=2, value=t.customer.name)
        ws.cell(row=row_num, column=3, value=t.transaction_type)
        ws.cell(row=row_num, column=4, value=crate_types[t.crate_type]['name'])
        ws.cell(row=row_num, column=5, value=t.crate_quantity)
        ws.cell(row=row_num, column=6, value=t.notes or '')

        for col in range(1, 7):
            ws.cell(row=row_num, column=col).border = BORDER

    auto_size_columns(ws)
    buffer = io.BytesIO()
    wb.save(buffer)
    buffer.seek(0)
    return buffer


def export_supplier_summary(supplier_data, crate_types):
    """Export supplier stock summary"""
    wb = Workbook()
    ws = wb.active
    ws.title = "Supplier Summary"

    ws['A1'] = "Drinks Depot - Supplier & Stock Report"
    ws['A1'].font = Font(bold=True, size=16)
    ws.merge_cells('A1:H1')
    ws['A2'] = f"Generated: {datetime.now().strftime('%d %b %Y, %H:%M')}"
    ws.merge_cells('A2:H2')

    headers = ["Supplier", "Crate Type", "Purchased", "Returned to Supplier",
               "Sold to Customers", "Returned by Customers",
               "Expected Full in Depot", "Owed by Customers"]
    for col_num, header in enumerate(headers, 1):
        ws.cell(row=4, column=col_num, value=header)
    style_header_row(ws, 4, len(headers))

    row_num = 5
    for sup_key, data in supplier_data.items():
        for c in data['crates']:
            ws.cell(row=row_num, column=1, value=data['info']['name'])
            ws.cell(row=row_num, column=2, value=c['crate_name'])
            ws.cell(row=row_num, column=3, value=c['purchased'])
            ws.cell(row=row_num, column=4, value=c['returned_to_supplier'])
            ws.cell(row=row_num, column=5, value=c['sold_to_customers'])
            ws.cell(row=row_num, column=6, value=c['returned_by_customers'])
            ws.cell(row=row_num, column=7, value=c['expected_full'])
            ws.cell(row=row_num, column=8, value=c['owed_by_customers'])

            for col in range(1, 9):
                ws.cell(row=row_num, column=col).border = BORDER
            row_num += 1

    auto_size_columns(ws)
    buffer = io.BytesIO()
    wb.save(buffer)
    buffer.seek(0)
    return buffer