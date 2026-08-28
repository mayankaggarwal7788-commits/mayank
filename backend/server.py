from fastapi import FastAPI, APIRouter, HTTPException
from dotenv import load_dotenv
from starlette.middleware.cors import CORSMiddleware
from motor.motor_asyncio import AsyncIOMotorClient
import os
import logging
from pathlib import Path
from pydantic import BaseModel, Field, ConfigDict
from typing import List, Optional
import uuid
from datetime import datetime, timezone


ROOT_DIR = Path(__file__).parent
load_dotenv(ROOT_DIR / '.env')

# MongoDB connection
mongo_url = os.environ['MONGO_URL']
client = AsyncIOMotorClient(mongo_url)
db = client[os.environ['DB_NAME']]

# Create the main app without a prefix
app = FastAPI()

# Create a router with the /api prefix
api_router = APIRouter(prefix="/api")


# Define Models
class StatusCheck(BaseModel):
    model_config = ConfigDict(extra="ignore")  # Ignore MongoDB's _id field
    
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

# Add your routes to the router instead of directly to app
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
    return {"id": order_id, "status": "Order Placed", "estimated_delivery": "Tomorrow, 10:00 AM", "total": order.total, "address": order.address, "payment_method": order.payment_method, "demo": True}

@api_router.post("/status", response_model=StatusCheck)
async def create_status_check(input: StatusCheckCreate):
    status_dict = input.model_dump()
    status_obj = StatusCheck(**status_dict)
    
    # Convert to dict and serialize datetime to ISO string for MongoDB
    doc = status_obj.model_dump()
    doc['timestamp'] = doc['timestamp'].isoformat()
    
    _ = await db.status_checks.insert_one(doc)
    return status_obj

@api_router.get("/status", response_model=List[StatusCheck])
async def get_status_checks():
    # Exclude MongoDB's _id field from the query results
    status_checks = await db.status_checks.find({}, {"_id": 0}).to_list(1000)
    
    # Convert ISO string timestamps back to datetime objects
    for check in status_checks:
        if isinstance(check['timestamp'], str):
            check['timestamp'] = datetime.fromisoformat(check['timestamp'])
    
    return status_checks

# Include the router in the main app
app.include_router(api_router)

app.add_middleware(
    CORSMiddleware,
    allow_credentials=True,
    allow_origins=os.environ.get('CORS_ORIGINS', '*').split(','),
    allow_methods=["*"],
    allow_headers=["*"],
)

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

@app.on_event("shutdown")
async def shutdown_db_client():
    client.close()