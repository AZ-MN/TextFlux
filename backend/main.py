from fastapi import FastAPI, UploadFile, File, Form, HTTPException, BackgroundTasks
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
import shutil
import os
import tempfile
import uuid
from typing import Dict
from pydantic import BaseModel
from converter import Converter, ConversionError
import concurrent.futures
import asyncio

app = FastAPI(title="TextFlux Converter API")

# CORS
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # Allow all for dev
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Create a ProcessPoolExecutor for CPU-bound tasks
# max_workers defaults to the number of processors on the machine
executor = concurrent.futures.ProcessPoolExecutor()

# Job Store (In-memory for simplicity)
class Job(BaseModel):
    id: str
    filename: str
    target_format: str
    status: str  # 'queued', 'processing', 'completed', 'failed'
    output_path: str = None
    error: str = None

jobs: Dict[str, Job] = {}

# Helper function to run in a separate process
def run_cpu_bound_conversion(input_path: str, target_format: str):
    # Instantiate Converter inside the process to avoid pickling issues
    # and ensure thread/process safety
    local_converter = Converter()
    return local_converter.convert(input_path, target_format)

async def process_conversion(job_id: str, input_path: str, target_format: str):
    job = jobs[job_id]
    job.status = 'processing'
    try:
        # Run the CPU-bound conversion in a separate process
        loop = asyncio.get_running_loop()
        output_path = await loop.run_in_executor(
            executor, 
            run_cpu_bound_conversion, 
            input_path, 
            target_format
        )
        
        job.output_path = output_path
        job.status = 'completed'
    except Exception as e:
        job.status = 'failed'
        job.error = str(e)
    finally:
        # Cleanup input file
        if os.path.exists(input_path):
            try:
                os.remove(input_path)
            except:
                pass

@app.on_event("shutdown")
def shutdown_event():
    executor.shutdown(wait=True)

@app.get("/")
def read_root():
    return {"message": "Welcome to TextFlux API"}

@app.post("/convert")
async def create_conversion_job(
    background_tasks: BackgroundTasks,
    file: UploadFile = File(...),
    target_format: str = Form(...)
):
    job_id = str(uuid.uuid4())
    
    # Save uploaded file
    input_ext = os.path.splitext(file.filename)[1]
    fd, input_path = tempfile.mkstemp(suffix=input_ext)
    os.close(fd)
    
    with open(input_path, "wb") as buffer:
        shutil.copyfileobj(file.file, buffer)
        
    # Create job
    job = Job(
        id=job_id,
        filename=file.filename,
        target_format=target_format,
        status='queued'
    )
    jobs[job_id] = job
    
    # Start background task
    # Note: We pass the async function directly to BackgroundTasks
    background_tasks.add_task(process_conversion, job_id, input_path, target_format)
    
    return {"job_id": job_id}

@app.get("/jobs/{job_id}")
def get_job_status(job_id: str):
    if job_id not in jobs:
        raise HTTPException(status_code=404, detail="Job not found")
    return jobs[job_id]

@app.get("/jobs/{job_id}/download")
def download_job_result(job_id: str):
    if job_id not in jobs:
        raise HTTPException(status_code=404, detail="Job not found")
    
    job = jobs[job_id]
    if job.status != 'completed':
        raise HTTPException(status_code=400, detail="Job not completed")
        
    filename = os.path.splitext(job.filename)[0] + "." + job.target_format
    return FileResponse(job.output_path, filename=filename)

@app.get("/formats")
def get_formats():
    return {
        "tabular": ["csv", "xlsx", "xls"],
        "document": ["md", "markdown", "html", "htm", "txt", "docx", "pdf", "epub"]
    }

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)
