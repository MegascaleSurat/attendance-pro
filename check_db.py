import pymongo

client = pymongo.MongoClient('mongodb://localhost:27017/')
for db_name in client.list_database_names():
    if db_name in ['admin', 'config', 'local']:
        continue
    db = client[db_name]
    print(f"=== DB: {db_name} ===")
    for coll_name in db.list_collection_names():
        doc = db[coll_name].find_one()
        print(f"  Collection: {coll_name}")
        if doc:
            print(f"    Sample: {str(doc)[:200]}")
