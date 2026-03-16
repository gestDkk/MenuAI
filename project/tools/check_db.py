"""
数据库检查脚本 - 用于排查菜品数据查询失败的问题
"""
import mysql.connector
import os
from dotenv import load_dotenv
import logging

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger()

load_dotenv()

def check_database():
    """检查数据库连接和表数据"""
    
    # 1. 数据库配置
    host = os.getenv("MYSQL_HOST", "localhost")
    port = os.getenv("MYSQL_PORT", "3306")
    user = os.getenv("MYSQL_USER_NAME", "root")
    password = os.getenv("MYSQL_USER_PASSWORD", "1234")
    db_name = os.getenv("MYSQL_DB_NAME", "menu")
    
    logger.info(f"尝试连接数据库：{host}:{port}/{db_name}")
    
    try:
        # 2. 连接数据库
        connection = mysql.connector.connect(
            host=host,
            port=port,
            user=user,
            password=password,
            database=db_name,
            charset="utf8"
        )
        
        logger.info("✅ 数据库连接成功")
        
        cursor = connection.cursor(dictionary=True)
        
        # 3. 检查表是否存在
        cursor.execute("""
            SELECT table_name 
            FROM information_schema.tables 
            WHERE table_schema = %s AND table_name = 'menu_items'
        """, (db_name,))
        
        tables = cursor.fetchall()
        
        if not tables:
            logger.error("❌ menu_items 表不存在！")
            return False
        
        logger.info("✅ menu_items 表存在")
        
        # 4. 检查表中总记录数
        cursor.execute("SELECT COUNT(*) as total FROM menu_items")
        total_count = cursor.fetchone()['total']
        logger.info(f"📊 menu_items 表总记录数：{total_count}")
        
        # 5. 检查可用的菜品数量 (is_available = 1)
        cursor.execute("""
            SELECT COUNT(*) as available_count 
            FROM menu_items 
            WHERE is_available = 1
        """)
        available_count = cursor.fetchone()['available_count']
        logger.info(f"📊 可用的菜品数量 (is_available=1): {available_count}")
        
        if available_count == 0:
            logger.warning("⚠️ 警告：没有可用的菜品 (is_available=0)")
            logger.info("请检查数据库中的菜品数据，确保至少有一条记录的 is_available = 1")
            
            # 显示所有菜品的 is_available 状态
            cursor.execute("SELECT id, dish_name, is_available FROM menu_items LIMIT 10")
            sample_data = cursor.fetchall()
            logger.info("前 10 条菜品的可用状态:")
            for item in sample_data:
                status = "✅ 可用" if item['is_available'] == 1 else "❌ 不可用"
                logger.info(f"  - ID:{item['id']}, 名称:{item['dish_name']}, 状态:{status}")
        else:
            # 6. 显示部分可用的菜品
            cursor.execute("""
                SELECT id, dish_name, price, category, is_available 
                FROM menu_items 
                WHERE is_available = 1 
                LIMIT 5
            """)
            available_items = cursor.fetchall()
            logger.info("✅ 部分可用的菜品示例:")
            for item in available_items:
                logger.info(f"  - ID:{item['id']}, 名称:{item['dish_name']}, 价格:¥{item['price']}, 分类:{item['category']}")
        
        cursor.close()
        connection.close()
        
        return available_count > 0
        
    except mysql.connector.Error as e:
        logger.error(f"❌ 数据库连接失败：{e}")
        return False
    except Exception as e:
        logger.error(f"❌ 检查过程出错：{e}")
        import traceback
        logger.error(traceback.format_exc())
        return False

if __name__ == '__main__':
    logger.info("=" * 60)
    logger.info("开始检查数据库...")
    logger.info("=" * 60)
    
    success = check_database()
    
    logger.info("=" * 60)
    if success:
        logger.info("✅ 数据库检查完成，有可用的菜品数据")
    else:
        logger.info("❌ 数据库检查完成，但没有可用的菜品数据")
        logger.info("\n解决方案:")
        logger.info("1. 检查 MySQL 服务是否正常运行")
        logger.info("2. 确认数据库 menu 是否存在")
        logger.info("3. 确认表 menu_items 是否存在")
        logger.info("4. 向 menu_items 表中插入一些测试数据，并确保 is_available = 1")
    logger.info("=" * 60)
