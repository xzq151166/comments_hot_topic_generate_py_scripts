#!/usr/bin/env python3
"""
轻量级热门话题刷新客户端
每隔5秒获取热门话题并展示
"""
import asyncio
import json
import time
import threading
from typing import List, Dict, Any
from dataclasses import dataclass, asdict
from datetime import datetime
from flask import Flask, render_template, jsonify, send_from_directory
import requests
from aiohttp import ClientSession, ClientTimeout
import logging
import os

# 配置日志
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)


@dataclass
class HotTopic:
    """热门话题数据模型"""
    topic_id: int
    topic_title: str
    tags: List[str]
    hot_value: int
    rank: int
    update_time: str

    def to_dict(self) -> Dict[str, Any]:
        return {
            "id": self.topic_id,
            "title": self.topic_title,
            "tags": self.tags,
            "hot_value": self.hot_value,
            "rank": self.rank,
            "update_time": self.update_time
        }


class HotTopicClient:
    """热门话题客户端"""

    def __init__(self, api_url: str = "http://localhost:8080/api/hotTopics/list"):
        self.api_url = api_url
        self.current_topics: List[HotTopic] = []
        self.update_interval = 5  # 5秒更新一次
        self.is_running = False
        self.last_update_time = None
        self.session = None

    def _parse_tags(self, tag_str: str) -> List[str]:
        """解析标签字符串"""
        if not tag_str:
            return []
        # 支持逗号、顿号、空格分隔
        tags = []
        for sep in [',', '、', ' ', ';']:
            if sep in tag_str:
                tags = [t.strip() for t in tag_str.split(sep) if t.strip()]
                break
        if not tags:
            tags = [tag_str.strip()]
        return tags[:3]  # 最多显示3个标签

    async def fetch_hot_topics_async(self) -> List[HotTopic]:
        """异步获取热门话题"""
        timeout = ClientTimeout(total=10)
        try:
            async with ClientSession(timeout=timeout) as session:
                async with session.get(self.api_url) as response:
                    if response.status == 200:
                        data = await response.json()
                        return self._parse_response(data)
                    else:
                        logger.error(f"HTTP {response.status}: {await response.text()}")
                        return []
        except Exception as e:
            logger.error(f"获取数据失败: {e}")
            return []

    def fetch_hot_topics_sync(self) -> List[HotTopic]:
        """同步获取热门话题"""
        try:
            response = requests.get(self.api_url, timeout=10)
            if response.status_code == 200:
                data = response.json()
                return self._parse_response(data)
            else:
                logger.error(f"HTTP {response.status_code}: {response.text}")
                return []
        except Exception as e:
            logger.error(f"获取数据失败: {e}")
            return []

    def _parse_response(self, data: Any) -> List[HotTopic]:
        """解析API响应"""
        topics = []

        # 处理不同格式的响应
        if isinstance(data, dict):
            # 如果返回的是字典，尝试获取数据列表
            items = data.get('data', []) or data.get('items', []) or data.get('topics', [])
        elif isinstance(data, list):
            items = data
        else:
            items = []

        for i, item in enumerate(items[:20]):  # 最多显示20条
            try:
                if isinstance(item, dict):
                    topic_id = item.get('id', i + 1)
                    title = item.get('topicTitle') or item.get('title') or f"话题{i + 1}"
                    tag_str = item.get('tags') or item.get('tag') or ""
                    hot_value = item.get('hotValue') or item.get('heat', 0)

                    topics.append(HotTopic(
                        topic_id=topic_id,
                        topic_title=title,
                        tags=self._parse_tags(tag_str),
                        hot_value=int(hot_value),
                        rank=i + 1,
                        update_time=datetime.now().strftime("%H:%M:%S")
                    ))
                elif isinstance(item, str):
                    # 如果是字符串，直接作为标题
                    topics.append(HotTopic(
                        topic_id=i + 1,
                        topic_title=item,
                        tags=["热"],
                        hot_value=1000 - i * 50,
                        rank=i + 1,
                        update_time=datetime.now().strftime("%H:%M:%S")
                    ))
            except Exception as e:
                logger.warning(f"解析话题数据失败: {e}, 数据: {item}")
                continue

        # 如果API没有返回数据，生成模拟数据
        if not topics:
            topics = self._generate_mock_data()

        return topics

    def _generate_mock_data(self) -> List[HotTopic]:
        """生成模拟数据（当API不可用时）"""
        mock_topics = [
            {"title": "人工智能助力科学新发现", "tags": "新,热", "heat": 9850},
            {"title": "Python 3.12 发布新特性解析", "tags": "新,爆", "heat": 8765},
            {"title": "Vue 3.4 性能优化指南", "tags": "热,荐", "heat": 7654},
            {"title": "深度学习在医疗影像中的应用", "tags": "热", "heat": 6543},
            {"title": "WebAssembly 开发生态现状", "tags": "新", "heat": 5432},
            {"title": "TypeScript 5.0 新特性速览", "tags": "新,热", "heat": 4321},
            {"title": "微前端架构实践案例", "tags": "热", "heat": 3210},
            {"title": "Rust 在Web开发中的崛起", "tags": "新,荐", "heat": 2109},
            {"title": "低代码平台发展前景分析", "tags": "热,讨", "heat": 1098},
            {"title": "量子计算最新研究进展", "tags": "新,爆", "heat": 987}
        ]

        return [
            HotTopic(
                topic_id=i + 1,
                topic_title=topic["title"],
                tags=self._parse_tags(topic["tags"]),
                hot_value=topic["heat"],
                rank=i + 1,
                update_time=datetime.now().strftime("%H:%M:%S")
            )
            for i, topic in enumerate(mock_topics)
        ]

    async def start_async(self):
        """启动异步更新循环"""
        self.is_running = True
        logger.info(f"开始监控热门话题，更新间隔: {self.update_interval}秒")

        while self.is_running:
            try:
                topics = await self.fetch_hot_topics_async()
                if topics:
                    self.current_topics = topics
                    self.last_update_time = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
                    logger.info(f"更新{len(topics)}条话题，最后更新: {self.last_update_time}")
            except Exception as e:
                logger.error(f"更新失败: {e}")

            await asyncio.sleep(self.update_interval)

    def start_sync(self):
        """启动同步更新循环（用于后台线程）"""
        self.is_running = True
        logger.info(f"开始同步监控热门话题，更新间隔: {self.update_interval}秒")

        while self.is_running:
            try:
                topics = self.fetch_hot_topics_sync()
                if topics:
                    self.current_topics = topics
                    self.last_update_time = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
                    logger.info(f"同步更新{len(topics)}条话题，最后更新: {self.last_update_time}")
            except Exception as e:
                logger.error(f"同步更新失败: {e}")

            time.sleep(self.update_interval)

    def stop(self):
        """停止更新"""
        self.is_running = False
        logger.info("停止热门话题监控")


# 创建Flask应用
app = Flask(__name__,
            template_folder='templates',
            static_folder='static')
client = HotTopicClient()


# 路由
@app.route('/')
def index():
    """首页"""
    return render_template('index.html')


@app.route('/api/topics')
def get_topics():
    """获取当前话题列表API"""
    return jsonify({
        "code": 200,
        "message": "success",
        "data": [topic.to_dict() for topic in client.current_topics],
        "update_time": client.last_update_time or datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "total": len(client.current_topics)
    })


@app.route('/health')
def health_check():
    """健康检查"""
    return jsonify({
        "status": "healthy",
        "update_interval": client.update_interval,
        "is_running": client.is_running,
        "last_update": client.last_update_time
    })


def start_background_task():
    """启动后台更新任务"""
    thread = threading.Thread(target=client.start_sync, daemon=True)
    thread.start()
    logger.info("后台更新线程已启动")


def open_browser():
    """自动打开浏览器"""
    import webbrowser
    import time
    time.sleep(2)  # 等待服务器启动
    webbrowser.open('http://localhost:5000')
    logger.info("正在打开浏览器...")


def main():
    """主函数"""
    print("=" * 60)
    print("热门话题监控客户端")
    print("=" * 60)
    print(f"API地址: {client.api_url}")
    print(f"更新间隔: {client.update_interval}秒")
    print(f"本地服务: http://localhost:5000")
    print("=" * 60)

    # 启动后台更新线程
    start_background_task()

    # 启动Flask应用
    try:
        # 在新线程中打开浏览器
        browser_thread = threading.Thread(target=open_browser, daemon=True)
        browser_thread.start()

        app.run(
            host='0.0.0.0',
            port=5000,
            debug=False,
            threaded=True
        )
    except KeyboardInterrupt:
        logger.info("接收到中断信号，正在停止...")
        client.stop()
    except Exception as e:
        logger.error(f"启动失败: {e}")
        client.stop()


if __name__ == '__main__':
    # 创建必要的目录
    os.makedirs('templates', exist_ok=True)
    os.makedirs('static/css', exist_ok=True)
    os.makedirs('static/js', exist_ok=True)

    # 生成HTML模板
    with open('templates/index.html', 'w', encoding='utf-8') as f:
        f.write("""<!DOCTYPE html>
<html lang="zh-CN">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>热门话题</title>
    <link rel="stylesheet" href="{{ url_for('static', filename='css/style.css') }}">
</head>
<body>
    <div class="container">
        <header class="header">
            <h1>热门话题</h1>
            <div class="controls">
                <span id="updateInfo">最后更新: --:--:--</span>
                <button class="btn" id="refreshBtn">刷新</button>
                <select id="intervalSelect">
                    <option value="5">5秒</option>
                    <option value="10">10秒</option>
                    <option value="30">30秒</option>
                    <option value="60">1分钟</option>
                </select>
            </div>
        </header>

        <main class="main-content">
            <table class="topic-table">
                <thead>
                    <tr>
                        <th class="col-rank">排名</th>
                        <th class="col-title">话题</th>
                        <th class="col-tags">标签</th>
                        <th class="col-heat">热度</th>
                    </tr>
                </thead>
                <tbody id="hotList">
                    <tr>
                        <td colspan="4" class="loading">正在加载...</td>
                    </tr>
                </tbody>
            </table>
        </main>
    </div>

    <script src="{{ url_for('static', filename='js/app.js') }}"></script>
</body>
</html>""")

    # 生成CSS文件
    with open('static/css/style.css', 'w', encoding='utf-8') as f:
        f.write("""/* 基础样式 */
* {
    margin: 0;
    padding: 0;
    box-sizing: border-box;
}

body {
    font-family: 'Microsoft YaHei', Arial, sans-serif;
    background: #f5f5f5;
    color: #333;
    line-height: 1.6;
}

.container {
    max-width: 1000px;
    margin: 0 auto;
    padding: 20px;
}

/* 头部样式 */
.header {
    background: white;
    border: 1px solid #ddd;
    padding: 15px 20px;
    margin-bottom: 20px;
    display: flex;
    justify-content: space-between;
    align-items: center;
}

.header h1 {
    font-size: 20px;
    color: #333;
    font-weight: normal;
}

.controls {
    display: flex;
    align-items: center;
    gap: 15px;
}

.controls span {
    font-size: 14px;
    color: #666;
}

.btn {
    background: #007bff;
    color: white;
    border: none;
    padding: 6px 15px;
    cursor: pointer;
    font-size: 14px;
}

.btn:hover {
    background: #0056b3;
}

.controls select {
    padding: 6px 10px;
    border: 1px solid #ddd;
    font-size: 14px;
}

/* 主内容区 */
.main-content {
    background: white;
    border: 1px solid #ddd;
}

.topic-table {
    width: 100%;
    border-collapse: collapse;
}

.topic-table thead {
    background: #f8f9fa;
}

.topic-table th {
    padding: 12px;
    text-align: left;
    font-weight: normal;
    border-bottom: 2px solid #ddd;
    font-size: 14px;
}

.topic-table td {
    padding: 12px;
    border-bottom: 1px solid #eee;
    font-size: 14px;
}

.topic-table tbody tr:hover {
    background: #f8f9fa;
}

.col-rank {
    width: 60px;
    text-align: center;
}

.col-title {
    width: auto;
}

.col-tags {
    width: 120px;
}

.col-heat {
    width: 100px;
    text-align: right;
}

.loading {
    text-align: center;
    color: #666;
    padding: 40px;
}

/* 标签样式 */
.tag {
    display: inline-block;
    padding: 2px 8px;
    margin-right: 5px;
    font-size: 12px;
    border: 1px solid #ddd;
    background: #f8f9fa;
    color: #666;
}

.tag.new {
    background: #e7f3ff;
    color: #0066cc;
    border-color: #b3d9ff;
}

.tag.hot {
    background: #fff0e7;
    color: #cc6600;
    border-color: #ffcc99;
}

.tag.boom {
    background: #ffe7e7;
    color: #cc0000;
    border-color: #ff9999;
}

.tag.rec {
    background: #e7f0ff;
    color: #0033cc;
    border-color: #99b3ff;
}

/* 响应式设计 */
@media (max-width: 768px) {
    .container {
        padding: 10px;
    }

    .header {
        flex-direction: column;
        gap: 10px;
        align-items: flex-start;
    }

    .topic-table {
        font-size: 12px;
    }

    .topic-table th,
    .topic-table td {
        padding: 8px;
    }
}""")

    # 生成JavaScript文件
    with open('static/js/app.js', 'w', encoding='utf-8') as f:
        f.write("""class HotTopicApp {
    constructor() {
        this.updateInterval = 5000; // 5秒
        this.isAutoRefresh = true;
        this.lastUpdateTime = null;
        this.timer = null;

        this.init();
    }

    init() {
        this.bindEvents();
        this.loadTopics();
        this.startAutoRefresh();
    }

    bindEvents() {
        // 手动刷新按钮
        document.getElementById('refreshBtn').addEventListener('click', () => {
            this.loadTopics();
        });

        // 更新间隔选择
        document.getElementById('intervalSelect').addEventListener('change', (e) => {
            this.updateInterval = parseInt(e.target.value) * 1000;
            this.restartAutoRefresh();
        });
    }

    startAutoRefresh() {
        if (this.timer) {
            clearInterval(this.timer);
        }
        this.timer = setInterval(() => {
            this.loadTopics();
        }, this.updateInterval);
    }

    restartAutoRefresh() {
        this.startAutoRefresh();
    }

    async loadTopics() {
        try {
            this.showLoading(true);
            const response = await fetch('/api/topics');
            const data = await response.json();

            if (data.code === 200) {
                this.renderTopics(data.data);
                this.updateStats(data);
            } else {
                throw new Error(data.message || '加载失败');
            }
        } catch (error) {
            console.error('加载话题失败:', error);
            this.showError('加载失败，请检查网络连接');
        } finally {
            this.showLoading(false);
        }
    }

    renderTopics(topics) {
        const hotList = document.getElementById('hotList');
        if (!topics || topics.length === 0) {
            hotList.innerHTML = '<tr><td colspan="4" class="loading">暂无热门话题</td></tr>';
            return;
        }

        hotList.innerHTML = topics.map((topic) => {
            const tagsHtml = topic.tags.map(tag => this.renderTag(tag)).join('');
            return `
                <tr data-id="${topic.id}">
                    <td class="col-rank">${topic.rank}</td>
                    <td class="col-title">${this.escapeHtml(topic.title)}</td>
                    <td class="col-tags">${tagsHtml}</td>
                    <td class="col-heat">${topic.hot_value.toLocaleString()}</td>
                </tr>
            `;
        }).join('');
    }

    renderTag(tag) {
        const tagClass = this.getTagClass(tag);
        return `<span class="tag ${tagClass}">${tag}</span>`;
    }

    getTagClass(tag) {
        const tagMap = {
            '新': 'new',
            '热': 'hot',
            '爆': 'boom',
            '荐': 'rec',
            '讨': 'other'
        };
        return tagMap[tag] || 'other';
    }

    updateStats(data) {
        const now = new Date();
        const timeStr = now.toTimeString().split(' ')[0];
        document.getElementById('updateInfo').textContent = `最后更新: ${timeStr}`;
        this.lastUpdateTime = now;
    }

    showUpdateAnimation() {
        // 简化版本，不需要动画
    }

    showLoading(show) {
        const refreshBtn = document.getElementById('refreshBtn');
        refreshBtn.disabled = show;
    }

    showError(message) {
        const hotList = document.getElementById('hotList');
        hotList.innerHTML = `<tr><td colspan="4" class="loading">${message}</td></tr>`;
    }

    escapeHtml(text) {
        const div = document.createElement('div');
        div.textContent = text;
        return div.innerHTML;
    }
}

// 全局应用实例
let app;

// 页面加载完成后初始化应用
document.addEventListener('DOMContentLoaded', () => {
    app = new HotTopicApp();
});""")

    # 检查依赖并启动
    print("\n正在检查依赖...")
    try:
        import flask
        import requests
        import aiohttp

        print("✓ 所有依赖已安装")
    except ImportError as e:
        print(f"✗ 缺少依赖: {e}")
        print("请运行: pip install -r requirements.txt")
        #return

    print("\n启动服务中...")
    main()