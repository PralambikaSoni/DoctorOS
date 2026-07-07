import os
import shutil
import uuid
from fastapi import UploadFile
from app.core.config import settings
from app.core.exceptions import DoctorOSException

ALLOWED_MIME_TYPES = {"image/jpeg", "image/png", "application/pdf"}
MAX_FILE_SIZE = 10 * 1024 * 1024  # 10MB

def save_upload(upload_file: UploadFile, subfolder: str = "") -> str:
    """
    Validates file type and size, generates a safe unique filename, and saves
    the file to the app/uploads/{subfolder} directory. Returns the relative path.
    """
    # 1. Validate file extension / MIME type
    if upload_file.content_type not in ALLOWED_MIME_TYPES:
        raise DoctorOSException(
            code="INVALID_FILE_TYPE",
            message=f"File type {upload_file.content_type} is not allowed. Allowed types: JPEG, PNG, PDF.",
            status_code=400
        )
    
    # 2. Check file size
    upload_file.file.seek(0, 2)
    file_size = upload_file.file.tell()
    upload_file.file.seek(0)
    
    if file_size > MAX_FILE_SIZE:
        raise DoctorOSException(
            code="FILE_TOO_LARGE",
            message="File size exceeds the 10MB limit.",
            status_code=400
        )
        
    # 3. Ensure target directory exists
    target_dir = os.path.abspath(os.path.join(settings.UPLOAD_DIR, subfolder))
    os.makedirs(target_dir, exist_ok=True)
    
    # 4. Generate unique file name to prevent collision and path traversal
    ext = os.path.splitext(upload_file.filename)[1].lower()
    if not ext:
        if upload_file.content_type == "image/jpeg":
            ext = ".jpg"
        elif upload_file.content_type == "image/png":
            ext = ".png"
        elif upload_file.content_type == "application/pdf":
            ext = ".pdf"
            
    unique_filename = f"{uuid.uuid4()}{ext}"
    relative_path = os.path.join(subfolder, unique_filename).replace("\\", "/")
    absolute_path = os.path.join(settings.UPLOAD_DIR, relative_path)
    
    # 5. Save output file
    try:
        with open(absolute_path, "wb") as buffer:
            shutil.copyfileobj(upload_file.file, buffer)
    except Exception as e:
        raise DoctorOSException(
            code="UPLOAD_FAILED",
            message=f"Could not save uploaded file: {str(e)}",
            status_code=500
        )
        
    return relative_path

def get_upload_path(relative_path: str) -> str:
    """
    Returns the absolute path, verifying to prevent directory traversal outside of uploads directory.
    """
    abs_dir = os.path.abspath(settings.UPLOAD_DIR)
    abs_path = os.path.abspath(os.path.join(abs_dir, relative_path))
    if not abs_path.startswith(abs_dir):
        raise DoctorOSException(
            code="ACCESS_DENIED",
            message="Access denied: path traversal detected.",
            status_code=403
        )
    return abs_path

def delete_upload(relative_path: str) -> None:
    """
    Deletes the uploaded file if it exists.
    """
    try:
        abs_path = get_upload_path(relative_path)
        if os.path.exists(abs_path):
            os.remove(abs_path)
    except Exception:
        pass
