# processing/compressor.py
import zipfile
import io

def compress_files(file_list):
    """
    Takes a list of uploaded file objects, zips them,
    and returns the zip file as bytes.
    """
    # Create an in-memory bytes buffer for the output zip
    zip_buffer = io.BytesIO()

    try:
        # Create a zip file in the buffer
        with zipfile.ZipFile(zip_buffer, 'w', zipfile.ZIP_DEFLATED) as zip_f:
            
            for file in file_list:
                # Get the file's data
                file_data = file.read()
                # Get the file's original name
                filename = file.filename
                
                # Write the file data to the zip file
                zip_f.writestr(filename, file_data)
        
        # Go back to the start of the buffer
        zip_buffer.seek(0)
        
        # Return the raw bytes of the new zip file
        return zip_buffer.getvalue()

    except Exception as e:
        print(f"Error compressing files: {e}")
        return None