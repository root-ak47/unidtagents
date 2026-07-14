LLM_ENGINE = "Doubao-pro-32k"
GPT_ENGINE = "gpt-4-1106-preview"
ENV = "prd"

# Dining room config
MAX_HEADCOUNT= 10

ENV_CONFIG = {
    "meeting": {
        "port": 19066,
        "url_prefix": "service-test",
        "wecom_url": "https://service-test.unidt.com/meeting-room/platform-user/list"
    },
    "gift": {
        "port": 19067,
        "url_prefix": "service-test"
    },
    "prd": {
        "port": 8000,
        "url_prefix": "service",
        "wecom_url": "https://service.unidt.com/meeting-room/platform-user/list"
    }
}

PORT_NUM = ENV_CONFIG[ENV]["port"]
URL_PREFIX = ENV_CONFIG[ENV]["url_prefix"]

REDIS_CONFIG = {
    "host": "redis.unidtai.com",
    "port": 56379,
    "password": "Kndi8Q_tg3a",
    "db": 10
}

# NameCard Config
WECOM_REQUEST_URL = ENV_CONFIG[ENV]["wecom_url"]
TOS_BACK_IMG_URL = "https://airepo.tos-cn-guangzhou.volces.com/rag/chunking/agent/namecard/card_back.png"