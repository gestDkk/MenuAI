"""
数据库查询工具模块

该模块提供MySQL数据库连接和查询功能，
专门用于查询menu数据库中的menu_items表的全部信息
"""
import logging
import os
from typing import List, Dict, Any

import mysql.connector
from dotenv import load_dotenv
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger()

load_dotenv()
class DataBaseConnection:
    """数据库管理相关的操作"""


    def __init__(self):
        # 1.定义了数据库的配置信息
        self.host = os.getenv("MYSQL_HOST","localhost")
        self.port = os.getenv("MYSQL_PORT","3306")
        self.user = os.getenv("MYSQL_USER_NAME","root")
        self.password = os.getenv("MYSQL_USER_PASSWORD","1234")
        self.db_name= os.getenv("MYSQL_DB_NAME","menu")

         # 2.数据库操作的两个对象
        self.connection = None
        self.cursor = None

    def initialize_connection(self) -> bool:
        """初始化数据库连接对象和游标对象"""
        try:
            self.connection = mysql.connector.connect(
                host=self.host,
                port=self.port,
                user=self.user,
                password=self.password,
                database=self.db_name,
                charset="utf8"
            )

            self.cursor = self.connection.cursor(dictionary=True)
            logger.info(f"数据库{self.db_name}连接成功")
            return True
        except mysql.connector.Error as e:
            logger.error(f"数据库{self.db_name}连接失败:{e}")
            return False

    def disconnect_connection(self) -> bool:
        """断开数据库连接"""
        try:
            # 1.关闭游标对象
            if self.cursor:
                self.cursor.close()
                self.cursor = None

            # 2.关闭连接
            if self.connection and self.connection.is_connected():
                self.connection.close()
                self.connection = None
            logger.info("数据库连接已关闭")
            return True
        except mysql.connector.Error as e:
            logger.error(f"数据库连接关闭失败:{e}")
            return False

    def __enter__(self):
        if self.initialize_connection():
            logger.info("数据库初始化成功")
            return self
        else:
            raise Exception

    def __exit__(self, exc_type, exc_val, exc_tb):
        self.disconnect_connection()

        if exc_type:
            logger.error(f"执行with代码块期间出现了异常:{exc_val}")

        return False



def get_all_menu_items() -> str:
    """
     获取所有菜单项
    Returns:
        str: 菜单项列表 所有菜品信息拼接成的完整字符串
    """
    try:
        with DataBaseConnection() as db:
            # 1.定义sql语句
            query_sql = """
                SELECT 
                    id, dish_name, price, description, category, 
                    spice_level, flavor, main_ingredients, cooking_method, 
                    is_vegetarian, allergens, is_available
                FROM menu_items 
                WHERE is_available = 1
                ORDER BY category, dish_name
            """
            # 2.执行sql语句
            db.cursor.execute(query_sql)
            menu_items = db.cursor.fetchall()

            # 3.处理结果
            if not menu_items:
                logger.info("当前无可用的菜品信息")
                return "没有找到任何菜单信息"

            menu_strings = []
            for item in menu_items:
                # 1.格式化辣度级别
                spice_level = {"0": "不辣", "1": "微辣", "2": "中辣", "3": "重辣"}
                spice_text = spice_level.get(item.get('spice_level'), "未知辣度")

                # 2.格式化是否是素食
                vegetarian_text = "是" if item.get('is_vegetarian') else "否"
                # 3.格式化菜品描述
                description_text = item.get('description') if item.get('description', '').strip() else "未知描述"
                # 4.格式化主要食材
                main_ingredients_text = item.get('main_ingredients') if item.get('main_ingredients', '').strip() else "未知食材"
                # 5.格式化过敏原
                allergens_text = item.get('allergens') if item.get('allergens', '').strip() else "无过敏原"

                # 6.拼接每个菜品的完整信息字符串
                menu_string = f"菜品ID:{item['id']}|菜品名称:{item['dish_name']}|价格:¥{item['price']:.2f}|菜品描述:{description_text}|分类:{item['category']}|辣度:{spice_text}|口味:{item['flavor']}|主要食材:{main_ingredients_text}|烹饪方法:{item['cooking_method']}|素食:{vegetarian_text}|过敏原:{allergens_text}"

                menu_strings.append(menu_string)

            # 将所有菜品信息用换行符连接成一个大字符串
            all_menu_info = "\n".join(menu_strings)
            logger.info(f"已成功查询到菜品信息，菜品数量: {len(menu_strings)}个")
            return all_menu_info

    except Exception as e:
        logger.error(f"查询菜品信息失败: {e}")
        return "查询菜品信息失败"

def get_menu_items() -> List[Dict[str,Any]]:
    """
    获取菜单区域展示
    Returns:
        字典列表:List[Dict[str,Any]]: 菜单项列表
    """
    try:
        with DataBaseConnection() as db:
            query_sql = """
                        SELECT 
                            id, dish_name, price, description, category, 
                            spice_level, flavor, main_ingredients, cooking_method, 
                            is_vegetarian, allergens, is_available
                        FROM menu_items 
                        WHERE is_available = 1
                        ORDER BY category, dish_name
            """

            # 2. 执行查询语句
            db.cursor.execute(query_sql)

            # 3. 获取查询结果
            menu_items_result = db.cursor.fetchall()

            if not menu_items_result:
                logger.error(f"查询菜品信息失败: 没有找到任何菜品信息")
                return []

            menu_items = []
            for item in menu_items_result:
                # 辣度等级转换
                spice_levels = {0: "不辣", 1: "微辣", 2: "中辣", 3: "重辣"}
                spice_text = spice_levels.get(item['spice_level'], "未知")

                # 处理数据
                processed_item = {
                    "id": item['id'],
                    "dish_name": item['dish_name'],
                    "price": float(item['price']),
                    "formatted_price": f"¥{item['price']:.2f}",
                    "description": item['description'] or "暂无描述",
                    "category": item['category'],
                    "spice_level": item['spice_level'],
                    "spice_text": spice_text,
                    "flavor": item['flavor'] or "暂无口味",
                    "main_ingredients": item['main_ingredients'] or "暂无主要食材",
                    "cooking_method": item['cooking_method'] or "暂无烹饪方法",
                    "is_vegetarian": bool(item['is_vegetarian']),
                    "vegetarian_text": "是" if item['is_vegetarian'] else "否",
                    "allergens": item['allergens'] if item['allergens'] and item['allergens'].strip() else "暂无过敏原",
                    "is_available": bool(item['is_available'])
                }
                menu_items.append(processed_item)

                logger.info(f"已成功查询到菜品信息，菜品数量: {len(menu_items)}个,并结构化菜品信息")
                return menu_items
    except Exception as e:
        logger.error(f"查询菜单区域展示失败: {e}")
        return "查询菜品信息失败"


if __name__ == "__main__":
    print("测试所有菜品信息的字符串")
    menu_item_str = get_all_menu_items()
    print(menu_item_str)




