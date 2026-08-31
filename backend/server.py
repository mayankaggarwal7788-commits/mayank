from dotenv import load_dotenv
from pathlib import Path

ROOT_DIR = Path(__file__).parent
load_dotenv(ROOT_DIR / '.env')

from fastapi import FastAPI, APIRouter, HTTPException, Depends, Request, status
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from fastapi.responses import StreamingResponse
from starlette.middleware.cors import CORSMiddleware
from motor.motor_asyncio import AsyncIOMotorClient
from emergentintegrations.llm.chat import LlmChat, UserMessage, TextDelta, StreamDone
import os
import json
import logging
import uuid
import secrets
import bcrypt
import jwt
from pydantic import BaseModel, Field, ConfigDict, EmailStr
from typing import List, Optional
from datetime import datetime, timezone, timedelta


# MongoDB connection
mongo_url = os.environ['MONGO_URL']
client = AsyncIOMotorClient(mongo_url)
db = client[os.environ['DB_NAME']]

# JWT config
JWT_ALGORITHM = "HS256"
JWT_EXPIRE_DAYS = 7  # demo-friendly long-lived token

app = FastAPI(title="FarmDirect API")
api_router = APIRouter(prefix="/api")
bearer_scheme = HTTPBearer(auto_error=False)

logger = logging.getLogger("farmdirect")
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(name)s - %(levelname)s - %(message)s')


# ============== Helpers ==============
def hash_password(plain: str) -> str:
    return bcrypt.hashpw(plain.encode('utf-8'), bcrypt.gensalt()).decode('utf-8')

def verify_password(plain: str, hashed: str) -> bool:
    try:
        return bcrypt.checkpw(plain.encode('utf-8'), hashed.encode('utf-8'))
    except Exception:
        return False

def create_access_token(user_id: str, email: str, role: str) -> str:
    payload = {
        "sub": user_id,
        "email": email,
        "role": role,
        "exp": datetime.now(timezone.utc) + timedelta(days=JWT_EXPIRE_DAYS),
        "type": "access",
    }
    return jwt.encode(payload, os.environ["JWT_SECRET"], algorithm=JWT_ALGORITHM)

def _user_public(u: dict) -> dict:
    return {"id": u["id"], "email": u["email"], "name": u.get("name", ""), "role": u["role"], "location": u.get("location")}

async def get_current_user(request: Request, creds: Optional[HTTPAuthorizationCredentials] = Depends(bearer_scheme)) -> dict:
    token = None
    if creds and creds.scheme.lower() == "bearer":
        token = creds.credentials
    if not token:
        token = request.cookies.get("access_token")
    if not token:
        raise HTTPException(status_code=401, detail="Not authenticated")
    try:
        payload = jwt.decode(token, os.environ["JWT_SECRET"], algorithms=[JWT_ALGORITHM])
    except jwt.ExpiredSignatureError:
        raise HTTPException(status_code=401, detail="Token expired")
    except jwt.InvalidTokenError:
        raise HTTPException(status_code=401, detail="Invalid token")
    user = await db.users.find_one({"id": payload.get("sub")}, {"_id": 0})
    if not user:
        raise HTTPException(status_code=401, detail="User not found")
    return user

def require_role(*allowed):
    async def _dep(user: dict = Depends(get_current_user)):
        if user.get("role") not in allowed:
            raise HTTPException(status_code=403, detail="Insufficient permissions")
        return user
    return _dep


# ============== Models ==============
class StatusCheck(BaseModel):
    model_config = ConfigDict(extra="ignore")
    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    client_name: str
    timestamp: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))

class StatusCheckCreate(BaseModel):
    client_name: str

class DemoSession(BaseModel):
    role: str
    demo: bool = True

class OrderCreate(BaseModel):
    items: list[dict]
    total: float
    address: str
    payment_method: str

class RegisterRequest(BaseModel):
    email: EmailStr
    password: str = Field(min_length=8, max_length=128)
    name: str = Field(min_length=1, max_length=80)
    role: str = Field(pattern="^(consumer|farmer)$")
    location: Optional[str] = None

class LoginRequest(BaseModel):
    email: EmailStr
    password: str

class ForgotPasswordRequest(BaseModel):
    email: EmailStr

class ResetPasswordRequest(BaseModel):
    token: str
    password: str = Field(min_length=8, max_length=128)

class UpdateProfileRequest(BaseModel):
    name: str = Field(min_length=1, max_length=80)
    location: Optional[str] = None

class ChangePasswordRequest(BaseModel):
    current_password: str
    new_password: str = Field(min_length=8, max_length=128)


# ============== Seed Data ==============
LISTINGS = [
    {"id":"tomatoes","crop_name":"Fresh Tomatoes","category":"Vegetables","price":25,"quantity":500,"farmer":"Ramesh Kumar","location":"Karnal, Haryana","image":"https://images.unsplash.com/photo-1592924357228-91a4daadcfea?w=900","freshness":"Harvested 2 days ago"},
    {"id":"wheat","crop_name":"Organic Wheat","category":"Grains","price":35,"quantity":1200,"farmer":"Suresh Singh","location":"Meerut, UP","image":"https://images.unsplash.com/photo-1574323347407-f5e1ad6d020b?w=900","freshness":"Harvested this season"},
    {"id":"rice","crop_name":"Basmati Rice","category":"Grains","price":80,"quantity":1500,"farmer":"Anita Devi","location":"Amroha, UP","image":"https://images.unsplash.com/photo-1586201375761-83865001e31c?w=900","freshness":"Milled 7 days ago"},
    {"id":"potatoes","crop_name":"Fresh Potatoes","category":"Vegetables","price":20,"quantity":800,"farmer":"Rajesh Verma","location":"Agra, UP","image":"https://images.unsplash.com/photo-1518977676601-b53f82aba655?w=900","freshness":"Harvested 4 days ago"},
    {"id":"onions","crop_name":"Red Onions","category":"Vegetables","price":15,"quantity":900,"farmer":"Vikram Patel","location":"Nashik, Maharashtra","image":"https://images.unsplash.com/photo-1618512496248-a07fe83aa8cb?w=900","freshness":"Harvested 3 days ago"},
    {"id":"mangoes","crop_name":"Sweet Mangoes (Alphonso)","category":"Fruits","price":150,"quantity":350,"farmer":"Sanjay Patil","location":"Ratnagiri, Maharashtra","image":"https://images.unsplash.com/photo-1553279768-865429fa0078?w=900","freshness":"Packed this morning"},
]
MARKET_RATES = [
    {"crop_name":"Wheat","msp":22.75,"mandi":23}, {"crop_name":"Paddy (Rice)","msp":24.5,"mandi":21.5},
    {"crop_name":"Tomato","msp":None,"mandi":None}, {"crop_name":"Potato","msp":None,"mandi":None},
    {"crop_name":"Onion","msp":None,"mandi":None}, {"crop_name":"Maize","msp":None,"mandi":None},
]


# ============== Public Routes ==============
@api_router.get("/")
async def root():
    return {"message": "FarmDirect API", "demo": True}

@api_router.get("/listings")
async def get_listings():
    return LISTINGS

@api_router.get("/market-rates")
async def get_market_rates():
    return MARKET_RATES

@api_router.post("/demo/session", response_model=DemoSession)
async def demo_session(role: str):
    if role not in {"consumer", "farmer", "admin"}:
        raise HTTPException(422, "Choose a supported demo role")
    return {"role": role, "demo": True}

@api_router.post("/orders")
async def create_order(order: OrderCreate):
    order_id = f"FD-{datetime.now(timezone.utc).strftime('%y%m%d')}-{str(uuid.uuid4())[:5].upper()}"
    return {
        "id": order_id, "status": "Order Placed",
        "estimated_delivery": "Tomorrow, 10:00 AM",
        "total": order.total, "address": order.address,
        "payment_method": order.payment_method, "demo": True,
    }


# ============== Auth Routes ==============
@api_router.post("/auth/register")
async def register(payload: RegisterRequest):
    email = payload.email.lower().strip()
    existing = await db.users.find_one({"email": email})
    if existing:
        raise HTTPException(status_code=409, detail="An account with this email already exists")
    user_doc = {
        "id": str(uuid.uuid4()),
        "email": email,
        "name": payload.name.strip(),
        "role": payload.role,
        "location": payload.location,
        "password_hash": hash_password(payload.password),
        "verified": True if payload.role == "consumer" else True,  # auto-verify farmers for demo
        "created_at": datetime.now(timezone.utc).isoformat(),
    }
    await db.users.insert_one(user_doc)
    token = create_access_token(user_doc["id"], email, payload.role)
    return {"token": token, "user": _user_public(user_doc)}

@api_router.post("/auth/login")
async def login(payload: LoginRequest):
    email = payload.email.lower().strip()
    user = await db.users.find_one({"email": email}, {"_id": 0})
    if not user or not verify_password(payload.password, user.get("password_hash", "")):
        raise HTTPException(status_code=401, detail="Invalid email or password")
    token = create_access_token(user["id"], user["email"], user["role"])
    return {"token": token, "user": _user_public(user)}

@api_router.get("/auth/me")
async def me(user: dict = Depends(get_current_user)):
    return _user_public(user)

@api_router.post("/auth/logout")
async def logout(user: dict = Depends(get_current_user)):
    return {"ok": True}


@api_router.post("/auth/forgot-password")
async def forgot_password(payload: ForgotPasswordRequest):
    """Generate a reset token. For the demo, we return the token in the response
    (a production build would email a link). Always returns 200 to avoid
    leaking which emails exist."""
    email = payload.email.lower().strip()
    user = await db.users.find_one({"email": email})
    reset_link = None
    if user:
        token = secrets.token_urlsafe(32)
        await db.password_reset_tokens.insert_one({
            "token": token,
            "user_id": user["id"],
            "email": email,
            "expires_at": (datetime.now(timezone.utc) + timedelta(hours=1)).isoformat(),
            "used": False,
            "created_at": datetime.now(timezone.utc).isoformat(),
        })
        reset_link = f"/reset-password?token={token}"
        logger.info(f"Password reset requested for {email}. Demo link: {reset_link}")
    return {
        "ok": True,
        "message": "If an account exists for that email, a reset link has been generated.",
        "demo_reset_link": reset_link,  # SIH demo aid — not present in production
    }


@api_router.post("/auth/reset-password")
async def reset_password(payload: ResetPasswordRequest):
    record = await db.password_reset_tokens.find_one({"token": payload.token})
    if not record or record.get("used"):
        raise HTTPException(status_code=400, detail="This reset link is invalid or already used.")
    try:
        expires_at = datetime.fromisoformat(record["expires_at"])
    except Exception:
        raise HTTPException(status_code=400, detail="Reset link has expired.")
    if expires_at < datetime.now(timezone.utc):
        raise HTTPException(status_code=400, detail="Reset link has expired.")
    await db.users.update_one(
        {"id": record["user_id"]},
        {"$set": {"password_hash": hash_password(payload.password)}},
    )
    await db.password_reset_tokens.update_one({"token": payload.token}, {"$set": {"used": True}})
    return {"ok": True, "message": "Password updated. You can now sign in."}


@api_router.patch("/auth/profile")
async def update_profile(payload: UpdateProfileRequest, user: dict = Depends(get_current_user)):
    await db.users.update_one(
        {"id": user["id"]},
        {"$set": {"name": payload.name.strip(), "location": payload.location}},
    )
    updated = await db.users.find_one({"id": user["id"]}, {"_id": 0})
    return _user_public(updated)


@api_router.post("/auth/change-password")
async def change_password(payload: ChangePasswordRequest, user: dict = Depends(get_current_user)):
    if not verify_password(payload.current_password, user.get("password_hash", "")):
        raise HTTPException(status_code=401, detail="Current password is incorrect.")
    if payload.current_password == payload.new_password:
        raise HTTPException(status_code=400, detail="New password must be different from the current one.")
    await db.users.update_one(
        {"id": user["id"]},
        {"$set": {"password_hash": hash_password(payload.new_password)}},
    )
    return {"ok": True, "message": "Password updated."}




# ============== AI (ChatGPT via Emergent Universal Key) ==============
LLM_MODEL = "gpt-5.4-mini"
LLM_PROVIDER = "openai"

def _llm_key():
    key = os.environ.get("EMERGENT_LLM_KEY")
    if not key:
        raise HTTPException(status_code=503, detail="AI service is not configured.")
    return key

def _new_chat(session_id: str, system_message: str) -> LlmChat:
    return LlmChat(
        api_key=_llm_key(),
        session_id=session_id,
        system_message=system_message,
    ).with_model(LLM_PROVIDER, LLM_MODEL)


class AiChatRequest(BaseModel):
    session_id: Optional[str] = None
    message: str = Field(min_length=1, max_length=2000)

class AiDescribeRequest(BaseModel):
    crop_name: str = Field(min_length=1, max_length=80)
    category: Optional[str] = None
    location: Optional[str] = None
    harvest_note: Optional[str] = None

class AiPriceRequest(BaseModel):
    crop_name: str = Field(min_length=1, max_length=80)
    proposed_price: float = Field(gt=0, le=100000)
    location: Optional[str] = None

class AiRecommendRequest(BaseModel):
    interests: Optional[List[str]] = None  # e.g. product ids or categories the user viewed
    location: Optional[str] = None


FARM_SYSTEM_PROMPT = (
    "You are FarmDirect's friendly assistant for an Indian farm-to-consumer marketplace (SIH 2026 project). "
    "Speak warmly, keep answers concise (max 4 short sentences). Use ₹ for prices, kg for weight, and Indian city names. "
    "Help consumers with produce questions (freshness, seasonal picks, storage tips) and farmers with pricing/market questions. "
    "If asked something outside food/farming, gently steer back. Never invent live prices — say 'ask FarmDirect Market Insights for live figures'."
)


@api_router.post("/ai/chat")
async def ai_chat(payload: AiChatRequest):
    """Streams a chatbot reply over SSE. Persists both user & assistant turns to MongoDB.
    Open to signed-out visitors — the widget is public on the marketplace."""
    session_id = (payload.session_id or f"anon-{uuid.uuid4()}")[:80]
    user_text = payload.message.strip()
    now = datetime.now(timezone.utc).isoformat()

    await db.chat_messages.insert_one({
        "id": str(uuid.uuid4()), "session_id": session_id, "role": "user",
        "content": user_text, "created_at": now,
    })

    chat = _new_chat(session_id, FARM_SYSTEM_PROMPT)

    async def event_stream():
        collected = []
        try:
            async for ev in chat.stream_message(UserMessage(text=user_text)):
                if isinstance(ev, TextDelta):
                    collected.append(ev.content)
                    yield f"data: {json.dumps({'delta': ev.content})}\n\n"
                elif isinstance(ev, StreamDone):
                    break
        except Exception as e:
            logger.exception("AI chat error")
            yield f"data: {json.dumps({'error': 'The assistant is briefly unavailable. Please try again.'})}\n\n"
        finally:
            full = "".join(collected).strip()
            if full:
                await db.chat_messages.insert_one({
                    "id": str(uuid.uuid4()), "session_id": session_id, "role": "assistant",
                    "content": full, "created_at": datetime.now(timezone.utc).isoformat(),
                })
            yield f"data: {json.dumps({'done': True, 'session_id': session_id})}\n\n"

    return StreamingResponse(event_stream(), media_type="text/event-stream", headers={
        "Cache-Control": "no-cache",
        "X-Accel-Buffering": "no",
        "Connection": "keep-alive",
    })


@api_router.get("/ai/chat/history/{session_id}")
async def ai_chat_history(session_id: str):
    msgs = await db.chat_messages.find(
        {"session_id": session_id}, {"_id": 0}
    ).sort("created_at", 1).to_list(500)
    return msgs


@api_router.post("/ai/product-description")
async def ai_product_description(payload: AiDescribeRequest, user: dict = Depends(get_current_user)):
    system = (
        "You write short, warm product descriptions for an Indian farm-to-consumer marketplace. "
        "2 short sentences max, ~35 words. Human, honest, sensory, mention freshness or the farm origin. "
        "No emoji. No prices. No sales-speak like 'best ever'. Return only the description text."
    )
    prompt = (
        f"Crop: {payload.crop_name}\n"
        f"Category: {payload.category or 'Fresh produce'}\n"
        f"Origin: {payload.location or 'a small Indian farm'}\n"
        f"Note from farmer: {payload.harvest_note or 'freshly harvested this week'}\n"
        "Write the description."
    )
    chat = _new_chat(f"desc-{user['id']}-{uuid.uuid4()}", system)
    try:
        text = await chat.send_message(UserMessage(text=prompt))
    except Exception:
        logger.exception("AI describe error")
        raise HTTPException(status_code=502, detail="Couldn't generate a description right now. Please try again.")
    return {"description": (text or "").strip().strip('"')}


@api_router.post("/ai/price-suggestion")
async def ai_price_suggestion(payload: AiPriceRequest, user: dict = Depends(get_current_user)):
    # Look up mandi/MSP context so the LLM has real numbers
    def _find_rate(name: str):
        key = name.lower()
        for r in MARKET_RATES:
            rn = r["crop_name"].lower()
            if key.split(" ")[-1] in rn or rn.split(" ")[0] in key:
                return r
        return None
    ctx = _find_rate(payload.crop_name)
    mandi = ctx["mandi"] if ctx else None
    msp = ctx["msp"] if ctx else None

    system = (
        "You are a market intelligence advisor for Indian farmers. "
        "Given a farmer's proposed price and available reference prices (mandi average and government MSP), "
        "respond ONLY with strict JSON: {\"band\": \"below\"|\"fair\"|\"above\", \"summary\": <one short sentence>, \"tip\": <one short suggestion>}. "
        "Use 'fair' when within ±10% of mandi. Use 'below' when notably under mandi. Use 'above' when notably over. "
        "If no mandi data, base the call on typical seasonal range and say so in the tip. No prose outside the JSON."
    )
    prompt = (
        f"Crop: {payload.crop_name}\n"
        f"Farmer's proposed price: ₹{payload.proposed_price}/kg\n"
        f"Local mandi average: {'₹'+str(mandi)+'/kg' if mandi else 'not available'}\n"
        f"Government MSP: {'₹'+str(msp)+'/kg' if msp else 'not applicable'}\n"
        f"Farmer location: {payload.location or 'unknown'}\n"
        "Return the JSON now."
    )
    chat = _new_chat(f"price-{user['id']}-{uuid.uuid4()}", system)
    try:
        raw = await chat.send_message(UserMessage(text=prompt))
    except Exception:
        logger.exception("AI price error")
        raise HTTPException(status_code=502, detail="Couldn't fetch a price signal right now.")
    text = (raw or "").strip()
    # Best-effort JSON parse (strip code fences if present)
    if text.startswith("```"):
        text = text.strip("`")
        if text.lower().startswith("json"):
            text = text[4:].strip()
    try:
        parsed = json.loads(text)
        band = parsed.get("band", "fair")
        summary = str(parsed.get("summary", "Price looks reasonable."))[:200]
        tip = str(parsed.get("tip", ""))[:200]
    except Exception:
        band, summary, tip = "fair", "Price looks reasonable given available signals.", (raw or "")[:200]
    if band not in {"below", "fair", "above"}:
        band = "fair"
    return {
        "band": band,
        "summary": summary,
        "tip": tip,
        "reference": {"mandi": mandi, "msp": msp, "crop_name": payload.crop_name},
    }


@api_router.post("/ai/recommendations")
async def ai_recommendations(payload: AiRecommendRequest, user: dict = Depends(get_current_user)):
    interests = ", ".join(payload.interests or []) or "seasonal Indian vegetables and fruits"
    system = (
        "You write a short, warm 'picks for you' paragraph (2-3 sentences, ~45 words) for a signed-in consumer "
        "on FarmDirect. Tone: friendly, seasonal, direct-from-farmer. Mention 1-2 categories they might enjoy this week. "
        "No emoji. No prices. No sales-speak. Address the person by first name if provided."
    )
    prompt = (
        f"Consumer first name: {user.get('name','there').split(' ')[0]}\n"
        f"Recent interests / categories: {interests}\n"
        f"Location: {payload.location or user.get('location') or 'India'}\n"
        "Write the picks paragraph."
    )
    chat = _new_chat(f"reco-{user['id']}-{uuid.uuid4()}", system)
    try:
        text = await chat.send_message(UserMessage(text=prompt))
    except Exception:
        logger.exception("AI reco error")
        raise HTTPException(status_code=502, detail="Couldn't build recommendations right now.")
    return {"paragraph": (text or "").strip().strip('"')}


@api_router.post("/status", response_model=StatusCheck)
async def create_status_check(input: StatusCheckCreate):
    status_dict = input.model_dump()
    status_obj = StatusCheck(**status_dict)
    doc = status_obj.model_dump()
    doc['timestamp'] = doc['timestamp'].isoformat()
    _ = await db.status_checks.insert_one(doc)
    return status_obj

@api_router.get("/status", response_model=List[StatusCheck])
async def get_status_checks():
    status_checks = await db.status_checks.find({}, {"_id": 0}).to_list(1000)
    for check in status_checks:
        if isinstance(check['timestamp'], str):
            check['timestamp'] = datetime.fromisoformat(check['timestamp'])
    return status_checks


# ============== Startup ==============
async def seed_demo_users():
    """Seed 3 demo accounts (admin, farmer, consumer). Idempotent."""
    demo = [
        (os.environ.get("ADMIN_EMAIL", "admin@farmdirect.in"), os.environ.get("ADMIN_PASSWORD", "Admin@123"), "admin", "FarmDirect Admin", "Delhi, India"),
        (os.environ.get("FARMER_EMAIL", "farmer@farmdirect.in"), os.environ.get("FARMER_PASSWORD", "Farmer@123"), "farmer", "Ramesh Kumar", "Karnal, Haryana"),
        (os.environ.get("CONSUMER_EMAIL", "consumer@farmdirect.in"), os.environ.get("CONSUMER_PASSWORD", "Consumer@123"), "consumer", "Aarav Sharma", "Karnal, India"),
    ]
    for email, password, role, name, location in demo:
        email = email.lower().strip()
        existing = await db.users.find_one({"email": email})
        if existing is None:
            await db.users.insert_one({
                "id": str(uuid.uuid4()),
                "email": email, "name": name, "role": role, "location": location,
                "password_hash": hash_password(password),
                "verified": True,
                "created_at": datetime.now(timezone.utc).isoformat(),
            })
            logger.info(f"Seeded demo user: {email} ({role})")
        elif not verify_password(password, existing.get("password_hash", "")):
            await db.users.update_one({"email": email}, {"$set": {"password_hash": hash_password(password)}})
            logger.info(f"Refreshed password for demo user: {email}")

@app.on_event("startup")
async def on_startup():
    try:
        await db.users.create_index("email", unique=True)
    except Exception as e:
        logger.warning(f"Index create issue: {e}")
    await seed_demo_users()

@app.on_event("shutdown")
async def shutdown_db_client():
    client.close()


app.include_router(api_router)

app.add_middleware(
    CORSMiddleware,
    allow_credentials=True,
    allow_origins=os.environ.get('CORS_ORIGINS', '*').split(','),
    allow_methods=["*"],
    allow_headers=["*"],
)
