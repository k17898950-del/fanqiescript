from flask_sqlalchemy import SQLAlchemy
from datetime import datetime
from werkzeug.security import generate_password_hash, check_password_hash

db = SQLAlchemy()

# 用户表
class User(db.Model):
    __tablename__ = 'users'
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(50), unique=True, nullable=False)
    password = db.Column(db.String(200), nullable=False)
    email = db.Column(db.String(100), unique=True, nullable=False)
    create_time = db.Column(db.DateTime, default=datetime.now)
    is_active = db.Column(db.Boolean, default=True)

    def set_password(self, password):
        self.password = generate_password_hash(password)

    def check_password(self, password):
        return check_password_hash(self.password, password)

# 小说信息表
class Novel(db.Model):
    __tablename__ = 'novels'
    id = db.Column(db.Integer, primary_key=True)
    novel_id = db.Column(db.String(50), unique=True, nullable=False)  # 小说唯一标识
    title = db.Column(db.String(200), nullable=False)  # 标题
    author = db.Column(db.String(100))  # 作者
    category = db.Column(db.String(50))  # 分类
    word_count = db.Column(db.BigInteger)  # 字数
    read_count = db.Column(db.BigInteger)  # 阅读量
    score = db.Column(db.Float)  # 评分
    update_time = db.Column(db.DateTime)  # 更新时间
    crawl_time = db.Column(db.DateTime, default=datetime.now)  # 爬取时间

# 爬取任务表
class CrawlTask(db.Model):
    __tablename__ = 'crawl_tasks'
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('users.id'))
    category = db.Column(db.String(50))
    status = db.Column(db.String(20), default='pending')  # pending/running/finished/failed
    create_time = db.Column(db.DateTime, default=datetime.now)
    finish_time = db.Column(db.DateTime)