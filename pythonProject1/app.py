from flask import Flask, render_template, request, redirect
import json
import os
from datetime import datetime
import psycopg2
from urllib.parse import urlparse

app = Flask(__name__)

# 从环境变量获取数据库URL（Render会自动提供）
DATABASE_URL = os.environ.get('DATABASE_URL')


def get_db_connection():
    """获取数据库连接"""
    if DATABASE_URL:
        # 解析数据库URL
        result = urlparse(DATABASE_URL)
        conn = psycopg2.connect(
            database=result.path[1:],
            user=result.username,
            password=result.password,
            host=result.hostname,
            port=result.port
        )
    else:
        # 本地开发时使用SQLite或默认值
        conn = None
    return conn


def create_table():
    """创建数据表（如果不存在）"""
    conn = get_db_connection()
    if conn:
        cur = conn.cursor()
        cur.execute('''
            CREATE TABLE IF NOT EXISTS items (
                id SERIAL PRIMARY KEY,
                name VARCHAR(200) NOT NULL,
                location VARCHAR(200) NOT NULL,
                date DATE NOT NULL,
                contact VARCHAR(100),
                description TEXT,
                status VARCHAR(20) DEFAULT '未认领',
                claimer VARCHAR(100),
                create_time TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                claim_time TIMESTAMP
            )
        ''')
        conn.commit()
        cur.close()
        conn.close()


def load_items():
    """从数据库加载数据"""
    conn = get_db_connection()
    if not conn:
        # 如果没有数据库连接，使用原来的JSON文件方式
        if os.path.exists('data.json'):
            try:
                with open('data.json', 'r', encoding='utf-8') as f:
                    return json.load(f)
            except:
                return []
        return []

    cur = conn.cursor()
    cur.execute('SELECT * FROM items ORDER BY create_time DESC')
    items = []
    for row in cur.fetchall():
        item = {
            'id': row[0],
            'name': row[1],
            'location': row[2],
            'date': row[3].strftime('%Y-%m-%d') if row[3] else '',
            'contact': row[4] or '',
            'description': row[5] or '',
            'status': row[6] or '未认领',
            'claimer': row[7] or '',
            'create_time': row[8].strftime('%Y-%m-%d %H:%M:%S') if row[8] else '',
            'claim_time': row[9].strftime('%Y-%m-%d %H:%M:%S') if row[9] else ''
        }
        items.append(item)

    cur.close()
    conn.close()
    return items


def save_items(items):
    """保存数据到数据库或JSON文件"""
    conn = get_db_connection()
    if not conn:
        # 如果没有数据库连接，使用原来的JSON文件方式
        with open('data.json', 'w', encoding='utf-8') as f:
            json.dump(items, f, ensure_ascii=False, indent=2)
        return

    # 对于数据库，我们不需要这个函数，因为每个操作都是独立的
    pass


@app.route('/')
def index():
    """首页"""
    items = load_items()
    # 只显示未认领的物品
    unclaimed_items = [item for item in items if item.get('status') != '已认领']
    return render_template('index.html', items=unclaimed_items)


@app.route('/add', methods=['GET', 'POST'])
def add_item():
    """添加失物"""
    if request.method == 'POST':
        conn = get_db_connection()
        if conn:
            # 使用数据库
            cur = conn.cursor()
            cur.execute('''
                INSERT INTO items (name, location, date, contact, description, status, create_time)
                VALUES (%s, %s, %s, %s, %s, %s, %s)
            ''', (
                request.form['name'],
                request.form['location'],
                request.form['date'],
                request.form.get('contact', ''),
                request.form.get('description', ''),
                '未认领',
                datetime.now()
            ))
            conn.commit()
            cur.close()
            conn.close()
        else:
            # 使用JSON文件
            items = load_items()
            new_item = {
                'id': len(items) + 1,
                'name': request.form['name'],
                'location': request.form['location'],
                'date': request.form['date'],
                'contact': request.form.get('contact', ''),
                'description': request.form.get('description', ''),
                'status': '未认领',
                'create_time': datetime.now().strftime('%Y-%m-%d %H:%M:%S')
            }
            items.append(new_item)
            save_items(items)

        return redirect('/')

    return render_template('add.html')


@app.route('/search', methods=['GET', 'POST'])
def search_items():
    """搜索失物"""
    items = load_items()
    results = []

    if request.method == 'POST':
        keyword = request.form.get('keyword', '').lower()
        if keyword:
            for item in items:
                if (keyword in item['name'].lower() or
                        keyword in item['location'].lower() or
                        keyword in item.get('description', '').lower()):
                    results.append(item)

    return render_template('search.html', results=results)


@app.route('/claim/<int:item_id>', methods=['POST'])
def claim_item(item_id):
    """认领物品"""
    conn = get_db_connection()
    if conn:
        # 使用数据库
        cur = conn.cursor()
        cur.execute('''
            UPDATE items 
            SET status = '已认领', claimer = %s, claim_time = %s
            WHERE id = %s
        ''', (
            request.form['claimer'],
            datetime.now(),
            item_id
        ))
        conn.commit()
        cur.close()
        conn.close()
    else:
        # 使用JSON文件
        items = load_items()
        for item in items:
            if item['id'] == item_id:
                item['status'] = '已认领'
                item['claimer'] = request.form['claimer']
                item['claim_time'] = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
                break
        save_items(items)

    return redirect('/')


# 初始化数据库表
@app.before_first_request
def create_tables():
    create_table()


if __name__ == '__main__':
    app.run(debug=True, host='0.0.0.0', port=5000)