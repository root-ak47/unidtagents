from bs4 import BeautifulSoup
from configs import TESTS_DATA_PATH

def reformat_html(html_content):
    # output_file_path = f'{TESTS_DATA_PATH}css/original_table.html'
    #
    # # 使用with语句打开文件，并写入修改后的HTML内容
    # with open(output_file_path, 'w', encoding='utf-8') as file:
    #     file.write(html_content)

    # Step 1: 解析HTML
    soup = BeautifulSoup(html_content, 'html.parser')

    # Step 2: 获取所有行和房间名
    rows = soup.find_all('tr')
    room_headers = soup.find('thead').find_all('th')
    room_names = [th.text.strip() for th in room_headers][1:]  # 跳过第一个“时间段”列

    # Step 3: 每个房间当前处理状态：记录当前预订人、开始行索引、结束行索引
    booking_status = {}  # 结构：{room_name: {'booker': name, 'start': i, 'end': i}}

    for i, row in enumerate(rows):
        tds = row.find_all('td')

        for room_idx, td in enumerate(tds):
            room_name = room_names[room_idx]
            current_booker = td.text.strip()

            if current_booker:
                # 如果不是同一个预订人，先关闭之前的预订
                if room_name in booking_status:
                    if booking_status[room_name]['booker'] != current_booker:
                        # 结束前一个预订
                        prev_start = booking_status[room_name]['start']
                        prev_end = booking_status[room_name]['end']

                        if prev_start == prev_end:
                            # 单一时间块
                            single_td = rows[prev_start].find_all('td')[room_idx]
                            new_div = soup.new_tag("div", **{'class': 'meeting-single'})
                            new_div.string = single_td.text
                            single_td.clear()
                            single_td.append(new_div)
                        else:
                            # 中间部分
                            for j in range(prev_start + 1, prev_end):
                                middle_td = rows[j].find_all('td')[room_idx]
                                new_div = soup.new_tag("div", **{'class': 'meeting-center'})
                                new_div.string = middle_td.text
                                middle_td.clear()
                                middle_td.append(new_div)

                            # 开始和结束
                            first_td = rows[prev_start].find_all('td')[room_idx]
                            last_td = rows[prev_end].find_all('td')[room_idx]

                            new_start = soup.new_tag("div", **{'class': 'meeting-start'})
                            new_start.string = first_td.text
                            first_td.clear()
                            first_td.append(new_start)

                            new_end = soup.new_tag("div", **{'class': 'meeting-end'})
                            new_end.string = last_td.text
                            last_td.clear()
                            last_td.append(new_end)

                        # 清除旧预订状态
                        del booking_status[room_name]

                # 开始新预订
                if room_name not in booking_status:
                    booking_status[room_name] = {
                        'booker': current_booker,
                        'start': i,
                        'end': i
                    }
                else:
                    booking_status[room_name]['end'] = i

            elif room_name in booking_status:
                # 当前为空，结束预订
                status = booking_status[room_name]
                start_idx, end_idx = status['start'], status['end']
                if start_idx == end_idx:
                    single_td = rows[start_idx].find_all('td')[room_idx]
                    new_div = soup.new_tag("div", **{'class': 'meeting-single'})
                    new_div.string = single_td.text
                    single_td.clear()
                    single_td.append(new_div)
                else:
                    # 中间部分
                    for j in range(start_idx + 1, end_idx):
                        middle_td = rows[j].find_all('td')[room_idx]
                        new_div = soup.new_tag("div", **{'class': 'meeting-center'})
                        new_div.string = middle_td.text
                        middle_td.clear()
                        middle_td.append(new_div)

                    # 开始和结束
                    first_td = rows[start_idx].find_all('td')[room_idx]
                    last_td = rows[end_idx].find_all('td')[room_idx]

                    new_start = soup.new_tag("div", **{'class': 'meeting-start'})
                    new_start.string = first_td.text
                    first_td.clear()
                    first_td.append(new_start)

                    new_end = soup.new_tag("div", **{'class': 'meeting-end'})
                    new_end.string = last_td.text
                    last_td.clear()
                    last_td.append(new_end)

                del booking_status[room_name]

    # Step 4: 处理尚未完成的预订
    for room_name, status in booking_status.items():
        if status['start'] == status['end']:
            single_td = rows[status['start']].find_all('td')[room_names.index(room_name)]
            new_div = soup.new_tag("div", **{'class': 'meeting-single'})
            new_div.string = single_td.text
            single_td.clear()
            single_td.append(new_div)
        else:
            for j in range(status['start'] + 1, status['end']):
                middle_td = rows[j].find_all('td')[room_names.index(room_name)]
                new_div = soup.new_tag("div", **{'class': 'meeting-center'})
                new_div.string = middle_td.text
                middle_td.clear()
                middle_td.append(new_div)

            first_td = rows[status['start']].find_all('td')[room_names.index(room_name)]
            last_td = rows[status['end']].find_all('td')[room_names.index(room_name)]

            new_start = soup.new_tag("div", **{'class': 'meeting-start'})
            new_start.string = first_td.text
            first_td.clear()
            first_td.append(new_start)

            new_end = soup.new_tag("div", **{'class': 'meeting-end'})
            new_end.string = last_td.text
            last_td.clear()
            last_td.append(new_end)

    # Step 5: 添加 body 标签用于设置背景颜色
    if soup.html:
        if not soup.body:
            new_body = soup.new_tag("body", style="background-color: #F7FAFF;")
            for element in list(soup.html.children):
                new_body.append(element.extract())
            soup.html.append(new_body)
        else:
            soup.body['style'] = "background-color: #F7FAFF;"
    else:
        # 若没有 html 标签，则创建包裹结构
        new_html = soup.new_tag("html")
        new_body = soup.new_tag("body", style="background-color: #F7FAFF;")
        for element in list(soup.contents):
            new_body.append(element.extract())
        new_html.append(new_body)
        soup.insert(0, new_html)

    # Step 6: 输出最终HTML
    modified_html = soup.prettify()

    # 查找是否已存在<body>标签，并替换
    if '<body>' in modified_html:
        wrapped_html = modified_html.replace('<body>', '<body style="background-color: #F7FAFF;">')
    else:
        # 若不存在<body>标签，则直接包裹内容
        wrapped_html = '<body style="background-color: #F7FAFF;">\n' + modified_html + '\n</body>'

    # output_file_path = f'{TESTS_DATA_PATH}css/modified_table.html'
    #
    # # 使用with语句打开文件，并写入修改后的HTML内容
    # with open(output_file_path, 'w', encoding='utf-8') as file:
    #     file.write(wrapped_html)

    return wrapped_html
