# Iter15: temp admin on backend's DB (Atlas if EXTERNAL_MONGO_URL). `setup` prints JWT, `cleanup <addr>` removes it.
import os, sys, jwt
from datetime import datetime, timezone, timedelta
from eth_account import Account
from pymongo import MongoClient
from dotenv import load_dotenv
load_dotenv("/app/backend/.env")
_EXT = os.environ.get("EXTERNAL_MONGO_URL")
db = MongoClient(_EXT or os.environ["MONGO_URL"])[os.environ["EXTERNAL_DB_NAME"] if _EXT else os.environ["DB_NAME"]]
if sys.argv[1] == "setup":
    acct = Account.create(); a = acct.address.lower()
    db.admin_users.insert_one({"_id": a, "address": acct.address, "role": "SUPER_ADMIN", "status": "active", "name": "TEST_ui"})
    db.settings.update_one({"_id": "global"}, {"$addToSet": {"admin_addresses": a}})
    db.members.insert_one({"_id": a, "address": acct.address, "sponsor": None, "is_admin": True, "status": "active",
                           "name": "TEST_ui", "joined_at": datetime.now(timezone.utc).isoformat()})
    n = datetime.now(timezone.utc)
    print(a, jwt.encode({"sub": a, "admin": True, "iss": os.environ["JWT_ISSUER"], "iat": n, "exp": n + timedelta(hours=1)},
                        os.environ["JWT_SECRET"], algorithm="HS256"))
else:
    a = sys.argv[2]
    db.audit_logs.delete_many({"admin_address": a}); db.admin_users.delete_one({"_id": a}); db.members.delete_one({"_id": a})
    db.settings.update_one({"_id": "global"}, {"$pull": {"admin_addresses": a}}); print("cleaned", a)
