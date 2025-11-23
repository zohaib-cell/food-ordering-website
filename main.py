# ============================================
# BYTE BITEZ - Complete FastAPI Backend
# ============================================
# Installation: pip install fastapi uvicorn sqlalchemy passlib python-jose python-multipart bcrypt

from fastapi import FastAPI, Depends, HTTPException, status
from fastapi.security import OAuth2PasswordBearer, OAuth2PasswordRequestForm
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import create_engine, Column, Integer, String, Float, Boolean, DateTime, ForeignKey, Enum as SQLEnum
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.orm import sessionmaker, Session, relationship
from pydantic import BaseModel, EmailStr
from passlib.context import CryptContext
from jose import JWTError, jwt
from datetime import datetime, timedelta
from typing import Optional, List
import enum

# ============================================
# CONFIGURATION
# ============================================
SECRET_KEY = "your-secret-key-change-this-in-production"  # CHANGE THIS!
ALGORITHM = "HS256"
ACCESS_TOKEN_EXPIRE_MINUTES = 30 * 24 * 60  # 30 days

# Database setup
SQLALCHEMY_DATABASE_URL = "sqlite:///./bytebitez.db"
engine = create_engine(SQLALCHEMY_DATABASE_URL, connect_args={"check_same_thread": False})
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
Base = declarative_base()

# Password hashing
pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")
oauth2_scheme = OAuth2PasswordBearer(tokenUrl="auth/login")

# ============================================
# DATABASE MODELS
# ============================================

class UserRole(str, enum.Enum):
    user = "user"
    admin = "admin"

class OrderStatus(str, enum.Enum):
    pending = "pending"
    confirmed = "confirmed"
    preparing = "preparing"
    out_for_delivery = "out_for_delivery"
    delivered = "delivered"
    cancelled = "cancelled"

class User(Base):
    __tablename__ = "users"
    
    id = Column(Integer, primary_key=True, index=True)
    name = Column(String, index=True)
    email = Column(String, unique=True, index=True)
    phone = Column(String, nullable=True)
    password_hash = Column(String)
    role = Column(SQLEnum(UserRole), default=UserRole.user)
    created_at = Column(DateTime, default=datetime.utcnow)
    
    # Relationships
    orders = relationship("Order", back_populates="user")
    cart_items = relationship("CartItem", back_populates="user", cascade="all, delete-orphan")
    favorites = relationship("Favorite", back_populates="user", cascade="all, delete-orphan")

class MenuItem(Base):
    __tablename__ = "menu_items"
    
    id = Column(Integer, primary_key=True, index=True)
    name = Column(String, index=True)
    description = Column(String)
    price = Column(Float)
    category = Column(String, index=True)  # desi, chinese, italian, drinks
    image_url = Column(String, nullable=True)
    is_available = Column(Boolean, default=True)
    rating = Column(Float, default=4.5)
    preparation_time = Column(Integer, default=25)  # in minutes
    is_hot = Column(Boolean, default=False)
    is_new = Column(Boolean, default=False)
    is_popular = Column(Boolean, default=False)
    created_at = Column(DateTime, default=datetime.utcnow)
    
    # Relationships
    cart_items = relationship("CartItem", back_populates="menu_item")
    order_items = relationship("OrderItem", back_populates="menu_item")
    favorites = relationship("Favorite", back_populates="menu_item")

class CartItem(Base):
    __tablename__ = "cart_items"
    
    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id"))
    menu_item_id = Column(Integer, ForeignKey("menu_items.id"))
    quantity = Column(Integer, default=1)
    created_at = Column(DateTime, default=datetime.utcnow)
    
    # Relationships
    user = relationship("User", back_populates="cart_items")
    menu_item = relationship("MenuItem", back_populates="cart_items")

class Order(Base):
    __tablename__ = "orders"
    
    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id"))
    delivery_address = Column(String)
    phone = Column(String)
    payment_method = Column(String, default="cash")
    notes = Column(String, nullable=True)
    status = Column(SQLEnum(OrderStatus), default=OrderStatus.pending)
    subtotal = Column(Float)
    delivery_fee = Column(Float, default=100.0)
    total = Column(Float)
    estimated_delivery = Column(String, default="20-25 mins")
    created_at = Column(DateTime, default=datetime.utcnow)
    
    # Relationships
    user = relationship("User", back_populates="orders")
    items = relationship("OrderItem", back_populates="order", cascade="all, delete-orphan")

class OrderItem(Base):
    __tablename__ = "order_items"
    
    id = Column(Integer, primary_key=True, index=True)
    order_id = Column(Integer, ForeignKey("orders.id"))
    menu_item_id = Column(Integer, ForeignKey("menu_items.id"))
    quantity = Column(Integer)
    price = Column(Float)  # Price at time of order
    
    # Relationships
    order = relationship("Order", back_populates="items")
    menu_item = relationship("MenuItem", back_populates="order_items")

class Favorite(Base):
    __tablename__ = "favorites"
    
    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id"))
    menu_item_id = Column(Integer, ForeignKey("menu_items.id"))
    created_at = Column(DateTime, default=datetime.utcnow)
    
    # Relationships
    user = relationship("User", back_populates="favorites")
    menu_item = relationship("MenuItem", back_populates="favorites")

# Create all tables
Base.metadata.create_all(bind=engine)

# ============================================
# PYDANTIC SCHEMAS
# ============================================

class UserRegister(BaseModel):
    name: str
    email: EmailStr
    password: str
    phone: Optional[str] = None

class UserLogin(BaseModel):
    email: EmailStr
    password: str

class UserResponse(BaseModel):
    id: int
    name: str
    email: str
    phone: Optional[str]
    role: str
    
    class Config:
        from_attributes = True

class Token(BaseModel):
    access_token: str
    token_type: str
    user: UserResponse

class MenuItemResponse(BaseModel):
    id: int
    name: str
    description: str
    price: float
    category: str
    image_url: Optional[str]
    is_available: bool
    rating: float
    preparation_time: int
    is_hot: bool
    is_new: bool
    is_popular: bool
    
    class Config:
        from_attributes = True

class CartItemResponse(BaseModel):
    id: int
    quantity: int
    menu_item: MenuItemResponse
    
    class Config:
        from_attributes = True

class CartResponse(BaseModel):
    items: List[CartItemResponse]
    subtotal: float
    delivery_fee: float
    total: float

class AddToCartRequest(BaseModel):
    menu_item_id: int
    quantity: int = 1

class CreateOrderRequest(BaseModel):
    delivery_address: str
    phone: str
    payment_method: str = "cash"
    notes: Optional[str] = None

class OrderItemResponse(BaseModel):
    id: int
    menu_item: MenuItemResponse
    quantity: int
    price: float
    
    class Config:
        from_attributes = True

class OrderResponse(BaseModel):
    id: int
    delivery_address: str
    phone: str
    payment_method: str
    notes: Optional[str]
    status: str
    subtotal: float
    delivery_fee: float
    total: float
    estimated_delivery: str
    created_at: datetime
    items: List[OrderItemResponse]
    
    class Config:
        from_attributes = True

# ============================================
# FASTAPI APP SETUP
# ============================================

app = FastAPI(title="BYTE BITEZ API", version="1.0.0")

# CORS middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # In production, replace with your frontend URL
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# ============================================
# DEPENDENCY FUNCTIONS
# ============================================

def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()

def verify_password(plain_password, hashed_password):
    return pwd_context.verify(plain_password, hashed_password)

def get_password_hash(password):
    return pwd_context.hash(password)

def create_access_token(data: dict):
    to_encode = data.copy()
    expire = datetime.utcnow() + timedelta(minutes=ACCESS_TOKEN_EXPIRE_MINUTES)
    to_encode.update({"exp": expire})
    encoded_jwt = jwt.encode(to_encode, SECRET_KEY, algorithm=ALGORITHM)
    return encoded_jwt

async def get_current_user(token: str = Depends(oauth2_scheme), db: Session = Depends(get_db)):
    credentials_exception = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Could not validate credentials",
        headers={"WWW-Authenticate": "Bearer"},
    )
    try:
        payload = jwt.decode(token, SECRET_KEY, algorithms=[ALGORITHM])
        email: str = payload.get("sub")
        if email is None:
            raise credentials_exception
    except JWTError:
        raise credentials_exception
    
    user = db.query(User).filter(User.email == email).first()
    if user is None:
        raise credentials_exception
    return user

# ============================================
# AUTHENTICATION ENDPOINTS
# ============================================

@app.post("/auth/register", response_model=Token)
def register(user_data: UserRegister, db: Session = Depends(get_db)):
    # Check if user exists
    existing_user = db.query(User).filter(User.email == user_data.email).first()
    if existing_user:
        raise HTTPException(status_code=400, detail="Email already registered")
    
    # Create new user
    hashed_password = get_password_hash(user_data.password)
    new_user = User(
        name=user_data.name,
        email=user_data.email,
        phone=user_data.phone,
        password_hash=hashed_password
    )
    db.add(new_user)
    db.commit()
    db.refresh(new_user)
    
    # Create access token
    access_token = create_access_token(data={"sub": new_user.email})
    
    return {
        "access_token": access_token,
        "token_type": "bearer",
        "user": new_user
    }

@app.post("/auth/login", response_model=Token)
def login(user_data: UserLogin, db: Session = Depends(get_db)):
    user = db.query(User).filter(User.email == user_data.email).first()
    if not user or not verify_password(user_data.password, user.password_hash):
        raise HTTPException(status_code=401, detail="Incorrect email or password")
    
    access_token = create_access_token(data={"sub": user.email})
    
    return {
        "access_token": access_token,
        "token_type": "bearer",
        "user": user
    }

@app.get("/auth/me", response_model=UserResponse)
async def get_me(current_user: User = Depends(get_current_user)):
    return current_user

# ============================================
# MENU ENDPOINTS
# ============================================

@app.get("/menu", response_model=List[MenuItemResponse])
def get_menu(category: Optional[str] = None, db: Session = Depends(get_db)):
    query = db.query(MenuItem).filter(MenuItem.is_available == True)
    if category:
        query = query.filter(MenuItem.category == category)
    return query.all()

@app.get("/menu/{item_id}", response_model=MenuItemResponse)
def get_menu_item(item_id: int, db: Session = Depends(get_db)):
    item = db.query(MenuItem).filter(MenuItem.id == item_id).first()
    if not item:
        raise HTTPException(status_code=404, detail="Item not found")
    return item

# ============================================
# CART ENDPOINTS
# ============================================

@app.get("/cart", response_model=CartResponse)
async def get_cart(current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    cart_items = db.query(CartItem).filter(CartItem.user_id == current_user.id).all()
    
    subtotal = sum(item.menu_item.price * item.quantity for item in cart_items)
    delivery_fee = 100.0
    total = subtotal + delivery_fee
    
    return {
        "items": cart_items,
        "subtotal": subtotal,
        "delivery_fee": delivery_fee,
        "total": total
    }

@app.post("/cart/add")
async def add_to_cart(
    request: AddToCartRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    # Check if menu item exists
    menu_item = db.query(MenuItem).filter(MenuItem.id == request.menu_item_id).first()
    if not menu_item:
        raise HTTPException(status_code=404, detail="Menu item not found")
    
    # Check if item already in cart
    cart_item = db.query(CartItem).filter(
        CartItem.user_id == current_user.id,
        CartItem.menu_item_id == request.menu_item_id
    ).first()
    
    if cart_item:
        # Update quantity
        cart_item.quantity += request.quantity
    else:
        # Add new item
        cart_item = CartItem(
            user_id=current_user.id,
            menu_item_id=request.menu_item_id,
            quantity=request.quantity
        )
        db.add(cart_item)
    
    db.commit()
    return {"message": "Item added to cart", "cart_item_id": cart_item.id}

@app.put("/cart/{item_id}")
async def update_cart_item(
    item_id: int,
    quantity: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    cart_item = db.query(CartItem).filter(
        CartItem.id == item_id,
        CartItem.user_id == current_user.id
    ).first()
    
    if not cart_item:
        raise HTTPException(status_code=404, detail="Cart item not found")
    
    cart_item.quantity = quantity
    db.commit()
    return {"message": "Cart updated"}

@app.delete("/cart/{item_id}")
async def remove_from_cart(
    item_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    cart_item = db.query(CartItem).filter(
        CartItem.id == item_id,
        CartItem.user_id == current_user.id
    ).first()
    
    if not cart_item:
        raise HTTPException(status_code=404, detail="Cart item not found")
    
    db.delete(cart_item)
    db.commit()
    return {"message": "Item removed from cart"}

# ============================================
# ORDER ENDPOINTS
# ============================================

@app.post("/orders", response_model=OrderResponse)
async def create_order(
    order_data: CreateOrderRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    # Get cart items
    cart_items = db.query(CartItem).filter(CartItem.user_id == current_user.id).all()
    
    if not cart_items:
        raise HTTPException(status_code=400, detail="Cart is empty")
    
    # Calculate totals
    subtotal = sum(item.menu_item.price * item.quantity for item in cart_items)
    delivery_fee = 100.0
    total = subtotal + delivery_fee
    
    # Create order
    new_order = Order(
        user_id=current_user.id,
        delivery_address=order_data.delivery_address,
        phone=order_data.phone,
        payment_method=order_data.payment_method,
        notes=order_data.notes,
        subtotal=subtotal,
        delivery_fee=delivery_fee,
        total=total,
        estimated_delivery="20-25 mins"
    )
    db.add(new_order)
    db.flush()
    
    # Create order items
    for cart_item in cart_items:
        order_item = OrderItem(
            order_id=new_order.id,
            menu_item_id=cart_item.menu_item_id,
            quantity=cart_item.quantity,
            price=cart_item.menu_item.price
        )
        db.add(order_item)
    
    # Clear cart
    db.query(CartItem).filter(CartItem.user_id == current_user.id).delete()
    
    db.commit()
    db.refresh(new_order)
    
    return new_order

@app.get("/orders", response_model=List[OrderResponse])
async def get_orders(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    orders = db.query(Order).filter(Order.user_id == current_user.id).order_by(Order.created_at.desc()).all()
    return orders

@app.get("/orders/{order_id}/track")
async def track_order(order_id: int, db: Session = Depends(get_db)):
    order = db.query(Order).filter(Order.id == order_id).first()
    if not order:
        raise HTTPException(status_code=404, detail="Order not found")
    
    return {
        "order_id": order.id,
        "status": order.status,
        "estimated_delivery": order.estimated_delivery,
        "created_at": order.created_at
    }

# ============================================
# FAVORITES ENDPOINTS
# ============================================

@app.get("/favorites", response_model=List[MenuItemResponse])
async def get_favorites(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    favorites = db.query(Favorite).filter(Favorite.user_id == current_user.id).all()
    return [fav.menu_item for fav in favorites]

@app.post("/favorites/{item_id}")
async def add_to_favorites(
    item_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    # Check if already favorited
    existing = db.query(Favorite).filter(
        Favorite.user_id == current_user.id,
        Favorite.menu_item_id == item_id
    ).first()
    
    if existing:
        return {"message": "Already in favorites"}
    
    favorite = Favorite(user_id=current_user.id, menu_item_id=item_id)
    db.add(favorite)
    db.commit()
    return {"message": "Added to favorites"}

@app.delete("/favorites/{item_id}")
async def remove_from_favorites(
    item_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    favorite = db.query(Favorite).filter(
        Favorite.user_id == current_user.id,
        Favorite.menu_item_id == item_id
    ).first()
    
    if not favorite:
        raise HTTPException(status_code=404, detail="Favorite not found")
    
    db.delete(favorite)
    db.commit()
    return {"message": "Removed from favorites"}

# ============================================
# ADMIN ENDPOINTS (For adding menu items)
# ============================================

@app.post("/admin/menu")
async def add_menu_item(
    name: str,
    description: str,
    price: float,
    category: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    if current_user.role != UserRole.admin:
        raise HTTPException(status_code=403, detail="Admin access required")
    
    new_item = MenuItem(
        name=name,
        description=description,
        price=price,
        category=category
    )
    db.add(new_item)
    db.commit()
    db.refresh(new_item)
    return new_item

# ============================================
# SEED DATABASE (Run once to populate menu)
# ============================================

@app.post("/seed-database")
def seed_database(db: Session = Depends(get_db)):
    # Check if already seeded
    if db.query(MenuItem).count() > 0:
        return {"message": "Database already seeded"}
    
    sample_menu = [
        # Desi
        MenuItem(name="Chicken Biryani", description="Aromatic basmati rice layered with tender chicken", price=450, category="desi", rating=4.9, is_hot=True),
        MenuItem(name="Chicken Karahi", description="Tender chicken in rich tomato-based gravy", price=850, category="desi", rating=4.8, is_popular=True),
        MenuItem(name="BBQ Platter", description="Assorted grilled meats", price=1500, category="desi", rating=4.8, is_hot=True),
        MenuItem(name="Seekh Kebabs", description="Spiced minced meat on skewers", price=600, category="desi", rating=4.7),
        MenuItem(name="Chicken Paratha Roll", description="Grilled chicken wrapped in paratha", price=350, category="desi", rating=4.6, is_popular=True),
        MenuItem(name="Mutton Pulao", description="Fragrant rice with tender mutton", price=900, category="desi", rating=4.7),
        MenuItem(name="Beef Nehari", description="Slow-cooked beef curry", price=950, category="desi", rating=4.9),
        
        # Chinese
        MenuItem(name="Chow Mein Noodles", description="Stir-fried noodles with vegetables", price=550, category="chinese", rating=4.6, is_hot=True),
        MenuItem(name="Chicken Fried Rice", description="Wok-tossed rice with chicken", price=500, category="chinese", rating=4.5),
        MenuItem(name="Spring Rolls", description="Crispy vegetable rolls", price=400, category="chinese", rating=4.4, is_new=True),
        MenuItem(name="Sweet & Sour Chicken", description="Crispy chicken in tangy sauce", price=750, category="chinese", rating=4.7),
        MenuItem(name="Manchurian", description="Fried veggie balls in spicy sauce", price=600, category="chinese", rating=4.6),
        
        # Italian
        MenuItem(name="Pepperoni Pizza", description="Classic pizza with pepperoni", price=1200, category="italian", rating=4.7, is_new=True),
        MenuItem(name="Creamy Alfredo Pasta", description="Rich creamy pasta", price=750, category="italian", rating=4.9, is_popular=True),
        MenuItem(name="Margherita Pizza", description="Fresh mozzarella and basil", price=1000, category="italian", rating=4.6),
        MenuItem(name="Lasagna", description="Layered pasta with meat sauce", price=900, category="italian", rating=4.8),
        MenuItem(name="Garlic Bread", description="Toasted bread with garlic butter", price=300, category="italian", rating=4.5),
        
        # Drinks
        MenuItem(name="Fresh Lemonade", description="Homemade lemonade with mint", price=150, category="drinks", rating=4.8, is_new=True, preparation_time=10),
        MenuItem(name="Mango Smoothie", description="Fresh mango blended smoothie", price=250, category="drinks", rating=4.9, preparation_time=10),
        MenuItem(name="Iced Coffee", description="Cold brew with ice", price=300, category="drinks", rating=4.7, preparation_time=5),
        MenuItem(name="Mint Margarita", description="Refreshing mint mocktail", price=200, category="drinks", rating=4.6, is_popular=True, preparation_time=10),
        MenuItem(name="Cola", description="Chilled soft drink", price=100, category="drinks", rating=4.3, preparation_time=2),
        MenuItem(name="Mineral Water", description="Bottled water", price=50, category="drinks", rating=4.5, preparation_time=1),
        MenuItem(name="Green Tea", description="Hot green tea", price=150, category="drinks", rating=4.4, preparation_time=5),
    ]
    
    db.add_all(sample_menu)
    db.commit()
    
    return {"message": f"Database seeded with {len(sample_menu)} items"}

# ============================================
# ROOT ENDPOINT
# ============================================

@app.get("/")
def root():
    return {
        "message": "BYTE BITEZ API",
        "version": "1.0.0",
        "status": "running",
        "endpoints": {
            "auth": "/auth/register, /auth/login",
            "menu": "/menu",
            "cart": "/cart",
            "orders": "/orders",
            "favorites": "/favorites"
        }
    }

# ============================================
# RUN SERVER
# ============================================
# To run: uvicorn main:app --reload
# Access API docs at: http://127.0.0.1:8000/docs