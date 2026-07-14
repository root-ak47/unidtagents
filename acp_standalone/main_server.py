# coding:utf-8
import os
import json
from fastapi import FastAPI, Request, Body, HTTPException
from fastapi.responses import StreamingResponse
from sse_starlette.sse import ServerSentEvent, EventSourceResponse
from typing import List, Dict
from fastapi.responses import JSONResponse
import time
import uvicorn
import logging
import traceback
from src.dialogue_management import DM
from configs.main_config import PORT_NUM


def get_logger(log_file):
    """获取日志信息"""
    logger = logging.getLogger(log_file)
    logger.setLevel(logging.DEBUG)
    fh = logging.FileHandler(log_file, encoding="utf-8")
    fh.setLevel(logging.DEBUG)
    ch = logging.StreamHandler()
    ch.setLevel(logging.INFO)
    formatter = logging.Formatter("%(asctime)s - %(name)s - %(levelname)s - %(message)s")
    ch.setFormatter(formatter)
    fh.setFormatter(formatter)
    logger.addHandler(ch)
    logger.addHandler(fh)
    return logger

# 创建log文件夹
log_dir = "./log"
log_file = "main_server.log"
if not os.path.exists(log_dir):
    os.makedirs(log_dir)
global logger
logger = get_logger(os.path.join(log_dir, log_file))

dm = DM()
app = FastAPI()
print("server started!")


@app.get('/get_scene_name')
def get_scene_name():
    print(f"调用 get_scene_name")
    logger.info(f"调用 get_scene_name")
    try:
        output = {
            "code": 200,
            "message": "success",
            "data": {
                "all_scene_name": list(dm.all_scene_info.all_scene.keys())
            }
        }
    except Exception as e:
        output = {
            "code": 500,
            "message": traceback.format_exc(),
            "data": {}
        }
    logger.info(f"Return: {output}")
    print(f"Return: {output}")
    return json.dumps(output, ensure_ascii=False)


@app.post('/end')
def end(session_id: str = Body("id0001", title="unique ID", embed=True)):
    params = {"session_id": session_id}
    print(f"end调用参数:{params}")
    logger.info(f"end调用参数:{params}")
    try:
        dm.end(session_id)
        output = {
            "code": 200,
            "message": "success"
        }
    except Exception as e:
        output = {
            "code": 500,
            "message": traceback.format_exc()
        }
    logger.info(f"Return: {output}")
    print(f"Return: {output}")
    return json.dumps(output, ensure_ascii=False)


@app.post('/start')
def start(session_id: str = Body("id0001", title="unique ID", embed=True),
          scene_name: str = Body("meeting_reserve", title="scene name", embed=True),
          user_id: str = Body("", title="user id", embed=True),
          user_name: str = Body("", title="user name", embed=True)):
    if scene_name == "get_premium":
        scene_name = "quotation"
    if scene_name == "unidt_gift":
        scene_name = "unidt_gift_pickup"
    if scene_name == "unidt_meeting_room":
        scene_name ="unidt_meeting_room_test"
    params = {"session_id": session_id, "scene_name": scene_name, "user_id": user_id, "user_name": user_name}
    print(f"start调用参数:{params}")
    logger.info(f"start调用参数:{params}")
    def generate():
        flag, if_end, resp = dm.start(**params)
        whole_response = ""
        for delta in resp:
            whole_response += delta
            out = {"success": flag, "if_end": if_end, "delta": delta, "response": whole_response}
            yield ServerSentEvent(json.dumps(out, ensure_ascii=False))
        logger.info(f"Return: {out}")
        print(f"Return: {out}")
    return EventSourceResponse(generate())


@app.post('/reply')
def reply(session_id: str = Body("id0001", title="unique ID", embed=True),
          query: str = Body("", title="user query", embed=True)):
    params = {"session_id": session_id, "query": query}
    print(f"reply调用参数:{params}")
    logger.info(f"reply调用参数:{params}")
    def generate():
        flag, if_end, resp = dm.reply(session_id, query)
        whole_response = ""
        for delta in resp:
            whole_response += delta
            out = {"success": flag, "if_end": if_end, "delta": delta, "response": whole_response}
            yield ServerSentEvent(json.dumps(out, ensure_ascii=False))
        logger.info(f"Return: {out}")
        print(f"Return: {out}")
    return EventSourceResponse(generate())

@app.post("/chat")
def chat(
    session_id: str = Body(..., title="会话ID"),
    query: str = Body(..., title="用户输入"),
    scene_name: str = Body("default", title="对话场景"),
    user_id: str = Body("", title="用户ID"),
    user_name: str = Body("", title="用户名"),
    stream: bool = Body(True)
):
    """
    统一大模型聊天接口：
    - 如果 session_id 不存在，则自动调用 start 初始化
        - 需要 scene_name、user_id、user_name（可选）
    - 否则只调用 reply
    - 支持流式输出（SSE）
    """
    params = {
        "session_id": session_id,
        "query": query,
        "scene_name": scene_name,
        "user_id": user_id,
        "user_name": user_name
    }
    print(f"chat调用参数:{params}")
    logger.info(f"chat调用参数:{params}")

    def generate():
        try:
            # 判断是否是新会话
            if not dm.has_session(session_id):
                # 自动修正scene名称（参考原/start中的逻辑）
                if scene_name == "get_premium":
                    real_scene = "quotation"
                elif scene_name == "unidt_gift":
                    real_scene = "unidt_gift_pickup"
                elif scene_name == "unidt_meeting_room":
                    real_scene = "unidt_meeting_room_test"
                else:
                    real_scene = scene_name

                # 调用 start 初始化
                flag_start, if_end_start, resp_start = dm.start(
                    session_id=session_id,
                    scene_name=real_scene,
                    user_id=user_id,
                    user_name=user_name
                )

                # 可选：把 welcome 语句也返回给客户端
                # for delta in resp_start:
                #     yield ServerSentEvent(json.dumps({"delta": delta}, ensure_ascii=False))

            # 不管是不是新会话，都执行 reply
            flag_reply, if_end_reply, resp_reply = dm.reply(session_id=session_id, query=query)

            whole_response = ""
            for delta in resp_reply:
                whole_response += delta
                out = {
                    "success": flag_reply,
                    "if_end": if_end_reply,
                    "delta": delta,
                    "response": whole_response
                }
                yield ServerSentEvent(json.dumps(out, ensure_ascii=False))

        except Exception as e:
            out = {
                "success": False,
                "if_end": True,
                "delta": "",
                "response": "",
                "error": str(e),
                "traceback": traceback.format_exc()
            }
            yield ServerSentEvent(json.dumps(out, ensure_ascii=False))

    return EventSourceResponse(generate())


# 示例模型到场景映射（可选）
MODEL_TO_SCENE_NAME = {
    "gpt-3.5-turbo": "default",
    "gpt-4": "premium_user",
    "meeting_bot": "unidt_meeting_room_test",
    "quotation_bot": "quotation",
}

@app.post("/v1/chat/completions")
async def openai_compatible_chat(
    request: Request,
    model: str = Body("default"),
    messages: List[Dict] = Body(...),
    stream: bool = Body(False),
    user: str = Body("", alias="user"),
):
    """
    兼容 OpenAI chat/completions 接口。

    所有自定义参数都通过 system 消息传入：
        {"session_id": "...", "user_id": "...", "user_name": "...", "scene_name": "..."}

    如果未提供，则使用默认值或 fallback。
    """
    # 提取用户 query
    query = ""
    for msg in reversed(messages):
        if msg.get("role") == "user":
            query = msg.get("content", "")
            break

    if not query:
        raise HTTPException(status_code=400, detail="没有找到有效的用户输入")

    # 默认参数
    parsed_params = {
        "session_id": None,
        "user_id": None,
        "user_name": None,
        "scene_name": None,
        "initial_history": None
    }

    # 查找 system 消息并尝试解析 JSON 参数
    for msg in messages:
        if msg.get("role") == "system":
            try:
                content = msg.get("content", "").strip()
                if content.startswith("{") and content.endswith("}"):
                    data = json.loads(content)
                    for key in parsed_params:
                        if key in data:
                            parsed_params[key] = data[key]
                    break  # 成功解析后停止查找
            except json.JSONDecodeError:
                continue  # 忽略无法解析的内容

    # 提取 scene_name（优先级：参数 > MODEL_TO_SCENE_NAME）
    scene_name = parsed_params["scene_name"] or MODEL_TO_SCENE_NAME.get(model, "default")

    # session_id 直接从参数中提取，不构造
    session_id = parsed_params["session_id"]

    # 用户信息
    user_id = parsed_params["user_id"] or user or "openai_compat"
    user_name = parsed_params["user_name"] or "OpenAIUser"

    # 外部传入的第一轮历史对话
    initial_history = parsed_params.get("initial_history")

    if (initial_history and
        isinstance(initial_history, list) and
        len(initial_history) == 1 and
        isinstance(initial_history[0], dict) and
        initial_history[0].get("user") == "" and
        initial_history[0].get("bot") == ""):
        initial_history = None

    print(f"[OpenAI Compatible] 解析参数: {parsed_params}")
    print(f"[OpenAI Compatible] 最终参数: session_id={session_id}, scene_name={scene_name}, user_id={user_id}")

    if scene_name == "get_premium":
        real_scene = "quotation"
    elif scene_name == "unidt_gift":
        real_scene = "unidt_gift_pickup"
    elif scene_name == "unidt_meeting_room":
        real_scene = "unidt_meeting_room_test"
    else:
        real_scene = scene_name

        # ------------------- 核心修改点 -------------------
        # 移除原有的 if/else 判断和对 dm.start() 的调用。
        # 所有请求，无论是第一轮还是后续轮次，都直接调用 dm.reply。
        # reply 方法将内部处理新会话的初始化。

    flag_reply, if_end_reply, resp_reply= dm.reply(
        session_id=session_id,
        query=query,
        # 传入初始化所需参数，供第一轮调用使用
        scene_name=real_scene,
        user_id=user_id,
        user_name=user_name,
        initial_history=initial_history
    )

    # === 流式输出逻辑===
    if stream:
        async def generate():
            whole_response = ""
            for delta in resp_reply:
                whole_response += delta
                chunk_data = {
                    "id": session_id,
                    "object": "chat.completion.chunk",
                    "created": int(time.time()),
                    "model": model,
                    "choices": [
                        {
                            "index": 0,
                            "delta": {"content": delta},
                            "finish_reason": None
                        }
                    ]
                }

                chunk_str = f"data: {json.dumps(chunk_data, ensure_ascii=False)}\n\n"
                # print(f"[DEBUG] Yielding: {repr(chunk_str)}")
                yield chunk_str

            if if_end_reply:
                print(f"[INFO] Session {session_id} 即将结束，调用 dm.end() 清理资源...")
                try:
                    dm.end(session_id=session_id)
                except Exception as e:
                    print(f"[ERROR] 结束 session {session_id} 时发生异常: {e}")

            # 最终结束信号
            final_chunk = {
                "id": session_id,
                "object": "chat.completion.chunk",
                "created": int(time.time()),
                "model": model,
                "choices": [
                    {
                        "index": 0,
                        "delta": {},
                        "finish_reason": "stop"
                    }
                ]
            }
            final_chunk_str = f"data: {json.dumps(final_chunk, ensure_ascii=False)}\n\n"
            # print(f"[DEBUG] Final data: {repr(final_chunk_str)}")
            yield final_chunk_str

        return StreamingResponse(generate(), media_type="text/event-stream", headers={"X-Accel-Buffering": "no"})

    # === 非流式输出逻辑 ===
    else:
        full_response = ""
        for delta in resp_reply:
            full_response += delta

        response_data = {
            "id": session_id,
            "object": "chat.completion",
            "created": int(time.time()),
            "model": model,
            "system_fingerprint": "your-system-id-here",
            "choices": [{
                "index": 0,
                "message": {
                    "role": "assistant",
                    "content": full_response
                },
                "finish_reason": "stop"
            }]
        }

        return JSONResponse(content=response_data)


if __name__ == '__main__':
    uvicorn.run(app, host="0.0.0.0", port=PORT_NUM)
