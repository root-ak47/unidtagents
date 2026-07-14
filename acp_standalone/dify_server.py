# coding:utf-8
import os
import json
from fastapi import FastAPI, Request, Body
from sse_starlette.sse import ServerSentEvent, EventSourceResponse
from pydantic import BaseModel
import uvicorn
import logging
import traceback
from src.dialogue_management import DM
from configs.main_config import PORT_NUM


class InputData(BaseModel):
    point: str
    params: dict = {}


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


if __name__ == '__main__':
    uvicorn.run(app, host="0.0.0.0", port=PORT_NUM)
