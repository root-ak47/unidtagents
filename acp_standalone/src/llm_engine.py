# coding:utf-8
import requests
import json


def get_llm_res(url, prompt, if_print=False):
    payload = {
        "model": "Qwen/Qwen-14B-Chat",
        "temperature": 0,
        "do_sample": True,
        "messages": [
            {"role": "system", "content": "You are a helpful assistant."},
            {"role": "user", "content": prompt}
        ],
        "stream": True,
        "max_tokens": 1024,
        "stop": ["<|endoftext|>", "<|im_start|>", "<|im_end|>"]
    }
    headers = {
        "Content-Type": "application/json"
    }
    response = requests.request("POST", url, headers=headers, json=payload, stream=True)
    whole_text = ""
    token_num = 0
    for chunk in response.iter_lines(chunk_size=1024):
        chunk = chunk.decode('UTF-8')
        if chunk and "data: [DONE]" not in chunk:
            delta = json.loads(chunk.replace("data: ", ""))["choices"][0]["delta"]
            if "content" in delta:
                cur_token = delta["content"]
                token_num += 1
                if if_print:
                    print(cur_token, end="", flush=True)
                whole_text += cur_token
    return whole_text

if __name__ == "__main__":
    prompt = """
    当前讨论主题为：会议室预定。
    提供以下几类意图名称与说明：
    greeting: 问好，包括你好等。
    inform: 提供当前对话主题所需的信息，包含会议室名字、参会人员、会议时间。
    chitchat: 闲聊，当前语句与讨论主题无关。
    请判断以下语句属于哪类意图，仅返回意图名称，不要返回其他内容：
    今天天气真不错！
    """
    res = get_llm_res(
        url="http://180.184.215.224:11121/v1/chat/completions",
        prompt=prompt,
        if_print=True
    )
