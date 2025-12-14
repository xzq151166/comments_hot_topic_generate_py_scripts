import pymysql
import requests
import time
import json
import random
from datetime import datetime, date


class CommentSender:
    """
    评论数据发送器，从数据库读取评论并发送到API接口
    """

    def __init__(self, db_config, api_url, interval=0.5):
        """
        初始化发送器

        :param db_config: 数据库连接配置
        :param api_url: API接口地址
        :param interval: 发送间隔时间（秒）
        """
        self.db_config = db_config
        self.api_url = api_url
        self.interval = interval
        self.connection = None

    def connect_database(self):
        """连接数据库"""
        try:
            self.connection = pymysql.connect(**self.db_config)
            print("数据库连接成功")
            return True
        except Exception as e:
            print(f"数据库连接失败: {e}")
            return False

    def datetime_serializer(self, obj):
        """处理日期时间对象的JSON序列化"""
        if isinstance(obj, (datetime, date)):
            return obj.isoformat()
        raise TypeError(f"Object of type {type(obj)} is not JSON serializable")

    def fetch_comments(self, batch_size=100):
        """
        从数据库分批次读取评论数据

        :param batch_size: 每批读取的数据量
        :return: 评论数据生成器
        """
        try:
            with self.connection.cursor(pymysql.cursors.DictCursor) as cursor:
                # 按id顺序读取数据
                query = """
                SELECT id, post_id, post_title, post_user_nickname, post_publish_time,
                       reply_user_nickname, reply_text, reply_like_count, reply_time, created_time
                FROM post_comments 
                ORDER BY id ASC
                """
                cursor.execute(query)

                while True:
                    # 分批读取，避免内存占用过大
                    results = cursor.fetchmany(batch_size)
                    if not results:
                        break

                    for row in results:
                        yield row

        except Exception as e:
            print(f"读取数据库失败: {e}")

    def send_comment(self, comment_data):
        """
        发送单条评论到API接口

        :param comment_data: 评论数据字典
        :return: 发送是否成功
        """
        try:
            # 生成随机统计数据
            # 如果原likeCount很小（小于10），则生成一个更大的随机值；否则基于原值生成一个范围
            original_like_count = comment_data.get('reply_like_count', 0) or 0
            if original_like_count < 10:
                like_count = random.randint(10, 500)  # 如果原值很小，生成10-500的随机值
            else:
                like_count = random.randint(original_like_count, original_like_count * 5)  # 基于原值生成范围
            
            # replyCount通常比likeCount少，生成1-100的随机值
            reply_count = random.randint(1, 100)
            
            # viewCount通常比likeCount多很多，生成100-10000的随机值
            view_count = random.randint(100, 10000)
            
            # 准备请求数据，处理日期时间序列化
            payload = {
                'id': comment_data['id'],
                'gameId': comment_data['post_id'],
                #'post_title': comment_data['post_title'],
               # 'post_user_nickname': comment_data['post_user_nickname'],
               #  'post_publish_time': comment_data['post_publish_time'].isoformat() if comment_data[
               #      'post_publish_time'] else None,
                'userNickName': comment_data['reply_user_nickname'],
                'content': comment_data['reply_text'],
                'likeCount': like_count,
                'replyCount': reply_count,
                'viewCount': view_count
                # 'likeCount': comment_data['reply_like_count'],
                # 'reply_time': comment_data['reply_time'].isoformat() if comment_data['reply_time'] else None,
                # 'created_time': comment_data['created_time'].isoformat() if comment_data['created_time'] else None
            }

            # 移除None值，避免序列化问题
            payload = {k: v for k, v in payload.items() if v is not None}

            headers = {
                'Content-Type': 'application/json',
                'User-Agent': 'CommentSender/1.0'
            }

            response = requests.post(
                self.api_url,
                data=json.dumps(payload, default=self.datetime_serializer),
                headers=headers,
                timeout=30  # 30秒超时
            )

            if response.status_code == 200:
                print(f"✓ 成功发送评论 ID: {comment_data['id']}")
                return True
            else:
                print(f"✗ 发送失败评论 ID: {comment_data['id']}, 状态码: {response.status_code}, 响应: {response.text}")
                return False

        except requests.exceptions.RequestException as e:
            print(f"✗ 请求异常评论 ID: {comment_data['id']}, 错误: {e}")
            return False
        except Exception as e:
            print(f"✗ 处理异常评论 ID: {comment_data['id']}, 错误: {e}")
            return False

    def run(self):
        """主运行方法"""
        if not self.connect_database():
            return

        try:
            total_sent = 0
            total_failed = 0

            print(f"开始发送评论数据到 {self.api_url}")
            print("=" * 50)

            for i, comment in enumerate(self.fetch_comments(), 1):
                print(f"处理第 {i} 条评论...")

                success = self.send_comment(comment)

                if success:
                    total_sent += 1
                else:
                    total_failed += 1

                # 如果不是最后一条，则等待指定间隔
                if i % 10 == 0:  # 每10条显示一次进度
                    print(f"进度: 已处理 {i} 条, 成功: {total_sent}, 失败: {total_failed}")

                time.sleep(self.interval)

            print("=" * 50)
            print(f"处理完成! 总计: {total_sent + total_failed} 条, 成功: {total_sent} 条, 失败: {total_failed} 条")

        except Exception as e:
            print(f"运行过程中发生错误: {e}")
        finally:
            if self.connection:
                self.connection.close()
                print("数据库连接已关闭")


def main():
    """主函数"""
    # 数据库配置 - 请根据您的实际配置修改
    db_config = {
        'host': 'localhost',
        'port': 3306,
        'user': 'root',
        'password': 'b4hkrhoGLb(p',  # 您的数据库密码
        'database': 'comments_resource',
        'charset': 'utf8mb4',
        'cursorclass': pymysql.cursors.DictCursor
    }

    # API接口配置
    api_url = 'http://localhost:8080/api/comments/commit'

    # 创建发送器实例
    sender = CommentSender(
        db_config=db_config,
        api_url=api_url,
        interval=0.5  # 发送间隔0.5秒
    )

    # 运行发送程序
    sender.run()


if __name__ == "__main__":
    main()