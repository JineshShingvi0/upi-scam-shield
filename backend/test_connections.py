import os
from pathlib import Path
from dotenv import load_dotenv
import psycopg
import redis
from google import genai

# Automatically locate backend/.env or root .env
BASE_DIR = Path(__file__).resolve().parent
ENV_CANDIDATES = [BASE_DIR / ".env", BASE_DIR.parent / ".env"]

loaded_env = None
for env_path in ENV_CANDIDATES:
    if env_path.exists():
        load_dotenv(env_path)
        loaded_env = env_path
        break

print(f"Loaded .env file: {loaded_env if loaded_env else 'NONE FOUND!'}\n")


def check_postgres():
    db_url = os.getenv("DATABASE_URL")
    if not db_url:
        print("[FAIL] Postgres: DATABASE_URL is missing from .env")
        return
    try:
        # prepare_threshold=None is required for Supabase PgBouncer Transaction Pooler (port 6543)
        with psycopg.connect(db_url, prepare_threshold=None) as conn:
            with conn.cursor() as cur:
                cur.execute(
                    "SELECT count(*) FROM information_schema.tables WHERE table_schema = 'public';"
                )
                count = cur.fetchone()[0]
                print(f"[OK] Supabase Postgres connected! Public tables found: {count}")
    except Exception as e:
        print(f"[FAIL] Postgres error: {e}")


def check_redis():
    redis_url = os.getenv("REDIS_URL")
    if not redis_url:
        print("[FAIL] Redis: REDIS_URL is missing from .env")
        return
    try:
        r = redis.from_url(redis_url, decode_responses=True)
        r.set("upi_shield:health", "ok", ex=30)
        val = r.get("upi_shield:health")
        print(f"[OK] Redis connected! Test value: {val}")
    except Exception as e:
        print(f"[FAIL] Redis error: {e}")


def check_gemini():
    api_key = os.getenv("GEMINI_API_KEY")
    model = os.getenv("GEMINI_MODEL", "gemini-3.5-flash-lite")
    if not api_key:
        print("[FAIL] Gemini: GEMINI_API_KEY is missing from .env")
        return
    try:
        client = genai.Client(api_key=api_key)
        resp = client.models.generate_content(
            model=model,
            contents="Reply with exactly two words: Shield Ready",
        )
        print(f"[OK] Gemini ({model}) connected! Response: {resp.text.strip()}")
    except Exception as e:
        print(f"[FAIL] Gemini error: {e}")


if __name__ == "__main__":
    check_postgres()
    check_redis()
    check_gemini()
