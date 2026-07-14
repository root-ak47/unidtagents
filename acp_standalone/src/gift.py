import os
import pandas as pd
import requests
import json
import imgkit
import uuid
from datetime import datetime
from dateutil.relativedelta import relativedelta
import time
import urllib.request

from utils.common_utils import parse_integer, round_corners
from configs import TMP_PATH
from configs import CSS_PATH
from configs import URL_PREFIX
from .gift_utils import generate_gift_html
from .tos_utils import TosClient
from utils.common_utils import dataframe_to_markdown

tos_client = TosClient()

IMAGE_CACHE_DIR = os.path.join(TMP_PATH, "gift_images")
if not os.path.exists(IMAGE_CACHE_DIR):
    os.makedirs(IMAGE_CACHE_DIR)


class HTTPRequestError(Exception):
    pass


def _cache_image(image_url):
    """
    下载并缓存图片（如果本地不存在），返回本地文件路径。
    """
    if not image_url or not isinstance(image_url, str):
        return ""
    try:
        path = urllib.parse.urlparse(image_url).path
        file_name = os.path.basename(path)

        if not file_name:
            query = urllib.parse.parse_qs(urllib.parse.urlparse(image_url).query)
            if 'fname' in query:
                file_name = query['fname'][0]
            else:  # 如果还是没有，就用uuid生成一个
                file_name = f"{uuid.uuid4()}.jpg"

        local_path = os.path.join(IMAGE_CACHE_DIR, file_name)

        if not os.path.exists(local_path):
            print(f"--- Caching image: {image_url} -> {local_path} ---")
            # 使用带有User-Agent的请求头，模拟浏览器访问，防止被部分服务器拒绝
            req = urllib.request.Request(image_url, headers={'User-Agent': 'Mozilla/5.0'})
            with urllib.request.urlopen(req) as response, open(local_path, 'wb') as out_file:
                out_file.write(response.read())

        return os.path.abspath(local_path)
    except Exception as e:
        print(f"--- Image caching failed for {image_url}: {e} ---")
        return image_url


def get_all_gifts(price_max=99999, price_min=0, stock_min=0):
    url = f"https://{URL_PREFIX}.unidt.com//agent-service/gift/list"
    payload = json.dumps({
      "priceMax": price_max,
      "priceMin": price_min,
      "stockMin": stock_min,
      "statusList": [1]
    })
    headers = {'Content-Type': 'application/json'}

    try:
        response = requests.request("POST", url, headers=headers, data=payload)
    except Exception as e:
        raise e
    try:
        res = response.json()
    except Exception:
        error_message = f"Request failed with status {response.status_code}: {response.text}"
        raise HTTPRequestError(error_message)

    if res["code"] != 200:
        raise HTTPRequestError(f"获取当前礼品信息时发生错误: {res['msg']}")

    for item in res["resultObj"]:
        if item.get('images') and item['images'][0]:
            # 将原始的URL替换为缓存后的本地文件路径
            item['images'][0] = _cache_image(item['images'][0])
            print(item["images"][0])

    return res

def get_gift_id(user_id="", user_name=""):
    gift_id_map = {}
    gift_category_map = {}
    try:
        res = get_all_gifts()
    except Exception as e:
        raise e

    gift_ids, gift_name, gift_category, gift_image, gift_stock, gift_price = [], [], [], [], [], []

    for item in res["resultObj"]:
        if user_id != "michael.xuan@unidt.com" and "宣老师专用" in item["giftName"]:
            continue
        # gift_id_map[item["giftName"]] = item["id"]
        # gift_category_map[item["giftName"]] = item["giftCategory"]

        gift_ids.append(item["id"])
        gift_name.append(item["giftName"])
        gift_category.append(item["giftCategory"])
        gift_price.append(item["price"] / 100)
        gift_stock.append(item["stockNum"])

    df = pd.DataFrame.from_dict(
        {
            "id": gift_ids,
            "礼品": gift_name,
            "类别": gift_category,
            "价格": gift_price,
            "库存": gift_stock
        }
    )

    df = df.sort_values(by=['类别', "价格"], ascending=False)

    for name, gift_id, category in zip(df["礼品"], df["id"], df["类别"]):
        gift_id_map[name] = gift_id
        gift_category_map[name] = category
    print("===========gift init===========")
    print("gift categories: ", gift_category_map)
    print("gift id: ", gift_id_map)

    return {
        "gift_id_map": gift_id_map,
        "gift_category_map": gift_category_map,
        "gift_table": dataframe_to_markdown(df[["礼品", "类别", "价格", "库存"]])
    }

def get_zero_quantity_gifts(gift_name_list, gift_number_list):
    if not gift_name_list:
        gift_name_list = []
    if not gift_number_list:
        gift_number_list = []
    # 检查输入是否为列表以及长度是否相等
    if not isinstance(gift_name_list, list) or not isinstance(gift_number_list, list):
        raise ValueError("Both inputs should be lists.")
    if len(gift_name_list) != len(gift_number_list):
        raise ValueError("The length of gift_name_list and gift_number_list must be equal.")

    # 创建一个空列表用于存储数量为0的礼物名称
    zero_quantity_gifts = []

    # 遍历两个列表，找出数量为0的礼物，并将其名称添加到结果列表中
    for name, number in zip(gift_name_list, gift_number_list):
        if number in [0, "0"]:
            zero_quantity_gifts.append(name)

    return zero_quantity_gifts


def get_uncleared_gifts(gift_name_list, gift_number_list, gift_category_map):
    if not gift_name_list:
        gift_name_list = []
    if not gift_number_list:
        gift_number_list = []
    # 检查输入是否为列表以及长度是否相等
    if not isinstance(gift_name_list, list) or not isinstance(gift_number_list, list):
        raise ValueError("Both inputs should be lists.")
    if len(gift_name_list) != len(gift_number_list):
        raise ValueError("The length of gift_name_list and gift_number_list must be equal.")

    category_list = list(set(gift_category_map.values()))

    zero_quantity_gifts = []
    uncleared_gifts = []

    # 遍历两个列表，找出数量为0的礼物，并将其名称添加到结果列表中
    for name, number in zip(gift_name_list, gift_number_list):
        if number in [0, "0"] and name not in category_list:
            zero_quantity_gifts.append(name)
        if name in category_list:
            uncleared_gifts.append(name)

    return zero_quantity_gifts, uncleared_gifts


def get_filtered_gift(gift_category_map, user_id="", user_name="", **kwargs):
    gift_name_list = kwargs.get("gift_name_list", [])
    category_list, item_list = [], []
    if gift_name_list:
        category_list = [gift_category_map[x] for x in gift_name_list if x in gift_category_map and gift_category_map[x]]
        item_list = [x for x in gift_name_list if x in gift_category_map and not gift_category_map[x]]
    print("category: ", category_list)
    try:
        res = get_all_gifts()
    except Exception as e:
        raise e

    gift_name, gift_category, gift_image, gift_stock, gift_price = [], [], [], [], []

    # for item in res["resultObj"]:
    #     if item["giftName"] not in ["数字人007aiyue"] and item['images'] and not item['images'][0].startswith("data:"):
    #         gift_name.append(item["giftName"])
    #         gift_image.append(f"![]({item['images'][0]})") if item['images'] else gift_image.append("无")
    #         gift_price.append(item["price"] / 100)
    #         gift_stock.append(item["stockNum"])

    for item in res["resultObj"]:
        if item["giftName"] not in ["数字人007aiyue"] and item['images'] and not item['images'][0].startswith("data:"):
            if user_id != "michael.xuan@unidt.com" and "宣老师专用" in item["giftName"]:
                continue
            gift_name.append(item["giftName"])
            gift_category.append(item["giftCategory"])
            # 注意这里为了适应HTML显示图片，需要使用<img>标签包裹图片链接
            # gift_image.append(f'<img src="{item["images"][0]}" style="max-width:100px;"/>') if item[
            #     'images'] else gift_image.append("无")
            print(item["images"][0])
            gift_image.append(item["images"][0]) if item['images'] else gift_image.append("无")
            gift_price.append(item["price"] / 100)
            gift_stock.append(item["stockNum"])

    df = pd.DataFrame.from_dict(
        {
            "礼品": gift_name,
            "类别": gift_category,
            "图片": gift_image,
            "价格": gift_price,
            "库存": gift_stock
        }
    )
    if gift_name_list and (category_list or item_list):
        filter_a = category_list
        filter_b = item_list

        # 构建筛选条件
        condition = pd.Series([False] * len(df))  # 初始条件为全False

        if filter_a:
            condition |= df['类别'].isin(filter_a)

        if filter_b:
            condition |= df['礼品'].isin(filter_b)

        filtered_df = df[condition]
        filtered_df = filtered_df.sort_values(by='类别', ascending=False)
    else:
        filtered_df = df.sort_values(by='类别', ascending=False)

    gifts = filtered_df.to_dict(orient='records')
    html_table = generate_gift_html(gifts)
    img_render_start_time = time.time()
    print(f"--- 开始渲染推荐礼品图片... ---")

    # html_table = filtered_df.to_html(escape=False, index=False)
    options = {
        'width': 1024,  # 设置输出图像的宽度
        'zoom': 1,  # 增加缩放比例
        'crop-w': 500,  # 设置裁剪后的宽度
        'enable-local-file-access': ''
    }
    img_path = f'{TMP_PATH}{str(uuid.uuid4())}.png'
    imgkit.from_string(html_table, img_path, options=options, css=f"{CSS_PATH}agent-gift.css")
    img_path = round_corners(
        image_path=img_path,
        output_path=img_path,
        radius=22
    )

    url = tos_client.upload_file(
        filename=img_path,
        target_dir=f"agent/gift/"
    )

    img_render_end_time = time.time()
    print(f"--- [耗时统计] 推荐礼品图片渲染与上传耗时: {img_render_end_time - img_render_start_time:.4f}s ---")

    if url:
        try:
            os.remove(img_path)
            print(f"Local file {img_path} has been deleted.")
        except Exception as e:
            print(f"Error occurred while deleting the local file {img_path}: {e}")

    return url

def get_recommended_gift(gift_category_map, user_id="", user_name="", generate_text=False, **kwargs):
    gift_name_list = kwargs.get("gift_name_list", [])
    recommended_text = ""
    if not gift_name_list:
        return "无"
    category_list, item_list = [], []
    if gift_name_list:
        category_list = [gift_category_map[x] for x in gift_name_list if x in gift_category_map and gift_category_map[x]]
        category_list += [x for x in gift_name_list if x in list(set(gift_category_map.values()))]
        item_list = [x for x in gift_name_list if x in gift_category_map and not gift_category_map[x]]
    print("category: ", category_list)
    try:
        res = get_all_gifts()
    except Exception as e:
        raise e

    gift_name, gift_category, gift_image, gift_stock, gift_price = [], [], [], [], []

    # for item in res["resultObj"]:
    #     if item["giftName"] not in ["数字人007aiyue"] and item['images'] and not item['images'][0].startswith("data:"):
    #         gift_name.append(item["giftName"])
    #         gift_image.append(f"![]({item['images'][0]})") if item['images'] else gift_image.append("无")
    #         gift_price.append(item["price"] / 100)
    #         gift_stock.append(item["stockNum"])
    for item in res["resultObj"]:
        if item["giftName"] not in ["数字人007aiyue"] and item['images'] and not item['images'][0].startswith("data:"):
            if user_id != "michael.xuan@unidt.com" and "宣老师专用" in item["giftName"]:
                continue
            gift_name.append(item["giftName"])
            gift_category.append(item["giftCategory"])
            # 注意这里为了适应HTML显示图片，需要使用<img>标签包裹图片链接
            # gift_image.append(f'<img src="{item["images"][0]}" style="max-width:100px;"/>') if item[
            #     'images'] else gift_image.append("无")
            gift_image.append(item["images"][0]) if item['images'] else gift_image.append("无")
            gift_price.append(item["price"] / 100)
            gift_stock.append(item["stockNum"])

    df = pd.DataFrame.from_dict(
        {
            "礼品": gift_name,
            "类别": gift_category,
            "图片": gift_image,
            "价格": gift_price,
            "库存": gift_stock
        }
    )
    if gift_name_list and (category_list or item_list):
        filter_a = category_list
        filter_b = item_list

        # 构建筛选条件
        condition = pd.Series([False] * len(df))  # 初始条件为全False

        if filter_a:
            condition |= df['类别'].isin(filter_a)

        if filter_b:
            condition |= df['礼品'].isin(filter_b)

        filtered_df = df[condition]
        filtered_df = filtered_df.sort_values(by='类别', ascending=False)
    else:
        filtered_df = df.sort_values(by='类别', ascending=False)

    idx = 1
    for name, category, price, stock in zip(
        filtered_df["礼品"],
        filtered_df["类别"],
        filtered_df["价格"],
        filtered_df["库存"]
    ):
        recommended_text += f"编号：{str(idx)}, 礼品：{name}，类别：{category}，价格：{price}，库存：{stock}\n"
        idx += 1

    if generate_text:
        return recommended_text

    # html_table = filtered_df[["礼品", "图片", "价格", "库存"]].to_html(escape=False, index=False)
    gifts = filtered_df.to_dict(orient='records')
    html_table = generate_gift_html(gifts)

    img_render_start_time = time.time()
    print(f"--- 开始渲染推荐礼品图片... ---")

    options = {
        'width': 1024,  # 设置输出图像的宽度
        'zoom': 1,  # 增加缩放比例
        'crop-w': 500,  # 设置裁剪后的宽度
        'enable-local-file-access': ''
    }
    img_path = f'{TMP_PATH}{str(uuid.uuid4())}.png'
    imgkit.from_string(html_table, img_path, options=options, css=f"{CSS_PATH}agent-gift.css")
    img_path = round_corners(
        image_path=img_path,
        output_path=img_path,
        radius=22
    )

    url = tos_client.upload_file(
        filename=img_path,
        target_dir=f"agent/gift/"
    )

    img_render_end_time = time.time()
    print(f"--- [耗时统计] 推荐礼品图片渲染与上传耗时: {img_render_end_time - img_render_start_time:.4f}s ---")

    if url:
        try:
            os.remove(img_path)
            print(f"Local file {img_path} has been deleted.")
        except Exception as e:
            print(f"Error occurred while deleting the local file {img_path}: {e}")

    return url


def get_gift_stocks(user_id="", user_name="", **kwargs):
    price_max = kwargs.get("price_max", "99999")
    price_min = kwargs.get("price_min", "0")
    stock_min = kwargs.get("stock_min", "0")

    if not price_max:
        price_max = "99999"
    if not price_min:
        price_min = "0"
    if not stock_min:
        stock_min = "0"
    try:
        res = get_all_gifts(
            price_max=parse_integer(price_max),
            price_min=parse_integer(price_min),
            stock_min=parse_integer(stock_min)
        )
    except Exception as e:
        raise e

    gift_name, gift_category, gift_image, gift_stock, gift_price = [], [], [], [], []

    # for item in res["resultObj"]:
    #     if item["giftName"] not in ["数字人007aiyue"] and item['images'] and not item['images'][0].startswith("data:"):
    #         gift_name.append(item["giftName"])
    #         gift_image.append(f"![]({item['images'][0]})") if item['images'] else gift_image.append("无")
    #         gift_price.append(item["price"] / 100)
    #         gift_stock.append(item["stockNum"])

    for item in res["resultObj"]:
        if item["giftName"] not in ["数字人007aiyue"] and item['images'] and not item['images'][0].startswith("data:"):
            if user_id != "michael.xuan@unidt.com" and "宣老师专用" in item["giftName"]:
                continue
            gift_name.append(item["giftName"])
            gift_category.append(item["giftCategory"])
            # 注意这里为了适应HTML显示图片，需要使用<img>标签包裹图片链接
            # gift_image.append(f'<img src="{item["images"][0]}" style="max-width:100px;"/>') if item[
            #     'images'] else gift_image.append("无")
            gift_image.append(item["images"][0]) if item['images'] else gift_image.append("无")
            gift_price.append(item["price"] / 100)
            gift_stock.append(item["stockNum"])

    df = pd.DataFrame.from_dict(
        {
            "礼品": gift_name,
            "类别": gift_category,
            "图片": gift_image,
            "价格": gift_price,
            "库存": gift_stock
        }
    )
    df = df.sort_values(by='类别', ascending=False)
    # html_table = df[["礼品", "图片", "价格", "库存"]].to_html(escape=False, index=False)
    gifts = df.to_dict(orient='records')
    html_table = generate_gift_html(gifts)

    img_render_start_time = time.time()
    print(f"--- 开始渲染推荐礼品图片... ---")

    options = {
        'width': 1024,  # 设置输出图像的宽度
        'zoom': 1,  # 增加缩放比例
        'crop-w': 500,  # 设置裁剪后的宽度
        'enable-local-file-access': ''
    }
    img_path = f'{TMP_PATH}{str(uuid.uuid4())}.png'
    imgkit.from_string(html_table, img_path, options=options, css=f"{CSS_PATH}agent-gift.css")
    img_path = round_corners(
        image_path=img_path,
        output_path=img_path,
        radius=22
    )

    url = tos_client.upload_file(
                    filename=img_path,
                    target_dir=f"agent/gift/"
                )

    img_render_end_time = time.time()
    print(f"--- [耗时统计] 推荐礼品图片渲染与上传耗时: {img_render_end_time - img_render_start_time:.4f}s ---")

    if url:
        try:
            os.remove(img_path)
            print(f"Local file {img_path} has been deleted.")
        except Exception as e:
            print(f"Error occurred while deleting the local file {img_path}: {e}")

    return url

def apply_api(gift_id_map, user_id="", user_name="", **kwargs):
    url = f"https://{URL_PREFIX}.unidt.com/agent-service/gift/apply"
    try:
        gift_name_list = kwargs.get("gift_name_list", [])
        gift_number_list = kwargs.get("gift_number_list", [])

        gift_count_list = []

        if gift_name_list and gift_number_list:
            for gift_name, gift_number in zip(gift_name_list, gift_number_list):
                if gift_name in gift_id_map:
                    gift_count_list.append({"count": gift_number, "id": gift_id_map[gift_name]})

        payload = json.dumps({
            "giftCountList": gift_count_list,
            "userId": "test" if not user_id else user_id,
            "userSource": 1,
            "username": "" if not user_id else user_name
        })
        headers = {
            'Content-Type': 'application/json'
        }

        response = requests.request("POST", url, headers=headers, data=payload)

    except Exception as e:
        raise e

    return response.json()

def apply_for_gift(gift_id_map, user_id="", user_name ="", **kwargs):
    try:
        res = apply_api(gift_id_map, user_id, user_name, **kwargs)
        print("apply res: ", res)
    except Exception as e:
        raise e

    out_of_stock = []
    if res["code"] == 200:
        return "success"

    elif res["code"] == 201:
        for item in res["resultObj"]:
            out_of_stock.append(item["name"])
        return out_of_stock

    else:
        return res["msg"]

def gift_records_api(date, user_id="", user_name=""):
    if not date:
        today = datetime.today()
        date = (today - relativedelta(months=1)).strftime('%Y-%m-%d')

    try:
        url = f"https://{URL_PREFIX}.unidt.com/agent-service/gift/apply/records"

        payload = json.dumps({
            "departmentIds": [],
            "endDate": "",
            "source": 1,
            "startDate": f"{date} 00:00:00",
            "statusList": [
                1
            ],
            "userId": "test" if not user_id else user_id
        })
        headers = {
            'Content-Type': 'application/json'
        }

        response = requests.request("POST", url, headers=headers, data=payload)

        return response.json()

    except Exception as e:
        raise e


def get_gift_records(user_id="", user_name="", **kwargs):
    date = kwargs.get("record_start_date", None)

    try:
        api_res = gift_records_api(date=date, user_id=user_id, user_name=user_name)
    except Exception as e:
        raise e

    records = []
    if api_res["code"] == 200:
        total_price = 0
        for record in api_res["resultObj"]:
            record_price = 0
            record_text = ""
            for gift in record["giftList"]:
                gift_price = gift['price'] / 100 * gift['count']
                record_price += gift_price
                record_text += f"记录id: {record['id']} 记录时间: {datetime.strptime(record['createTime'], '%Y-%m-%d %H:%M:%S').strftime('%m-%d')} 礼品: {gift['giftName']} 数量: {gift['count']} 金额（元）: {gift_price}\n"
            record_text += f"总价（元）: {record_price}"
            total_price += record_price
            records.append(record_text)
        if records:
            records.append(f"总价值（元）：{total_price}")
        else:
            return "无礼品申领记录"

        return records
    else:
        return api_res["msg"]
