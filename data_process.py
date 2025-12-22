import pandas as pd
import numpy as np
import matplotlib.pyplot as plt
import seaborn as sns
from models import Novel
from sklearn.metrics.pairwise import cosine_similarity
from sklearn.preprocessing import StandardScaler
import os

# 设置中文字体（兼容不同系统）
plt.rcParams['font.sans-serif'] = ['SimHei', 'Microsoft YaHei', 'DejaVu Sans']
plt.rcParams['axes.unicode_minus'] = False

# 确保可视化/导出目录存在（避免保存文件时报错）
os.makedirs('static/visualization', exist_ok=True)
os.makedirs('static/exports', exist_ok=True)


class DataProcessor:
    def __init__(self):
        pass

    def get_novel_dataframe(self):
        """从数据库获取数据并转换为DataFrame（增加空数据/列缺失防护）"""
        novels = Novel.query.all()
        # 初始化数据列表，确保每个字段都有默认值
        data = []
        for n in novels:
            data.append({
                'novel_id': n.novel_id if n.novel_id else '',
                'title': n.title if n.title else '未知标题',
                'author': n.author if n.author else '未知作者',  # 提前填充默认值
                'category': n.category if n.category else '未知分类',
                'word_count': n.word_count if n.word_count else 0,
                'read_count': n.read_count if n.read_count else 0,
                'score': n.score if n.score else 0.0,
                'update_time': n.update_time if hasattr(n, 'update_time') else pd.NaT,
                'crawl_time': n.crawl_time if hasattr(n, 'crawl_time') else pd.NaT
            })

        # 生成DataFrame，显式指定列名（确保列顺序/存在性）
        df = pd.DataFrame(
            data,
            columns=['novel_id', 'title', 'author', 'category', 'word_count', 'read_count', 'score', 'update_time',
                     'crawl_time']
        )
        return df

    def clean_data(self, df):
        """数据清洗（增加列存在性校验+异常防护）"""
        # 1. 校验并补充必需列（核心：解决KeyError）
        required_cols = ['novel_id', 'title', 'author', 'category', 'word_count', 'read_count', 'score', 'update_time',
                         'crawl_time']
        for col in required_cols:
            if col not in df.columns:
                if col in ['word_count', 'read_count']:
                    df[col] = 0  # 数值列默认0
                elif col == 'score':
                    df[col] = 0.0  # 评分默认0.0
                elif col in ['update_time', 'crawl_time']:
                    df[col] = pd.NaT  # 时间列默认空
                else:
                    df[col] = ''  # 字符串列默认空

        # 2. 处理缺失值（此时所有列已存在，不会报KeyError）
        df['author'] = df['author'].fillna('未知作者')
        df['title'] = df['title'].fillna('未知标题')
        df['category'] = df['category'].fillna('未知分类')
        # 评分缺失值用均值填充（避免空值，且均值计算前先过滤0值）
        valid_scores = df[df['score'] > 0]['score']
        df['score'] = df['score'].fillna(valid_scores.mean() if not valid_scores.empty else 0.0)

        # 3. 处理异常值（增加空数据判断，避免过滤后无数据）
        if not df.empty:
            df = df[df['word_count'] >= 0]  # 改为>=0，避免过滤全部数据
            df = df[df['read_count'] >= 0]
            df = df[(df['score'] >= 0) & (df['score'] <= 10)]

        # 4. 数据类型转换（增加异常捕获）
        try:
            df['update_time'] = pd.to_datetime(df['update_time'], errors='coerce')
            df['crawl_time'] = pd.to_datetime(df['crawl_time'], errors='coerce')
        except Exception as e:
            print(f"时间列转换异常：{e}")

        # 5. 去重（按novel_id去重，保留最后一条）
        df = df.drop_duplicates(subset=['novel_id'], keep='last')

        return df

    def generate_visualization(self, df):
        """生成可视化图表（增加空数据防护）"""
        # 空数据直接返回空字典
        if df.empty:
            return {}

        # 1. 分类分布饼图（处理分类为空/数量过多的情况）
        try:
            plt.figure(figsize=(10, 6))
            category_count = df['category'].value_counts()
            # 合并占比<1%的分类为“其他”，避免饼图标签重叠
            if len(category_count) > 8:
                threshold = category_count.sum() * 0.01
                small_cats = category_count[category_count < threshold]
                large_cats = category_count[category_count >= threshold]
                large_cats['其他'] = small_cats.sum()
                category_count = large_cats
            plt.pie(category_count.values, labels=category_count.index, autopct='%1.1f%%', startangle=90)
            plt.title('小说分类分布')
            plt.savefig('static/visualization/category_dist.png', dpi=300, bbox_inches='tight')
            plt.close()
        except Exception as e:
            print(f"分类分布饼图生成失败：{e}")

        # 2. 评分与阅读量关系散点图（处理无数值的情况）
        try:
            plt.figure(figsize=(12, 8))
            # 过滤阅读量为0的极端值，避免图表失真
            plot_df = df[df['read_count'] > 0]
            if not plot_df.empty:
                sns.scatterplot(x='score', y='read_count', hue='category', data=plot_df, alpha=0.7)
            else:
                sns.scatterplot(x='score', y='read_count', hue='category', data=df, alpha=0.7)
            plt.title('小说评分与阅读量关系')
            plt.xlabel('评分')
            plt.ylabel('阅读量（次）')
            plt.legend(bbox_to_anchor=(1.05, 1), loc='upper left')
            plt.savefig('static/visualization/score_read.png', dpi=300, bbox_inches='tight')
            plt.close()
        except Exception as e:
            print(f"评分-阅读量散点图生成失败：{e}")

        # 3. 各分类平均字数柱状图（转换为万字，处理空数据）
        try:
            plt.figure(figsize=(12, 8))
            avg_word_count = df.groupby('category')['word_count'].mean() / 10000  # 转换为万字
            avg_word_count.plot(kind='bar')
            plt.title('各分类小说平均字数')
            plt.xlabel('分类')
            plt.ylabel('平均字数（万字）')
            plt.xticks(rotation=45, ha='right')  # 旋转标签，避免重叠
            plt.tight_layout()  # 自适应布局
            plt.savefig('static/visualization/category_word.png', dpi=300, bbox_inches='tight')
            plt.close()
        except Exception as e:
            print(f"分类平均字数柱状图生成失败：{e}")

        return {
            'category_dist': '/static/visualization/category_dist.png',
            'score_read': '/static/visualization/score_read.png',
            'category_word': '/static/visualization/category_word.png'
        }

    def novel_recommendation(self, novel_id, top_n=5):
        """基于内容的小说推荐（全面异常防护）"""
        # 1. 获取并清洗数据
        df = self.get_novel_dataframe()
        df = self.clean_data(df)

        # 2. 空数据直接返回空列表
        if df.empty:
            print("推荐失败：无可用小说数据")
            return []

        # 3. 校验目标小说ID是否存在
        if novel_id not in df['novel_id'].values:
            print(f"推荐失败：未找到小说ID {novel_id}")
            return []

        # 4. 筛选特征列并标准化（增加特征列存在性校验）
        feature_cols = ['word_count', 'read_count', 'score']
        # 确保特征列都存在且为数值型
        for col in feature_cols:
            if col not in df.columns:
                df[col] = 0
            df[col] = pd.to_numeric(df[col], errors='coerce').fillna(0)

        # 5. 标准化特征（避免数值范围影响）
        scaler = StandardScaler()
        features = scaler.fit_transform(df[feature_cols])

        # 6. 计算余弦相似度（异常捕获）
        try:
            target_idx = df[df['novel_id'] == novel_id].index[0]
            similarity = cosine_similarity([features[target_idx]], features)[0]
        except Exception as e:
            print(f"相似度计算失败：{e}")
            return []

        # 7. 获取相似度排序（处理数据量不足的情况）
        # 若数据量不足top_n，取所有数据（排除自身）
        valid_similar_idx = [i for i in similarity.argsort()[::-1] if i != target_idx]
        similar_idx = valid_similar_idx[:top_n] if len(valid_similar_idx) >= top_n else valid_similar_idx

        # 8. 生成推荐列表（确保返回字段完整）
        recommendations = []
        for idx in similar_idx:
            row = df.iloc[idx]
            recommendations.append({
                'novel_id': row['novel_id'],
                'title': row['title'],
                'author': row['author'],
                'score': round(row['score'], 1)  # 评分保留1位小数，更友好
            })

        return recommendations

    def export_data(self, format='csv'):
        """导出数据（增加格式校验+异常处理）"""
        # 1. 获取并清洗数据
        df = self.get_novel_dataframe()
        df = self.clean_data(df)

        # 2. 空数据直接返回空字符串
        if df.empty:
            print("导出失败：无可用小说数据")
            return ""

        # 3. 生成文件名（避免特殊字符）
        timestamp = pd.Timestamp.now().strftime("%Y%m%d%H%M%S")
        file_path = f'static/exports/novel_data_{timestamp}.{format}'

        # 4. 导出数据（异常捕获）
        try:
            if format == 'csv':
                df.to_csv(file_path, index=False, encoding='utf-8-sig')  # utf-8-sig兼容Excel
            elif format == 'excel':
                df.to_excel(file_path, index=False, engine='openpyxl')
            else:
                print(f"导出失败：不支持的格式 {format}")
                return ""
            print(f"数据导出成功：{file_path}")
            return file_path
        except Exception as e:
            print(f"数据导出失败：{e}")
            return ""