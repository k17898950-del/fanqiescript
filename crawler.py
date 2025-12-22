import requests
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry
from bs4 import BeautifulSoup
import re
import time
import random
import logging
from datetime import datetime
from models import Novel, db

# 配置日志
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[logging.StreamHandler()]
)
logger = logging.getLogger('TomatoNovelCrawler')

# 请求头配置（增强模拟浏览器）
HEADERS = {
    'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36',
    'Referer': 'https://fanqienovel.com/',
    'Accept-Language': 'zh-CN,zh;q=0.9',
    'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,image/avif,image/webp,image/apng,*/*;q=0.8',
    'Connection': 'keep-alive'
}

# 重试配置
RETRY_STRATEGY = Retry(
    total=3,
    backoff_factor=1,
    status_forcelist=[429, 500, 502, 503, 504]
)


class TomatoNovelCrawler:
    def __init__(self):
        self.session = requests.Session()
        # 配置重试适配器
        adapter = HTTPAdapter(max_retries=RETRY_STRATEGY)
        self.session.mount("https://", adapter)
        self.session.mount("http://", adapter)
        self.session.headers.update(HEADERS)

    def get_novel_list(self, category, page=1):
        """获取分类下小说列表"""
        try:
            url = f'https://fanqienovel.com/category/{category}?page={page}'
            logger.info(f"请求小说列表: {url}")
            response = self.session.get(url, timeout=15)
            response.raise_for_status()  # 抛出HTTP错误状态码
            soup = BeautifulSoup(response.text, 'html.parser')

            novel_list = []
            novel_items = soup.select('.novel-item')
            logger.info(f"找到{len(novel_items)}个小说项")

            for item in novel_items:
                novel_info = self.parse_novel_item(item)
                if novel_info:
                    novel_list.append(novel_info)
            return novel_list
        except requests.exceptions.RequestException as e:
            logger.error(f"获取小说列表失败: {str(e)}")
            return []
        except Exception as e:
            logger.error(f"处理小说列表时出错: {str(e)}")
            return []

    def parse_novel_item(self, item):
        """解析单本小说信息（适配新页面结构）"""
        try:
            novel_info = {}
            # 提取小说ID（适配新页面链接格式）
            novel_link = item.find('a')['href']
            novel_id_match = re.findall(r'/novel/(\w+)', novel_link)
            novel_info['novel_id'] = novel_id_match[0] if novel_id_match else ''

            # 提取标题（适配新页面类名）
            title_elem = item.find('h3', class_='muye-novel-title')  # 新类名
            novel_info['title'] = title_elem.text.strip() if title_elem else ''

            # 提取作者（适配新页面结构）
            author_elem = item.find('span', class_='muye-author')  # 新类名
            novel_info['author'] = author_elem.text.strip().replace('作者：', '') if author_elem else '未知作者'

            # 提取分类（适配新页面类名）
            category_elem = item.find('span', class_='muye-category')  # 新类名
            novel_info['category'] = category_elem.text.strip() if category_elem else ''

            # 提取字数（处理新页面单位显示）
            word_count_elem = item.find('span', class_='muye-word-count')  # 新类名
            if word_count_elem:
                word_count_str = word_count_elem.text.strip().replace('万字', '')
                novel_info['word_count'] = int(float(word_count_str) * 10000) if word_count_str else 0
            else:
                novel_info['word_count'] = 0

            # 提取阅读量（适配新页面显示格式）
            read_count_elem = item.find('span', class_='muye-read-count')  # 新类名
            if read_count_elem:
                read_count_str = read_count_elem.text.strip().replace('万', '')
                # 处理"亿"单位的情况（新页面可能出现）
                if '亿' in read_count_str:
                    read_count_str = read_count_str.replace('亿', '')
                    novel_info['read_count'] = int(float(read_count_str) * 100000000) if read_count_str else 0
                else:
                    novel_info['read_count'] = int(float(read_count_str) * 10000) if read_count_str else 0
            else:
                novel_info['read_count'] = 0  # 修复原代码此处变量名错误

            # 提取评分（适配新页面类名）
            score_elem = item.find('span', class_='muye-score')  # 新类名
            novel_info['score'] = float(score_elem.text.strip()) if score_elem and score_elem.text.strip() else 0.0

            # 提取更新时间（处理新页面时间格式）
            update_time_str = item.find('span', class_='muye-update-time').text.strip() if item.find('span',
                                                                                                     class_='muye-update-time') else ''
            try:
                # 新页面可能的时间格式："2024-05-12" 或 "刚刚更新"
                if '刚刚' in update_time_str:
                    novel_info['update_time'] = datetime.now()
                else:
                    novel_info['update_time'] = datetime.strptime(update_time_str,
                                                                  '%Y-%m-%d') if update_time_str else None
            except:
                novel_info['update_time'] = None

            return novel_info
        except Exception as e:
            logger.error(f"解析小说信息失败：{e}")  # 统一使用logger输出
            return None

    def parse_update_time(self, time_str):
        """解析更新时间，支持多种格式"""
        if not time_str:
            return None

        formats = [
            '%Y-%m-%d',
            '%m-%d',
            '%Y/%m/%d',
            '%m/%d',
            '%Y年%m月%d日',
            '%m月%d日'
        ]

        for fmt in formats:
            try:
                return datetime.strptime(time_str, fmt)
            except ValueError:
                continue

        # 尝试处理相对时间（如"3天前"）
        if '天前' in time_str:
            days = int(re.findall(r'(\d+)天前', time_str)[0])
            return datetime.now() - timedelta(days=days)

        logger.warning(f"无法解析时间格式: {time_str}")
        return None

    def save_novel_data(self, novel_info_list):
        """保存小说数据到数据库（批量处理优化）"""
        if not novel_info_list:
            logger.info("没有小说数据需要保存")
            return True

        try:
            novel_ids = [str(info['novel_id']) for info in novel_info_list if info.get('novel_id')]
            existing_novels = {n.novel_id: n for n in Novel.query.filter(Novel.novel_id.in_(novel_ids)).all()}

            for info in novel_info_list:
                novel_id = str(info['novel_id'])
                if not novel_id:
                    logger.warning("跳过无ID的小说数据")
                    continue

                if novel_id in existing_novels:
                    # 更新现有记录
                    novel = existing_novels[novel_id]
                    novel.title = str(info['title'])
                    novel.author = str(info['author'])
                    novel.category = str(info['category'])
                    novel.word_count = int(info['word_count'])
                    novel.read_count = int(info['read_count'])
                    novel.score = float(info['score'])
                    novel.update_time = info['update_time']
                else:
                    # 创建新记录
                    novel = Novel(
                        novel_id=novel_id,
                        title=str(info['title']),
                        author=str(info['author']),
                        category=str(info['category']),
                        word_count=int(info['word_count']),
                        read_count=int(info['read_count']),
                        score=float(info['score']),
                        update_time=info['update_time']
                    )
                    db.session.add(novel)

            db.session.commit()
            logger.info(f"成功保存{len(novel_info_list)}条小说数据")
            return True
        except Exception as e:
            db.session.rollback()
            logger.error(f"保存小说数据失败: {str(e)}")
            return False

    def crawl_category(self, category, pages=5):
        """爬取指定分类多页数据（增加随机延迟）"""
        all_novels = []
        try:
            pages = int(pages)
            if pages < 1:
                logger.warning("爬取页数必须大于0，已调整为1")
                pages = 1

            for page in range(1, pages + 1):
                logger.info(f"开始爬取{category}分类第{page}页")
                novels = self.get_novel_list(category, page)

                if not novels:
                    logger.info(f"{category}分类第{page}页无数据，停止爬取")
                    break

                all_novels.extend(novels)
                logger.info(f"第{page}页爬取完成，累计{len(all_novels)}条数据")

                # 随机延迟2-5秒，避免反爬
                delay = random.uniform(2, 5)
                logger.info(f"等待{delay:.2f}秒后继续下一页")
                time.sleep(delay)

            # 保存数据
            self.save_novel_data(all_novels)
            return len(all_novels)
        except Exception as e:
            logger.error(f"爬取{category}分类失败: {str(e)}")
            return len(all_novels)