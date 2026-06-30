import openpyxl
from openpyxl.styles import PatternFill, Font
from openpyxl.formatting.rule import CellIsRule

def create_presentation_excel():
    # Create a new Excel workbook
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "OCR Extraction Results"

    # 1. Add the Headers
    ws.append(["Invoice ID", "Document Type", "Extracted Total", "Confidence Score (%)"])
    
    # Make headers bold
    for cell in ws[1]:
        cell.font = Font(bold=True)

    # 2. Add the Mock Data
    data = [
        ["INV-1001", "Clean Digital PDF", "$4,919.00", 92],
        ["INV-1002", "Clear Scanned Image", "$150.00", 88],
        ["INV-1003", "Blurry/Smudged Scan", "$???.??", 54],
        ["INV-1004", "Standard Invoice", "$1,200.50", 76],
        ["INV-1005", "Corrupted/Dark Image", "N/A", 42],
        ["INV-1006", "Clean Digital PDF", "$8,500.00", 95],
    ]
    
    for row in data:
        ws.append(row)

    # 3. Define the Official Microsoft Excel Colors
    green_fill = PatternFill(start_color="C6EFCE", end_color="C6EFCE", fill_type="solid")
    green_font = Font(color="006100")
    
    yellow_fill = PatternFill(start_color="FFEB9C", end_color="FFEB9C", fill_type="solid")
    yellow_font = Font(color="9C6500")
    
    red_fill = PatternFill(start_color="FFC7CE", end_color="FFC7CE", fill_type="solid")
    red_font = Font(color="9C0006")

    # 4. Apply the Rules to the Confidence Score Column (Column D, Rows 2 through 7)
    # Rule 1: >= 85 (Green / Good)
    ws.conditional_formatting.add('D2:D7', CellIsRule(operator='greaterThanOrEqual', formula=['85'], fill=green_fill, font=green_font))
    
    # Rule 2: 55 to 84 (Yellow / Needs Quick Check)
    ws.conditional_formatting.add('D2:D7', CellIsRule(operator='between', formula=['55', '84'], fill=yellow_fill, font=yellow_font))
    
    # Rule 3: < 55 (Red / Issue Detected)
    ws.conditional_formatting.add('D2:D7', CellIsRule(operator='lessThan', formula=['55'], fill=red_fill, font=red_font))

    # Adjust column widths so it looks nice
    ws.column_dimensions['A'].width = 15
    ws.column_dimensions['B'].width = 25
    ws.column_dimensions['C'].width = 20
    ws.column_dimensions['D'].width = 25

    # Save the file
    filename = "Aveenya_OCR_Demo.xlsx"
    wb.save(filename)
    print(f"✅ Excel file '{filename}' has been generated perfectly!")

if __name__ == "__main__":
    create_presentation_excel()