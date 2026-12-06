import os
import sys
import json
import uuid
import shutil
import threading
from typing import Optional
from fastapi import FastAPI, File, UploadFile, BackgroundTasks, HTTPException
from fastapi.staticfiles import StaticFiles
from fastapi.responses import HTMLResponse, JSONResponse, FileResponse
from pydantic import BaseModel

from vlm_engine import analyze_video_events
from fastapi.middleware.cors import CORSMiddleware

app = FastAPI(title="SutureAI Action Annotation API & Platform")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Dynamically resolve directory where app.py lives
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
UPLOAD_DIR = os.path.join(BASE_DIR, "uploads")
STATIC_DIR = os.path.join(BASE_DIR, "static")
TEMP_DIR = os.path.join(BASE_DIR, "temp_frames")

os.makedirs(UPLOAD_DIR, exist_ok=True)
os.makedirs(STATIC_DIR, exist_ok=True)
os.makedirs(TEMP_DIR, exist_ok=True)

# In-memory task state tracking for the API
TASKS = {}

app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")
app.mount("/uploads", StaticFiles(directory=UPLOAD_DIR), name="uploads")

class TaskStatus(BaseModel):
    task_id: str
    status: str # "pending", "processing", "completed", "failed"
    progress: int
    message: str
    video_url: Optional[str] = None
    result: Optional[dict] = None

def run_analysis_task(task_id: str, video_path: str, video_rel_url: str):
    task_temp_dir = os.path.join(TEMP_DIR, task_id)
    os.makedirs(task_temp_dir, exist_ok=True)
    
    def on_progress(pct: int, msg: str):
        if task_id in TASKS:
            TASKS[task_id]["progress"] = pct
            TASKS[task_id]["message"] = msg
            
    try:
        TASKS[task_id]["status"] = "processing"
        res = analyze_video_events(video_path, task_temp_dir, progress_callback=on_progress)
        TASKS[task_id]["status"] = "completed"
        TASKS[task_id]["progress"] = 100
        TASKS[task_id]["message"] = "分析完成"
        TASKS[task_id]["result"] = res
        
        # Persist task result
        result_file = os.path.join(UPLOAD_DIR, f"{task_id}_result.json")
        with open(result_file, "w", encoding="utf-8") as f:
            json.dump(res, f, ensure_ascii=False, indent=2)
            
    except Exception as e:
        TASKS[task_id]["status"] = "failed"
        TASKS[task_id]["message"] = f"处理失败: {str(e)}"
    finally:
        # Clean up extracted frame temp files
        shutil.rmtree(task_temp_dir, ignore_errors=True)

@app.get("/", response_class=HTMLResponse)
def index_page():
    index_html = os.path.join(STATIC_DIR, "index.html")
    if os.path.exists(index_html):
        with open(index_html, "r", encoding="utf-8") as f:
            return f.read()
    return "<h1>SutureAI Web Platform Initializing...</h1>"

# ----------------- Core API Endpoints -----------------

@app.post("/api/v1/analyze-video")
async def api_upload_video(file: UploadFile = File(...), background_tasks: BackgroundTasks = BackgroundTasks()):
    task_id = str(uuid.uuid4())[:8]
    ext = os.path.splitext(file.filename)[1].lower() or ".mp4"
    save_filename = f"{task_id}_{file.filename}"
    save_path = os.path.join(UPLOAD_DIR, save_filename)
    
    with open(save_path, "wb") as buffer:
        shutil.copyfileobj(file.file, buffer)
        
    video_rel_url = f"/uploads/{save_filename}"
    
    TASKS[task_id] = {
        "task_id": task_id,
        "status": "pending",
        "progress": 0,
        "message": "视频已上传，准备排队处理...",
        "video_url": video_rel_url,
        "filename": file.filename,
        "result": None
    }
    
    background_tasks.add_task(run_analysis_task, task_id, save_path, video_rel_url)
    
    return {
        "code": 200,
        "message": "Task created successfully",
        "task_id": task_id,
        "status_url": f"/api/v1/tasks/{task_id}"
    }

@app.get("/api/v1/tasks/{task_id}")
def api_get_task_status(task_id: str):
    if task_id not in TASKS:
        # Check if saved on disk
        result_file = os.path.join(UPLOAD_DIR, f"{task_id}_result.json")
        if os.path.exists(result_file):
            with open(result_file, "r", encoding="utf-8") as f:
                res = json.load(f)
            return {
                "task_id": task_id,
                "status": "completed",
                "progress": 100,
                "message": "已完成",
                "result": res
            }
        raise HTTPException(status_code=404, detail="Task not found")
        
    return TASKS[task_id]

# Quick demo loader with existing dataset videos
@app.post("/api/v1/load-sample")
def api_load_sample(sample_name: str = "Z13N.mp4", background_tasks: BackgroundTasks = BackgroundTasks()):
    sample_path = os.path.join("D:/SutureAI/Data/Package 11", sample_name)
    if not os.path.exists(sample_path):
        sample_path = "D:/SutureAI/Data/Package 09/T98Q.mp4"
        
    task_id = "sample_" + str(uuid.uuid4())[:6]
    target_path = os.path.join(UPLOAD_DIR, f"{task_id}_{sample_name}")
    shutil.copyfile(sample_path, target_path)
    
    video_rel_url = f"/uploads/{task_id}_{sample_name}"
    TASKS[task_id] = {
        "task_id": task_id,
        "status": "pending",
        "progress": 0,
        "message": "加载示例样本中...",
        "video_url": video_rel_url,
        "filename": sample_name,
        "result": None
    }
    
    background_tasks.add_task(run_analysis_task, task_id, target_path, video_rel_url)
    return {"code": 200, "task_id": task_id}

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="127.0.0.1", port=8000)
