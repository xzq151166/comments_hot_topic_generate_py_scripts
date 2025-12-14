class HotTopicApp {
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
});