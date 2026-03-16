"""
高德地图工具模块

该模块提供高德地图的API调用功能，
用于获取地图上的地点信息、路线规划等
"""
import logging
from dataclasses import dataclass
from typing import Dict, Any, Optional, Literal, Union

import requests
from requests.adapters import HTTPAdapter
from urllib3 import Retry
import os
from dotenv import load_dotenv
load_dotenv()



PathInputModel = Literal["1","2","3"]  # 外部用
PathModel = Literal["walking","electrobike","driving",]  #内部


class PathModelConverter:
    """
    路径规划模式转换器
    """
    # 映射关系， 外部输入的路径模式 -> 内部使用的路径模式
    MODE_MAPPING = {
        "1": "walking",
        "2": "electrobike",
        "3": "driving",
    }

    @classmethod
    def to_mode(self,mode_input: Union[PathInputModel]) -> PathModel:
        if mode_input in self.MODE_MAPPING:
            return self.MODE_MAPPING[mode_input]
        else:
            raise ValueError("无效的路径模式")

@dataclass
class AmapConfig:
    AMAP_API_KEY:str = os.getenv("AMAP_API_KEY")
    MERCHANT_LONGITUDE:str = os.getenv("MERCHANT_LONGITUDE")
    MERCHANT_LATITUDE:str = os.getenv("MERCHANT_LATITUDE")
    DELIVERY_RADIUS:int = int(os.getenv("DELIVERY_RADIUS"))
    DEFAULT_PATH_MODE = os.getenv("DEFAULT_PATH_MODE")

    def __post_init__(self):
        if self.AMAP_API_KEY is None:
            raise ValueError("请设置高德地图的API密钥")

# 创建配置实例
config = AmapConfig()

def create_session_with_retries():
    """
    创建session对象，并设置重试次数
    :return: session对象
    """

    # 1.创建session对象
    session = requests.Session()

    # 2.定义重试机制
    retry_rule = Retry(
        total=3,  #总共重试次数
        backoff_factor=1, # 重试间隔时间
        status_forcelist=[429, 500, 502, 503, 504], # 遇到这些状态码就重试
    )

    # 3.创建HttpAdapter（自定义http请求的行为）
    adapter = HTTPAdapter(max_retries=retry_rule)

    # 4.将HttpAdapter添加到session对象中
    session.mount('https://', adapter)
    session.mount('http://', adapter)

    return session

def safe_request(base_url: str, params: dict) -> Optional[Dict]:
    """
    安全的HTTP请求，处理重试和SSL降级
    :param base_url: 请求的URL
    :param params: 请求的参数
    :return: 请求结果
    """
    # 1.获取到带重试机制的session对象
    session = create_session_with_retries()
    try:
        # 2.发送请求
        response = session.get(url=base_url, params=params, timeout=10)

        return response.json()  # 将网络传输的字节转为json
    except requests.exceptions.SSLError as e:
        try:
            # 降级发送请求
            http_request_url = base_url.replace("https://","http://")
            response = session.get(url=http_request_url, params=params, timeout=10)
            return response.json()
        except requests.exceptions.RequestException as e:
            logging.error(f"HTTP协议的请求发送失败，原因是{e}")
            raise requests.exceptions.RequestException(f"HTTP协议的请求发送失败，原因是{e}")
    except requests.exceptions.RequestException as e:
        logging.error(f"HTTP请求发送失败，原因是{e}")
        raise requests.exceptions.RequestException(f"HTTP请求发送失败，原因是{e}")

def geocode_address(address: str) -> Dict[str, Any]:
    """
    地理编码功能 将增量转换为坐标
    :param address: 用户输入要查询的地址
    :return: 地理编码结果
    """

    try:
        # 1.构建请求URL
        request_url = "https://restapi.amap.com/v3/geocode/geo"
        # 2.构建请求param
        param = {
            "address": address,
            "key": "46f9c7073e63d94dd5340507fd3f17de"
        }
        # 3.发送请求
        response = safe_request(request_url, param)
        # 4.解析结果
        # 失败
        if response["status"] != "1":
            return {
                "success": False,
                "message": response["info"]
            }

        # 成功
        geocodes = response["geocodes"][0]
        return {
            "formatted_address": geocodes["formatted_address"],
            "location": geocodes["location"],
            "success": True
        }

    except Exception as e:
        logging.error(f"高德地图-地理编码功能调用失败，原因是{e}")
        raise e

def calculate_distance(origin_location: str, destination_location: str,
                           path_mode_input: PathInputModel = "2") -> Dict[str, Any]:
    """
    不同的路径模式计算两个地点之间的距离和预计时间
    :param origin_location: 起点坐标
    :param destination_location: 终点坐标
    :param path_mode_input: 路径规划模式 1:步行 2:骑行 3:驾车
    :return: 距离结果和时间
    """

    try:
        # 1.计算高德的API_KEY
        if config.AMAP_API_KEY is None:
            raise ValueError("请设置高德地图的API密钥")

        # 2.将外部路径模式转换为内部用的
        inner_model = PathModelConverter.to_mode(path_mode_input)

        # 3.构建请求的 URL
        path_endpoint = {
            "walking": "https://restapi.amap.com/v5/direction/walking",
            "electrobike": "https://restapi.amap.com/v5/direction/bicycling",
            "driving": "https://restapi.amap.com/v5/direction/driving",
        }

        # 4.构建param
        params = {
            "key": config.AMAP_API_KEY,
            "origin": origin_location,
            "destination": destination_location,
        }
        if inner_model == "driving":
            params["show_fields"] = "cost"

        # 5.发送请求获取响应
        response = safe_request(path_endpoint[inner_model], params)

        # 6.解析结果
        # 失败
        if response["status"] != "1":
            return {
                "success": False,
                "message": response["info"]
            }
        # 成功
        path = response["route"]["paths"][0]
        duration = path["duration"] if inner_model == "electrobike" else path["cost"]["duration"]
        return {
            "distance": int(path["distance"]),  # 距离
            "duration": duration,  # 时间
            "success": True  # 状态
        }
    except Exception as e:
        logging.error(f"高德地图-距离计算功能调用失败，原因是{e}")
        raise e

def cheeck_delivery_range(address: str, path_mode_input: PathInputModel = None) -> Dict[str, Any]:
    """
    检查地址是否在配送范围
    :param address:  用户输入的地址
    :param path_mode_input:  路径规划模式 1:步行 2:骑行 3:驾车
    :return:
    """
    try:
        # 1.获取终点的坐标
        geocode_result = geocode_address(address)

        if not geocode_result["success"]:
            return {
                "success": False,
                "message": geocode_result["message"]
            }

        # 2.调用距离函数
        # 2.1 起点坐标（餐厅地址）拼接经纬度
        origin_location = f"{config.MERCHANT_LONGITUDE},{config.MERCHANT_LATITUDE}"

        calculate_distance_result = calculate_distance(origin_location, geocode_result["location"],
                                                       path_mode_input=path_mode_input or config.DEFAULT_PATH_MODE)

        if not calculate_distance_result["success"]:
            return {
                "success": False,
                "message": calculate_distance_result.get("message")
            }

        distance = calculate_distance_result["distance"]
        in_range = distance <= config.DELIVERY_RADIUS
        # 两点之间的距离 时间 是否在配送范围之内 格式化地址
        return {
            "success": True,
            "in_range": in_range,
            "distance": round(distance/1000, 2),
            "duration": int(calculate_distance_result["duration"]),
            "formatted_address": geocode_result["formatted_address"],
            "message": (
                f"配送地址:{geocode_result['formatted_address']}\n"
                f"配送距离:{distance/1000:.2f}公里\n"
                f"配送状态:{'在配送范围' if in_range else '超出配送范围'}"
            )
        }

    except Exception as e:
        logging.error(f"高德地图-配送范围检查功能调用失败，原因是{e}")
        raise e
if __name__ == '__main__':
    # print(geocode_address(address="武汉大学"))
    # print(calculate_distance(origin_location="116.481028,39.989643", destination_location="116.434446,39.90816"))

    test_address = "武汉大学"
    print('\n=== 测试不同路径模式 ===')

    # 测试步行路径
    print("\n 1.步行模式测试:")
    result1 = cheeck_delivery_range(test_address, "1")
    print(f"步行模式距离：{result1['distance']}公里  时间：{result1['duration']}秒")
    print(f"是否在配送范围内：{result1['message']}")

    # 测试驾车路径
    print("\n 2.驾车模式测试:")
    result1 = cheeck_delivery_range(test_address, "3")
    print(f"步行模式距离：{result1['distance']}公里  时间：{result1['duration']}秒")
    print(f"是否在配送范围内：{result1['message']}")






