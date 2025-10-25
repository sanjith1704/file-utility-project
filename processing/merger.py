# processing/merger.py
from PyPDF2 import PdfMerger
import io

def merge_pdfs(file_streams):
    """
    Takes a list of file streams (from the upload), 
    merges them, and returns the merged PDF as bytes.
    """
    merger = PdfMerger()
    
    try:
        for pdf_stream in file_streams:
            merger.append(pdf_stream)
        
        # Create an in-memory bytes buffer for the output PDF
        output_buffer = io.BytesIO()
        merger.write(output_buffer)
        merger.close()
        
        # Return the raw bytes of the new PDF
        return output_buffer.getvalue()

    except Exception as e:
        print(f"Error merging PDFs: {e}")
        merger.close()
        return None