import os
import io
import sys
import threading
import customtkinter as ctk
from tkinter import filedialog, messagebox
from PIL import Image, ImageDraw
import pytesseract
import cv2
import numpy as np
import fitz  # PyMuPDF
import openpyxl
from docx import Document

# ──────────────────────────────────────────────
# Debug Logger
# ──────────────────────────────────────────────
_exe_dir = os.path.dirname(sys.executable if getattr(sys, 'frozen', False) else os.path.abspath(__file__))
LOG_PATH = os.path.join(_exe_dir, "extractor_debug.log")

def log(msg):
    try:
        with open(LOG_PATH, "a", encoding="utf-8") as f:
            f.write(msg + "\n")
    except Exception:
        pass

log("=" * 60)
log(f"App starting. Log path: {LOG_PATH}")

# ──────────────────────────────────────────────
# Tesseract Setup
# ──────────────────────────────────────────────
def get_base_path():
    try:
        return sys._MEIPASS
    except Exception:
        return os.path.dirname(os.path.abspath(__file__))

def setup_tesseract():
    base_path = get_base_path()
    local_tesseract = os.path.join(base_path, 'Tesseract-OCR', 'tesseract.exe')
    tessdata_dir   = os.path.join(base_path, 'Tesseract-OCR', 'tessdata')
    
    if os.path.exists(local_tesseract):
        pytesseract.pytesseract.tesseract_cmd = local_tesseract
        os.environ['TESSDATA_PREFIX'] = tessdata_dir
        log("Tesseract configured OK.")
    else:
        log("ERROR: tesseract.exe not found — check --add-data in build command.")

setup_tesseract()

# ──────────────────────────────────────────────
# Preprocessing Engine (The 3-Way Router)
# ──────────────────────────────────────────────
def preprocess_image(image, is_scanned_pdf=False, remove_watermark=False):
    opencv_image = cv2.cvtColor(np.array(image.convert("RGB")), cv2.COLOR_RGB2BGR)

    if is_scanned_pdf:
        if remove_watermark:
            # 🧨 MODE 1: THE WATERMARK DESTROYER
            # Blows out contrast/brightness to melt gray watermarks into the background.
            gray = cv2.cvtColor(opencv_image, cv2.COLOR_BGR2GRAY)
            gray = cv2.resize(gray, None, fx=2, fy=2, interpolation=cv2.INTER_CUBIC)
            
            adjusted = cv2.convertScaleAbs(gray, alpha=1.5, beta=30)
            denoised = cv2.fastNlMeansDenoising(adjusted, h=15)
            _, thresh = cv2.threshold(denoised, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)
            return thresh
            
        else:
            # 📄 MODE 2: THE 90%+ HIGH ACCURACY BASELINE (Normal Scans)
            # Removes shadows and thickens faded typewriter ink.
            img = cv2.resize(opencv_image, None, fx=2, fy=2, interpolation=cv2.INTER_CUBIC)
            gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
            
            dilated = cv2.dilate(gray, np.ones((7,7), np.uint8))
            bg = cv2.medianBlur(dilated, 21)
            diff = 255 - cv2.absdiff(gray, bg)
            norm = cv2.normalize(diff, None, 0, 255, cv2.NORM_MINMAX)
            
            kernel = np.ones((2,2), np.uint8)
            thickened = cv2.erode(norm, kernel, iterations=1)
            _, thresh = cv2.threshold(thickened, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)
            return thresh

    else:
        # 💻 MODE 3: SCREENSHOT/IMAGE MODE (70%+ Baseline)
        # Smart inversion for dark mode/colored backgrounds.
        gray = cv2.cvtColor(opencv_image, cv2.COLOR_BGR2GRAY)
        gray = cv2.resize(gray, None, fx=2, fy=2, interpolation=cv2.INTER_CUBIC)
        
        if np.mean(gray) < 127: 
            gray = cv2.bitwise_not(gray)
            
        clahe = cv2.createCLAHE(clipLimit=3.0, tileGridSize=(8, 8))
        contrast = clahe.apply(gray)
        _, thresh = cv2.threshold(contrast, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)
        return thresh

# ──────────────────────────────────────────────
# OCR: Image files
# ──────────────────────────────────────────────
def ocr_image(image_path):
    image = Image.open(image_path)
    processed = preprocess_image(image, is_scanned_pdf=False)
    config_string = r'--oem 3 --psm 6'
    
    ocr_data = pytesseract.image_to_data(processed, output_type=pytesseract.Output.DICT, config=config_string)
    text = pytesseract.image_to_string(processed, config=config_string)
    
    confidences = [int(c) for c in ocr_data['conf'] if int(c) > 0]
    accuracy = sum(confidences) / len(confidences) if confidences else 0.0
    return text.strip(), accuracy

# ──────────────────────────────────────────────
# OCR: PDF files
# ──────────────────────────────────────────────
def extract_text_from_pdf(pdf_path, progress_callback=None, remove_watermark=False):
    doc = fitz.open(pdf_path)
    full_text = []
    all_conf = []
    total_pages = len(doc)
    
    # 1. SMART CHECK: Is it Natively Digital?
    first_page_text = doc[0].get_text("text").strip()
    
    if len(first_page_text) > 500:
        for i, page in enumerate(doc):
            if progress_callback: progress_callback(i + 1, total_pages)
            full_text.append(page.get_text("text"))
        doc.close()
        return '\n\n'.join(full_text).strip(), None  

    # 2. SCANNED PDF FALLBACK
    config_string = r'--oem 3 --psm 3' 

    for i, page in enumerate(doc):
        if progress_callback: progress_callback(i + 1, total_pages)
        try:
            pix = page.get_pixmap(matrix=fitz.Matrix(4, 4))
            image = Image.open(io.BytesIO(pix.tobytes("png")))
            
            # Pass the watermark UI switch state to the router!
            processed = preprocess_image(image, is_scanned_pdf=True, remove_watermark=remove_watermark)
            
            ocr_data = pytesseract.image_to_data(processed, config=config_string, output_type=pytesseract.Output.DICT)
            page_conf = [int(c) for c in ocr_data['conf'] if int(c) > 0]
            all_conf.extend(page_conf)
            
            text = pytesseract.image_to_string(processed, config=config_string)
            full_text.append(text)
        except Exception as e:
            full_text.append("")

    doc.close()
    accuracy = sum(all_conf) / len(all_conf) if all_conf else 0.0
    return '\n\n'.join(full_text).strip(), accuracy

# ──────────────────────────────────────────────
# Excel & Word
# ──────────────────────────────────────────────
def extract_text_from_excel(excel_path):
    wb = openpyxl.load_workbook(excel_path)
    out = []
    for name in wb.sheetnames:
        sheet = wb[name]
        out.append(f"=== Sheet: {name} ===\n")
        for row in sheet.iter_rows(values_only=True):
            row_text = '\t'.join([str(c) if c is not None else '' for c in row])
            if row_text.strip(): out.append(row_text)
    return '\n'.join(out).strip(), None

def extract_text_from_word(docx_path):
    doc = Document(docx_path)
    out = [p.text for p in doc.paragraphs if p.text.strip()]
    for table in doc.tables:
        for row in table.rows:
            out.append('\t'.join([cell.text for cell in row.cells]))
    return '\n'.join(out).strip(), None

# ──────────────────────────────────────────────
# Cloud Icon Generator
# ──────────────────────────────────────────────
def generate_cloud_icon():
    img  = Image.new("RGBA", (120, 120), (255, 255, 255, 0))
    draw = ImageDraw.Draw(img)
    c, w = "#e2e8f0", 6
    draw.line([(35, 90), (85, 90)], fill=c, width=w)
    draw.arc((15, 50, 55, 90), 90, 270, fill=c, width=w)
    draw.arc((65, 50, 105, 90), 270, 450, fill=c, width=w)
    draw.arc((35, 25, 85, 75), 180, 360, fill=c, width=w)
    draw.line([(60, 45), (60, 85)], fill=c, width=w)
    draw.line([(60, 45), (48, 57)], fill=c, width=w)
    draw.line([(60, 45), (72, 57)], fill=c, width=w)
    return img

# ──────────────────────────────────────────────
# UI Configuration
# ──────────────────────────────────────────────
class ModernExtractorApp(ctk.CTk):
    def __init__(self):
        super().__init__()
        self.selected_file_path = None

        self.title("Document Extractor Pro")
        self.geometry("900x750")
        self.configure(fg_color="#4a78ba")

        ctk.CTkLabel(self, text="Document Extractor", font=ctk.CTkFont(family="Segoe UI", size=42, weight="bold"), text_color="white").pack(pady=(40, 5))
        ctk.CTkLabel(self, text="Convert your images, PDFs, and documents to text with high accuracy.", font=ctk.CTkFont(family="Segoe UI", size=16), text_color="#e2e8f0").pack(pady=(0, 20))

        self.card = ctk.CTkFrame(self, fg_color="#6391d1", corner_radius=20)
        self.card.pack(pady=10, padx=50, fill="both", expand=True)

        # ── UPLOAD VIEW ──
        self.upload_frame = ctk.CTkFrame(self.card, fg_color="transparent")
        self.upload_frame.pack(fill="both", expand=True, pady=40)

        icon = generate_cloud_icon()
        self.custom_logo = ctk.CTkImage(light_image=icon, size=(70, 70))
        ctk.CTkLabel(self.upload_frame, text="", image=self.custom_logo).pack(pady=(0, 10))
        ctk.CTkLabel(self.upload_frame, text="Drop your files here\n\nor", font=ctk.CTkFont(size=18, weight="bold"), text_color="white", justify="center").pack(pady=(10, 10))

        af = ctk.CTkFrame(self.upload_frame, fg_color="transparent")
        af.pack(pady=10)

        self.browse_btn = ctk.CTkButton(af, text="Browse Files", font=ctk.CTkFont(size=16, weight="bold"), fg_color="#0a3663", hover_color="#154b85", text_color="white", corner_radius=25, height=45, width=160, command=self.select_file)
        self.browse_btn.grid(row=0, column=0, padx=10)

        self.convert_btn = ctk.CTkButton(af, text="Convert Document", font=ctk.CTkFont(size=16, weight="bold"), fg_color="#a0aec0", hover_color="#a0aec0", text_color="white", corner_radius=25, height=45, width=160, state="disabled", command=self.start_extraction)
        self.convert_btn.grid(row=0, column=1, padx=10)
        
        self.watermark_switch = ctk.CTkSwitch(self.upload_frame, text="Aggressive Watermark Removal (Scans Only)", font=ctk.CTkFont(size=14, weight="bold"), text_color="white", progress_color="#eab308")
        self.watermark_switch.pack(pady=(20, 0))

        self.filename_label = ctk.CTkLabel(self.upload_frame, text="No file selected.", font=ctk.CTkFont(size=14, slant="italic"), text_color="#cbd5e1")
        self.filename_label.pack(pady=(20, 10))

        # ── RESULT VIEW ──
        self.result_frame = ctk.CTkFrame(self.card, fg_color="transparent")
        self.result_frame.grid_columnconfigure(0, weight=1)

        self.badge = ctk.CTkLabel(self.result_frame, text="Confidence: 0%", font=ctk.CTkFont(size=14, weight="bold"), fg_color="#28c340", text_color="white", corner_radius=15, width=150, height=30)
        self.badge.grid(row=0, column=0, pady=(20, 10))

        self.textbox = ctk.CTkTextbox(self.result_frame, fg_color="#b9d2f2", text_color="#1a202c", font=ctk.CTkFont(family="Consolas", size=14), corner_radius=10, height=350)
        self.textbox.grid(row=1, column=0, padx=30, pady=(0, 20), sticky="nsew")
        self.result_frame.grid_rowconfigure(1, weight=1)

        bc = ctk.CTkFrame(self.result_frame, fg_color="transparent")
        bc.grid(row=2, column=0, pady=(0, 20))

        ctk.CTkButton(bc, text="Download File", font=ctk.CTkFont(size=16, weight="bold"), fg_color="#0a3663", hover_color="#154b85", height=45, corner_radius=25, command=self.download_txt).pack(side="left", padx=10)
        ctk.CTkButton(bc, text="Process New File", font=ctk.CTkFont(size=16, weight="bold"), fg_color="#dce8f9", hover_color="#b6cde8", text_color="#0a3663", height=45, corner_radius=25, command=self.reset_view).pack(side="left", padx=10)

    def update_progress(self, current, total):
        self.after(0, lambda: self.filename_label.configure(text=f"Extracting Page {current} of {total}... Please wait."))

    def select_file(self):
        path = filedialog.askopenfilename(filetypes=[("Supported Files", "*.png;*.jpg;*.jpeg;*.pdf;*.xlsx;*.xls;*.docx;*.doc")])
        if path:
            self.selected_file_path = path
            self.filename_label.configure(text=f"Ready to convert: {os.path.basename(path)}", text_color="#28c340")
            self.browse_btn.configure(text="Change File")
            self.convert_btn.configure(state="normal", fg_color="#28c340", hover_color="#1e902b")

    def start_extraction(self):
        if not self.selected_file_path: return
        self.browse_btn.configure(state="disabled")
        self.convert_btn.configure(state="disabled", text="Extracting...", fg_color="#a0aec0")
        self.filename_label.configure(text="Processing document... please wait.", text_color="#eab308")
        threading.Thread(target=self.process_file, args=(self.selected_file_path,), daemon=True).start()

    def process_file(self, path):
        try:
            ext = os.path.splitext(path)[1].lower()
            remove_watermark_flag = self.watermark_switch.get() == 1 # Get UI Toggle State
            
            if ext in ['.png', '.jpg', '.jpeg']:
                text, acc = ocr_image(path)
            elif ext == '.pdf':
                text, acc = extract_text_from_pdf(path, self.update_progress, remove_watermark_flag)
            elif ext in ['.xlsx', '.xls']:
                text, acc = extract_text_from_excel(path)
            elif ext in ['.docx', '.doc']:
                text, acc = extract_text_from_word(path)
            else:
                raise ValueError("Unsupported file format")
            self.after(0, self.show_results, text, acc)
        except Exception as e:
            self.after(0, lambda: messagebox.showerror("Error", str(e)))
            self.after(0, self.reset_view)

    def show_results(self, text, acc):
        self.upload_frame.pack_forget()
        self.result_frame.pack(fill="both", expand=True)
        
        if acc is None:
            self.badge.configure(text="Format: Digital File", fg_color="#3182ce")
        else:
            color = "#28c340" if acc >= 80 else "#eab308" if acc >= 60 else "#e53e3e"
            self.badge.configure(text=f"Confidence: {round(acc, 2)}%", fg_color=color)
            
        self.textbox.delete("1.0", "end")
        self.textbox.insert("1.0", text)

    def reset_view(self):
        self.selected_file_path = None
        self.filename_label.configure(text="No file selected.", text_color="#cbd5e1")
        self.browse_btn.configure(state="normal", text="Browse Files")
        self.convert_btn.configure(state="disabled", text="Convert Document", fg_color="#a0aec0", hover_color="#a0aec0")
        self.watermark_switch.deselect() # Reset toggle
        self.result_frame.pack_forget()
        self.upload_frame.pack(fill="both", expand=True, pady=40)

    def download_txt(self):
        text = self.textbox.get("1.0", "end-1c").strip()
        if not text: return
        save_path = filedialog.asksaveasfilename(defaultextension=".txt", filetypes=[("Text File", "*.txt")], title="Save Extracted Text")
        if save_path:
            with open(save_path, "w", encoding="utf-8") as f:
                f.write(text)
            messagebox.showinfo("Success", "File saved successfully!")

if __name__ == "__main__":
    ctk.set_appearance_mode("Light")
    app = ModernExtractorApp()
    app.mainloop()