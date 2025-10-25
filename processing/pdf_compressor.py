import pikepdf
import io
import traceback # Import traceback module for detailed error info

def compress_pdf_stream(input_stream, compression_level='default'):
    """
    Compress a PDF from an input stream and return the output as bytes.

    compression_level is kept for potential future use but not directly used in this basic save.
    """
    pdf = None
    try:
        try:
             # Need to read the stream into memory first as pikepdf might consume it
             input_stream.seek(0) # Ensure we start from the beginning
             pdf_data = input_stream.read()
             # --- MODIFICATION: Removed password=False argument ---
             # The default password='' is correct for unencrypted files
             pdf = pikepdf.open(io.BytesIO(pdf_data))
             # ---------------------------------------------------
        except pikepdf.PasswordError:
             # This will now only trigger if pikepdf *requires* a password
             print("Error compressing PDF: pikepdf detected the file is password-protected and requires a password.")
             return None # Exit early if password protected
        except Exception as open_e:
             # If opening fails for other reasons, re-raise to be caught below
             print(f"Error opening PDF with pikepdf: {type(open_e).__name__} - {open_e}")
             raise open_e

        output_buffer = io.BytesIO()

        # Basic save still performs some optimization/rewriting.
        pdf.save(output_buffer)

        pdf.close() # Close the pdf object after saving

        output_buffer.seek(0)
        return output_buffer.getvalue()

    except Exception as e:
        print(f"Error during PDF compression/saving with pikepdf: {type(e).__name__} - {e}")
        print("Detailed Traceback:")
        traceback.print_exc()

        if pdf is not None:
             try:
                 if hasattr(pdf, 'close') and callable(pdf.close):
                     pdf.close()
             except Exception as close_e:
                 print(f"Error closing PDF during exception handling: {close_e}")
        return None

