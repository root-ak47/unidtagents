#!/usr/bin/env python
# -*- coding: utf-8 -*-
# @Time    : 2024/3/14 10:19
# @Author  : wanghaoran
# @File    : test_api.py
import requests
import json
import sys
sys.path.append("../")
from schema.kb import RAG_KB


def get_response(question, context):
    prompt = """
    You are a powerful text-to-SQL model. Your job is to answer questions about a database. You are given a question and context regarding one or more tables.
    You must output the SQL query that answers the question.
    ### Input:
    {}
    ### Context:
    {}
    ### Response:
    """.format(question, context)
    # url = "http://180.184.215.224:11120/v1/chat/completions"  # 7B
    url = "http://180.184.215.224:11122/v1/chat/completions"    # 13B
    payload = {
          "model": "",
          "messages": [
            {
              "role": "user",
              "content": prompt
            }
          ],
          "tools": [],
          "do_sample": True,
          "temperature": 0,
          "top_p": 0,
          "n": 1,
          "max_tokens": 0,
          "stream": True
        }
    headers = {
        "Content-Type": "application/json"
    }
    response = requests.request(
        "POST",
        url,
        headers=headers,
        json=payload,
        stream=True,
        timeout=20
        )
    whole_text = ""
    for chunk in response.iter_lines(chunk_size=1024):
        chunk = chunk.decode('UTF-8')
        # print(chunk)
        if chunk and "data: " in chunk and "[DONE]" not in chunk:
            delta = json.loads(chunk.replace("data: ", ""))
            delta = delta["choices"][0]["delta"]
            if "content" in delta:
                whole_text += delta["content"]
                yield delta["content"]


if __name__ == "__main__":
    question = '查找2024年1月31日以后创建的项目名称及其包含的知识库'
    # context = 'PRAGMA foreign_keys = ON;CREATE TABLE "architect" ("id" text,"name" text,"nationality" text,"gender" text,primary key("id"));CREATE TABLE "bridge" ("architect_id" int,"id" int,"name" text,"location" text,"length_meters" real,"length_feet" real,primary key("id"),foreign key ("architect_id" ) references `architect`("id"));CREATE TABLE "mill" ("architect_id" int,"id" int,"location" text,"name" text,"type" text,"built_year" int,"notes" text,primary key ("id"),foreign key ("architect_id" ) references `architect`("id"));'
    context = RAG_KB

    resp = get_response(question, context)
    for idx, i in enumerate(resp):
        print(i, end="", flush=True)
