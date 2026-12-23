import pymysql
import chromadb
import os

print("=" * 60)
print("1. MySQL 数据库 (rag_system)")
print("=" * 60)

from app.config import MYSQL_HOST, MYSQL_PORT, MYSQL_USER, MYSQL_PASSWORD, MYSQL_DATABASE

conn = pymysql.connect(host=MYSQL_HOST, port=MYSQL_PORT, user=MYSQL_USER, password=MYSQL_PASSWORD, database=MYSQL_DATABASE, charset='utf8mb4')
cursor = conn.cursor()

cursor.execute('SHOW TABLES')
tables = cursor.fetchall()

for t in tables:
    tname = t[0]
    cursor.execute('DESCRIBE ' + tname)
    print('\nTable: ' + tname)
    print('-' * 50)
    for row in cursor.fetchall():
        nullable = 'NULL' if row[2] == 'YES' else 'NOT NULL'
        key = row[3] if row[3] else ''
        default = str(row[4]) if row[4] else ''
        extra = row[5] if row[5] else ''
        print('  %-20s %-30s %-8s %-6s %s %s' % (row[0], row[1], nullable, key, default, extra))

    cursor.execute('SELECT * FROM ' + tname)
    rows = cursor.fetchall()
    cols = [d[0] for d in cursor.description]
    print('\n  Data (%d rows):' % len(rows))
    for r in rows:
        d = dict(zip(cols, r))
        for k, v in d.items():
            if isinstance(v, str) and len(v) > 60:
                d[k] = v[:60] + '...'
        print('  ', d)

conn.close()

print("\n" + "=" * 60)
print("2. Chroma 向量数据库")
print("=" * 60)

db_path = os.path.join('data', 'chroma_db')
client = chromadb.PersistentClient(path=db_path)

for col in client.list_collections():
    print('\nCollection: ' + col.name)
    print('  Count: %d' % col.count())
    if col.count() > 0:
        results = col.get(limit=3, include=['documents', 'metadatas', 'embeddings'])
        if results.get('embeddings') and len(results['embeddings']) > 0:
            print('  Embedding dim: %d' % len(results['embeddings'][0]))
        print('  Metadata keys: %s' % list(results['metadatas'][0].keys()))
        for i in range(min(3, len(results['ids']))):
            print('  [%d] id=%s' % (i, results['ids'][i]))
            print('      document=%s' % results['documents'][i][:80])
            meta = results['metadatas'][i]
            for mk, mv in meta.items():
                val = str(mv)[:80] if mv else ''
                print('      %s=%s' % (mk, val))
