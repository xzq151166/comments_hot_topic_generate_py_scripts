import pymysql
from datetime import datetime
import logging
from typing import List, Dict, Any
from stock_stil import comments
import time

# 配置日志
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


class MySQLStorage:
    def __init__(self, host='localhost', user='root', password='your_password',
                 database='stock_comments', charset='utf8mb4'):
        """
        初始化MySQL连接
        """
        self.db_config = {
            'host': host,
            'user': user,
            'password': password,
            'database': database,
            'charset': charset,
            'autocommit': True
        }
        self.connection = None

    def connect(self):
        """建立数据库连接"""
        try:
            self.connection = pymysql.connect(**self.db_config)
            logger.info("成功连接到MySQL数据库")
            return True
        except Exception as e:
            logger.error(f"数据库连接失败: {e}")
            return False

    def disconnect(self):
        """关闭数据库连接"""
        if self.connection:
            self.connection.close()
            logger.info("数据库连接已关闭")


    def insert_comments_with_post_info(self, comments_data: List[Dict[str, Any]]) -> bool:
        """
        批量插入评论数据（包含帖子信息）
        使用INSERT IGNORE避免完全重复的评论
        """
        sql = """
        INSERT IGNORE INTO post_comments 
        (post_id, post_title, post_user_nickname, post_publish_time,
         reply_user_nickname, reply_text, reply_like_count, reply_time)
        VALUES (%s,  %s, %s, %s, %s, %s, %s, %s)
        """

        try:
            with self.connection.cursor() as cursor:
                values = []
                for comment_data in comments_data:
                    values.append((
                        comment_data['post_id'],
                        comment_data['post_title'],
                        comment_data['post_user_nickname'],
                        comment_data.get('post_publish_time'),
                        comment_data['reply_user_nickname'],
                        comment_data['reply_text'],
                        comment_data.get('reply_like_count', 0),
                        comment_data.get('reply_time', datetime.now())
                    ))

                cursor.executemany(sql, values)
                self.connection.commit()
                logger.info(f"成功插入 {len(comments_data)} 条评论数据")
                return True

        except Exception as e:
            logger.error(f"插入评论数据失败: {e}")
            self.connection.rollback()
            return False

    def get_comments_by_stock(self, stock_code: str, limit: int = 100):
        """根据股票代码获取评论"""
        sql = """
        SELECT post_id, post_title, reply_user_nickname, reply_text, reply_like_count, reply_time
        FROM post_comments 
        WHERE stock_code = %s 
        ORDER BY reply_time DESC 
        LIMIT %s
        """

        try:
            with self.connection.cursor(pymysql.cursors.DictCursor) as cursor:
                cursor.execute(sql, (stock_code, limit))
                return cursor.fetchall()
        except Exception as e:
            logger.error(f"查询评论失败: {e}")
            return []


def get_all_comments_for_post(post_id, max_pages=50):
    """
    获取一个帖子的所有评论（自动翻页）

    :param post_id: 帖子ID
    :param max_pages: 最大爬取页数（防止无限循环）
    :return: 该帖子的所有评论列表
    """
    all_comments = []

    for page in range(1, max_pages + 1):
        try:
            logger.info(f"正在爬取帖子 {post_id} 的第 {page} 页评论...")
            comments_list = comments.getEasyMoneyPostReplyList(post_id=post_id, page=page)

            # 如果当前页没有评论，说明已爬完所有页
            if not comments_list:
                logger.info(f"帖子 {post_id} 的第 {page} 页无数据，爬取完成")
                break

            # 将当前页的评论添加到总列表
            all_comments.extend(comments_list)
            logger.info(f"成功获取帖子 {post_id} 第 {page} 页的 {len(comments_list)} 条评论")

            # 添加延迟，避免请求过快
            time.sleep(1)

        except Exception as e:
            logger.error(f"获取帖子 {post_id} 第 {page} 页评论失败: {e}")
            break

    return all_comments

# 整合到您现有的代码中
def main():
    # 初始化数据库存储
    db_storage = MySQLStorage(
        host='localhost',
        user='root',
        password='b4hkrhoGLb(p',  # 请修改为您的MySQL密码
        database='comments_resource'
    )

    if not db_storage.connect():
        logger.error("无法连接到数据库，程序退出")
        return

    try:
        # 1. 获取股票吧的帖子列表（例如上证指数吧）
        #post_list = comments.getEastMoneyPostList(stock_code="zssh000001")
        post_list = crawl_posts_paginated()

        all_comments_data = []

        for post in post_list:
            print(f"帖子ID: {post.post_id}, 标题: {post.post_title}, 作者: {post.user_nickname}")

            # 2. 获取每个帖子的详细评论
            try:
                comments_list = get_all_comments_for_post(post.post_id)

                for comment in comments_list:
                    print(
                        f"评论用户: {post.user_nickname}, 内容: {comment.reply_text}, 点赞: {comment.reply_like_count}")

                    # 准备包含帖子信息的评论数据
                    comment_data = {
                        'post_id': post.post_id,
                        'post_title': post.post_title,
                        'post_user_nickname': post.user_nickname,
                        'post_publish_time': getattr(post, 'publish_time', None),
                        'reply_user_nickname': post.user_nickname,
                        'reply_text': comment.reply_text,
                        'reply_like_count': comment.reply_like_count,
                        'reply_time': getattr(comment, 'reply_time', datetime.now())
                    }
                    all_comments_data.append(comment_data)

            except Exception as e:
                logger.error(f"获取帖子 {post.post_id} 的评论失败: {e}")
                continue

        # 批量存储所有评论数据
        if all_comments_data:
            # 分批插入，避免单次插入数据量过大
            batch_size = 100
            for i in range(0, len(all_comments_data), batch_size):
                batch = all_comments_data[i:i + batch_size]
                db_storage.insert_comments_with_post_info(batch)

            logger.info(f"总共处理了 {len(post_list)} 个帖子的评论数据")
        else:
            logger.warning("没有获取到任何评论数据")

    except Exception as e:
        logger.error(f"爬取或存储过程中发生错误: {e}")

    finally:
        # 关闭数据库连接
        db_storage.disconnect()


from typing import List, Any
from stock_stil import comments


def crawl_posts_paginated(stock_code: str = "zssh000001", max_pages: int = 20, delay: float = 1) -> List[Any]:
    """
    分页爬取指定股票代码的帖子列表

    参数:
        stock_code (str): 股票代码，默认为'sh000001'
        max_pages (int): 最大爬取页数，默认为5
        delay (float): 请求间的延迟时间（秒），默认为1秒，用于避免请求过于频繁

    返回:
        List[Any]: 爬取到的所有帖子列表
    """
    all_posts = []  # 用于存储所有帖子

    for page_num in range(1, max_pages + 1):
        try:
            # 获取当前页的帖子数据
            current_page_posts = comments.getEastMoneyPostList(stock_code=stock_code, page=page_num)

            # 如果当前页没有数据，说明已到末页，停止爬取
            if not current_page_posts:
                print(f"第 {page_num} 页无数据，停止爬取。")
                break

            # 将当前页的帖子添加到总列表
            all_posts.extend(current_page_posts)
            print(f"已成功获取第 {page_num} 页的 {len(current_page_posts)} 条帖子。")

            # 添加请求延迟（最后一页后不需要延迟）
            if page_num < max_pages and delay > 0:
                time.sleep(delay)

        except Exception as e:
            print(f"获取第 {page_num} 页数据时出错: {e}")
            # 根据错误类型决定是否继续，这里选择中断爬取
            break

    print(f"爬取完成，总共获取了 {len(all_posts)} 条帖子。")
    return all_posts

if __name__ == "__main__":
    main()