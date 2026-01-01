import os
import io
import json
import pandas as pd
import pytesseract
from PIL import Image
from fastapi import FastAPI, UploadFile, File, Request, HTTPException
from fastapi.responses import StreamingResponse, HTMLResponse
from fastapi.templating import Jinja2Templates
from fastapi.staticfiles import StaticFiles
from groq import Groq
from dotenv import load_dotenv
from slowapi import Limiter, _rate_limit_exceeded_handler
from slowapi.util import get_remote_address
from slowapi.errors import RateLimitExceeded


load_dotenv()


if os.name == 'nt':
    pytesseract.pytesseract.tesseract_cmd = r'C:\Program Files\Tesseract-OCR\tesseract.exe'


limiter = Limiter(key_func=get_remote_address)
app = FastAPI(title="Snap2Sheet API")
app.state.limiter = limiter
app.add_exception_handler(RateLimitExceeded, _rate_limit_exceeded_handler)


client = Groq(api_key=os.getenv("GROQ_API_KEY"))


templates = Jinja2Templates(directory="templates")


@app.get("/", response_class=HTMLResponse)
async def read_root(request: Request):
    return templates.TemplateResponse("index.html", {"request": request})


@app.post("/convert")
@limiter.limit("5/minute")
async def convert_invoice(request: Request, file: UploadFile = File(...)):

    if not file.content_type.startswith('image/'):
        raise HTTPException(status_code=400, detail="File must be an image.")

    try:
        image_data = await file.read()
        image = Image.open(io.BytesIO(image_data))

        raw_text = pytesseract.image_to_string(image.convert('L'))

        if not raw_text.strip():
            raise HTTPException(status_code=400, detail="Could not extract any text from image.")

        system_msg = (
            "You are a professional data architect. Extract invoice data into JSON.\n"
            "If the text is NOT an invoice, return {'is_invoice': false}.\n"
            "If it IS an invoice, return:\n"
            "1. 'is_invoice': true\n"
            "2. 'Metadata': Dictionary of headers (Vendor, Date, Invoice#, etc.)\n"
            "3. 'Line_Items': List of objects (Description, Qty, Price, Total)\n"
            "4. 'Totals': Dictionary (Subtotal, Tax, Grand_Total)\n"
            "Be dynamic. Extract every field you find."
        )

        chat_completion = client.chat.completions.create(
            messages=[
                {"role": "system", "content": system_msg},
                {"role": "user", "content": f"Text to parse: {raw_text}"}
            ],
            model="llama-3.1-8b-instant",
            response_format={"type": "json_object"},
            temperature=0
        )

        data = json.loads(chat_completion.choices[0].message.content)

        if not data.get("is_invoice", True):
            raise HTTPException(status_code=400, detail="The uploaded image does not appear to be an invoice.")

        metadata = data.get("Metadata", {})
        items = data.get("Line_Items", [])
        totals = data.get("Totals", {})

        output = io.BytesIO()
        with pd.ExcelWriter(output, engine='openpyxl') as writer:
            pd.DataFrame().to_excel(writer, sheet_name="Invoice_Data")
            ws = writer.sheets['Invoice_Data']

            ws['A1'] = "SNAP2SHEET DYNAMIC EXTRACTION REPORT"

            curr_row = 3
            for key, value in metadata.items():
                ws.cell(row=curr_row, column=1, value=key.replace('_', ' ').title() + ":")
                ws.cell(row=curr_row, column=2, value=str(value))
                curr_row += 1

            t_row = 3
            for key, value in totals.items():
                ws.cell(row=t_row, column=4, value=key.replace('_', ' ').title() + ":")
                ws.cell(row=t_row, column=5, value=str(value))
                t_row += 1

            table_start_row = max(curr_row, t_row) + 2
            if items:
                df_items = pd.DataFrame(items)
                df_items.columns = [c.replace('_', ' ').title() for c in df_items.columns]
                df_items.to_excel(writer, sheet_name="Invoice_Data", startrow=table_start_row, index=False)

            for col in ws.columns:
                max_length = 0
                column_letter = col[0].column_letter
                for cell in col:
                    try:
                        if len(str(cell.value)) > max_length:
                            max_length = len(str(cell.value))
                    except:
                        pass
                ws.column_dimensions[column_letter].width = max_length + 3

        output.seek(0)
        vendor_name = metadata.get("Vendor", "Extracted").replace(" ", "_")

        return StreamingResponse(
            output,
            media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            headers={"Content-Disposition": f"attachment; filename=Snap2Sheet_{vendor_name}.xlsx"}
        )

    except HTTPException as e:
        raise e
    except Exception as e:
        print(f"Error: {str(e)}")
        raise HTTPException(status_code=500, detail="Internal Server Error during processing.")


if __name__ == "__main__":
    import uvicorn

    uvicorn.run(app, host="0.0.0.0", port=8000)