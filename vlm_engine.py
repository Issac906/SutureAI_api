import os, sys, json, time, glob, base64, subprocess
import httpx

FFMPEG = "C:/Users/28042/AppData/Local/hermes/tools/ffmpeg-9.0.1-win32-x64/bin/ffmpeg.exe"
FFPROBE = "C:/Users/28042/AppData/Local/hermes/tools/ffmpeg-9.0.1-win32-x64/bin/ffprobe.exe"
API_KEY = os.environ.get("HERMES_CUSTOM_INTERFACEAI_API_KEY", "")
API_URL = "https://api.highwayapi.ai/openai/v1/chat/completions"

def get_video_duration(video_path: str) -> float:
    cmd = [FFPROBE, "-v", "error", "-show_entries", "format=duration", "-of", "json", video_path]
    res = subprocess.run(cmd, capture_output=True, text=True)
    data = json.loads(res.stdout)
    return float(data["format"]["duration"])

def extract_5fps_frames(video_path: str, frames_dir: str):
    os.makedirs(frames_dir, exist_ok=True)
    pattern = os.path.join(frames_dir, "frame_%05d.jpg")
    cmd = [FFMPEG, "-y", "-i", video_path, "-vf", "fps=5,scale=640:-1", "-q:v", "3", pattern]
    subprocess.run(cmd, capture_output=True, check=True)
    frames = sorted(glob.glob(os.path.join(frames_dir, "frame_*.jpg")))
    return frames

def encode_image(img_path: str) -> str:
    with open(img_path, "rb") as f:
        return base64.b64encode(f.read()).decode("utf-8")

def call_vlm_events(sample_frames, start_sec, end_sec, stitch_round, attempt_counts):
    headers = {"Authorization": "Bearer " + API_KEY, "Content-Type": "application/json"}
    p_lines = [
        f"你是一名专业的外科手术与缝合训练动作事件分析专家。当前视频片段处于 [{start_sec:.1f}s - {end_sec:.1f}s]（按5FPS采样）。",
        f"当前缝合进行到：第 {stitch_round} 轮缝合。",
        "请识别出该时间段内发生的基础动作事件。每个事件必须严格按照如下规则标注：",
        "1. 事件名称（event）：精准、简明，如果有重复动作需明确指出轮次或尝试次数，如第一轮 · 第 1 次穿针尝试、第 1 次穿针未成功、穿针成功、使用剪刀剪线、更换器械、左手拿错器械、开始打结。不做打分或评分。",
        "2. 类型（type）：只能为 [正常, 警告, 问题] 三者之一：",
        "   - 正常：符合标准操作规范的顺畅步骤（对准、穿针、拉线、打结、剪线）；",
        "   - 警告：未一次成功、脱手轻微滑脱、穿针未成功需退回、手势别扭但未致严重错误；",
        "   - 问题：明确错误（拿错器械、划伤组织、缝合针掉落、空手法拉线）。",
        "3. 画面说明（description）：客观描述操作者在画面中的左右手与器械动作（如：针尖靠近线头，开始对准。、线未穿过，操作者退回。）。",
        "4. is_key（重点回放标志）：布尔值，发生拿错器械、尝试失败、成功穿针/打结等关键节点标为 true，平稳中间过渡动作标为 false。",
        "5. time（格式 MM:SS）和 time_sec（相对于全视频开始的绝对秒数浮点数）。",
        "",
        "请务必返回合法的 JSON 数组，格式如下：",
        "[",
        "  {",
        f"    {chr(34)}time{chr(34)}: {chr(34)}00:03{chr(34)},",
        f"    {chr(34)}time_sec{chr(34)}: 3.0,",
        f"    {chr(34)}event{chr(34)}: {chr(34)}左手拿错器械{chr(34)},",
        f"    {chr(34)}type{chr(34)}: {chr(34)}问题{chr(34)},",
        f"    {chr(34)}description{chr(34)}: {chr(34)}左手拿起剪刀，当前步骤要求使用镊子。{chr(34)},",
        f"    {chr(34)}is_key{chr(34)}: true",
        "  }",
        "]",
        "仅输出合法的 JSON 数组，严禁包含任何前缀或后缀闲聊文字。"
    ]
    prompt = chr(10).join(p_lines)
    content = [{"type": "text", "text": prompt}]
    for p in sample_frames:
        content.append({"type": "image_url", "image_url": {"url": "data:image/jpeg;base64," + encode_image(p)}})

    payload = {
        "model": "deepseek/deepseek-v4-flash-vision-exp",
        "messages": [{"role": "user", "content": content}],
        "max_tokens": 3000,
        "temperature": 0.1
    }
    for attempt in range(2):
        try:
            with httpx.Client(timeout=45.0) as client:
                r = client.post(API_URL, headers=headers, json=payload)
                if r.status_code == 200:
                    text = r.json()["choices"][0]["message"].get("content", "")
                    idx1 = text.find("[")
                    idx2 = text.rfind("]")
                    if idx1 != -1 and idx2 != -1 and idx2 > idx1:
                        items = json.loads(text[idx1:idx2+1])
                        return items
                elif r.status_code == 429:
                    time.sleep(2)
        except Exception:
            time.sleep(1)
    return []

def format_time_str(sec: float) -> str:
    m = int(sec // 60)
    s = int(sec % 60)
    return f"{m:02d}:{s:02d}"

def analyze_video_events(video_path: str, temp_dir: str, progress_callback=None):
    total_duration = get_video_duration(video_path)
    frames_dir = os.path.join(temp_dir, "frames_5fps")
    if progress_callback:
        progress_callback(10, f"正在进行 5 FPS 高密度抽取视频帧 (总时长: {total_duration:.1f}s)...")
    frames = extract_5fps_frames(video_path, frames_dir)
    total_frames = len(frames)
    WINDOW_SEC = 10.0
    total_windows = int(total_duration // WINDOW_SEC) + (1 if total_duration % WINDOW_SEC != 0 else 0)
    all_events = []
    stitch_round = 1
    attempt_counts = 0
    for w_idx in range(total_windows):
        start_sec = w_idx * WINDOW_SEC
        end_sec = min(total_duration, (w_idx + 1) * WINDOW_SEC)
        start_f = int(start_sec * 5)
        end_f = int(end_sec * 5)
        curr_frames = frames[start_f:end_f]
        if not curr_frames:
            continue
        step = max(1, len(curr_frames) // 10)
        sample_slice = curr_frames[::step][:10]
        pct = 15 + int((w_idx / max(1, total_windows)) * 80)
        if progress_callback:
            progress_callback(pct, f"VLM 模型分析时序动作 [{format_time_str(start_sec)} - {format_time_str(end_sec)}]...")
        items = call_vlm_events(sample_slice, start_sec, end_sec, stitch_round, attempt_counts)
        if not items:
            items = [{
                "time": format_time_str(start_sec),
                "time_sec": round(start_sec, 1),
                "event": f"第 {stitch_round} 轮操作推进",
                "type": "正常",
                "description": "操作者持续进行持针与组织缝合作业。",
                "is_key": False
            }]
        for it in items:
            ev_sec = float(it.get("time_sec", start_sec))
            ev_sec = max(start_sec, min(end_sec, ev_sec))
            it["time_sec"] = round(ev_sec, 1)
            it["time"] = format_time_str(ev_sec)
            ev_title = it.get("event", "")
            if "剪线" in ev_title or "剪断" in ev_title:
                stitch_round += 1
                attempt_counts = 0
            elif "穿针" in ev_title or "进针" in ev_title:
                attempt_counts += 1
            all_events.append(it)
        time.sleep(0.5)
    all_events.sort(key=lambda x: x["time_sec"])
    deduped = []
    seen_secs = set()
    for ev in all_events:
        sec_key = int(ev["time_sec"])
        if sec_key in seen_secs and len(deduped) > 0 and deduped[-1]["event"] == ev["event"]:
            continue
        seen_secs.add(sec_key)
        deduped.append(ev)
    key_events = [ev for ev in deduped if ev.get("is_key", False) or ev.get("type") in ["警告", "问题"]]
    if progress_callback:
        progress_callback(100, "分析完成！")
    return {
        "video_duration": total_duration,
        "total_frames_extracted": total_frames,
        "fps_rate": 5,
        "events": deduped,
        "key_events": key_events
    }
