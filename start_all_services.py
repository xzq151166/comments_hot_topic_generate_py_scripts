#!/usr/bin/env python3
"""
一键启动所有服务
按顺序启动：ali_model_proxy.py -> sent_comments.py -> refresh_hot_topic_client.py
每个服务启动间隔5秒
"""
import subprocess
import time
import sys
import os
from pathlib import Path

# 获取当前脚本所在目录
BASE_DIR = Path(__file__).parent.absolute()

# 服务配置
SERVICES = [
    {
        'name': '通义大模型代理服务',
        'script': 'ali_model_proxy.py',
        'description': 'Ali Model Proxy Service (端口: 5000)'
    },
    {
        'name': '模拟用户发送评论服务',
        'script': 'sent_comments.py',
        'description': 'Comment Sender Service'
    },
    {
        'name': '话题热门刷新客户端',
        'script': 'refresh_hot_topic_client.py',
        'description': 'Hot Topic Refresh Client (端口: 5000)'
    }
]

# 存储进程对象
processes = []


def print_header():
    """打印启动头部信息"""
    print("=" * 60)
    print("一键启动所有服务")
    print("=" * 60)
    print(f"工作目录: {BASE_DIR}")
    print(f"服务数量: {len(SERVICES)}")
    print("=" * 60)
    print()


def start_service(service_info, index):
    """启动单个服务"""
    script_path = BASE_DIR / service_info['script']
    
    # 检查文件是否存在
    if not script_path.exists():
        print(f"✗ [{index}/{len(SERVICES)}] {service_info['name']}")
        print(f"  错误: 文件不存在 - {script_path}")
        return None
    
    print(f"[{index}/{len(SERVICES)}] 正在启动: {service_info['name']}")
    print(f"  脚本: {service_info['script']}")
    print(f"  描述: {service_info['description']}")
    
    try:
        # 在Windows下使用subprocess.Popen启动Python脚本
        # 使用CREATE_NEW_CONSOLE标志，让每个服务在独立的控制台窗口运行
        process = subprocess.Popen(
            [sys.executable, str(script_path)],
            cwd=str(BASE_DIR),
            creationflags=subprocess.CREATE_NEW_CONSOLE if sys.platform == 'win32' else 0
        )
        
        processes.append({
            'name': service_info['name'],
            'process': process,
            'script': service_info['script']
        })
        
        print(f"  ✓ 启动成功 (PID: {process.pid})")
        return process
        
    except Exception as e:
        print(f"  ✗ 启动失败: {e}")
        return None


def wait_interval(seconds, service_name=None):
    """等待指定秒数，显示倒计时"""
    if service_name:
        print(f"  等待 {seconds} 秒后启动下一个服务...")
    else:
        print(f"等待 {seconds} 秒...")
    
    for i in range(seconds, 0, -1):
        print(f"  {i}...", end='\r', flush=True)
        time.sleep(1)
    print("  完成!        ")


def check_processes():
    """检查所有进程是否还在运行"""
    print("\n" + "=" * 60)
    print("进程状态检查")
    print("=" * 60)
    
    for proc_info in processes:
        proc = proc_info['process']
        try:
            # 检查进程是否还在运行
            if proc.poll() is None:
                print(f"✓ {proc_info['name']} (PID: {proc.pid}) - 运行中")
            else:
                print(f"✗ {proc_info['name']} (PID: {proc.pid}) - 已停止 (退出码: {proc.returncode})")
        except Exception as e:
            print(f"✗ {proc_info['name']} - 检查失败: {e}")
    
    print("=" * 60)


def main():
    """主函数"""
    print_header()
    
    # 按顺序启动所有服务
    for index, service_info in enumerate(SERVICES, 1):
        process = start_service(service_info, index)
        
        # 如果不是最后一个服务，等待5秒
        if index < len(SERVICES):
            print()
            wait_interval(5, service_info['name'])
            print()
    
    # 所有服务启动完成
    print("\n" + "=" * 60)
    print("所有服务启动完成!")
    print("=" * 60)
    print(f"已启动 {len(processes)} 个服务")
    print("\n提示:")
    print("- 每个服务都在独立的控制台窗口中运行")
    print("- 关闭对应的控制台窗口即可停止该服务")
    print("- 按 Ctrl+C 可以退出此启动脚本（不会停止已启动的服务）")
    print("=" * 60)
    
    # 等待用户中断或定期检查进程状态
    try:
        while True:
            time.sleep(10)  # 每10秒检查一次
            check_processes()
            print("\n继续监控中... (按 Ctrl+C 退出)")
    except KeyboardInterrupt:
        print("\n\n接收到中断信号，正在退出...")
        print("注意: 已启动的服务将继续运行，请手动关闭对应的控制台窗口")
        sys.exit(0)


if __name__ == '__main__':
    try:
        main()
    except Exception as e:
        print(f"\n发生错误: {e}")
        sys.exit(1)


