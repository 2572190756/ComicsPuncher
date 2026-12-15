import logging
import time

from jmcomic import JmOption


class JmPuncher:
    """禁漫天堂自动签到类（基于 jmcomic，自动获取当前可用域名）

    注意：login() 只建立登录态 / 活跃，不会触发每日打卡。
    必须再调用 daily_checkin() 才是真正的签到。

    服务端偶发 401/500 时会自愈：失败后等待重试，最多 MAX_ATTEMPTS 次。
    """

    MAX_ATTEMPTS = 3
    RETRY_DELAY = 10  # 秒

    def __init__(self, username, password, proxy=None):
        self.username = username
        self.password = password
        self.proxy = proxy

    def _build_option(self):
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
        return JmOption.construct(config)

    def _attempt(self):
        """单次尝试：登录 -> 签到。成功/今日已签返回 True，失败返回 False 或抛异常。"""
        option = self._build_option()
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

    def run(self):
        """带重试的完整流程。返回 True 表示成功，False 表示最终失败。"""
        for attempt in range(1, self.MAX_ATTEMPTS + 1):
            try:
                if self._attempt():
                    return True
            except Exception as e:
                logging.error(
                    "禁漫第 %d/%d 次尝试失败: %s",
                    attempt,
                    self.MAX_ATTEMPTS,
                    e,
                )
            if attempt < self.MAX_ATTEMPTS:
                logging.info("禁漫 %d 秒后重试（第 %d 次）...", self.RETRY_DELAY, attempt + 1)
                time.sleep(self.RETRY_DELAY)
        logging.error("禁漫签到最终失败，已重试 %d 次", self.MAX_ATTEMPTS)
        return False
