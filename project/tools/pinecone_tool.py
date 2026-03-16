"""
Pinecone向量数据库工具模块

该模块提供Pinecone向量数据库的连接和操作功能，
用于存储和查询菜品信息的向量化数据，支持语义搜索
"""
import os
import logging
from typing import List, Dict, Any
from dotenv import load_dotenv
import dashscope
from pinecone import Pinecone, ServerlessSpec
from http import HTTPStatus

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger()
from pinecone import Pinecone

load_dotenv()


class PineconeVectorDB:
    """
    Pinecone向量数据库工具类
    """
    def __init__(self):
        """初始化Pinecone连接配置"""
        # 1.配置环境变量
        self.dashscope_api_key = os.getenv("DASHSCOPE_API_KEY")
        self.pinecone_api_key = os.getenv("PINECONE_API_KEY")
        self.pinecone_env = os.getenv("PINECONE_ENV","us-east-1")

        # 2.配置向量数据库参数
        self.index_name = "menu-items1" #菜品索引名称
        self.model_name = "text-embedding-v4" #DashScope嵌入模型
        self.dimension = 1536 #嵌入向量的维度

        # 3.初始化Pinecone连接和索引
        self.pc = None
        self.index = None

    def initialize_connection(self) -> bool:
        """
        初始化Pinecone连接和索引
        :return 同步结果bool
        """

        try:
            # 1.初始化Pinecone客户端
            if not self.pinecone_api_key:
                logger.error("请设置DashScope API Key")
                return False

            # 2.初始化DashScope客户端
            self.pc = Pinecone(api_key=self.pinecone_api_key)

            # 3.创建或连接索引
            if not self.pc.has_index(self.index_name):
                self.pc.create_index(
                    name=self.index_name,
                    dimension=self.dimension,
                    metric="cosine",
                    spec=ServerlessSpec(
                        cloud="aws",
                        region=self.pinecone_env,
                    ),
                )

            # 4.获取索引对象
            self.index = self.pc.Index(self.index_name)
            return True
        except Exception as e:
            logger.error(f"初始化Pinecone连接失败: {e}")
            return False

    def get_dashscope_embedding(self, text: str) -> List[float]:
        """
        使用Dashscope生成文本向量
        :arg:
            text:str: 输入的文本
        :return
            List[float]: 生成的向量
        """

        try:
            # 1.初始化DashScope客户端，指定嵌入模型名称和维度
            resp = dashscope.TextEmbedding.call(
                model=self.model_name,
                input=text,
                dimension=self.dimension,
            )

            # 2.判断响应状态码是否为200
            if resp.status_code == HTTPStatus.OK:
                embedding = resp.get('output').get('embeddings')[0].get('embedding')
                return embedding
            else:
                logger.error(f"使用Dashscope生成文本向量失败: {resp.status_code}")
                return []
        except Exception as e:
            logger.error(f"使用Dashscope生成文本向量失败: {e}")
            return []

    def delete_all_items_vector_data(self) -> bool:
        """
        删除向量数据库所有向量数据
        :return
            删除结果 bool
        """
        try:
            # 1.判断向量数据库是否初始化
            if not self.index and not self.initialize_connection():
                return False

            # 2.获取所有索引信息
            stats = self.index.describe_index_stats()
            count = stats.total_vector_count
            if count == 0:
                return True

            # 4.删除所有向量数据
            self.index.delete(delete_all=True)
            return True
        except Exception as e:
            logger.error(f"删除向量数据库所有向量数据失败: {e}")
            return False

    def _get_menu_data_from_db(self) -> str:
        """
        从数据库中获取菜品数据
        :return:
            str: 菜品数据
        """
        try:
            from project.tools.db_tool import get_all_menu_items
            return get_all_menu_items()
        except Exception as e:
            logger.error(f"从数据库中获取菜品数据失败: {e}")
            return ""

    def _validate_datasource(self, validation_content: str) -> bool:
        """
        检查菜单数据有效性
        :arg:
            menu_data: str: 菜品数据
        :return:
            bool: 检查结果
        """
        # 1.校验是否有
        if not validation_content:
            logger.error("数据源不存在")
            return False

        # 2.校验是否能用
        validate_result_str = ("没有找到任何菜单信息","查询菜品信息失败")

        # 3.判断最终结果
        return not validation_content.startswith(validate_result_str)


    def _split_menu_data(self, split_content: str) -> List[str]:
        """
         文本分割逻辑

        Args:
            menu_data: str:  菜品数据字符串

        Returns:
            List[str]: 分割后的文本列表
        """
        try:
            # 1.定义文本分割器(递归文本切分器)
            from langchain_text_splitters import RecursiveCharacterTextSplitter
            text_splitter = RecursiveCharacterTextSplitter(chunk_size=100, chunk_overlap=20, separators=["\n"],length_function=len)

            # 2.切割
            docs = text_splitter.create_documents([split_content])

            clearn_docs = []
            # 3.处理切后的文档列表
            for doc in docs:
                # 提取的文档对象的内容
                page_content = doc.page_content

                # 提取的文档对象的内容做一个小清洗
                clearn_content = page_content.strip()
                clearn_docs.append(clearn_content)
                print(f"菜品信息切割后的块个数:{len(clearn_docs)}")
            return clearn_docs
        except Exception as e:
            logger.error(f"文本分割失败: {e}")
            return []

    def search_similar_menu(self, query: str, top_k: int = 2) -> List[Dict[str, Any]]:
        """
        查询相似的菜品
        :arg:
            query: str: 查询的文本
            top_k: int: 返回的相似度最高的菜品数量
        :return:
            List[Dict[str, Any]]: 相似度最高的菜品列表
        """
        try:
            # 1.初始化检查
            if not self.index and not self.initialize_connection():
                logger.error("索引不存在")
                return False

            # 2.向量问题
            query_vector = self.get_dashscope_embedding(query)

            # 3.判断向量是否有效
            if not query_vector or len(query_vector) != self.dimension:
                logger.error("向量值不存在或者维度不匹配")
                return False

            # 4.执行语义检索
            similar_result = self.index.query(
                vector = query_vector,
                top_k = top_k,
                include_metadata = True,
            )

            # 5.提取相关文档结果
            matches_result = similar_result['matches']

            if not matches_result:
                logger.error("没有找到任何匹配的菜品")
                return []

            final_matches_result = []
            for item in matches_result:
                match_item = {
                    'id': item['id'],
                    'score': item['score'],
                    "content": item['metadata']['content'],
                    "line_number": item['metadata']['line_number']
                }
                final_matches_result.append(match_item)
            logger.info(f"相似度最高的菜品数量:{len(final_matches_result)}")
            return final_matches_result
        except Exception as e:
            logger.error(f"查询相似的菜品失败: {e}")
            return []

    def upsert_menu_data(self, menu_data: str = None, batch_size: int = 30, clear_existing: bool = True) -> bool:
        """
        将菜品数据插入向量数据库
        :arg:
            menu_data: str: 菜品数据，默认为None
            batch_size: int: 每批次插入数据的数量，默认为30
            clear_existing: bool: 是否清除现有pinecone中向量数据
        :return:
            bool: 同步结果
        """

        try:
            if not menu_data:
                from project.tools.db_tool import get_all_menu_items
                # 1.从数据库查
                menu_item_str = get_all_menu_items()

                # 2.校验数据源
                if not self._validate_datasource(menu_item_str):
                    logger.error("校验数据源失败，不能进行向量")
                    return False

                # 3.对加载到的数据切分
                embedding_chunks = self._split_menu_data(menu_item_str)
                if not embedding_chunks:
                    logger.error("数据源切分失败，不能进行向量")
                    return False

                # 4.对切分后的chunk进行向量操作
                batch = []
                for line_num,chunk in enumerate(embedding_chunks,1):
                    # 对chunk进行向量操作
                    vector_content = self.get_dashscope_embedding(chunk)
                    # 判断向量结果
                    if not vector_content or len(vector_content) != self.dimension:
                        logger.error("向量值不存在或者维度不匹配")
                        return False

                    # 判断索引对象
                    if not self.index and not self.initialize_connection():
                        logger.error("索引对象不存在")
                        return False

                    # 准备一些元数据
                    menu_medata = {
                        "content": chunk,
                        "line_number": line_num,
                        "dish_id": f"奖品ID{line_num}",
                        "type": "menu_item",
                    }

                    # 准备向量数据的唯一标识
                    unique_vector_id = f"{line_num}"

                    batch.append((unique_vector_id, vector_content, menu_medata))

                    # 将文本向量的结果插入到向量数据库中
                    if len(batch) >= batch_size:
                        self.index.upsert(vectors=batch)
                        batch = []
                if batch:
                    self.index.upsert(vectors=batch)
                logger.info("切分之后的文本内容成功存入到向量数据库中...")
                return True
            else:
                logger.info("处理文本数据")
                logger.info("向量化文本数据")
                logger.info("向量结果存储到向量数据库")
                return False
        except Exception as e:
            logger.error(f"同步数据到向量数据库失败{e}")
            return  False

def pinecone_input(menu_data: str = None,clear_existing: bool = True) -> bool:
    """
    将菜品数据输入到pinecone向量数据库中
    :param menu_data:
    :param clear_existing:
    :return:
    """
    return pinecone_db.upsert_menu_data(menu_data, clear_existing=clear_existing)

def search_menu_items(query: str = None, top_k: int = 2) -> List[str]:
    """
    根据查询搜索相关菜品
    :param query:
    :param top_k:
    :return:
    """
    match_result = pinecone_db.search_similar_menu(query, top_k=top_k)

    if not match_result:
        return []

    return [item['content'] for item in match_result]

def search_menu_items_with_ids(query: str = None, top_k: int = 2) -> Dict[str, Any]:
    """
    根据查询搜索相关菜品
    :param query:
    :param top_k:
    :return:
    """

    match_result = pinecone_db.search_similar_menu(query=query, top_k=top_k)
    if not match_result:
        return []

    ids = []
    for item in match_result:
        content = item['content']
        import re
        re_match = re.match(r"菜品ID:(\d+)", content)

        id = re_match.group(1) if re_match else item['id']

        ids.append(id)
    return {
        "content": [item['content'] for item in match_result],
        "ids": ids,
        "scores": [item['score'] for item in match_result],
    }

pinecone_db = PineconeVectorDB()

if __name__ == '__main__':
    # print("Pinecone向量数据库初始化检查...")
    # pinecone_db.initialize_connection()

    # print("将菜品数据插入向量数据库...")
    # pinecone_db.upsert_menu_data(menu_data=None, batch_size=30)
    #
    # print("菜品的相似度检索")
    # matches_result = pinecone_db.search_similar_menu(query="请给我推荐川菜系列的菜品")
    # for match in matches_result:
    #     print(match)

    print("菜品的相似度检索，使用全局方法")

    similar_content = search_menu_items_with_ids(query="请给我推荐川菜系列的菜品", top_k=2)

    print(similar_content)



















