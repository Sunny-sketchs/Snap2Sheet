# Snap2Sheet: The Data Trap Breaker

Snap2Sheet is a functional MicroSaaS developed to solve the **Problem 3: The Data Trap (Unlocking Static Data)** challenge. It addresses the friction accountants and freelancers face when receiving invoice data as static screenshots, turning "dead" pixels into structured Excel documents in seconds.

## The Problem

Accountants waste significant billable hours manually transcribing data from images into spreadsheets. Static data is "trapped" in pixels. Snap2Sheet unlocks this data, turning a painful manual process into a single-click utility.

## The One Feature Solution

**Screenshot to Excel.** The application focuses on doing one thing: accepting an invoice image and returning a professional .xlsx report with all line items correctly mapped and formatted.

## Technical Architecture (Eyes + Brain)

The system uses a two-stage processing pipeline to ensure data integrity:

1. **The Eyes (Tesseract OCR):** Handles initial character recognition, pulling raw text strings from the uploaded image.
2. **The Brain (Groq + Llama 3):** Using Groq's low-latency inference, the raw text is passed to Llama 3. The LLM acts as an intelligent parser to identify the Vendor, Date, and Tax, while breaking down individual line items (Description, Quantity, and Amount) into a structured format.

## Tech Stack

* **FastAPI:** High-performance Python framework for the backend API and asynchronous file handling.
* **Groq (Llama 3):** Used for near-instant data structuring and JSON extraction.
* **Pytesseract:** OCR engine for initial text extraction.
* **Pandas & Openpyxl:** Used to generate professional Excel reports with custom formatting and summary headers.
* **Tailwind CSS:** Minimalist, single-page frontend designed for high utility.
* **Docker:** Containerization of the application and system-level OCR dependencies for reliable deployment.

## Local Setup

1. **Clone the repository:**

```bash
git clone https://github.com/yourusername/SnapSheet.git
cd SnapSheet
pip install -r requirements.txt

```

2. **Configure Environment:**
Create a .env file in the root directory and add your Groq API key:
`GROQ_API_KEY=gsk_your_key_here`
3. **Launch the Application:**

```bash
uvicorn main:app --reload

```

## Builder Accountability

* **Pure Utility:** No signups, no onboarding fluff, and no "coming soon" features. It is a tool built to work immediately.
* **Data Privacy:** Everything is processed in memory. The application does not store user images or the resulting financial data.
* **Line-item Accuracy:** Uses LLM logic to ensure that multi-line invoices are correctly categorized into separate spreadsheet rows, preserving the document structure.
