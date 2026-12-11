import logging

from jmcomic import JmOption, JmcomicException


class JmPuncher:
    """禁漫天堂自动签到类（基于 jmcomic，自动获取当前可用域名）

    注意：login() 只建立登录态 / 活跃，不会触发每日打卡。
    必须再调用 daily_checkin() 才是真正的签到。
    """

    def __init__(self, username, password, proxy=None):
        self.username = username
        self.password = password
        self.proxy = proxy

    def run(self):
        """返回 True 表示今日签到成功或已完成，False 表示失败。"""
        try:
            config = {
                "auth": {
                    "username": self.username,
                    "password": self.password,
                }
            }
            if self.proxy:
                config["client"] = {
                    "postman": {
                        "meta_data": {
                            "proxies": {
                                "http": self.proxy,
                                "https": self.proxy,
                            }
                        }
                    }
                }

            option = JmOption.construct(config)
            client = option.build_jm_client()
            logging.info("正在尝试登录禁漫（用户: %s）...", self.username)

            resp = client.login(self.username, self.password)
            user_data = resp.res_data
            logging.info("禁漫登录成功（活跃）")
            logging.info("用户名: %s", user_data.get("username"))
            logging.info("金币余额: %s", user_data.get("coin"))

            # 关键：登录不等于打卡，必须显式调用签到接口
            logging.info("正在执行禁漫每日签到（daily_checkin）...")
            checkin = client.daily_checkin()
            if checkin.code == 0:
                logging.info("禁漫签到成功！%s", checkin.msg)
                return True
            elif checkin.code == 1:
                logging.info("禁漫今日已签到（重复打卡）: %s", checkin.msg)
                return True
            else:
                logging.error("禁漫签到返回未知状态 code=%s msg=%s", checkin.code, checkin.msg)
                return False
        except JmcomicException as e:
            logging.error("禁漫签到失败: %s", e)
            return False
        except Exception as e:
            logging.error("禁漫运行异常: %s", e)
            return False
