# coding:utf-8
import redis
import json

from configs import REDIS_CONFIG
from src.dialogue_state_tracking import DST


class DSTCache:
    def __init__(self):
        # self.cache = {}
        self.redis_client = redis.StrictRedis(decode_responses=True, **REDIS_CONFIG)

    def create_dst(self, session_id, scene_info, history=None):
        """
        创建新对话，新dst
        :param session_id:
        :param scene_info: 场景对应的完整json
        :param history: 外部传入的history
        :return:
        """
        empty_slot_info = {key: scene_info["slot_info"][key].get("default", None) for key in scene_info["slot_info"].keys()}
        action_info = {}
        for each_node, node_info in scene_info["node"].items():
            if node_info["node_action"]:
                action_info[each_node] = node_info["node_action"]
        new_dst = DST(
            session_id=session_id, scene=scene_info["scene"], start_node=scene_info["start_node"],
            empty_slot_info=empty_slot_info, system_info=scene_info["system_info"], action_info=action_info,
            history=history
        )
        self.set_dst(session_id, new_dst)
        return new_dst

    def get_dst(self, session_id):
        """
        根据session_id获取当前dst
        :param session_id:
        :return:
        """
        # if session_id in self.cache:
        #     return self.cache[session_id]
        # else:
        #     return None
        dst_data = self.redis_client.get(session_id)
        if dst_data is not None:
            # 将JSON字符串反序列化为对象
            return DST.from_dict(json.loads(dst_data))
        else:
            return None

    def set_dst(self, session_id, dst):
        """
        根据session_id更新dst
        :param session_id:
        :param dst:
        :return:
        """
        # self.cache[session_id] = dst
        self.redis_client.set(session_id, json.dumps(dst.to_dict()))

    def remove_dst(self, session_id):
        """
        删除某个session_id对话
        :param session_id:
        :return:
        """
        # if session_id in self.cache:
        #     self.cache.pop(session_id)
        self.redis_client.delete(session_id)
