def generate_gift_card(gift):
    """
    生成单个礼品卡片的HTML
    gift: 字典，包含name(名称)、image(图片URL)、price(价格)、stock(库存)
    """
    return f'''
      <div class="gift-card">
        <div class="gift-image-container">
          <img class="gift-image" src="{gift['图片']}" alt="{gift['礼品']}" />
          <div class="gift-name">
            <span>{gift['礼品']}</span>
          </div>
        </div>
        <div class="gift-info">
          <div class="gift-price">
            <span class="price-symbol">¥</span>
            <span class="price-value">{gift['价格']}</span>
          </div>
          <div class="gift-stock">
            <span class="stock-label">库存</span>
            <span class="stock-value">{gift['库存']}</span>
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
    rows = [gifts[i:i + 3] for i in range(0, len(gifts), 3)]

    # 生成HTML
    rows_html = []
    for row in rows:
        cards_html = ''.join(generate_gift_card(gift) for gift in row)
        rows_html.append(f'''
    <div class="gift-row">
      {cards_html}
    </div>''')

    return f'''
<body>
  <div class="gift-container">
    {''.join(rows_html)}
  </div>
</body>'''
