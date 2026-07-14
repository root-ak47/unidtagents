import requests
import json
import time

url = " http://121.46.237.139:18691/"


def get_api_res(endpoint, **kwargs):
    """
    Get streaming response from corresponding APIs.
    :param endpoint: endpoint
    :param kwargs: payload
    :return:
    """
    headers = {
        "Content-Type": "application/json"
    }

    payload = json.dumps(kwargs)

    response = requests.request("POST", f"{url}{endpoint}", headers=headers, data=payload, stream=True)

    whole_text = ""
    for chunk in response.iter_lines(chunk_size=1024):
        chunk = chunk.decode("UTF-8")
        if chunk and "data: " in chunk and "data: [DONE]" not in chunk:
            delta = json.loads(chunk.replace("data: ", ""))["delta"]
            end_flag = json.loads(chunk.replace("data: ", ""))["if_end"]
            whole_text += delta
            yield end_flag, delta


def test(session_id, scene_name):
    """
    Dialogue interation via API calling.
    :param session_id: dialogue session id
    :param scene_name: dialogue scene name
    :return:
    """
    ## Start session
    print("Bot:")
    session_config = {
        "session_id": session_id,
        "scene_name": scene_name,
    }
    resp = get_api_res(endpoint="start", **session_config)
    for idx, i in enumerate(resp):
        print(i[1], end="", flush=True)

    ## Get responses
    print()
    while True:
        user_query = input("User:")
        query = {
            "session_id": session_id,
            "query": user_query
        }
        t0 = time.time()
        resp = get_api_res(endpoint="reply", **query)
        print("Bot:")
        for idx, i in enumerate(resp):
            if idx == 0:
                print(f"^^^^^^等待时间为{time.time() - t0}^^^^^^^")
            print(i[1], end="", flush=True)
        if_end = i[0]

        print()
        if if_end:
            break
    print("###流程结束###")


if __name__ == "__main__":
    ## Determine session id & scene name for testing
    test_session_id = "122624000"
    ## Determine FWD get premium value scenario
    test_scene_name = "get_premium"

    test(session_id=test_session_id, scene_name=test_scene_name)
