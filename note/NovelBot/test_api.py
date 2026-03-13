import requests

API_BASE = "http://127.0.0.1:8000/api"

def test_create_novel():
    """创建测试小说"""
    novel_data = {
        "title": "测试小说",
        "genre": "科幻",
        "description": "这是一个测试小说，用于验证GLM API功能",
        "target_chapter_count": 3
    }
    
    response = requests.post(f"{API_BASE}/novels", json=novel_data)
    print(f"创建小说响应: {response.status_code}")
    if response.status_code == 200:
        novel = response.json()
        print(f"小说ID: {novel['id']}")
        print(f"小说标题: {novel['title']}")
        print(f"章节数量: {novel['target_chapter_count']}")
        return novel['id']
    else:
        print(f"创建失败: {response.text}")
        return None

def test_generate_chapter(novel_id):
    """生成章节"""
    response = requests.post(f"{API_BASE}/novels/{novel_id}/generate")
    print(f"生成章节响应: {response.status_code}")
    if response.status_code == 200:
        print("章节生成请求已提交")
    else:
        print(f"生成失败: {response.text}")

def test_get_logs():
    """获取日志"""
    response = requests.get(f"{API_BASE}/logs?limit=10")
    print(f"日志响应: {response.status_code}")
    if response.status_code == 200:
        logs = response.json()
        print(f"最新日志数量: {len(logs)}")
        for log in logs[:3]:
            print(f"- [{log['level']}] {log['message'][:100]}")

if __name__ == "__main__":
    print("=== 开始测试小说生成功能 ===")
    
    # 1. 创建小说
    novel_id = test_create_novel()
    
    if novel_id:
        # 2. 生成章节
        test_generate_chapter(novel_id)
        
        # 3. 等待几秒后查看日志
        import time
        time.sleep(5)
        
        # 4. 查看日志
        test_get_logs()
    
    print("=== 测试完成 ===")