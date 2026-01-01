import os
import io
import json
import pandas as pd
import pytesseract
from PIL import Image
from fastapi import FastAPI, UploadFile, File, Request
from fastapi.responses import StreamingResponse, HTMLResponse
from fastapi.templating import Jinja2Templates
from groq import Groq
from dotenv import load_dotenv

# 1. Load configuration
load_dotenv()

# Windows Tesseract Path (Only active if running on Windows)
if os.name == 'nt':
    pytesseract.pytesseract.tesseract_cmd = r'C:\Program Files\Tesseract-OCR\tesseract.exe'

app = FastAPI()
client = Groq(api_key=os.getenv("GROQ_API_KEY"))
templates = Jinja2Templates(directory="templates")


@app.get("/", response_class=HTMLResponse)
async def read_root(request: Request):
    return templates.TemplateResponse("index.html", {"request": request})


@app.post("/convert")
async def convert_invoice(file: UploadFile = File(...)):
    # 1. Image to Raw Text
    image_data = await file.read()
    image = Image.open(io.BytesIO(image_data))
    raw_text = pytesseract.image_to_string(image)

    # 2. Raw Text to Structured JSON (The Brain)
    system_msg = (
        "You are an expert accountant. Extract invoice data into JSON. "
        "If the text does not look like an invoice, set 'is_invoice' to false. "
        "Fields: is_invoice (bool), Vendor, Date, Total, Tax, and Items (a list of {Description, Quantity, Amount})."
    )
    user_msg = f"Extract from this text: {raw_text}"

    chat_completion = client.chat.completions.create(
        messages=[
            {"role": "system", "content": system_msg},
            {"role": "user", "content": user_msg}
        ],
        model="llama-3.1-8b-instant",
        response_format={"type": "json_object"},
        temperature=0
    )

    data = json.loads(chat_completion.choices[0].message.content)

    # Inside your /convert route after data = json.loads(...)
    if not data.get("is_invoice", True):
        from fastapi import HTTPException
        raise HTTPException(status_code=400, detail="The uploaded image does not appear to be an invoice.")

    # 3. Create Document-Style Excel
    output = io.BytesIO()

    # Extract metadata
    vendor = data.get("Vendor", "Unknown Vendor")
    date = data.get("Date", "Unknown Date")
    total = data.get("Total", "0.00")
    tax = data.get("Tax", "0.00")
    items = data.get("Items", [])

    # Create the DataFrame for the table part
    if not items:
        items = [{"Description": "Invoice Total (No line items found)", "Quantity": 1, "Amount": total}]

    df_items = pd.DataFrame(items)

    with pd.ExcelWriter(output, engine='openpyxl') as writer:
        # We don't write the DF immediately; we want to add headers first
        df_items.to_excel(writer, index=False, sheet_name="Invoice Data", startrow=5)

        workbook = writer.book
        worksheet = writer.sheets['Invoice Data']

        # Add Professional Header Info
        worksheet['A1'] = "INVOICE EXTRACTION REPORT"
        worksheet['A2'] = f"Vendor: {vendor}"
        worksheet['A3'] = f"Date: {date}"

        worksheet['D2'] = f"Tax Amount: {tax}"
        worksheet['D3'] = f"GRAND TOTAL:"
        worksheet['E3'] = total  # Placing the total in its own cell for easy calculation

        # UI Polish: Auto-adjust column widths
        for col in worksheet.columns:
            max_length = 0
            column_letter = col[0].column_letter
            for cell in col:
                try:
                    if len(str(cell.value)) > max_length:
                        max_length = len(str(cell.value))
                except:
                    pass
            worksheet.column_dimensions[column_letter].width = max_length + 2

    output.seek(0)
    return StreamingResponse(
        output,
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={"Content-Disposition": f"attachment; filename=Invoice_{vendor.replace(' ', '_')}.xlsx"}
    )