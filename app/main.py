"""
FastAPI 后端入口 —— 提供 API 接口
/api/crawl      - 爬取并构建知识库
/api/ask        - 用户提问接口
/api/clear_db   - 清空向量库
/api/login      - 用户登录
/api/users      - 账号管理（admin）
/api/upload     - 上传文档构建知识库（admin）
/api/schedule   - 定时爬虫配置（admin）
"""
import secrets
import os
from fastapi import FastAPI, Request, UploadFile, File
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse
from pydantic import BaseModel
from app.config import HOST, PORT
from app.core.crawler import crawl
from app.core.chunker import semantic_chunk
from app.core.question_generator import generate_questions_for_chunks
from app.core.vector_store import store_chunks, clear_collection, get_collection_count, get_all_vectors
from app.core.rag_pipeline import ask
from app.core.database import verify_user, get_all_users, create_user, delete_user, save_conversation, get_conversations, get_all_conversations, delete_conversation, get_crawl_schedule, update_crawl_schedule, update_crawl_last_run, get_all_sensitive_words, add_alert, get_user_alert_count, get_all_alerts, freeze_user, unfreeze_user, get_users_with_alert_counts, create_session, get_sessions_by_user, get_session_by_id, update_session_title, delete_session, get_conversations_by_session
from app.core.document_parser import parse_document, save_upload_file

from apscheduler.schedulers.background import BackgroundScheduler
from apscheduler.triggers.interval import IntervalTrigger
import logging

logging.basicConfig()
logging.getLogger('apscheduler').setLevel(logging.INFO)

app = FastAPI(title="RAG 智能问答系统", version="1.0.0")

app.mount("/static", StaticFiles(directory="static"), name="static")

active_sessions = {}
scheduler = BackgroundScheduler(timezone="Asia/Shanghai")


def scheduled_crawl():
    """定时爬虫任务"""
    try:
        print("=" * 50)
        print("[定时爬虫] 开始执行...")
        
        crawl_result = crawl()
        
        with open("content.txt", "r", encoding="utf-8") as f:
            full_text = f.read()
        
        if not full_text.strip():
            print("[定时爬虫] 爬取内容为空")
            return
        
        chunks = semantic_chunk(full_text)
        chunk_data = generate_questions_for_chunks(chunks)
        vector_count = store_chunks(chunk_data)
        
        update_crawl_last_run()
        
        print(f"[定时爬虫] 完成！共 {vector_count} 条向量记录")
    except Exception as e:
        print(f"[定时爬虫] 失败: {str(e)}")


def start_scheduler():
    """启动定时任务"""
    schedule = get_crawl_schedule()
    if schedule and schedule.get("enabled"):
        interval_days = schedule.get("interval_days", 30)
        scheduler.add_job(
            scheduled_crawl,
            trigger=IntervalTrigger(days=interval_days),
            id="crawl_job",
            replace_existing=True
        )
        print(f"[定时爬虫] 已启动，每 {interval_days} 天执行一次")
    scheduler.start()


def update_scheduler(interval_days: int, enabled: bool):
    """更新定时任务配置"""
    if scheduler.get_job("crawl_job"):
        scheduler.remove_job("crawl_job")
    
    if enabled:
        scheduler.add_job(
            scheduled_crawl,
            trigger=IntervalTrigger(days=interval_days),
            id="crawl_job",
            replace_existing=True
        )
        print(f"[定时爬虫] 已更新，每 {interval_days} 天执行一次")
    else:
        print("[定时爬虫] 已禁用")


def get_current_user(request: Request):
    token = request.cookies.get("token") or request.headers.get("Authorization", "").replace("Bearer ", "")
    if token in active_sessions:
        return active_sessions[token]
    return None


def check_sensitive_words(text: str):
    sensitive_words = get_all_sensitive_words()
    matched = [word for word in sensitive_words if word in text]
    return matched


def verify_user_with_freeze(username: str, password: str):
    import pymysql
    from app.config import MYSQL_HOST, MYSQL_PORT, MYSQL_USER, MYSQL_PASSWORD, MYSQL_DATABASE
    import bcrypt
    
    conn = pymysql.connect(
        host=MYSQL_HOST,
        port=MYSQL_PORT,
        user=MYSQL_USER,
        password=MYSQL_PASSWORD,
        database=MYSQL_DATABASE,
        charset="utf8mb4",
        cursorclass=pymysql.cursors.DictCursor,
    )
    try:
        with conn.cursor() as cursor:
            cursor.execute("SELECT id, username, password_hash, role, frozen FROM users WHERE username=%s", (username,))
            user = cursor.fetchone()
            if not user:
                return None, "用户不存在"
            if user["frozen"] == 1:
                return None, "账号已被冻结"
            if bcrypt.checkpw(password.encode("utf-8"), user["password_hash"].encode("utf-8")):
                return {"id": user["id"], "username": user["username"], "role": user["role"]}, None
            return None, "密码错误"
    finally:
        conn.close()


ALERT_LIMIT = 3


class AskRequest(BaseModel):
    question: str
    session_id: int = None


class LoginRequest(BaseModel):
    username: str
    password: str


class CreateUserRequest(BaseModel):
    username: str
    password: str


class ScheduleRequest(BaseModel):
    interval_days: int
    enabled: bool


@app.get("/favicon.ico")
async def favicon():
    return FileResponse("static/index.html", status_code=204)


@app.get("/")
async def root():
    return FileResponse("static/index.html")


@app.post("/api/login")
async def api_login(request: LoginRequest):
    user, error = verify_user_with_freeze(request.username, request.password)
    if not user:
        return {"status": "error", "message": error}
    token = secrets.token_hex(32)
    active_sessions[token] = user
    from fastapi.responses import JSONResponse
    resp = JSONResponse({"status": "success", "data": {"username": user["username"], "role": user["role"]}})
    resp.set_cookie("token", token, httponly=True, max_age=86400)
    return resp


@app.post("/api/logout")
async def api_logout(request: Request):
    token = request.cookies.get("token") or request.headers.get("Authorization", "").replace("Bearer ", "")
    active_sessions.pop(token, None)
    from fastapi.responses import JSONResponse
    resp = JSONResponse({"status": "success", "message": "已退出登录"})
    resp.delete_cookie("token")
    return resp


@app.get("/api/me")
async def api_me(request: Request):
    user = get_current_user(request)
    if not user:
        return {"status": "error", "message": "未登录"}
    return {"status": "success", "data": {"username": user["username"], "role": user["role"]}}


@app.get("/api/users")
async def api_list_users(request: Request):
    user = get_current_user(request)
    if not user:
        return {"status": "error", "message": "未登录"}
    if user["role"] != "admin":
        return {"status": "error", "message": "权限不足，仅管理员可查看用户列表"}
    users = get_all_users()
    return {"status": "success", "data": users}


@app.post("/api/users")
async def api_create_user(request: Request, body: CreateUserRequest):
    user = get_current_user(request)
    if not user:
        return {"status": "error", "message": "未登录"}
    if user["role"] != "admin":
        return {"status": "error", "message": "权限不足，仅管理员可创建账号"}
    if not body.username.strip() or not body.password.strip():
        return {"status": "error", "message": "用户名和密码不能为空"}
    ok = create_user(body.username.strip(), body.password.strip())
    if not ok:
        return {"status": "error", "message": "用户名已存在"}
    return {"status": "success", "message": "账号创建成功"}


@app.delete("/api/users/{username}")
async def api_delete_user(request: Request, username: str):
    user = get_current_user(request)
    if not user:
        return {"status": "error", "message": "未登录"}
    if user["role"] != "admin":
        return {"status": "error", "message": "权限不足，仅管理员可删除账号"}
    ok = delete_user(username)
    if not ok:
        return {"status": "error", "message": "删除失败，用户不存在或为管理员账号"}
    return {"status": "success", "message": "账号已删除"}


@app.get("/api/vectors/visualize")
async def api_visualize_vectors(request: Request):
    user = get_current_user(request)
    if not user:
        return {"status": "error", "message": "未登录"}
    if user["role"] != "admin":
        return {"status": "error", "message": "权限不足，仅管理员可访问"}

    try:
        vectors = get_all_vectors()
        if not vectors:
            return {"status": "error", "message": "向量数据库为空，请先构建知识库"}

        import numpy as np
        from sklearn.manifold import TSNE

        embeddings = np.array([v["embedding"] for v in vectors])
        n_samples = len(embeddings)
        perplexity = min(30, max(2, n_samples - 1))

        tsne = TSNE(n_components=2, perplexity=perplexity, random_state=42, max_iter=1000)
        coords = tsne.fit_transform(embeddings)

        x_min, x_max = coords[:, 0].min(), coords[:, 0].max()
        y_min, y_max = coords[:, 1].min(), coords[:, 1].max()
        x_range = x_max - x_min if x_max != x_min else 1
        y_range = y_max - y_min if y_max != y_min else 1
        coords[:, 0] = (coords[:, 0] - x_min) / x_range * 100
        coords[:, 1] = (coords[:, 1] - y_min) / y_range * 100

        points = []
        for i, v in enumerate(vectors):
            points.append({
                "x": round(float(coords[i][0]), 2),
                "y": round(float(coords[i][1]), 2),
                "question": v["document"],
                "source": v["source_text"][:200],
            })

        return {"status": "success", "data": {"points": points, "total": len(points)}}
    except Exception as e:
        return {"status": "error", "message": str(e)}


@app.post("/api/upload")
async def api_upload_document(request: Request, file: UploadFile = File(...)):
    user = get_current_user(request)
    if not user:
        return {"status": "error", "message": "未登录"}
    if user["role"] != "admin":
        return {"status": "error", "message": "权限不足，仅管理员可上传文档"}

    ext = os.path.splitext(file.filename)[1].lower()
    if ext not in (".doc", ".docx", ".pdf"):
        return {"status": "error", "message": "仅支持 doc、docx、pdf 格式文件"}

    tmp_path = None
    try:
        print("=" * 50)
        print(f"[文档上传] 收到文件: {file.filename}")
        tmp_path = save_upload_file(file)

        print("=" * 50)
        print("[文档上传] 解析文档内容...")
        full_text = parse_document(tmp_path)

        if not full_text.strip():
            return {"status": "error", "message": "文档内容为空"}

        print(f"[文档上传] 解析完成，共 {len(full_text)} 字符")

        print("=" * 50)
        print("[文档上传] 语义分块")
        chunks = semantic_chunk(full_text)

        print("=" * 50)
        print("[文档上传] 生成问题")
        chunk_data = generate_questions_for_chunks(chunks)

        print("=" * 50)
        print("[文档上传] 向量入库")
        vector_count = store_chunks(chunk_data)

        print("=" * 50)
        print(f"[文档上传] 完成！共 {vector_count} 条向量记录")

        return {
            "status": "success",
            "message": "文档处理完成",
            "data": {
                "filename": file.filename,
                "chars": len(full_text),
                "chunks": len(chunks),
                "vectors": vector_count,
            },
        }
    except ValueError as e:
        return {"status": "error", "message": str(e)}
    except Exception as e:
        return {"status": "error", "message": str(e)}
    finally:
        if tmp_path and os.path.exists(tmp_path):
            os.unlink(tmp_path)


@app.post("/api/crawl")
async def api_crawl():
    try:
        print("=" * 50)
        print("[流程] 第1步: 爬取网站数据")
        crawl_result = crawl()

        print("=" * 50)
        print("[流程] 第2步: 语义分块")
        with open("content.txt", "r", encoding="utf-8") as f:
            full_text = f.read()

        if not full_text.strip():
            return {"status": "error", "message": "爬取内容为空"}

        chunks = semantic_chunk(full_text)

        print("=" * 50)
        print("[流程] 第3步: 生成问题")
        chunk_data = generate_questions_for_chunks(chunks)

        print("=" * 50)
        print("[流程] 第4步: 向量入库")
        vector_count = store_chunks(chunk_data)

        print("=" * 50)
        print(f"[流程] 知识库构建完成！共 {vector_count} 条向量记录")

        return {
            "status": "success",
            "message": "知识库构建完成",
            "data": {
                "crawl_pages": crawl_result["pages"],
                "crawl_chars": crawl_result["chars"],
                "chunks": len(chunks),
                "vectors": vector_count,
            },
        }
    except Exception as e:
        return {"status": "error", "message": str(e)}


@app.post("/api/ask")
async def api_ask(request: Request, body: AskRequest):
    if not body.question.strip():
        return {"status": "error", "message": "问题不能为空"}

    user = get_current_user(request)

    if user:
        matched_words = check_sensitive_words(body.question)
        if matched_words:
            alert_count = get_user_alert_count(user["id"]) + 1
            add_alert(user["id"], body.question, ",".join(matched_words))
            
            if alert_count >= ALERT_LIMIT:
                freeze_user(user["id"])
                return {"status": "error", "message": f"您的账号已被冻结，原因：使用敏感词。预警次数：{alert_count}"}
            
            return {"status": "error", "message": f"您的提问包含敏感词，已触发预警 ({alert_count}/{ALERT_LIMIT})"}

    try:
        history = []
        current_session_id = body.session_id
        
        if current_session_id and user:
            convs = get_conversations_by_session(current_session_id)
            history = [{"question": c["question"], "answer": c["answer"]} for c in convs]
        
        result = ask(body.question, history)

        if user:
            try:
                sources_str = "\n---\n".join(result.get("sources", []))
                save_conversation(user["id"], body.question, result.get("answer", ""), sources_str, current_session_id)
            except Exception:
                pass

        return {"status": "success", "data": result, "session_id": current_session_id}
    except Exception as e:
        return {"status": "error", "message": str(e)}


@app.get("/api/conversations")
async def api_list_conversations(request: Request):
    user = get_current_user(request)
    if not user:
        return {"status": "error", "message": "未登录"}

    if user["role"] == "admin":
        data = get_all_conversations(limit=100)
    else:
        data = get_conversations(user["id"], limit=50)

    return {"status": "success", "data": data}


@app.delete("/api/conversations/{conv_id}")
async def api_delete_conversation(request: Request, conv_id: int):
    user = get_current_user(request)
    if not user:
        return {"status": "error", "message": "未登录"}

    ok = delete_conversation(conv_id, user_id=user["id"] if user["role"] != "admin" else None)
    if ok:
        return {"status": "success", "message": "已删除"}
    return {"status": "error", "message": "删除失败"}


@app.post("/api/clear_db")
async def api_clear_db():
    try:
        success = clear_collection()
        if success:
            return {"status": "success", "message": "向量数据库已清空"}
        else:
            return {"status": "error", "message": "清空失败"}
    except Exception as e:
        return {"status": "error", "message": str(e)}


@app.get("/api/status")
async def api_status():
    count = get_collection_count()
    return {
        "status": "success",
        "data": {
            "vector_count": count,
            "message": f"知识库中共有 {count} 条向量记录" if count > 0 else "知识库为空，请先构建知识库",
        },
    }


@app.get("/api/schedule")
async def api_get_schedule(request: Request):
    user = get_current_user(request)
    if not user:
        return {"status": "error", "message": "未登录"}
    if user["role"] != "admin":
        return {"status": "error", "message": "权限不足，仅管理员可访问"}
    
    schedule = get_crawl_schedule()
    if schedule:
        return {"status": "success", "data": schedule}
    return {"status": "error", "message": "获取定时任务配置失败"}


@app.post("/api/schedule")
async def api_set_schedule(request: Request, body: ScheduleRequest):
    user = get_current_user(request)
    if not user:
        return {"status": "error", "message": "未登录"}
    if user["role"] != "admin":
        return {"status": "error", "message": "权限不足，仅管理员可配置"}
    
    if body.interval_days < 1:
        return {"status": "error", "message": "间隔天数不能小于1"}
    
    ok = update_crawl_schedule(body.interval_days, body.enabled)
    if ok:
        update_scheduler(body.interval_days, body.enabled)
        return {"status": "success", "message": "定时爬虫配置已更新", "data": {"interval_days": body.interval_days, "enabled": body.enabled}}
    return {"status": "error", "message": "更新失败"}


@app.get("/api/alerts")
async def api_list_alerts(request: Request, user_id: int = None):
    user = get_current_user(request)
    if not user:
        return {"status": "error", "message": "未登录"}
    if user["role"] != "admin":
        return {"status": "error", "message": "权限不足，仅管理员可查看预警记录"}
    
    if user_id:
        alerts = get_user_alerts(user_id, limit=100)
    else:
        alerts = get_all_alerts(limit=100)
    return {"status": "success", "data": alerts}


@app.get("/api/users/alerts")
async def api_users_with_alerts(request: Request):
    user = get_current_user(request)
    if not user:
        return {"status": "error", "message": "未登录"}
    if user["role"] != "admin":
        return {"status": "error", "message": "权限不足，仅管理员可查看"}
    
    users = get_users_with_alert_counts()
    return {"status": "success", "data": users}


@app.post("/api/users/{user_id}/unfreeze")
async def api_unfreeze_user(request: Request, user_id: int):
    user = get_current_user(request)
    if not user:
        return {"status": "error", "message": "未登录"}
    if user["role"] != "admin":
        return {"status": "error", "message": "权限不足，仅管理员可解封账号"}
    
    ok = unfreeze_user(user_id)
    if ok:
        return {"status": "success", "message": "账号已解封"}
    return {"status": "error", "message": "解封失败，用户不存在"}


@app.post("/api/sessions")
async def api_create_session(request: Request):
    user = get_current_user(request)
    if not user:
        return {"status": "error", "message": "未登录"}
    
    session_id = create_session(user["id"])
    return {"status": "success", "data": {"session_id": session_id}}


@app.get("/api/sessions")
async def api_list_sessions(request: Request):
    user = get_current_user(request)
    if not user:
        return {"status": "error", "message": "未登录"}
    
    sessions = get_sessions_by_user(user["id"])
    return {"status": "success", "data": sessions}


@app.get("/api/sessions/{session_id}")
async def api_get_session(request: Request, session_id: int):
    user = get_current_user(request)
    if not user:
        return {"status": "error", "message": "未登录"}
    
    session = get_session_by_id(session_id)
    if not session:
        return {"status": "error", "message": "会话不存在"}
    if session["user_id"] != user["id"] and user["role"] != "admin":
        return {"status": "error", "message": "权限不足"}
    
    convs = get_conversations_by_session(session_id)
    return {"status": "success", "data": {"session": session, "messages": convs}}


@app.put("/api/sessions/{session_id}")
async def api_update_session(request: Request, session_id: int):
    user = get_current_user(request)
    if not user:
        return {"status": "error", "message": "未登录"}
    
    session = get_session_by_id(session_id)
    if not session:
        return {"status": "error", "message": "会话不存在"}
    if session["user_id"] != user["id"] and user["role"] != "admin":
        return {"status": "error", "message": "权限不足"}
    
    try:
        body = await request.json()
        title = body.get("title")
        if title:
            update_session_title(session_id, title)
            return {"status": "success", "message": "会话标题已更新"}
        return {"status": "error", "message": "缺少标题"}
    except Exception:
        return {"status": "error", "message": "请求格式错误"}


@app.delete("/api/sessions/{session_id}")
async def api_delete_session(request: Request, session_id: int):
    user = get_current_user(request)
    if not user:
        return {"status": "error", "message": "未登录"}
    
    session = get_session_by_id(session_id)
    if not session:
        return {"status": "error", "message": "会话不存在"}
    if session["user_id"] != user["id"] and user["role"] != "admin":
        return {"status": "error", "message": "权限不足"}
    
    ok = delete_session(session_id)
    if ok:
        return {"status": "success", "message": "会话已删除"}
    return {"status": "error", "message": "删除失败"}


if __name__ == "__main__":
    start_scheduler()
    import uvicorn
    uvicorn.run(app, host=HOST, port=PORT)
