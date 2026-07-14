# coding:utf-8


class ActionFunc:
    def __init__(self):
        pass

    def execute(self, dst):
        """
        按照顺序执行每个节点的node_action，若执行次数降为0则不再执行，每次执行都会对于执行次数-1。
        :param dst:
            cur_node: current node_name
            action_info: [{"action_name": action_name, "execute_times": K}, {...}, ...]
        :return:
        """
        cur_node = dst.cur_node
        if cur_node in dst.action_info:
            for idx, each_action in enumerate(dst.action_info[cur_node]):
                print("######cur action", each_action['action_name'])
                # 尝试执行每个action，全程维护dst信息，如果action需要对部分信息(例如某个槽位值)进行修改直接修改dst即可。
                print("######execute times", each_action["execute_times"])
                if each_action["execute_times"] >= 1:  # 当前剩余可执行次数至少为1时才会执行。
                    try:
                        print("START action: ", f"self.{dst.scene}_{each_action['action_name']}")
                        dst = eval(f"self.{dst.scene}_{each_action['action_name']}")(dst)
                    except Exception as e:
                        print("!!!action exec failed: ", e)
                        pass
                    dst.action_info[cur_node][idx]["execute_times"] -= 1
        return dst

    def meeting_reserve_get_authority(self, dst):
        # 会议室预定场景 - 获取用户预定权限
        authority = True
        dst.system_info["authority"] = authority
        return dst

    def leave_get_vacation_remaining(self, dst):
        # TODO check user vacation remaining
        vacation_remains = 10
        dst.system_info["vacation_remaining"] = (vacation_remains > 0)
        dst.slot_info["vacation_days_remaining"] = vacation_remains
        return dst


    def new_scene_new_action(self, dst):
        pass
        return dst
