import pymysql
from app.config import MYSQL_HOST, MYSQL_PORT, MYSQL_USER, MYSQL_PASSWORD, MYSQL_DATABASE

conn = pymysql.connect(
    host=MYSQL_HOST,
    port=MYSQL_PORT,
    user=MYSQL_USER,
    password=MYSQL_PASSWORD,
    database=MYSQL_DATABASE,
    charset='utf8mb4'
)

cursor = conn.cursor()

# 创建敏感词表
cursor.execute('''
CREATE TABLE IF NOT EXISTS sensitive_words (
    id INT AUTO_INCREMENT PRIMARY KEY,
    word VARCHAR(100) NOT NULL UNIQUE,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;
''')

# 创建预警记录表
cursor.execute('''
CREATE TABLE IF NOT EXISTS alerts (
    id INT AUTO_INCREMENT PRIMARY KEY,
    user_id INT NOT NULL,
    question TEXT NOT NULL,
    matched_words TEXT NOT NULL,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE,
    INDEX idx_user_id (user_id),
    INDEX idx_created_at (created_at)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;
''')

# 初始化一些默认敏感词
default_words = ['法轮功', '六四', '天安门', '习近平', '李克强', '中南海', '共产党', '政府', '政治', '民主', '维权', '抗议', '游行', '示威', '罢工', '罢课', '暴动', '革命', '独立', '台独', '藏独', '疆独', '港独']

for word in default_words:
    try:
        cursor.execute('INSERT INTO sensitive_words (word) VALUES (%s)', (word,))
    except pymysql.err.IntegrityError:
        pass

conn.commit()
conn.close()
print('Tables created successfully')
