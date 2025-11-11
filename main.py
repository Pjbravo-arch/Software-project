from fastapi import FastAPI, File, UploadFile, HTTPException, Depends, status
from fastapi.responses import HTMLResponse
from fastapi.security import HTTPBasic, HTTPBasicCredentials
from typing import List
from PIL import Image
import pytesseract
import pdfplumber
import os
from docx import Document
from embedding import chunk_text, embed_chunks
import shutil
import secrets
import socket

app = FastAPI()

security = HTTPBasic()  # Basic Auth scheme

UPLOAD_DIR = "uploads"
if not os.path.exists(UPLOAD_DIR):
    os.makedirs(UPLOAD_DIR)

# Dummy user for demonstration
USERNAME = "23BRS1323"
PASSWORD = "password123"


def authenticate(credentials: HTTPBasicCredentials = Depends(security)):
    correct_username = secrets.compare_digest(credentials.username, USERNAME)
    correct_password = secrets.compare_digest(credentials.password, PASSWORD)
    if not (correct_username and correct_password):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Incorrect email or password",
            headers={"WWW-Authenticate": "Basic"},
        )
    return credentials.username


def get_host_ip():
    hostname = socket.gethostname()
    ip = socket.gethostbyname(hostname)
    return ip


@app.get("/", response_class=HTMLResponse)
def root():
    ip = get_host_ip()
    link = f"http://{ip}:8000"
    return f"""
    <html>
        <head>
            <title>Archivus Backend</title>
        </head>
        <body>
            <h1>Archivus Backend Running!</h1>
            <p>Your IP address: <strong>{ip}</strong></p>
            <p>Access the API at: <a href="{link}" target="_blank">{link}</a></p>
            <p>Go to <a href="{link}/docs" target="_blank">{link}/docs</a> for API documentation.</p>
        </body>
    </html>
    """


@app.post("/extract-and-process/")
async def extract_and_process(files: List[UploadFile] = File(...), username: str = Depends(authenticate)):
    results = []
    for file in files:
        filename = file.filename.lower()
        text = ""
        # --- OCR for images ---
        if filename.endswith((".jpg", ".jpeg", ".png")):
            image = Image.open(file.file)
            text = pytesseract.image_to_string(image)
            file.file.seek(0)
        # --- PDF extraction ---
        elif filename.endswith(".pdf"):
            with pdfplumber.open(file.file) as pdf:
                text = "\n".join(page.extract_text() or "" for page in pdf.pages)
            file.file.seek(0)
        # --- Word (docx) extraction ---
        elif filename.endswith(".docx"):
            doc = Document(file.file)
            text = "\n".join(paragraph.text for paragraph in doc.paragraphs)
            file.file.seek(0)
        # --- Plain text files ---
        elif filename.endswith((".txt", ".csv")):
            content = await file.read()
            text = content.decode("utf-8", errors="ignore")
            file.file.seek(0)
        else:
            text = "Unsupported file type: " + filename

        if text and "Unsupported file type" not in text:
            chunks = chunk_text(text)
            embeddings = embed_chunks(chunks)
            results.append({
                "filename": filename,
                "num_chunks": len(chunks),
                "sample_text": text,
                "sample_embedding": embeddings[0] if embeddings else None
            })
        else:
            results.append({"filename": filename, "error": text})
    return {"results": results}


@app.post("/upload-multiple/")
async def upload_multiple_files(files: List[UploadFile] = File(...), username: str = Depends(authenticate)):
    saved_files = []
    for file in files:
        file_path = os.path.join(UPLOAD_DIR, file.filename)
        with open(file_path, "wb") as buffer:
            shutil.copyfileobj(file.file, buffer)
        saved_files.append(file.filename)
    return {"uploaded_files": saved_files}


@app.get("/files/")
def list_files(username: str = Depends(authenticate)):
    files = os.listdir(UPLOAD_DIR)
    return {"files": files}


@app.get("/download/{filename}")
def download_file(filename: str, username: str = Depends(authenticate)):
    file_path = os.path.join(UPLOAD_DIR, filename)
    if os.path.exists(file_path):
        return FileResponse(path=file_path, filename=filename)
    raise HTTPException(status_code=404, detail="File not found")
