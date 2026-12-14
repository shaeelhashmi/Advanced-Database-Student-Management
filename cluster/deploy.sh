ATLAS_URI="" \
/home/shaeel/Downloads/docs/advanced_db_assignment/backend/.venv/bin/python - <<'EOF'
import os, random
from pymongo import MongoClient

client = MongoClient(os.environ["ATLAS_URI"])
col = client["UniversityDB"]["students"]
col.create_index("studentId", unique=True)

if col.count_documents({}) == 0:
    docs = [
        {
            "studentId": i,
            "name": f"Student {i}",
            "department": "CS" if i % 2 == 0 else "SE",
            "semester": (i % 8) + 1,
            "email": f"student{i}@example.edu",
            "cgpa": round(2 + random.random() * 2, 2),
        }
        for i in range(1, 1001)
    ]
    col.insert_many(docs)
    print("Inserted 1000 students into Atlas.")
else:
    print("Already has", col.count_documents({}), "documents.")
EOF