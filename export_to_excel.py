# export_to_excel.py
# Eksportuje firmy z emailem do pliku Excel

import openpyxl
from openpyxl.styles import Font, PatternFill, Alignment
from database import get_session
from models import Company
from sqlalchemy import select

def export_leads_to_excel(filename: str = "leady_novasol.xlsx"):
    """Eksportuje wszystkie firmy z emailem do Excela."""

    with get_session() as session:
        stmt = (
            select(Company)
            .where(Company.email.isnot(None))
            .order_by(Company.voivodeship, Company.company_name)
        )
        companies = list(session.scalars(stmt).all())

    print(f"Eksportuję {len(companies)} firm...")

    # ── Utwórz workbook ──────────────────────────────────────
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "Leady"

    # ── Nagłówki ─────────────────────────────────────────────
    headers = [
        "Lp.", "Nazwa obiektu", "Województwo", "Miasto",
        "Email", "Strona WWW", "Źródło emaila",
        "Liczba opinii", "PKD", "Data dodania"
    ]

    header_fill = PatternFill(
        start_color="4F46E5",
        end_color="4F46E5",
        fill_type="solid"
    )
    header_font = Font(color="FFFFFF", bold=True, size=11)

    for col, header in enumerate(headers, 1):
        cell = ws.cell(row=1, column=col, value=header)
        cell.fill      = header_fill
        cell.font      = header_font
        cell.alignment = Alignment(horizontal="center", vertical="center")

    ws.row_dimensions[1].height = 22

    # ── Dane ─────────────────────────────────────────────────
    for row_idx, company in enumerate(companies, 2):
        # Naprzemienne kolory wierszy
        if row_idx % 2 == 0:
            row_fill = PatternFill(
                start_color="EEF2FF",
                end_color="EEF2FF",
                fill_type="solid"
            )
        else:
            row_fill = PatternFill(
                start_color="FFFFFF",
                end_color="FFFFFF",
                fill_type="solid"
            )

        data = [
            row_idx - 1,
            company.company_name,
            company.voivodeship or "",
            company.city or "",
            company.email,
            company.website or "",
            company.email_source or "",
            company.review_count or "",
            company.pkd or "",
            company.created_at.strftime("%Y-%m-%d") if company.created_at else "",
        ]

        for col, value in enumerate(data, 1):
            cell = ws.cell(row=row_idx, column=col, value=value)
            cell.fill      = row_fill
            cell.alignment = Alignment(vertical="center")
            if col == 5:  # Email — pogrub
                cell.font = Font(bold=True)

    # ── Szerokości kolumn ────────────────────────────────────
    column_widths = [6, 45, 22, 20, 35, 45, 18, 14, 10, 14]
    for col, width in enumerate(column_widths, 1):
        ws.column_dimensions[
            openpyxl.utils.get_column_letter(col)
        ].width = width

    # ── Zamroź nagłówek ──────────────────────────────────────
    ws.freeze_panes = "A2"

    # ── Auto-filter ──────────────────────────────────────────
    ws.auto_filter.ref = f"A1:J{len(companies) + 1}"

    # ── Zapisz ───────────────────────────────────────────────
    wb.save(filename)
    print(f"Zapisano: {filename}")
    print(f"Gotowe — {len(companies)} leadów")


if __name__ == "__main__":
    export_leads_to_excel()