# coding:utf-8
import requests
import json

import sys
sys.path.append("../")
from configs import LLM_ENGINE_CONFIG


class LlmEngine:
    def __init__(self, name):
        self.engine_name = name
        self.engine_config = LLM_ENGINE_CONFIG.get(self.engine_name, LLM_ENGINE_CONFIG["Qwen-14B-Chat"])

    def get_llm_res(self, query, if_print=False, temperature=0.7, do_sample=False):
        payload = {
            "model": self.engine_config["model"],
            "temperature": temperature,
            "top_k": 1,
            "do_sample": do_sample,
            "messages": [
                {"role": "system", "content": "You are a helpful assistant."},
                {"role": "user", "content": query}
            ],
            "stream": True,
            "max_tokens": 1024,
            "stop": ["<|endoftext|>", "<|im_start|>", "<|im_end|>"]
        }
        headers = {
            "Content-Type": "application/json",
            "Authorization": "Bearer sk-98b657fa45cf41598aa38c42c4aa3926"
        }
        response = requests.request("POST", self.engine_config["url"], headers=headers, json=payload, stream=True)
        whole_text = ""
        token_num = 0
        for chunk in response.iter_lines(chunk_size=1024):
            chunk = chunk.decode('UTF-8')
            if chunk and "data: [DONE]" not in chunk:
                delta = json.loads(chunk.replace("data:", ""))["choices"][0]["delta"]
                if "content" in delta:
                    cur_token = delta["content"]
                    token_num += 1
                    if if_print:
                        print(cur_token, end="", flush=True)
                    whole_text += cur_token
                    yield cur_token
        # return whole_text

    def to_dict(self):
        return {
            "engine_name": self.engine_name,
            "engine_config": self.engine_config,
        }

    @staticmethod
    def from_dict(data):
        llm_engine = LlmEngine(name=data["engine_name"])
        llm_engine.engine_config = data["engine_config"]
        return llm_engine


class GptEngine:
    def __init__(self, name):
        self.engine_name = name

    def get_gpt_res(self, query, if_print=False):
        url = "https://api.close2openai.com/v1/chat/completions"
        payload = {
            "model": self.engine_name,  # "gpt-4",
            # "model": "gpt-3.5-turbo",
            "temperature": 0,
            "messages": [{"role": "user", "content": query}],
            "stream": True
        }
        headers = {
            # "Content-Type": "application/json",
            "Authorization": "sk-xBE3GIfrRcdlNIsr3537250bEeD34c1aB7F98eF6B85aB7Ef",
        }
        response = requests.request("POST", url, headers=headers, json=payload, stream=True)
        whole_text = ""
        for chunk in response.iter_lines(chunk_size=1024):
            chunk = chunk.decode('UTF-8')
            if chunk and "data: [DONE]" not in chunk:
                delta = json.loads(chunk.replace("data: ", ""))["choices"][0]["delta"]
                if delta:
                    cur_token = delta["content"]
                    if if_print:
                        print(cur_token, end="", flush=True)
                    whole_text += cur_token
                    yield cur_token
        # return whole_text


if __name__ == "__main__":
    prompt = """
    请介绍一下通义千问大模型，需要包括开源优势，在任务型对话任务中的适配优势，推理速度优势等，400字左右。
    """
    engine = LlmEngine("Qwen-72B-Chat")
    x = engine.get_llm_res(query=prompt, if_print=True)
    print(x)
