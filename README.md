# Document Extractor Pro

Document Extractor Pro is a desktop application designed to convert your images, PDFs, and documents to text with high accuracy. Built with a modern graphical interface, it utilizes a 3-way preprocessing engine to handle various document states, from digital text to heavily watermarked scans. 

## 🚀 Features

* **Modern GUI:** A clean, user-friendly interface built using CustomTkinter.
* **Smart PDF Handling:** Automatically checks if a PDF is natively digital; if it contains more than 500 characters on the first page, it extracts text directly without optical character recognition.
* **3-Way Preprocessing Engine:** Uses OpenCV to optimize images before extraction:
  * *Mode 1 (The Watermark Destroyer):* An aggressive mode that blows out contrast to melt gray watermarks into the background.
  * *Mode 2 (High Accuracy Baseline):* Removes shadows and thickens faded ink for normal document scans.
  * *Mode 3 (Screenshot Mode):* Employs smart inversion for dark mode or colored backgrounds.
* **Multi-Format Support:** Extracts text from spreadsheets (iterating through all sheets) and Word documents (reading both paragraphs and tables).
* **Accuracy Metrics:** Provides a confidence badge colored green, yellow, or red based on the calculated accuracy of the extraction[cite: 1].
* **Debug Logging:** Automatically logs operations and errors to a local `extractor_debug.log` file[cite: 1].

## 📂 Supported File Formats

* **Images:** `.png`, `.jpg`, `.jpeg`[cite: 1]
* **Documents:** `.pdf`, `.docx`, `.doc`[cite: 1]
* **Spreadsheets:** `.xlsx`, `.xls`[cite: 1]

## 🛠️ Prerequisites & Installation

To run this application from the source code, you will need Python installed along with several dependencies.

1. **Clone the repository:**
   ```bash
   git clone [https://github.com/yourusername/your-repo-name.git](https://github.com/yourusername/your-repo-name.git)
   cd your-repo-name


   1. Install Required Python Libraries:
The application requires several external libraries[cite: 1]. Install them via pip:
pip install customtkinter Pillow pytesseract opencv-python numpy PyMuPDF openpyxl python-docx


2. Tesseract OCR Setup:
The application is configured to look for a local Tesseract executable[cite: 1].

You must place the Tesseract executable in a folder named Tesseract-OCR within the application's base path[cite: 1].

The folder must contain tesseract.exe and a tessdata directory[cite: 1].


3. How to Use
Launch the application by running the script:
python native_app.py
