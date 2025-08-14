from PyPDF2 import PdfMerger
import os

def merge_pdfs(pdf_paths, output_path):
    merger = PdfMerger()
    for path in pdf_paths:
        if os.path.exists(path):
            merger.append(path)
    merger.write(output_path)
    merger.close()
    return output_path
