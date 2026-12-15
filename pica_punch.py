import hashlib
import hmac
import logging
import time

import requests


class PicaPuncher:
    """哔咔漫画自动签到类

    服务端偶发失败时会自愈：失败后等待重试，最多 MAX_ATTEMPTS 次。
    """

    API_URL = "https://picaapi.picacomic.com"
    SECRET_KEY = r"~d}$Q7$eIni=V)9\RK/P.RM4;9[7|@/CA}b~OW!3?EV`:<>M7pddUBL5n|0/*Cn"
    API_KEY = "C69BAF41DA5ABD1FFEDC6D2FEA56B"
    MAX_ATTEMPTS = 3
    RETRY_DELAY = 10  # 秒

    def __init__(self, username, password, proxy=None):
        self.username = username
        self.password = password
        self.proxies = {"http": proxy, "https": proxy} if proxy else None

    def _get_headers(self, path, method, token=None):
        """构建哔咔特有的加密请求头"""
        nonce = "b1ab87b4800d4d4590a11701b8551afa"
        ts = str(int(time.time()))
        raw = (path + ts + nonce + method + self.API_KEY).lower()
        signature = hmac.new(
            self.SECRET_KEY.encode(), raw.encode(), hashlib.sha256
        ).hexdigest()
        headers = {
            "api-key": self.API_KEY,
            "signature": signature,
            "time": ts,
            "nonce": nonce,
            "app-channel": "2",
            "app-version": "2.2.1.2.3.3",
            "app-uuid": "defaultUuid",
            "app-platform": "android",
            "app-build-version": "44",
            "Content-Type": "application/json; charset=UTF-8",
            "User-Agent": "okhttp/3.8.1",
            "accept": "application/vnd.picacomic.com.v1+json",
        }
        if token:
            headers["authorization"] = token
        return headers

    def _attempt(self):
        """单次尝试：登录 -> 签到。成功返回 True，失败返回 False 或抛异常。"""
        login_path = "auth/sign-in"
        res = requests.post(
            f"{self.API_URL}/{login_path}",
            json={"email": self.username, "password": self.password},
            headers=self._get_headers(login_path, "POST"),
            proxies=self.proxies,
            timeout=20,
        )
        login_data = res.json()
        if res.status_code != 200 or login_data.get("message") != "success":
            logging.error("哔咔登录失败: %s", login_data)
            return False
        token = login_data["data"]["token"]
        logging.info("哔咔登录成功")

        punch_path = "users/punch-in"
        res = requests.post(
            f"{self.API_URL}/{punch_path}",
            headers=self._get_headers(punch_path, "POST", token),
            proxies=self.proxies,
            timeout=20,
        )
        punch_data = res.json()
        if punch_data.get("message") != "success":
            logging.error("哔咔签到失败: %s", punch_data.get("message"))
            return False

        status = punch_data["data"]["res"]["status"]
        if status == "ok":
            logging.info("哔咔签到成功！")
        elif status == "fail":
            logging.info("哔咔今日已签到（重复打卡）")
        else:
            logging.error("哔咔签到返回未知状态: %s", status)
            return False
        return True

    def run(self):
        """带重试的完整流程。返回 True 表示成功，False 表示最终失败。"""
        for attempt in range(1, self.MAX_ATTEMPTS + 1):
            try:
                if self._attempt():
                    return True
            except Exception as e:
                logging.error(
                    "哔咔第 %d/%d 次尝试失败: %s",
                    attempt,
                    self.MAX_ATTEMPTS,
                    e,
                )
            if attempt < self.MAX_ATTEMPTS:
                logging.info("哔咔 %d 秒后重试（第 %d 次）...", self.RETRY_DELAY, attempt + 1)
                time.sleep(self.RETRY_DELAY)
        logging.error("哔咔签到最终失败，已重试 %d 次", self.MAX_ATTEMPTS)
        return False
