from flask import Flask, render_template, request, send_file
import boto3
from config import S3_BUCKET, DYNAMO_TABLE
import uuid # Used to generate unique job IDs
import io   # Used for in-memory file handling

# --- Our processing imports ---
try:
    from processing.merger import merge_pdfs
    from processing.compressor import compress_files
    from processing.converter import convert_image, compress_image, convert_images_to_pdf
    from processing.pdf_compressor import compress_pdf_stream # Added PDF compression
    print("--- All processing modules imported successfully ---")
except ImportError as e:
    print(f"--- FATAL ERROR: Failed to import a processing module ---")
    print(f"--- ERROR: {e} ---")
    print("--- Please check your 'processing' folder and file names, ensure pikepdf is installed ---")
# ------------------------------

app = Flask(__name__)

# Initialize Boto3 (it will automatically find your environment variables)
try:
    s3 = boto3.client('s3')
    dynamodb = boto3.resource('dynamodb')
    table = dynamodb.Table(DYNAMO_TABLE)

    s3.list_buckets()
    print("--- AWS connection successful ---")

except Exception as e:
    print(f"--- AWS connection FAILED: {e} ---")
    print("Please check your AWS credentials and region.")


@app.route('/')
def index():
    return render_template('index.html')


# --- 1. Route for merging ---
@app.route('/merge', methods=['POST'])
def handle_merge():
    uploaded_files = request.files.getlist('files')
    if not uploaded_files:
        return "No files selected", 400

    file_streams = [file.stream for file in uploaded_files]
    merged_pdf_bytes = merge_pdfs(file_streams)

    if merged_pdf_bytes is None:
        return "Error processing PDFs", 500

    job_id = str(uuid.uuid4())
    output_filename = f"results/{job_id}/merged.pdf"

    try:
        s3.put_object(
            Bucket=S3_BUCKET,
            Key=output_filename,
            Body=merged_pdf_bytes,
            ContentType='application/pdf'
        )
    except Exception as e:
        print(f"Error uploading merged PDF to S3: {e}")
        return "Error saving file", 500

    try:
        table.put_item(
            Item={
                'job_id': job_id,
                'status': 'complete',
                'output_key': output_filename,
                'original_filenames': [f.filename for f in uploaded_files],
                'task_type': 'merge'
            }
        )
    except Exception as e:
        print(f"Error saving merge metadata to DynamoDB: {e}")
        pass # Non-critical, proceed with download

    return send_file(
        io.BytesIO(merged_pdf_bytes),
        mimetype='application/pdf',
        as_attachment=True,
        download_name='merged_result.pdf'
    )

# --- 2. Route for compressing (zipping) ---
@app.route('/compress', methods=['POST'])
def handle_compress():
    uploaded_files = request.files.getlist('files')
    if not uploaded_files:
        return "No files selected", 400

    compressed_zip_bytes = compress_files(uploaded_files)

    if compressed_zip_bytes is None:
        return "Error compressing files", 500

    job_id = str(uuid.uuid4())
    output_filename = f"results/{job_id}/compressed.zip"

    try:
        s3.put_object(
            Bucket=S3_BUCKET,
            Key=output_filename,
            Body=compressed_zip_bytes,
            ContentType='application/zip'
        )
    except Exception as e:
        print(f"Error uploading zip to S3: {e}")
        return "Error saving file", 500

    try:
        table.put_item(
            Item={
                'job_id': job_id,
                'status': 'complete',
                'output_key': output_filename,
                'original_filenames': [f.filename for f in uploaded_files],
                'task_type': 'compress'
            }
        )
    except Exception as e:
        print(f"Error saving zip metadata to DynamoDB: {e}")
        pass # Non-critical

    return send_file(
        io.BytesIO(compressed_zip_bytes),
        mimetype='application/zip',
        as_attachment=True,
        download_name='compressed_files.zip'
    )

# --- 3. Route for converting image format ---
@app.route('/convert', methods=['POST'])
def handle_convert():
    uploaded_file = request.files.get('file')
    target_format = request.form.get('format')

    if not uploaded_file:
        return "No file selected", 400
    if not target_format:
        return "No format selected", 400

    converted_image_bytes = convert_image(uploaded_file.stream, target_format)

    if converted_image_bytes is None:
        return "Error converting image", 500

    job_id = str(uuid.uuid4())
    original_filename = uploaded_file.filename
    # Handle cases where filename might not have an extension
    base_filename = original_filename.rsplit('.', 1)[0] if '.' in original_filename else original_filename
    new_filename = f"{base_filename}.{target_format.lower()}"
    output_key = f"results/{job_id}/{new_filename}"

    content_type = f"image/{target_format.lower()}"

    try:
        s3.put_object(
            Bucket=S3_BUCKET,
            Key=output_key,
            Body=converted_image_bytes,
            ContentType=content_type
        )
    except Exception as e:
        print(f"Error uploading converted image to S3: {e}")
        return "Error saving file", 500

    try:
        table.put_item(
            Item={
                'job_id': job_id,
                'status': 'complete',
                'output_key': output_key,
                'original_filenames': [original_filename],
                'task_type': f'convert-to-{target_format.lower()}'
            }
        )
    except Exception as e:
        print(f"Error saving image conversion metadata to DynamoDB: {e}")
        pass # Non-critical

    return send_file(
        io.BytesIO(converted_image_bytes),
        mimetype=content_type,
        as_attachment=True,
        download_name=new_filename
    )

# --- 4. Route for compressing image size ---
@app.route('/compress-image', methods=['POST'])
def handle_compress_image():
    uploaded_file = request.files.get('file')
    # Provide a default quality if not specified or invalid
    try:
        quality = int(request.form.get('quality', 75))
        if not 1 <= quality <= 100: # Pillow quality is 1-100, though UI shows 10-95
             quality = 75
    except (ValueError, TypeError):
        quality = 75

    if not uploaded_file:
        return "No file selected", 400

    original_filename = uploaded_file.filename
    compressed_image_bytes = compress_image(uploaded_file.stream, quality)

    if compressed_image_bytes is None:
        return "Error compressing image", 500

    job_id = str(uuid.uuid4())
    download_name = f"compressed_{original_filename}"
    output_key = f"results/{job_id}/{download_name}"

    try:
        s3.put_object(
            Bucket=S3_BUCKET,
            Key=output_key,
            Body=compressed_image_bytes,
            ContentType=uploaded_file.content_type # Keep original content type
        )
    except Exception as e:
        print(f"Error uploading compressed image to S3: {e}")
        return "Error saving file", 500

    try:
        table.put_item(
            Item={
                'job_id': job_id,
                'status': 'complete',
                'output_key': output_key,
                'original_filenames': [original_filename],
                'task_type': f'compress-image-q{quality}'
            }
        )
    except Exception as e:
        print(f"Error saving image compression metadata to DynamoDB: {e}")
        pass # Non-critical

    return send_file(
        io.BytesIO(compressed_image_bytes),
        mimetype=uploaded_file.content_type,
        as_attachment=True,
        download_name=download_name
    )

# --- 5. Route for converting images to PDF ---
@app.route('/images-to-pdf', methods=['POST'])
def handle_images_to_pdf():
    uploaded_files = request.files.getlist('files')
    if not uploaded_files:
        return "No files selected", 400

    pdf_bytes = convert_images_to_pdf([f.stream for f in uploaded_files])

    if pdf_bytes is None:
        return "Error converting images to PDF", 500

    job_id = str(uuid.uuid4())
    output_filename = f"results/{job_id}/images_converted.pdf"
    download_name = "converted_images.pdf"

    try:
        s3.put_object(
            Bucket=S3_BUCKET,
            Key=output_filename,
            Body=pdf_bytes,
            ContentType='application/pdf'
        )
    except Exception as e:
        print(f"Error uploading images-to-PDF result to S3: {e}")
        return "Error saving file", 500

    try:
        table.put_item(
            Item={
                'job_id': job_id,
                'status': 'complete',
                'output_key': output_filename,
                'original_filenames': [f.filename for f in uploaded_files],
                'task_type': 'images-to-pdf'
            }
        )
    except Exception as e:
        print(f"Error saving images-to-PDF metadata to DynamoDB: {e}")
        pass # Non-critical

    return send_file(
        io.BytesIO(pdf_bytes),
        mimetype='application/pdf',
        as_attachment=True,
        download_name=download_name
    )

# --- 6. Route for compressing PDF size (NEW) ---
@app.route('/compress-pdf', methods=['POST'])
def handle_compress_pdf():
    uploaded_file = request.files.get('file')
    level = request.form.get('level', 'default') # Get level from form

    if not uploaded_file:
        return "No file selected", 400
    # Basic check if it's likely a PDF
    if not uploaded_file.filename or not uploaded_file.filename.lower().endswith('.pdf'):
         return "Please upload a PDF file.", 400

    original_filename = uploaded_file.filename
    # Call the new compression function
    compressed_pdf_bytes = compress_pdf_stream(uploaded_file.stream, level)

    if compressed_pdf_bytes is None:
        # Provide a more specific error if possible, check terminal logs
        print(f"PDF compression failed for file: {original_filename}")
        return "Error compressing PDF. The file might be corrupted or password-protected.", 500

    job_id = str(uuid.uuid4())
    # Make a readable download filename
    base_name = original_filename.rsplit('.', 1)[0] if '.' in original_filename else original_filename
    download_name = f"{base_name}_compressed_{level}.pdf"
    output_key = f"results/{job_id}/{download_name}" # Use same name for S3 key

    try:
        s3.put_object(
            Bucket=S3_BUCKET,
            Key=output_key,
            Body=compressed_pdf_bytes,
            ContentType='application/pdf'
        )
    except Exception as e:
        print(f"Error uploading compressed PDF to S3: {e}")
        return "Error saving file", 500

    try:
        table.put_item(
            Item={
                'job_id': job_id,
                'status': 'complete',
                'output_key': output_key,
                'original_filenames': [original_filename],
                'task_type': f'compress-pdf-{level}' # Store level used
            }
        )
    except Exception as e:
        print(f"Error saving PDF compression metadata to DynamoDB: {e}")
        pass # Non-critical, proceed with download

    # Send the compressed file back
    return send_file(
        io.BytesIO(compressed_pdf_bytes),
        mimetype='application/pdf',
        as_attachment=True,
        download_name=download_name # Use the new download name
    )
# ------------------------------------


if __name__ == '__main__':
    print("--- Starting Flask Server ---")
    app.run(debug=True) # Runs on http://127.0.0.1:5000 by default

