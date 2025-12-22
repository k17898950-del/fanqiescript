from flask import Flask, request, jsonify, send_file, render_template
from flask_cors import CORS
from models import db, User, CrawlTask
from crawler import TomatoNovelCrawler
from data_process import DataProcessor
from datetime import datetime
import os

app = Flask(__name__)
# 配置数据库
app.config['SQLALCHEMY_DATABASE_URI'] = 'mysql+pymysql://tomato_user:123456@localhost:3306/tomato_novel'
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False
app.config['SECRET_KEY'] = 'your_secret_key'

# 初始化
db.init_app(app)
CORS(app)

# 创建静态文件夹
os.makedirs('static/visualization', exist_ok=True)
os.makedirs('static/exports', exist_ok=True)


# 前端页面路由
@app.route('/')
def index():
    return render_template('index.html')


@app.route('/login')
def login_page():
    return render_template('login.html')


@app.route('/register')
def register_page():
    return render_template('register.html')


@app.route('/crawl')
def crawl_page():
    return render_template('crawl.html')


@app.route('/visualization')
def visualization_page():
    return render_template('visualization.html')


@app.route('/recommend')
def recommend_page():
    return render_template('recommend.html')


# 用户接口
@app.route('/api/register', methods=['POST'])
def register():
    data = request.json
    # 检查参数
    if not all([data.get('username'), data.get('password'), data.get('email')]):
        return jsonify({'code': 400, 'msg': '参数不全'})

    # 检查用户是否已存在
    if User.query.filter_by(username=data['username']).first():
        return jsonify({'code': 400, 'msg': '用户名已存在'})

    if User.query.filter_by(email=data['email']).first():
        return jsonify({'code': 400, 'msg': '邮箱已存在'})

    # 创建用户
    user = User(
        username=data['username'],
        email=data['email']
    )
    user.set_password(data['password'])
    db.session.add(user)
    db.session.commit()

    return jsonify({'code': 200, 'msg': '注册成功'})


@app.route('/api/login', methods=['POST'])
def login():
    data = request.json
    user = User.query.filter_by(username=data['username']).first()
    if not user or not user.check_password(data['password']):
        return jsonify({'code': 400, 'msg': '用户名或密码错误'})

    return jsonify({
        'code': 200,
        'msg': '登录成功',
        'data': {'user_id': user.id, 'username': user.username}
    })


# 爬虫接口
@app.route('/api/crawl', methods=['POST'])
def crawl():
    data = request.json
    user_id = data.get('user_id')
    category = data.get('category')
    pages = data.get('pages', 5)

    # 创建爬取任务
    task = CrawlTask(
        user_id=user_id,
        category=category,
        status='running'
    )
    db.session.add(task)
    db.session.commit()

    # 执行爬取
    crawler = TomatoNovelCrawler()
    try:
        count = crawler.crawl_category(category, pages)
        task.status = 'finished'
        task.finish_time = datetime.now()
        db.session.commit()
        return jsonify({
            'code': 200,
            'msg': f'爬取完成，共获取{count}本小说数据',
            'data': {'task_id': task.id, 'count': count}
        })
    except Exception as e:
        task.status = 'failed'
        task.finish_time = datetime.now()
        db.session.commit()
        return jsonify({'code': 500, 'msg': f'爬取失败：{str(e)}'})


# 数据处理接口
@app.route('/api/process', methods=['GET'])
def process_data():
    processor = DataProcessor()
    df = processor.get_novel_dataframe()
    df = processor.clean_data(df)
    # 生成可视化
    vis_paths = processor.generate_visualization(df)
    return jsonify({
        'code': 200,
        'msg': '数据处理完成',
        'data': {'visualization': vis_paths, 'total_count': len(df)}
    })


# 推荐接口
@app.route('/api/recommend', methods=['POST'])
def recommend():
    data = request.json
    novel_id = data.get('novel_id')
    top_n = data.get('top_n', 5)

    processor = DataProcessor()
    recommendations = processor.novel_recommendation(novel_id, top_n)
    return jsonify({
        'code': 200,
        'msg': '推荐成功',
        'data': recommendations
    })


# 导出接口
@app.route('/api/export', methods=['GET'])
def export():
    format = request.args.get('format', 'csv')
    if format not in ['csv', 'excel']:
        return jsonify({'code': 400, 'msg': '不支持的导出格式'})

    processor = DataProcessor()
    file_path = processor.export_data(format)
    return jsonify({
        'code': 200,
        'msg': '导出成功',
        'data': {'file_path': file_path}
    })


# 文件下载接口
@app.route('/download/<path:filename>')
def download(filename):
    return send_file(f'static/exports/{filename}', as_attachment=True)


# 初始化数据库
with app.app_context():
    db.create_all()

if __name__ == '__main__':
    app.run(debug=True, host='0.0.0.0', port=5000)