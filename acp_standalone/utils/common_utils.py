import json
import time
from datetime import datetime
from collections import defaultdict
from PIL import Image, ImageDraw

from .constants import TRUE_SET

def load_json(filename):
    with open(filename, "r") as file:
        data = json.load(file)

    return data


def get_date():
    t = time.localtime()
    date = f"{t.tm_year}年{t.tm_mon}月{t.tm_mday}日"
    week_list = ["星期一", "星期二", "星期三", "星期四", "星期五", "星期六", "星期日"]
    weekday = week_list[datetime.today().weekday()]
    return date, weekday


def is_true(x):
    result = True if x and x.lower() in TRUE_SET else False
    return result


def parse_integer(s, default=0):
    try:
        s = int(s)
        return s
    except Exception:
        return default


def dataframe_to_markdown(df):
    # 开始和结束的Markdown标记
    markdown = ['| ' + ' | '.join(df.columns) + ' |']
    markdown.append('| ' + ' --- |' * len(df.columns))

    # 遍历DataFrame的每一行，并将其转化为Markdown表格的一行
    for index, row in df.iterrows():
        markdown.append('| ' + ' | '.join([str(item) for item in row]) + ' |')

    return '\n'.join(markdown)

def generate_gift_type(gifts, categories_map):
    if not gifts:
        return "无"
    # 获取礼品列表中涉及的所有类别
    involved_categories = set(categories_map[gift] for gift in gifts if gift in categories_map)

    # 构造一个只包含涉及类别的新映射字典
    involved_map = {gift: category for gift, category in categories_map.items() if category in involved_categories}

    # 创建一个默认字典来保存每个类别的礼品列表
    categories_gifts = {}
    for category in involved_categories:
        categories_gifts[category] = [gift for gift in categories_map.keys() if involved_map.get(gift) == category]

    # 构造输出字符串
    output_string = ""
    for category, gifts_in_category in categories_gifts.items():
        output_string += f"{category}：" + "、".join(gifts_in_category) + "\n"

    return output_string.strip()


def round_corners(image_path, output_path, radius):
    image = Image.open( image_path).convert("RGBA")
    mask = Image.new( "RGBA", image.size, (0,0, 0,0) )
    draw = ImageDraw.Draw( mask)
    draw.rounded_rectangle((0,0,image.width,image.height), radius, fill=(255,255,255))

    result = Image.new( "RGBA", image.size)
    #粘贴原图，遮罩用上面绘制的圆角图片
    result.paste(image, mask=mask)
    result.save(output_path)

    return output_path


if __name__ == "__main__":
    date, weekday = get_date()
    print(date)
    print(weekday)
