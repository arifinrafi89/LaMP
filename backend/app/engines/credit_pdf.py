"""The credit record's PDF (build plan 3.7; task I3.2), drawn with fpdf2.

The PDF is in English, for a lender. It holds the shop's payments to its suppliers and
nothing about its customers. The core fonts cover Latin-1 only, so a name written in Bangla
is shown as "(name in Bangla)"; the lender's web page shows it as typed. A Bangla font with
text shaping comes in Phase 2.
"""
from datetime import date, datetime

from fpdf import FPDF

INK = (23, 32, 42)
MUTED = (92, 102, 112)
RULE = (214, 219, 224)


def latin(text: str, fallback: str) -> str:
    """`text` if the PDF's core font can write it, else `fallback`."""
    try:
        text.encode("latin-1")
        return text
    except UnicodeEncodeError:
        return fallback


def _day(d: date | str) -> str:
    d = date.fromisoformat(d) if isinstance(d, str) else d
    return f"{d.day} {d:%b %Y}"


def build(figures: dict, record_id: str) -> bytes:
    """The PDF for `figures` (credit_record.figures_for)."""
    pdf = FPDF(format="A4")
    pdf.set_title("LaMP credit record")
    pdf.set_author("LaMP")
    pdf.set_creation_date(datetime.fromisoformat(figures["made_at"]))
    pdf.set_auto_page_break(auto=True, margin=18)
    pdf.add_page()
    w = pdf.epw

    pdf.set_text_color(*INK)
    pdf.set_font("helvetica", "B", 20)
    pdf.cell(w, 10, "Credit record", new_x="LMARGIN", new_y="NEXT")
    pdf.set_font("helvetica", "", 12)
    shop = latin(figures["shop_name"], "(name in Bangla)")
    city = latin(figures.get("city") or "", "")
    pdf.cell(w, 7, f"{shop}, {city}" if city else shop, new_x="LMARGIN", new_y="NEXT")
    pdf.set_text_color(*MUTED)
    pdf.set_font("helvetica", "", 9)
    pdf.cell(w, 5, f"Made by LaMP on {_day(figures['as_of'])} - record {record_id}", new_x="LMARGIN", new_y="NEXT")
    pdf.ln(6)

    pdf.set_text_color(*INK)
    pdf.set_font("helvetica", "B", 13)
    total, on_time, months = figures["bills_total"], figures["paid_on_time"], figures["months"]
    if total:
        pdf.multi_cell(w, 7, f"{on_time} of {total} supplier bills paid on time, over the last "
                             f"{months} month{'s' if months != 1 else ''}.", new_x="LMARGIN", new_y="NEXT")
        pdf.set_font("helvetica", "", 10)
        pdf.multi_cell(w, 6, f"{figures['confirmed']} of these bills were confirmed by the supplier. "
                             f"Bills from {_day(figures['from'])} to {_day(figures['as_of'])}.",
                       new_x="LMARGIN", new_y="NEXT")
    else:
        pdf.multi_cell(w, 7, "No supplier bills were paid in the last 3 months.", new_x="LMARGIN", new_y="NEXT")
    pdf.ln(4)

    if figures["bills"]:
        cols = [("Bill", 0.16), ("Supplier", 0.32), ("Due", 0.15), ("Paid", 0.15), ("On time", 0.10),
                ("Confirmed", 0.12)]
        pdf.set_font("helvetica", "B", 9)
        pdf.set_draw_color(*RULE)
        for name, share in cols:
            pdf.cell(w * share, 7, name, border="B")
        pdf.ln()
        pdf.set_font("helvetica", "", 9)
        for b in figures["bills"]:
            row = [latin(b["bill"], "-"), latin(b["supplier"], "(name in Bangla)"), _day(b["due"]),
                   _day(b["paid"]), "yes" if b["on_time"] else "late", "yes" if b["confirmed"] else "no"]
            for (_, share), text in zip(cols, row):
                pdf.cell(w * share, 6, text[:40], border="B")
            pdf.ln()
        pdf.ln(4)

    pdf.set_text_color(*MUTED)
    pdf.set_font("helvetica", "", 8)
    pdf.multi_cell(w, 4.5, (
        "LaMP made this record from the shop's own books: the supplier bills it photographed and the "
        "payments it recorded. A bill counts as on time when it was paid by its due date. It shows only "
        "the shop's payments to its suppliers and nothing about the shop's customers. The owner chose to "
        "share it with you; the link they sent expires, and they can turn it off at any time."),
        new_x="LMARGIN", new_y="NEXT")
    return bytes(pdf.output())
