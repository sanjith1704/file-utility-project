from PIL import Image
import io

def convert_image(file_stream, target_format):
    """
    Takes an image file stream and a target format (e.g., "JPEG", "PNG"),
    converts the image, and returns it as bytes.
    """
    try:
        img = Image.open(file_stream)
        output_buffer = io.BytesIO()
        
        # PIL uses "JPEG" not "JPG"
        if target_format.lower() == 'jpg':
            target_format = 'jpeg'
            
        # We must save in RGB mode for JPEGs
        if target_format.lower() == 'jpeg' and img.mode != 'RGB':
            img = img.convert('RGB')
            
        img.save(output_buffer, format=target_format)
        return output_buffer.getvalue()

    except Exception as e:
        print(f"Error converting image: {e}")
        return None

def compress_image(file_stream, quality):
    """
    Takes an image file stream and a quality setting (1-95),
    compresses it, and returns it as bytes.
    """
    try:
        img = Image.open(file_stream)
        original_format = img.format.upper()
        
        # PIL uses "JPEG" not "JPG"
        if original_format == 'JPG':
            original_format = 'JPEG'
            
        # We must save in RGB mode for JPEGs
        if original_format == 'JPEG' and img.mode != 'RGB':
            img = img.convert('RGB')
            
        output_buffer = io.BytesIO()
        
        # Save with the specified quality
        # optimize=True tries to make the file smaller
        img.save(output_buffer, 
                 format=original_format, 
                 quality=quality, 
                 optimize=True)
        
        return output_buffer.getvalue()

    except Exception as e:
        print(f"Error compressing image: {e}")
        return None

def convert_images_to_pdf(file_streams):
    """
    Takes a list of image file streams, converts them to RGB,
    and saves them as a single PDF.
    """
    try:
        images = []
        for stream in file_streams:
            img = Image.open(stream)
            # Convert to RGB (PDFs don't handle all PNG modes well)
            if img.mode != 'RGB':
                img = img.convert('RGB')
            images.append(img)
        
        if not images:
            return None

        output_buffer = io.BytesIO()
        
        # Take the first image and save it, appending the rest
        images[0].save(
            output_buffer, 
            format="PDF", 
            save_all=True, 
            append_images=images[1:]
        )
        
        return output_buffer.getvalue()

    except Exception as e:
        print(f"Error converting images to PDF: {e}")
        return None