def generate_gift_card(gift):
    """
    生成单个礼品卡片的HTML
    gift: 字典，包含name(名称)、image(图片URL)、price(价格)、stock(库存)
    """
    return f'''
      <div class="gift-card">
        <div class="gift-image-container">
          <img class="gift-image" src="{gift['image']}" alt="{gift['name']}" />
          <div class="gift-name">
            <span>{gift['name']}</span>
          </div>
        </div>
        <div class="gift-info">
          <div class="gift-price">
            <span class="price-symbol">¥</span>
            <span class="price-value">{gift['price']}</span>
          </div>
          <div class="gift-stock">
            <span class="stock-label">库存</span>
            <span class="stock-value">{gift['stock']}</span>
          </div>
        </div>
      </div>
    '''

def generate_gift_html(gifts):
    """
    生成完整的礼品展示HTML
    gifts: 礼品列表，每个元素为包含name、image、price、stock的字典
    """
    # 计算需要多少行（每行3个礼品）
    rows = [gifts[i:i+3] for i in range(0, len(gifts), 3)]
    
    # 生成HTML
    rows_html = []
    for row in rows:
        cards_html = ''.join(generate_gift_card(gift) for gift in row)
        rows_html.append(f'''
    <div class="gift-row">
      {cards_html}
    </div>''')
    
    return f'''
  <div class="gift-container">
    {''.join(rows_html)}
  </div>'''

if __name__ == '__main__':
    # 示例数据
    sample_gifts = [
        {
            'name': '元广号茶叶',
            'image': 'https://product-1255423687.cos.ap-shanghai.myqcloud.com/agent/%E5%85%83%E5%B9%BF%E5%8F%B7%E8%8C%B6%E5%8F%B6.jpg',
            'price': '150.0',
            'stock': '5'
        },
        {
            'name': '元广号茶叶22222',
            'image': 'https://product-1255423687.cos.ap-shanghai.myqcloud.com/agent/%E5%85%83%E5%B9%BF%E5%8F%B7%E8%8C%B6%E5%8F%B6.jpg',
            'price': '15000.0',
            'stock': '500'
        },
        {
            'name': '新款孢子粉',
            'image': 'https://product-1255423687.cos.ap-shanghai.myqcloud.com/agent/%E6%96%B0%E6%AC%BE%E5%AD%A2%E5%AD%90%E7%B2%89.jpg',
            'price': '260.0',
            'stock': '9'
        },
        {
            'name': '习酒',
            'image': 'https://product-1255423687.cos.ap-shanghai.myqcloud.com/agent/%E4%B9%A0%E9%85%92.jpg',
            'price': '666.0',
            'stock': '10'
        },
        {
            'name': '五粮液',
            'image': 'https://product-1255423687.cos.ap-shanghai.myqcloud.com/agent/%E4%BA%94%E7%B2%AE%E6%B6%B2.jpg',
            'price': '1000.0',
            'stock': '3'
        },
        {
            'name': 'O:TU干白',
            'image': 'https://product-1255423687.cos.ap-shanghai.myqcloud.com/agent/TU%E5%B9%B2%E7%99%BD.jpg',
            'price': '10000.0',
            'stock': '4'
        }
    ]
    
    # 生成HTML并打印
    print(generate_gift_html(sample_gifts))

    # 也可以将HTML保存到文件
    # with open('output.html', 'w', encoding='utf-8') as f:
    #     f.write(generate_gift_html(sample_gifts))
