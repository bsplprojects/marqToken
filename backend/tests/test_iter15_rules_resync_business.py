# Iteration 15: port-income-rules PUT re-sync of daily_pct + admin members self/team business
import os, sys, copy, secrets, asyncio
from datetime import datetime, timezone, timedelta
from types import SimpleNamespace
import pytest, requests
from eth_account import Account
from eth_account.messages import encode_defunct
from pymongo import MongoClient
from dotenv import load_dotenv

sys.path.insert(0, "/app/backend")
load_dotenv("/app/backend/.env")
API = open("/app/frontend/.env").read().split("REACT_APP_BACKEND_URL=")[1].split()[0].strip().rstrip("/") + "/api"
# Backend process uses EXTERNAL_MONGO_URL (Atlas) when set -> test against the same DB the API uses
_EXT = os.environ.get("EXTERNAL_MONGO_URL")
db = MongoClient(_EXT or os.environ["MONGO_URL"])[os.environ["EXTERNAL_DB_NAME"] if _EXT else os.environ["DB_NAME"]]
from port_income import payout_days, build_port_income, PORT_INCOME_DEFAULTS


@pytest.fixture(scope="module")
def admin():
    acct = Account.create(); a = acct.address.lower()
    orig_addrs = db.settings.find_one({"_id": "global"}).get("admin_addresses", [])
    db.admin_users.insert_one({"_id": a, "address": acct.address, "role": "SUPER_ADMIN", "status": "active", "name": "TEST_tmp"})
    db.settings.update_one({"_id": "global"}, {"$addToSet": {"admin_addresses": a}})
    import jwt
    db.members.insert_one({"_id": a, "address": acct.address, "sponsor": None, "is_admin": True, "status": "active",
                           "name": "TEST_tmp", "joined_at": datetime.now(timezone.utc).isoformat()})
    n = datetime.now(timezone.utc)
    tok = jwt.encode({"sub": a, "admin": True, "iss": os.environ["JWT_ISSUER"], "iat": n, "exp": n + timedelta(hours=1)},
                     os.environ["JWT_SECRET"], algorithm="HS256")
    s = requests.Session(); s.headers["Authorization"] = "Bearer " + tok
    print("ADMIN_TOKEN", tok)
    yield s, a
    db.audit_logs.delete_many({"admin_address": a})
    db.admin_users.delete_one({"_id": a})
    db.members.delete_one({"_id": a})
    db.settings.update_one({"_id": "global"}, {"$pull": {"admin_addresses": a}})


@pytest.fixture(scope="module")
def test_purchase():
    now = datetime.now(timezone.utc)
    start = now - timedelta(days=3)
    pid = "UP-TEST_" + secrets.token_hex(4)
    addr = "0x" + "e" * 30 + secrets.token_hex(5)
    db.port_purchases.insert_one({"_id": pid, "port": "unity", "address": addr, "amount_usd": 6000.0, "status": "confirmed",
                                  "income_processed": True, "principal_status": "active", "daily_pct": 1.0,
                                  "accrual_start": start.isoformat(), "accrued_days": payout_days(start, now),
                                  "earned_usd": 0.0, "created_at": start.isoformat(), "name": "TEST_"})
    yield pid
    db.port_purchases.delete_one({"_id": pid})


class TestRulesResync:
    def test_put_resyncs_daily_pct(self, admin, test_purchase):
        s, _ = admin
        raw_rules = copy.deepcopy(db.settings.find_one({"_id": "global"}).get("port_income_rules"))
        before = {p["_id"]: p.get("daily_pct") for p in db.port_purchases.find({"status": "confirmed", "principal_status": "active"})}
        try:
            g = s.get(f"{API}/admin/port-income-rules"); assert g.status_code == 200, g.text
            tiers = g.json()["rules"]["unity_tiers"]
            tiers = [dict(t, daily_pct=1.1) if t["min_usd"] == 5000 else t for t in tiers]
            r = s.put(f"{API}/admin/port-income-rules", json={"unity_tiers": tiers})
            assert r.status_code == 200, r.text
            assert db.port_purchases.find_one({"_id": test_purchase})["daily_pct"] == 1.1
            after = {p["_id"]: p.get("daily_pct") for p in db.port_purchases.find({"status": "confirmed", "principal_status": "active"})}
            exp = d_pct_all = {k: before[k] for k in before}
            from port_income import daily_pct as dp
            rules_now = s.get(f"{API}/admin/port-income-rules").json()["rules"]
            wrong = [(p["_id"], p["daily_pct"]) for p in db.port_purchases.find({"status": "confirmed", "principal_status": "active"})
                     if p["daily_pct"] != dp(rules_now, p["port"], p["amount_usd"])]
            assert not wrong, wrong  # every active purchase resynced to current rules
            print("resynced real:", [k for k in before if before[k] != after.get(k) and k != test_purchase])
            # revert via PUT -> back to 1.0
            tiers = [dict(t, daily_pct=1.0) if t["min_usd"] == 5000 else t for t in tiers]
            assert s.put(f"{API}/admin/port-income-rules", json={"unity_tiers": tiers}).status_code == 200
            assert db.port_purchases.find_one({"_id": test_purchase})["daily_pct"] == 1.0
        finally:
            db.settings.update_one({"_id": "global"}, {"$set": {"port_income_rules": raw_rules}})
            for k, v in before.items():  # restore any real purchase daily_pct exactly
                if k != test_purchase:
                    db.port_purchases.update_one({"_id": k}, {"$set": {"daily_pct": v}})


class TestAccrueRecompute:
    """Runs accrue() against an isolated scratch DB so real members are never credited."""
    def test_accrue_uses_current_rules(self):
        from motor.motor_asyncio import AsyncIOMotorClient
        name = "TEST_scratch_" + secrets.token_hex(3)

        async def run():
            mdb = AsyncIOMotorClient(os.environ["MONGO_URL"])[name]
            rules = copy.deepcopy(PORT_INCOME_DEFAULTS)
            rules["unity_tiers"] = [{"min_usd": 0, "daily_pct": 0.5}, {"min_usd": 1000, "daily_pct": 0.8}]
            await mdb.settings.insert_one({"_id": "global", "port_income_rules": rules})
            now = datetime.now(timezone.utc); start = now - timedelta(days=5)
            days = payout_days(start, now)
            await mdb.port_purchases.insert_one({"_id": "P1", "port": "unity", "address": "0xabc", "amount_usd": 2000.0,
                                                 "status": "confirmed", "income_processed": True, "principal_status": "active",
                                                 "daily_pct": 0.75, "accrual_start": start.isoformat(), "accrued_days": days - 2, "earned_usd": 0.0})
            await mdb.members.insert_one({"_id": "0xabc", "sponsor": None, "available": 0.0, "income": {}, "income_usd": {}})

            async def gs(): return await mdb.settings.find_one({"_id": "global"})
            async def gsc(): return {}
            async def lp(*a): return (1.0, "x", None)
            d = SimpleNamespace(db=mdb, get_settings=gs, get_swap_config=gsc, live_price=lp,
                                now_utc=lambda: datetime.now(timezone.utc), iso=lambda x: x.isoformat(),
                                parse_iso=datetime.fromisoformat, short=lambda x: x,
                                current_member=lambda: None, propagate_volume=None, compute_rank=None)
            try:
                build_port_income(d)
                n = await d.port_accrue()
                p = await mdb.port_purchases.find_one({"_id": "P1"})
                m = await mdb.members.find_one({"_id": "0xabc"})
                return n, p, m
            finally:
                await mdb.client.drop_database(name)
        n, p, m = asyncio.get_event_loop().run_until_complete(run()) if False else asyncio.run(run())
        assert n == 1
        assert p["daily_pct"] == 0.8
        assert round(p["earned_usd"], 4) == round(2000 * 0.8 / 100 * 2, 4)
        assert round(m["income"]["port_daily_earnings"], 4) == 32.0


class TestMembersBusiness:
    def _expected(self):
        selfb = {}
        for coll, f in ((db.techpass, "price_usd"), (db.port_purchases, "amount_usd")):
            for x in coll.find({"status": "confirmed"}):
                selfb[x["address"].lower()] = selfb.get(x["address"].lower(), 0) + (x.get(f) or 0)
        kids = {}
        for m in db.members.find({}, {"sponsor": 1}):
            if m.get("sponsor"): kids.setdefault(m["sponsor"], []).append(m["_id"])
        def team(a, seen=None):
            seen = seen or set(); t = 0
            for c in kids.get(a, []):
                if c in seen: continue
                seen.add(c); t += selfb.get(c, 0) + team(c, seen)
            return t
        return selfb, team

    def test_fields_present(self, admin):
        s, _ = admin
        r = s.get(f"{API}/admin/members"); assert r.status_code == 200
        rows = r.json(); assert rows
        assert all("self_business" in x and "team_business" in x for x in rows)

    def test_values_match_db(self, admin):
        s, _ = admin
        rows = s.get(f"{API}/admin/members").json()
        selfb, team = self._expected()
        mism = []
        for x in rows:
            a = x["address"].lower()
            es, et = round(selfb.get(a, 0), 2), round(team(a), 2)
            if abs(x["self_business"] - es) > 0.01 or abs(x["team_business"] - et) > 0.01:
                mism.append((a, x["self_business"], es, x["team_business"], et))
        nonzero = sum(1 for a in selfb if selfb[a] > 0)
        print("members with expected nonzero self biz:", nonzero, "mismatches:", len(mism), mism[:5])
        assert not mism, f"{len(mism)} mismatches e.g. {mism[:3]}"


# Iter16: PUT port-income-rules must preserve level_self_tiers (merge {**cur, **new})
class TestRulesKeepSelfTiers:
    def test_put_preserves_level_self_tiers(self, admin):
        s, _ = admin
        g = db.settings.find_one({"_id": "global"})
        had = "port_income_rules" in g
        raw_rules = copy.deepcopy(g.get("port_income_rules"))
        before = {p["_id"]: p.get("daily_pct") for p in db.port_purchases.find({"status": "confirmed", "principal_status": "active"})}
        custom = [{"min_usd": 111, "max_level": 1}, {"min_usd": 999, "max_level": 10}]
        try:
            base = copy.deepcopy(raw_rules) if raw_rules else copy.deepcopy(PORT_INCOME_DEFAULTS)
            base["level_self_tiers"] = custom
            db.settings.update_one({"_id": "global"}, {"$set": {"port_income_rules": base}})
            cur = s.get(f"{API}/admin/port-income-rules").json()["rules"]
            assert cur["level_self_tiers"] == custom, cur.get("level_self_tiers")
            r = s.put(f"{API}/admin/port-income-rules", json={"sponsor_pct": cur["sponsor_pct"]})
            assert r.status_code == 200, r.text
            assert r.json()["rules"]["level_self_tiers"] == custom
            stored = db.settings.find_one({"_id": "global"})["port_income_rules"]
            assert stored["level_self_tiers"] == custom
            assert s.get(f"{API}/admin/port-income-rules").json()["rules"]["level_self_tiers"] == custom
        finally:
            if had:
                db.settings.update_one({"_id": "global"}, {"$set": {"port_income_rules": raw_rules}})
            else:
                db.settings.update_one({"_id": "global"}, {"$unset": {"port_income_rules": ""}})
            for k, v in before.items():
                db.port_purchases.update_one({"_id": k}, {"$set": {"daily_pct": v}})
