# SutureAI 缝合训练动作事件分析 API 服务

基于视觉大语言模型（VLM）与 5 FPS 密集采样的缝合训练视频基础动作事件识别后端，可独立运行或无缝对接到任意第三方 Web / 客户端前端中。

---

## 📁 1. 项目文件夹位置

- **根目录绝对路径**：`D:\SutureAI\WebPlatform`
- **核心文件结构**：
  ```text
  D:\SutureAI\WebPlatform\
  ├── app.py              # FastAPI 后端主服务（包含 CORS 跨域、任务管理与 REST API）
  ├── vlm_engine.py       # VLM 视频分析核心引擎（5 FPS 抽帧、时间窗口滑动分析、事件归类）
  ├── README.md           # 本说明文档
  ├── static/
  │   └── index.html      # 内置的可视化演示前端（带视频联动、重点回放、表格过滤）
  ├── uploads/            # 上传的视频源文件与持久化的分析结果 JSON
  └── temp_frames/        # 任务处理过程中的临时帧缓存（处理后自动清理）
  ```

---

## 🚀 2. 启动服务

### 依赖环境说明
- Python 环境已配置好 `fastapi`, `uvicorn`, `httpx`, `Pillow`
- 系统内置 FFmpeg/FFprobe: `C:\Users\28042\AppData\Local\hermes	oolsfmpeg-9.0.1-win32-x64infmpeg.exe`
- API Key: 读取系统环境变量 `HERMES_CUSTOM_INTERFACEAI_API_KEY`

### 启动命令
在终端或命令行中执行：
```bash
python -m uvicorn app:app --host 0.0.0.0 --port 8000
```
启动后：
- **API 基础地址**：`http://127.0.0.1:8000`
- **交互式 API 文档 (Swagger)**：`http://127.0.0.1:8000/docs`
- **内置演示前端界面**：`http://127.0.0.1:8000/`

---

## 📡 3. API 接口调用规范（供现有前端调用）

后端已默认开启 **CORS 跨域支持（`allow_origins=["*"]`）**，现有前端无论是运行在 `http://localhost:3000`、`http://localhost:5173` 还是其他端口，均可直接通过 Fetch / Axios 跨域调用。

### 接口一：提交视频进行分析（异步非阻塞）
- **接口路径**：`POST /api/v1/analyze-video`
- **请求方法**：`POST`
- **Content-Type**：`multipart/form-data`
- **请求参数**：
  | 字段名 | 类型 | 必填 | 说明 |
  |---|---|---|---|
  | `file` | File (Binary) | 是 | 缝合训练视频文件（支持 `.mp4`, `.mov`, `.avi` 等） |

- **成功响应示例** (HTTP 200)：
  ```json
  {
    "code": 200,
    "message": "Task created successfully",
    "task_id": "a1b2c3d4",
    "status_url": "/api/v1/tasks/a1b2c3d4"
  }
  ```

---

### 接口二：轮询任务进度与获取分析结果
- **接口路径**：`GET /api/v1/tasks/{task_id}`
- **请求方法**：`GET`
- **路径参数**：
  | 参数名 | 类型 | 说明 |
  |---|---|---|
  | `task_id` | string | 上一步获取到的任务 ID |

- **处理中响应示例**：
  ```json
  {
    "task_id": "a1b2c3d4",
    "status": "processing",
    "progress": 45,
    "message": "VLM 模型分析时序动作 [00:40 - 00:50]...",
    "video_url": "/uploads/a1b2c3d4_my_video.mp4",
    "filename": "my_video.mp4",
    "result": null
  }
  ```

- **处理完成响应示例**：
  ```json
  {
    "task_id": "a1b2c3d4",
    "status": "completed",
    "progress": 100,
    "message": "分析完成",
    "video_url": "/uploads/a1b2c3d4_my_video.mp4",
    "filename": "my_video.mp4",
    "result": {
      "video_duration": 304.4,
      "total_frames_extracted": 1522,
      "fps_rate": 5,
      "events": [
        {
          "time": "00:03",
          "time_sec": 3.0,
          "event": "左手拿错器械",
          "type": "问题",
          "description": "左手拿起剪刀，当前步骤要求使用镊子。",
          "is_key": true
        },
        {
          "time": "00:05",
          "time_sec": 5.0,
          "event": "更换器械",
          "type": "正常",
          "description": "左手放下剪刀，换成镊子。",
          "is_key": false
        },
        {
          "time": "00:17",
          "time_sec": 17.0,
          "event": "第一轮 · 第 1 次穿针尝试",
          "type": "正常",
          "description": "针尖靠近线头，开始对准。",
          "is_key": false
        },
        {
          "time": "00:26",
          "time_sec": 26.0,
          "event": "第 1 次穿针未成功",
          "type": "警告",
          "description": "线未穿过，操作者退回。",
          "is_key": true
        },
        {
          "time": "00:35",
          "time_sec": 35.0,
          "event": "穿针成功",
          "type": "正常",
          "description": "第 2 次尝试后，可见线已穿过针眼。",
          "is_key": true
        }
      ],
      "key_events": [
        {
          "time": "00:03",
          "time_sec": 3.0,
          "event": "左手拿错器械",
          "type": "问题",
          "description": "左手拿起剪刀，当前步骤要求使用镊子。",
          "is_key": true
        },
        {
          "time": "00:26",
          "time_sec": 26.0,
          "event": "第 1 次穿针未成功",
          "type": "警告",
          "description": "线未穿过，操作者退回。",
          "is_key": true
        },
        {
          "time": "00:35",
          "time_sec": 35.0,
          "event": "穿针成功",
          "type": "正常",
          "description": "第 2 次尝试后，可见线已穿过针眼。",
          "is_key": true
        }
      ]
    }
  }
  ```

---

## 💻 4. 前端对接集成代码示例

### JavaScript (Fetch / Vue / React)

```javascript
const API_BASE = "http://127.0.0.1:8000";

// 1. 上传视频文件并创建分析任务
async function uploadAndAnalyzeVideo(videoFile, onProgressUpdate) {
  const formData = new FormData();
  formData.append("file", videoFile);

  const res = await fetch(`${API_BASE}/api/v1/analyze-video`, {
    method: "POST",
    body: formData
  });
  const data = await res.json();
  const taskId = data.task_id;

  // 2. 轮询任务状态
  return new Promise((resolve, reject) => {
    const timer = setInterval(async () => {
      try {
        const statusRes = await fetch(`${API_BASE}/api/v1/tasks/${taskId}`);
        const taskData = await statusRes.json();

        if (onProgressUpdate) {
          onProgressUpdate(taskData.progress, taskData.message);
        }

        if (taskData.status === "completed") {
          clearInterval(timer);
          // 3. 拿到完整的视频播放相对URL与动作事件序列
          resolve({
            fullVideoUrl: `${API_BASE}${taskData.video_url}`,
            events: taskData.result.events,
            keyEvents: taskData.result.key_events
          });
        } else if (taskData.status === "failed") {
          clearInterval(timer);
          reject(new Error(taskData.message));
        }
      } catch (err) {
        clearInterval(timer);
        reject(err);
      }
    }, 2000); // 每2秒轮询一次
  });
}

// 4. 前端视频播放器联动跳转（核心交互）
function jumpToEventTime(videoElement, timeSec) {
  videoElement.currentTime = timeSec;
  videoElement.play();
}
```

---

## 📊 5. 数据字段对照表

| 字段名 | 类型 | 说明 |
|---|---|---|
| `time` | `string` | 格式 `MM:SS`，视频当前事件起点时间，用于表格展示 |
| `time_sec` | `number` | 秒数浮点数（如 `3.0`），用于控制 `<video>.currentTime = time_sec` 跳转 |
| `event` | `string` | 动作名称，标明轮次与尝试次数（如 `第一轮 · 第 1 次穿针尝试`、`使用剪刀剪线`） |
| `type` | `string` | 事件类型：只能为 `正常`、`警告`、`问题`，用于时间轴和徽章分类上色 |
| `description` | `string` | 画面说明，客观描述操作者器械与动作细节 |
| `is_key` | `boolean` | 是否为关键重点事件（用于顶部“重点回放”胶囊区快捷跳转） |
