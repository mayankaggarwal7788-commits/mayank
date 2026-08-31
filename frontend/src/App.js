import React, { createContext, useContext, useEffect, useMemo, useState } from "react";
import { BrowserRouter, Link, Navigate, Route, Routes, useLocation, useNavigate, useParams } from "react-router-dom";
import axios from "axios";
import { ArrowRight, BadgeCheck, BarChart3, ChevronDown, ChevronRight, CircleUserRound, KeyRound, Leaf, LogOut, Mail, MapPin, MessageCircle, Minus, PackageCheck, Plus, Search, Send, Settings, ShoppingBag, Sparkles, Store, Truck, Users, X } from "lucide-react";
import "@/App.css";

const API = `${process.env.REACT_APP_BACKEND_URL}/api`;

// Axios interceptor for auth token
axios.interceptors.request.use((cfg) => {
  const t = localStorage.getItem("fd_token");
  if (t) cfg.headers.Authorization = `Bearer ${t}`;
  return cfg;
});

const formatErr = (d) => {
  if (d == null) return "Something went wrong. Please try again.";
  if (typeof d === "string") return d;
  if (Array.isArray(d)) return d.map((e) => e?.msg || JSON.stringify(e)).join(" ");
  if (typeof d?.msg === "string") return d.msg;
  return String(d);
};

// ================= AuthContext =================
const AuthCtx = createContext(null);
const useAuth = () => useContext(AuthCtx);

function AuthProvider({ children }) {
  const [user, setUser] = useState(null);       // logged-in user or null
  const [demoRole, setDemoRole] = useState(sessionStorage.getItem("farmRole") || null);
  const [ready, setReady] = useState(false);

  useEffect(() => {
    const t = localStorage.getItem("fd_token");
    if (!t) { setReady(true); return; }
    axios.get(`${API}/auth/me`).then(r => setUser(r.data)).catch(() => {
      localStorage.removeItem("fd_token");
    }).finally(() => setReady(true));
  }, []);

  const login = async (email, password) => {
    const { data } = await axios.post(`${API}/auth/login`, { email, password });
    localStorage.setItem("fd_token", data.token);
    setUser(data.user);
    setDemoRole(null);
    sessionStorage.removeItem("farmRole");
    return data.user;
  };

  const register = async (form) => {
    const { data } = await axios.post(`${API}/auth/register`, form);
    localStorage.setItem("fd_token", data.token);
    setUser(data.user);
    setDemoRole(null);
    sessionStorage.removeItem("farmRole");
    return data.user;
  };

  const logout = () => {
    localStorage.removeItem("fd_token");
    sessionStorage.removeItem("farmRole");
    setUser(null); setDemoRole(null);
  };

  const startDemo = (role) => {
    setDemoRole(role);
    sessionStorage.setItem("farmRole", role);
  };

  const updateProfile = async (updates) => {
    const { data } = await axios.patch(`${API}/auth/profile`, updates);
    setUser(data);
    return data;
  };

  const changePassword = async (current_password, new_password) => {
    await axios.post(`${API}/auth/change-password`, { current_password, new_password });
  };

  // "effective" role: real user's role wins; else demo role
  const role = user?.role || demoRole || null;
  const displayName = user?.name || (demoRole === "farmer" ? "Suresh" : demoRole === "admin" ? "FarmDirect team" : demoRole === "consumer" ? "Aarav" : "");

  return (
    <AuthCtx.Provider value={{ user, role, demoRole, displayName, ready, login, register, logout, startDemo, updateProfile, changePassword }}>
      {children}
    </AuthCtx.Provider>
  );
}

function ProtectedRoute({ roles, children }) {
  const { role, ready } = useAuth();
  const loc = useLocation();
  if (!ready) return <div className="page-loading">Loading…</div>;
  if (!role) return <Navigate to={`/login?redirect=${encodeURIComponent(loc.pathname)}`} replace />;
  if (roles && !roles.includes(role)) return <Navigate to="/" replace />;
  return children;
}

// ================= Data helpers =================
const fallbackProducts = [
  {id:"tomatoes",crop_name:"Fresh Tomatoes",category:"Vegetables",price:25,quantity:500,farmer:"Ramesh Kumar",location:"Karnal, Haryana",image:"https://images.unsplash.com/photo-1592924357228-91a4daadcfea?w=900",freshness:"Harvested 2 days ago"},
  {id:"wheat",crop_name:"Organic Wheat",category:"Grains",price:35,quantity:1200,farmer:"Suresh Singh",location:"Meerut, UP",image:"https://images.unsplash.com/photo-1574323347407-f5e1ad6d020b?w=900",freshness:"Harvested this season"},
  {id:"rice",crop_name:"Basmati Rice",category:"Grains",price:80,quantity:1500,farmer:"Anita Devi",location:"Amroha, UP",image:"https://images.unsplash.com/photo-1586201375761-83865001e31c?w=900",freshness:"Milled 7 days ago"},
  {id:"potatoes",crop_name:"Fresh Potatoes",category:"Vegetables",price:20,quantity:800,farmer:"Rajesh Verma",location:"Agra, UP",image:"https://images.unsplash.com/photo-1518977676601-b53f82aba655?w=900",freshness:"Harvested 4 days ago"},
  {id:"onions",crop_name:"Red Onions",category:"Vegetables",price:15,quantity:900,farmer:"Vikram Patel",location:"Nashik, Maharashtra",image:"https://images.unsplash.com/photo-1618512496248-a07fe83aa8cb?w=900",freshness:"Harvested 3 days ago"},
  {id:"mangoes",crop_name:"Sweet Mangoes (Alphonso)",category:"Fruits",price:150,quantity:350,farmer:"Sanjay Patil",location:"Ratnagiri, Maharashtra",image:"https://images.unsplash.com/photo-1553279768-865429fa0078?w=900",freshness:"Packed this morning"}
];
const rates = [{crop:"Wheat",msp:22.75,mandi:23},{crop:"Paddy (Rice)",msp:24.5,mandi:21.5},{crop:"Tomato",msp:null,mandi:null},{crop:"Potato",msp:null,mandi:null},{crop:"Onion",msp:null,mandi:null},{crop:"Maize",msp:null,mandi:null}];
const money = n => `₹${Number(n).toLocaleString("en-IN")}`;
const matchRate = p => rates.find(r => r.crop.toLowerCase().includes(p.crop_name.toLowerCase().replace("fresh ","").split(" ")[0]) || (p.id === "rice" && r.crop.includes("Rice")));

// ================= Layout =================
function Header({ cartCount }) {
  const { role, user, demoRole, displayName, logout } = useAuth();
  const nav = useNavigate();
  const onLogout = () => { logout(); window.location.replace("/"); };
  return (
    <header className="topbar">
      <Link to="/" className="brand" data-testid="brand-home"><span className="brand-mark"><Leaf size={19}/></span><span>Farm<span>Direct</span></span></Link>
      <nav className="navlinks">
        <Link to="/marketplace" data-testid="nav-marketplace">Marketplace</Link>
        <Link to="/market-insights" data-testid="nav-insights">Market insights</Link>
        <Link to="/impact" data-testid="nav-impact">Our impact</Link>
      </nav>
      <div className="header-actions">
        <button className="location-btn" data-testid="location-selector"><MapPin size={15}/> Karnal, India <ChevronDown size={14}/></button>
        <Link to="/cart" className="cart-btn" data-testid="nav-cart"><ShoppingBag size={18}/><span>{cartCount}</span></Link>
        {role ? (
          <div className="user-menu">
            <button className="role-chip" onClick={() => nav(`/${role}/dashboard`)} data-testid="active-role-button">
              <CircleUserRound size={16}/> {user ? displayName.split(" ")[0] : role}{demoRole && !user && <em className="demo-tag">DEMO</em>}
            </button>
            {user && <button className="icon-btn" onClick={() => nav("/profile")} title="Profile settings" data-testid="profile-button"><Settings size={15}/></button>}
            <button className="icon-btn" onClick={onLogout} title="Sign out" data-testid="logout-button"><LogOut size={15}/></button>
          </div>
        ) : (
          <>
            <Link to="/login" className="signin-link" data-testid="signin-link">Sign in</Link>
            <Link to="/login?mode=signup" className="signup-btn" data-testid="login-link">Register <ArrowRight size={14}/></Link>
          </>
        )}
      </div>
    </header>
  );
}

function Shell({ children, cartCount = 0 }) {
  return (
    <>
      <Header cartCount={cartCount} />
      {children}
      <footer>
        <div className="footer-brand"><span className="brand-mark"><Leaf size={17}/></span><strong>FarmDirect</strong><p>From farm to family — fair prices, better lives.</p></div>
        <div className="footer-note">Seed data from FarmDirect_DB.xlsx · Demo marketplace for SIH 2026</div>
      </footer>
    </>
  );
}

// ================= Product Card =================
function ProductCard({p, add}) {
  const r = matchRate(p);
  return (
    <article className="product-card" data-testid={`product-card-${p.id}`}>
      <Link to={`/product/${p.id}`} className="product-image">
        <img src={p.image} alt={p.crop_name}/>
        <span className="verified"><BadgeCheck size={14}/> Verified</span>
        <span className="image-tag">{p.category}</span>
      </Link>
      <div className="product-info">
        <div className="product-title-row"><Link to={`/product/${p.id}`} data-testid={`product-name-${p.id}`}><h3>{p.crop_name}</h3></Link><span className="fresh-dot" title={p.freshness}></span></div>
        <p className="farmer-line"><span>{p.farmer}</span> · {p.location}</p>
        <div className="price-row"><strong>{money(p.price)}<small>/kg</small></strong><span>{p.quantity.toLocaleString("en-IN")} kg available</span></div>
        {r?.mandi ? <div className="fair-line"><Sparkles size={13}/> {Math.round((1-p.price/r.mandi)*100)}% below mandi average</div> : <div className="fair-line muted"><BarChart3 size={13}/> Transparent farm price</div>}
        <button className="add-btn" onClick={()=>add(p)} data-testid={`add-to-cart-${p.id}`}><Plus size={17}/> Add to basket</button>
      </div>
    </article>
  );
}

// ================= Pages =================
function Home({products, add, cartCount}) {
  return (
    <Shell cartCount={cartCount}>
      <main>
        <section className="hero">
          <div className="hero-copy">
            <div className="eyebrow"><span></span> A fairer food system starts here</div>
            <h1>Fresh from farms.<br/><em>Fair for everyone.</em></h1>
            <p>FarmDirect connects you to verified farmers, transparent market prices, and produce that travels a shorter, kinder distance to your kitchen.</p>
            <div className="hero-ctas">
              <Link to="/marketplace" className="primary-btn" data-testid="hero-shop-button">Shop fresh produce <ArrowRight size={17}/></Link>
              <Link to="/login?role=farmer" className="text-btn" data-testid="hero-sell-button">Start selling as a farmer <ChevronRight size={16}/></Link>
            </div>
            <div className="trust-row">
              <div><strong>40%</strong><span>better farmer<br/>earnings, potential</span></div>
              <div><strong>6</strong><span>verified farmers<br/>in our pilot</span></div>
              <div><strong>100%</strong><span>price<br/>transparency</span></div>
            </div>
          </div>
          <div className="hero-visual">
            <img src="https://images.unsplash.com/photo-1597362925123-77861d3fbac7?crop=entropy&cs=srgb&fm=jpg&q=85" alt="Fresh produce on a farm table"/>
            <div className="hero-float top"><span className="float-icon green"><BadgeCheck size={17}/></span><span><strong>Direct from farms</strong><small>Verified produce, fair prices</small></span></div>
            <div className="hero-float bottom"><span className="float-icon gold"><BarChart3 size={17}/></span><span><strong>Know your price</strong><small>Compared to local mandi rates</small></span></div>
          </div>
        </section>
        <section className="section intro-band">
          <div><div className="eyebrow">THE FARM-DIRECT DIFFERENCE</div><h2>One less layer<br/><em>changes everything.</em></h2></div>
          <div className="intro-copy"><p>Every FarmDirect order puts more value where it belongs: with the person who grew your food. See what you pay, what your farmer earns, and how your choice helps build a more resilient food system.</p><Link to="/impact" className="arrow-link" data-testid="impact-link">See our impact <ArrowRight size={16}/></Link></div>
        </section>
        <section className="section">
          <div className="section-heading"><div><div className="eyebrow">JUST HARVESTED</div><h2>Good food, fairly priced.</h2></div><Link to="/marketplace" className="arrow-link" data-testid="view-all-products">View all produce <ArrowRight size={16}/></Link></div>
          <div className="product-grid">{products.slice(0,3).map(p=><ProductCard key={p.id} p={p} add={add}/>)}</div>
        </section>
        <section className="section how-band">
          <div className="eyebrow">HOW IT WORKS</div>
          <h2>The shorter route<br/><em>to your table.</em></h2>
          <div className="route-compare">
            <div className="route traditional"><span className="route-label">Traditional supply chain <small>5 layers of added margins</small></span><div className="route-line"><b>Farmer</b><i>→</i><b>Trader</b><i>→</i><b>Wholesaler</b><i>→</i><b>Retailer</b><i>→</i><b>Home</b></div></div>
            <div className="route direct"><span className="route-label">The FarmDirect route <small>Direct, transparent, human</small></span><div className="route-line"><b>Farmer</b><i>→</i><b className="route-highlight">FarmDirect</b><i>→</i><b>Home</b></div></div>
          </div>
        </section>
        <section className="section impact-strip">
          <div><div className="eyebrow light">OUR PILOT IMPACT · DEMO DATA</div><h2>Fair food is a<br/><em>shared harvest.</em></h2></div>
          <div className="impact-metrics"><div><strong>1,240</strong><span>kg sold directly</span></div><div><strong>₹38k</strong><span>value to farmers</span></div><div><strong>3.2</strong><span>layers avoided</span></div></div>
        </section>
      </main>
    </Shell>
  );
}

function Marketplace({products, add, cartCount}) {
  const [q,setQ]=useState(""); const [cat,setCat]=useState("All produce"); const [sort,setSort]=useState("default");
  const filtered=useMemo(()=>products.filter(p=>(cat==="All produce"||p.category===cat)&&p.crop_name.toLowerCase().includes(q.toLowerCase())).sort((a,b)=>sort==="low"?a.price-b.price:sort==="high"?b.price-a.price:sort==="qty"?b.quantity-a.quantity:0),[products,q,cat,sort]);
  return (
    <Shell cartCount={cartCount}>
      <main className="market-page">
        <div className="page-kicker"><span className="eyebrow">DIRECT FROM VERIFIED FARMS</span><span className="seed-label">● Seed market data</span></div>
        <div className="market-title">
          <div><h1>Shop the harvest.</h1><p>Fresh produce, honest prices, and a direct connection to the people who grow it.</p></div>
          <div className="match-card"><Sparkles size={19}/><span><strong>Best match for Karnal</strong><small>Fresh Tomatoes · 18 km away</small></span><ChevronRight size={17}/></div>
        </div>
        <div className="filter-bar">
          <label className="search-box"><Search size={18}/><input value={q} onChange={e=>setQ(e.target.value)} placeholder="Search produce, farmers, or places" data-testid="market-search"/></label>
          <div className="category-tabs">{["All produce","Vegetables","Fruits","Grains"].map(c=><button className={cat===c?"active":""} key={c} onClick={()=>setCat(c)} data-testid={`filter-${c.toLowerCase().replace(" ","-")}`}>{c}</button>)}</div>
          <select value={sort} onChange={e=>setSort(e.target.value)} data-testid="sort-products"><option value="default">Sort: Recommended</option><option value="low">Price: low to high</option><option value="high">Price: high to low</option><option value="qty">Most available</option></select>
        </div>
        <div className="market-meta"><span>{filtered.length} harvests available</span><span><BadgeCheck size={15}/> All farmers verified</span></div>
        <div className="product-grid market-grid">{filtered.map(p=><ProductCard key={p.id} p={p} add={add}/>)}</div>
        {!filtered.length && <div className="empty-state"><Leaf size={30}/><h3>No harvests found</h3><p>Try another crop, category, or place.</p></div>}
      </main>
    </Shell>
  );
}

function ProductDetail({products, add, cartCount}) {
  const {id}=useParams(); const p=products.find(x=>x.id===id)||products[0]; const r=matchRate(p); const [qty,setQty]=useState(2);
  return (
    <Shell cartCount={cartCount}>
      <main className="detail-page">
        <Link to="/marketplace" className="back-link" data-testid="back-marketplace">← Back to marketplace</Link>
        <div className="detail-grid">
          <div className="detail-image"><img src={p.image} alt={p.crop_name}/><span className="image-tag">{p.category}</span></div>
          <div className="detail-copy">
            <span className="eyebrow">{p.freshness}</span><h1>{p.crop_name}</h1>
            <p className="detail-sub">Grown by <strong>{p.farmer}</strong> · {p.location}</p>
            <div className="detail-price"><strong>{money(p.price)}<small>/kg</small></strong><span className="verified"><BadgeCheck size={14}/> Verified farmer</span></div>
            <p className="detail-description">Carefully grown and sent directly from the farm. Every order helps this farmer keep more of the value from their harvest.</p>
            <div className="quantity-line"><span>Quantity</span><div className="stepper"><button onClick={()=>setQty(Math.max(1,qty-1))} data-testid="quantity-minus"><Minus size={15}/></button><strong data-testid="quantity-value">{qty} kg</strong><button onClick={()=>setQty(qty+1)} data-testid="quantity-plus"><Plus size={15}/></button></div><small>{p.quantity.toLocaleString("en-IN")} kg available</small></div>
            <div className="detail-actions"><button className="primary-btn" onClick={()=>add(p,qty)} data-testid="detail-add-cart">Add {qty} kg to basket <ShoppingBag size={17}/></button><Link to="/cart" className="outline-btn" data-testid="detail-buy-now">Buy now</Link></div>
            <div className="privacy-note"><BadgeCheck size={16}/> Farmer contact details stay private until an order is placed.</div>
          </div>
        </div>
        <section className="transparency">
          <div><div className="eyebrow">PRICE TRANSPARENCY</div><h2>Know the real price.</h2><p>FarmDirect makes every comparison visible before you buy.</p></div>
          <div className="comparison">
            <div><span>FarmDirect price</span><strong>{money(p.price)}<small>/kg</small></strong><em>What you pay</em></div>
            <div><span>Local mandi average</span><strong>{r?.mandi?money(r.mandi):"N/A"}{r?.mandi&&<small>/kg</small>}</strong><em>Seed market data</em></div>
            <div><span>Government MSP</span><strong>{r?.msp?money(r.msp):"N/A"}{r?.msp&&<small>/kg</small>}</strong><em>Where applicable</em></div>
          </div>
        </section>
      </main>
    </Shell>
  );
}

function Cart({cart, update, remove}) {
  const nav=useNavigate(); const subtotal=cart.reduce((s,x)=>s+x.price*x.qty,0); const delivery=subtotal?40:0;
  return (
    <Shell cartCount={cart.length}>
      <main className="cart-page">
        <div className="eyebrow">YOUR BASKET</div><h1>Good choices<br/><em>in here.</em></h1>
        {!cart.length ? (
          <div className="empty-state"><ShoppingBag size={32}/><h3>Your basket is waiting</h3><p>Browse the harvest and bring something fresh home.</p><Link to="/marketplace" className="primary-btn" data-testid="empty-cart-shop">Shop produce <ArrowRight size={16}/></Link></div>
        ) : (
          <div className="cart-grid">
            <div className="cart-items">{cart.map(item=>(
              <div className="cart-item" key={item.id} data-testid={`cart-item-${item.id}`}>
                <img src={item.image} alt=""/>
                <div><h3>{item.crop_name}</h3><p>{item.farmer} · {item.location}</p><strong>{money(item.price)}<small>/kg</small></strong></div>
                <div className="stepper"><button onClick={()=>update(item.id,-1)} data-testid={`cart-minus-${item.id}`}><Minus size={14}/></button><b>{item.qty}</b><button onClick={()=>update(item.id,1)} data-testid={`cart-plus-${item.id}`}><Plus size={14}/></button></div>
                <button className="remove" onClick={()=>remove(item.id)} data-testid={`remove-${item.id}`}><X size={16}/></button>
              </div>
            ))}</div>
            <aside className="summary">
              <div className="eyebrow">ORDER SUMMARY</div>
              <div className="summary-row"><span>Product total</span><b>{money(subtotal)}</b></div>
              <div className="summary-row"><span>FarmDirect delivery</span><b>{money(delivery)}</b></div>
              <div className="summary-row"><span>Platform fee</span><b className="green-text">₹0</b></div>
              <div className="summary-total"><span>Total</span><strong>{money(subtotal+delivery)}</strong></div>
              <button className="primary-btn full" onClick={()=>nav("/checkout")} data-testid="proceed-checkout">Proceed to checkout <ArrowRight size={16}/></button>
              <p className="demo-note">Demo checkout · no real payment will be processed</p>
            </aside>
          </div>
        )}
      </main>
    </Shell>
  );
}

function Checkout({cart, clear}) {
  const [address,setAddress]=useState(""); const [payment,setPayment]=useState("UPI"); const [done,setDone]=useState(null);
  const total=cart.reduce((s,x)=>s+x.price*x.qty,0)+40;
  const place=async()=>{
    try{const res=await axios.post(`${API}/orders`,{items:cart,total,address,payment_method:payment});setDone(res.data);clear();}
    catch(e){setDone({id:"FD-DEMO-2406",status:"Order Placed",estimated_delivery:"Tomorrow, 10:00 AM",total});}
  };
  if (done) return (
    <Shell><main className="success-page">
      <div className="success-icon"><PackageCheck size={33}/></div><div className="eyebrow">ORDER CONFIRMED</div>
      <h1>Thank you for<br/><em>choosing direct.</em></h1>
      <p>Your order <strong>{done.id}</strong> is on its way from the farm.</p>
      <div className="order-card"><div><span>Estimated delivery</span><strong>{done.estimated_delivery}</strong></div><div><span>Order total</span><strong>{money(done.total)}</strong></div><div><span>Status</span><strong className="green-text">{done.status}</strong></div></div>
      <div className="success-actions"><Link to={`/order/${done.id}`} className="primary-btn" data-testid="track-order">Track your order <Truck size={17}/></Link><Link to="/marketplace" className="outline-btn" data-testid="continue-shopping">Continue shopping</Link></div>
    </main></Shell>
  );
  return (
    <Shell cartCount={cart.length}>
      <main className="checkout-page">
        <Link to="/cart" className="back-link" data-testid="back-cart">← Back to basket</Link>
        <div className="checkout-title"><div className="eyebrow">CHECKOUT</div><h1>Almost at your<br/><em>front door.</em></h1><span className="demo-pill">SIMULATED PAYMENT · DEMO</span></div>
        <div className="checkout-grid">
          <div className="checkout-form">
            <section><h2>01 <span>Delivery address</span></h2><label>Where should we deliver?<textarea value={address} onChange={e=>setAddress(e.target.value)} placeholder="Flat / house number, street, city" data-testid="delivery-address"/></label></section>
            <section><h2>02 <span>Payment method</span></h2><div className="payment-options">{["UPI","Card","Cash on delivery"].map(x=><button className={payment===x?"selected":""} onClick={()=>setPayment(x)} key={x} data-testid={`payment-${x.toLowerCase().replaceAll(" ","-")}`}>{x}{payment===x&&<BadgeCheck size={16}/>}</button>)}</div><p className="form-hint">This is a simulated hackathon checkout. No money will be charged.</p></section>
          </div>
          <aside className="summary">
            <div className="eyebrow">YOUR ORDER</div>
            {cart.map(x=><div className="summary-product" key={x.id}><span>{x.crop_name} <small>× {x.qty} kg</small></span><b>{money(x.price*x.qty)}</b></div>)}
            <div className="summary-row"><span>Delivery</span><b>₹40</b></div>
            <div className="summary-total"><span>Total</span><strong>{money(total)}</strong></div>
            <button disabled={!address||!cart.length} className="primary-btn full" onClick={place} data-testid="place-order">Place demo order <ArrowRight size={16}/></button>
          </aside>
        </div>
      </main>
    </Shell>
  );
}

function Insights() {
  return (
    <Shell><main className="insights-page">
      <div className="insight-hero"><div><div className="eyebrow light">MARKET INTELLIGENCE</div><h1>Know the<br/><em>real price.</em></h1><p>Compare what farmers receive, what mandis report, and what a fair direct price looks like.</p></div><div className="insight-score"><span>Average transparency score</span><strong>94<span>/100</span></strong><small>Across available harvests</small></div></div>
      <div className="seed-banner"><BarChart3 size={17}/> Demo / Seed Market Data <span>Values are from the uploaded FarmDirect_DB.xlsx and are not live government rates.</span></div>
      <div className="rate-table">
        <div className="table-head"><span>Crop</span><span>FarmDirect</span><span>Local mandi</span><span>Govt. MSP</span><span>Signal</span></div>
        {rates.map(r=>{const p=fallbackProducts.find(x=>x.crop_name.toLowerCase().includes(r.crop.toLowerCase().split(" ")[0].replace("paddy","basmati")));return <div className="table-row" key={r.crop}><strong>{r.crop}</strong><span>{p?money(p.price)+" / kg":"—"}</span><span>{r.mandi?money(r.mandi)+" / kg":"N/A"}</span><span>{r.msp?money(r.msp)+" / kg":"N/A"}</span><span className={p&&r.mandi&&p.price<r.mandi?"deal":"neutral"}>{p&&r.mandi&&p.price<r.mandi?"Below mandi":"No comparison"}</span></div>})}
      </div>
      <section className="insight-explain">
        <div><div className="eyebrow">WHY THIS MATTERS</div><h2>Pricing should never<br/><em>be a black box.</em></h2></div>
        <div className="explain-points"><p><strong>For farmers</strong> Market context before listing means more confidence, less guesswork, and a fairer share of the final price.</p><p><strong>For families</strong> You see the reference price before you buy — and know your order supports the person who grew it.</p></div>
      </section>
    </main></Shell>
  );
}

function Dashboard({ role: fallback }) {
  const { role: authRole, displayName, user } = useAuth();
  const role = authRole || fallback || "consumer";
  const isFarmer = role === "farmer", isAdmin = role === "admin";
  const heroName = user?.name?.split(" ")[0] || (isAdmin?"FarmDirect team":isFarmer?"Suresh":"Aarav");
  const isConsumer = !isFarmer && !isAdmin;
  const [aiPicks, setAiPicks] = useState(null);
  const [picksBusy, setPicksBusy] = useState(false);
  const [picksErr, setPicksErr] = useState("");

  const fetchPicks = async () => {
    setPicksBusy(true); setPicksErr("");
    try {
      const { data } = await axios.post(`${API}/ai/recommendations`, {
        interests: ["Vegetables", "Fruits"],
        location: user?.location || null,
      });
      setAiPicks(data.paragraph);
    } catch (e) {
      setPicksErr(formatErr(e.response?.data?.detail) || "Recommendations unavailable right now.");
    } finally { setPicksBusy(false); }
  };

  useEffect(() => {
    if (isConsumer && user) fetchPicks();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [isConsumer, user?.id]);

  return (
    <Shell><main className="dashboard">
      <div className="dash-top">
        <div><div className="eyebrow">{isAdmin?"OPERATIONS OVERVIEW":isFarmer?"FARMER STUDIO":"YOUR FARM-DIRECT ACCOUNT"}</div><h1>Good morning,<br/><em>{heroName}.</em></h1></div>
        <span className="demo-pill">{user?"SIGNED IN":"DEMO"} · {role.toUpperCase()}</span>
      </div>
      {isConsumer && user && (
        <div className="ai-picks-card" data-testid="ai-picks-card">
          <div className="ai-picks-head">
            <span className="ai-picks-icon"><Sparkles size={17}/></span>
            <div>
              <div className="eyebrow">AI PICKS FOR YOU</div>
              <strong>Curated by GPT-5.4 Mini</strong>
            </div>
            <button className="ai-chip" onClick={fetchPicks} disabled={picksBusy} data-testid="ai-picks-refresh">
              {picksBusy ? "Refreshing…" : "Refresh"}
            </button>
          </div>
          {picksBusy && !aiPicks ? <p className="ai-picks-text muted">Reading the season…</p>
          : picksErr ? <p className="ai-picks-text muted" data-testid="ai-picks-error">{picksErr}</p>
          : <p className="ai-picks-text" data-testid="ai-picks-text">{aiPicks || "Curating your picks…"}</p>}
        </div>
      )}
      <div className="metric-grid">
        <div><span>{isFarmer?"Total earnings":isAdmin?"Transaction value":"Money saved"}</span><strong>{isFarmer?"₹48,620":isAdmin?"₹2.84L":"₹1,240"}</strong><small>↑ 12.4% vs last month</small></div>
        <div><span>{isFarmer?"Active listings":isAdmin?"Total farmers":"Active orders"}</span><strong>{isFarmer?"12":isAdmin?"248":"03"}</strong><small>Across the pilot network</small></div>
        <div><span>{isFarmer?"Products sold":isAdmin?"Direct orders":"Saved products"}</span><strong>{isFarmer?"1,486 kg":isAdmin?"1,240":"08"}</strong><small>+18% this week</small></div>
      </div>
      <div className="dashboard-columns">
        <section className="dash-panel">
          <div className="panel-heading"><div><div className="eyebrow">{isFarmer?"RECENT ORDERS":isAdmin?"MARKETPLACE HEALTH":"RECOMMENDED FOR YOU"}</div><h2>{isFarmer?"Your harvest in motion":isAdmin?"The direct effect":"Fresh around you"}</h2></div><BarChart3 size={19}/></div>
          {isFarmer ? [['#FD-240618','Fresh Tomatoes','42 kg','₹1,050','Preparing'],['#FD-240617','Organic Wheat','20 kg','₹700','Picked up'],['#FD-240616','Red Onions','15 kg','₹225','Delivered']].map(x=><div className="order-row" key={x[0]}><span><strong>{x[0]}</strong><small>{x[1]} · {x[2]}</small></span><b>{x[3]}</b><em>{x[4]}</em></div>)
          : isAdmin ? <div className="bar-chart"><div className="bars">{[38,54,46,70,62,82,76,94].map((h,i)=><span style={{height:`${h}%`}} key={i}></span>)}</div><div className="chart-labels"><small>May 28</small><small>Jun 04</small><small>Jun 11</small><small>Today</small></div><p><strong>₹38,420</strong> transferred directly to farmers this month</p></div>
          : <div className="mini-recommendations">{fallbackProducts.slice(0,2).map(p=><Link to={`/product/${p.id}`} key={p.id}><img src={p.image} alt=""/><span><strong>{p.crop_name}</strong><small>{p.location} · {money(p.price)}/kg</small></span><ChevronRight size={15}/></Link>)}</div>}
        </section>
        <aside className="dash-panel action-panel">
          <div className="eyebrow">QUICK ACTIONS</div>
          {isFarmer ? <>
            <Link to="/farmer/add-product" className="action-item" data-testid="add-listing-action"><span><Plus size={17}/></span><strong>Add a new listing<small>Put your harvest in front of families</small></strong><ArrowRight size={16}/></Link>
            <Link to="/market-insights" className="action-item" data-testid="farmer-insights-action"><span><BarChart3 size={17}/></span><strong>Check market prices<small>Price with confidence</small></strong><ArrowRight size={16}/></Link>
          </> : <>
            <Link to="/marketplace" className="action-item" data-testid="dashboard-shop-action"><span><ShoppingBag size={17}/></span><strong>Shop the harvest<small>Fresh produce, direct from farms</small></strong><ArrowRight size={16}/></Link>
            <Link to="/impact" className="action-item" data-testid="dashboard-impact-action"><span><Users size={17}/></span><strong>See your impact<small>Every order tells a story</small></strong><ArrowRight size={16}/></Link>
          </>}
        </aside>
      </div>
    </main></Shell>
  );
}

// ============= Login / Register =============
function Login() {
  const { login, register, startDemo } = useAuth();
  const nav = useNavigate();
  const loc = useLocation();
  const params = new URLSearchParams(loc.search);
  const redirect = params.get("redirect");
  const preRole = params.get("role");
  const initialMode = params.get("mode") === "signup" ? "signup" : "signin";

  const [mode, setMode] = useState(initialMode); // signin | signup | forgot
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [name, setName] = useState("");
  const [role, setRole] = useState(preRole === "farmer" ? "farmer" : "consumer");
  const [location, setLocation] = useState("");
  const [err, setErr] = useState("");
  const [busy, setBusy] = useState(false);
  const [forgotResult, setForgotResult] = useState(null);

  const goAfter = (user) => {
    if (redirect) nav(redirect);
    else nav(`/${user.role}/dashboard`);
  };

  const onSubmit = async (e) => {
    e.preventDefault();
    setErr(""); setBusy(true);
    try {
      if (mode === "signin") {
        const u = await login(email, password);
        goAfter(u);
      } else if (mode === "signup") {
        if (password.length < 8) throw new Error("Password must be at least 8 characters.");
        const u = await register({ email, password, name, role, location: location || null });
        goAfter(u);
      } else if (mode === "forgot") {
        const { data } = await axios.post(`${API}/auth/forgot-password`, { email });
        setForgotResult(data);
      }
    } catch (e) {
      setErr(formatErr(e.response?.data?.detail) || e.message);
    } finally { setBusy(false); }
  };

  const fillDemo = (kind) => {
    if (kind === "admin") { setEmail("admin@farmdirect.in"); setPassword("Admin@123"); }
    if (kind === "farmer") { setEmail("farmer@farmdirect.in"); setPassword("Farmer@123"); }
    if (kind === "consumer") { setEmail("consumer@farmdirect.in"); setPassword("Consumer@123"); }
    setMode("signin"); setErr(""); setForgotResult(null);
  };

  const quickDemo = async (r) => { startDemo(r); nav(`/${r}/dashboard`); };

  const switchMode = (m) => { setMode(m); setErr(""); setForgotResult(null); };

  const titleH1 = mode === "signin" ? <>Sign in to your<br/><em>account.</em></>
    : mode === "signup" ? <>Create your<br/><em>account.</em></>
    : <>Reset your<br/><em>password.</em></>;
  const titleSub = mode === "signin" ? "Enter your email and password to continue. New here? Create an account or explore the demo below."
    : mode === "signup" ? "Join the pilot. Consumers get transparent prices, farmers keep more of what they earn."
    : "Enter your email — we'll generate a reset link you can use to set a new password.";

  return (
    <main className="login-page">
      <Link to="/" className="brand" data-testid="login-brand"><span className="brand-mark"><Leaf size={19}/></span><span>Farm<span>Direct</span></span></Link>
      <div className="login-shell">
        <div className="login-wrap">
          <div className="eyebrow">WELCOME TO FARMDIRECT</div>
          <h1>{titleH1}</h1>
          <p>{titleSub}</p>

          <div className="auth-tabs">
            <button className={mode==="signin"?"active":""} onClick={()=>switchMode("signin")} data-testid="tab-signin">Sign in</button>
            <button className={mode==="signup"?"active":""} onClick={()=>switchMode("signup")} data-testid="tab-signup">Create account</button>
          </div>

          {mode === "forgot" && forgotResult ? (
            <div className="forgot-success" data-testid="forgot-success">
              <div className="success-icon-sm"><KeyRound size={20}/></div>
              <h3>Reset link generated</h3>
              <p>{forgotResult.message}</p>
              {forgotResult.demo_reset_link && (
                <div className="demo-link-card">
                  <span className="demo-pill">DEMO MODE</span>
                  <p>In production this would be emailed to you. For SIH judges, use the link below:</p>
                  <Link to={forgotResult.demo_reset_link} className="primary-btn full" data-testid="use-reset-link">Open reset link <ArrowRight size={16}/></Link>
                </div>
              )}
              <button className="linky" onClick={()=>switchMode("signin")} data-testid="back-to-signin">← Back to sign in</button>
            </div>
          ) : (
            <form className="auth-form" onSubmit={onSubmit}>
              {mode === "signup" && (
                <label>Full name
                  <input value={name} onChange={e=>setName(e.target.value)} required data-testid="input-name" placeholder="Your name"/>
                </label>
              )}
              <label>Email
                <input type="email" value={email} onChange={e=>setEmail(e.target.value)} required data-testid="input-email" placeholder="you@example.com"/>
              </label>
              {mode !== "forgot" && (
                <label>Password
                  <input type="password" value={password} onChange={e=>setPassword(e.target.value)} required minLength={mode==="signup"?8:1} data-testid="input-password" placeholder={mode==="signup"?"At least 8 characters":"Your password"}/>
                </label>
              )}
              {mode === "signup" && (
                <>
                  <label>I am joining as
                    <select value={role} onChange={e=>setRole(e.target.value)} data-testid="input-role">
                      <option value="consumer">Consumer — buying direct</option>
                      <option value="farmer">Farmer — selling my harvest</option>
                    </select>
                  </label>
                  <label>Location <small>(optional)</small>
                    <input value={location} onChange={e=>setLocation(e.target.value)} data-testid="input-location" placeholder="City, State"/>
                  </label>
                </>
              )}
              {mode === "signin" && (
                <div className="forgot-row">
                  <button type="button" className="linky" onClick={()=>switchMode("forgot")} data-testid="forgot-password-link">Forgot password?</button>
                </div>
              )}
              {err && <div className="auth-error" data-testid="auth-error">{err}</div>}
              <button className="primary-btn full" disabled={busy} type="submit" data-testid="auth-submit">
                {busy ? "Please wait…" : mode === "signin" ? "Sign in" : mode === "signup" ? "Create account" : "Send reset link"} <ArrowRight size={16}/>
              </button>
              {mode === "forgot" && (
                <button type="button" className="linky center" onClick={()=>switchMode("signin")} data-testid="cancel-forgot">← Back to sign in</button>
              )}
            </form>
          )}

          {mode !== "forgot" && (
            <>
              <div className="auth-divider"><span>or one-click demo</span></div>
              <div className="demo-buttons">
                <button onClick={()=>fillDemo("consumer")} data-testid="fill-demo-consumer"><Mail size={14}/> Use consumer demo login</button>
                <button onClick={()=>fillDemo("farmer")} data-testid="fill-demo-farmer"><Mail size={14}/> Use farmer demo login</button>
                <button onClick={()=>fillDemo("admin")} data-testid="fill-demo-admin"><Mail size={14}/> Use admin demo login</button>
              </div>
              <p className="demo-note">Prefer the classic shortcut? <button className="linky" onClick={()=>quickDemo("consumer")} data-testid="quick-demo-consumer">Consumer</button> · <button className="linky" onClick={()=>quickDemo("farmer")} data-testid="quick-demo-farmer">Farmer</button> · <button className="linky" onClick={()=>quickDemo("admin")} data-testid="quick-demo-admin">Admin</button></p>
            </>
          )}
        </div>

        <aside className="login-side">
          <div className="eyebrow light">SIH 2026 · SIH26033</div>
          <h2>Every account tells<br/><em>a fair-food story.</em></h2>
          <ul>
            <li><ShoppingBag size={16}/> Consumers: shop transparent prices.</li>
            <li><Store size={16}/> Farmers: publish listings, earn more.</li>
            <li><BarChart3 size={16}/> Admin: monitor the direct marketplace.</li>
          </ul>
        </aside>
      </div>
    </main>
  );
}

function ResetPassword() {
  const nav = useNavigate();
  const loc = useLocation();
  const token = new URLSearchParams(loc.search).get("token") || "";
  const [password, setPassword] = useState("");
  const [confirm, setConfirm] = useState("");
  const [err, setErr] = useState("");
  const [busy, setBusy] = useState(false);
  const [done, setDone] = useState(false);

  const onSubmit = async (e) => {
    e.preventDefault();
    setErr("");
    if (password.length < 8) { setErr("Password must be at least 8 characters."); return; }
    if (password !== confirm) { setErr("Passwords do not match."); return; }
    setBusy(true);
    try {
      await axios.post(`${API}/auth/reset-password`, { token, password });
      setDone(true);
      setTimeout(() => nav("/login"), 1600);
    } catch (e) {
      setErr(formatErr(e.response?.data?.detail) || e.message);
    } finally { setBusy(false); }
  };

  return (
    <main className="login-page">
      <Link to="/" className="brand" data-testid="reset-brand"><span className="brand-mark"><Leaf size={19}/></span><span>Farm<span>Direct</span></span></Link>
      <div className="login-shell">
        <div className="login-wrap">
          <div className="eyebrow">SECURITY</div>
          <h1>Set a new<br/><em>password.</em></h1>
          <p>Choose a strong password (at least 8 characters). You'll be able to sign in right after.</p>
          {done ? (
            <div className="forgot-success" data-testid="reset-success">
              <div className="success-icon-sm"><BadgeCheck size={20}/></div>
              <h3>Password updated</h3>
              <p>Taking you to the sign-in page…</p>
            </div>
          ) : (
            <form className="auth-form" onSubmit={onSubmit}>
              <label>New password
                <input type="password" value={password} onChange={e=>setPassword(e.target.value)} minLength={8} required data-testid="reset-password-input" placeholder="At least 8 characters"/>
              </label>
              <label>Confirm password
                <input type="password" value={confirm} onChange={e=>setConfirm(e.target.value)} minLength={8} required data-testid="reset-confirm-input" placeholder="Type it again"/>
              </label>
              {err && <div className="auth-error" data-testid="reset-error">{err}</div>}
              {!token && <div className="auth-error">Missing reset token. Return to the sign-in page and request a new link.</div>}
              <button className="primary-btn full" disabled={busy || !token} type="submit" data-testid="reset-submit">
                {busy ? "Updating…" : "Update password"} <ArrowRight size={16}/>
              </button>
            </form>
          )}
        </div>
        <aside className="login-side">
          <div className="eyebrow light">KEEP YOUR ACCOUNT SAFE</div>
          <h2>Your food story<br/><em>stays yours.</em></h2>
          <ul>
            <li><KeyRound size={16}/> Passwords are stored hashed (bcrypt).</li>
            <li><BadgeCheck size={16}/> Only you can change it with this link.</li>
          </ul>
        </aside>
      </div>
    </main>
  );
}

function Profile() {
  const { user, updateProfile, changePassword } = useAuth();
  const nav = useNavigate();
  useEffect(() => { if (!user) nav("/login?redirect=/profile", { replace: true }); }, [user, nav]);
  const [name, setName] = useState(user?.name || "");
  const [location, setLocation] = useState(user?.location || "");
  const [profileMsg, setProfileMsg] = useState(null);
  const [profileErr, setProfileErr] = useState("");
  const [savingProfile, setSavingProfile] = useState(false);

  const [current, setCurrent] = useState("");
  const [nextPw, setNextPw] = useState("");
  const [confirmPw, setConfirmPw] = useState("");
  const [pwMsg, setPwMsg] = useState(null);
  const [pwErr, setPwErr] = useState("");
  const [savingPw, setSavingPw] = useState(false);

  const saveProfile = async (e) => {
    e.preventDefault();
    setProfileErr(""); setProfileMsg(null); setSavingProfile(true);
    try {
      await updateProfile({ name, location: location || null });
      setProfileMsg("Your details have been updated.");
    } catch (e) {
      setProfileErr(formatErr(e.response?.data?.detail) || e.message);
    } finally { setSavingProfile(false); }
  };

  const savePassword = async (e) => {
    e.preventDefault();
    setPwErr(""); setPwMsg(null);
    if (nextPw.length < 8) { setPwErr("New password must be at least 8 characters."); return; }
    if (nextPw !== confirmPw) { setPwErr("New passwords do not match."); return; }
    setSavingPw(true);
    try {
      await changePassword(current, nextPw);
      setPwMsg("Password updated. Use it next time you sign in.");
      setCurrent(""); setNextPw(""); setConfirmPw("");
    } catch (e) {
      setPwErr(formatErr(e.response?.data?.detail) || e.message);
    } finally { setSavingPw(false); }
  };

  if (!user) return <Shell><main className="page-loading">Loading…</main></Shell>;

  return (
    <Shell>
      <main className="profile-page">
        <div className="eyebrow">ACCOUNT SETTINGS</div>
        <h1>Your FarmDirect<br/><em>profile.</em></h1>
        <p className="profile-sub">Update your details or change your password. Your email and role are managed by FarmDirect and can only be updated by an admin.</p>

        <div className="profile-grid">
          <section className="profile-card">
            <div className="panel-heading"><div><div className="eyebrow">PROFILE DETAILS</div><h2>Who you are</h2></div><CircleUserRound size={19}/></div>
            <form className="profile-form" onSubmit={saveProfile}>
              <label>Full name
                <input value={name} onChange={e=>setName(e.target.value)} required data-testid="profile-name-input" placeholder="Your name"/>
              </label>
              <label>Email <small>(read-only)</small>
                <input value={user?.email || ""} disabled data-testid="profile-email-input"/>
              </label>
              <label>Role <small>(read-only)</small>
                <input value={user?.role || ""} disabled data-testid="profile-role-input"/>
              </label>
              <label>Location
                <input value={location} onChange={e=>setLocation(e.target.value)} data-testid="profile-location-input" placeholder="City, State"/>
              </label>
              {profileMsg && <div className="profile-msg success" data-testid="profile-success">{profileMsg}</div>}
              {profileErr && <div className="profile-msg error" data-testid="profile-error">{profileErr}</div>}
              <button className="primary-btn" disabled={savingProfile} type="submit" data-testid="save-profile-button">
                {savingProfile ? "Saving…" : "Save details"} <ArrowRight size={16}/>
              </button>
            </form>
          </section>

          <section className="profile-card">
            <div className="panel-heading"><div><div className="eyebrow">SECURITY</div><h2>Change your password</h2></div><KeyRound size={19}/></div>
            <form className="profile-form" onSubmit={savePassword}>
              <label>Current password
                <input type="password" value={current} onChange={e=>{setCurrent(e.target.value);setPwErr("");setPwMsg(null);}} required data-testid="current-password-input" placeholder="Your current password"/>
              </label>
              <label>New password
                <input type="password" value={nextPw} onChange={e=>{setNextPw(e.target.value);setPwErr("");setPwMsg(null);}} required data-testid="new-password-input" placeholder="At least 8 characters"/>
              </label>
              <label>Confirm new password
                <input type="password" value={confirmPw} onChange={e=>{setConfirmPw(e.target.value);setPwErr("");setPwMsg(null);}} required data-testid="confirm-password-input" placeholder="Type it again"/>
              </label>
              {pwMsg && <div className="profile-msg success" data-testid="password-success">{pwMsg}</div>}
              {pwErr && <div className="profile-msg error" data-testid="password-error">{pwErr}</div>}
              <button className="primary-btn" disabled={savingPw} type="submit" data-testid="change-password-button">
                {savingPw ? "Updating…" : "Update password"} <ArrowRight size={16}/>
              </button>
            </form>
          </section>
        </div>
      </main>
    </Shell>
  );
}

function Impact() {
  return (
    <Shell><main className="impact-page">
      <div className="impact-hero"><div className="eyebrow light">THE FARM-DIRECT DIFFERENCE</div><h1>Every direct purchase<br/><em>creates an impact.</em></h1><p>We are building a food system where the person who grows your food gets a fairer share — and you know exactly what you pay for.</p></div>
      <div className="impact-flow">
        <div className="flow-card traditional"><span>TRADITIONAL MODEL</span><h2>Farmer earns less.<br/>Family pays more.</h2><div className="flow-nodes"><b>Farmer</b><i>→</i><b>Trader</b><i>→</i><b>Wholesaler</b><i>→</i><b>Retail</b><i>→</i><b>Home</b></div></div>
        <div className="flow-card direct"><span>FARMDIRECT MODEL</span><h2>Farmer earns better.<br/>Family sees the price.</h2><div className="flow-nodes"><b>Farmer</b><i>→</i><b>FarmDirect</b><i>→</i><b>Home</b></div></div>
      </div>
      <div className="impact-bottom">
        <div className="impact-number"><strong>3.2</strong><span>intermediary layers<br/>avoided per order</span></div>
        <div className="impact-number"><strong>₹38k</strong><span>estimated value<br/>transferred to farmers</span></div>
        <div className="impact-number"><strong>1,240</strong><span>kilograms moved<br/>directly to homes</span></div>
      </div>
      <p className="estimate-note">* Demo estimates based on pilot activity and configured assumptions, not live transaction data.</p>
    </main></Shell>
  );
}

function Order() {
  return (
    <Shell><main className="order-page">
      <div className="eyebrow">ORDER FD-240618</div><h1>Your harvest<br/><em>is on its way.</em></h1>
      <div className="tracking-card">
        <div className="tracking-head"><div><span>Estimated delivery</span><strong>Tomorrow, 10:00 AM</strong></div><span className="status-badge">Preparing</span></div>
        <div className="timeline">{[["Order placed","18 Jun · 09:42 AM",true],["Confirmed by farmer","18 Jun · 09:46 AM",true],["Harvesting / preparing","In progress",true],["Picked up","Expected today",false],["Delivered","Tomorrow",false]].map((x,i)=><div className={x[2]?"timeline-step active":"timeline-step"} key={x[0]}><span className="timeline-dot">{x[2]?<BadgeCheck size={14}/>:<span/>}</span><div><strong>{x[0]}</strong><small>{x[1]}</small></div></div>)}</div>
      </div>
      <Link to="/marketplace" className="outline-btn" data-testid="order-shop-more">Shop more produce</Link>
    </main></Shell>
  );
}

function AddProduct() {
  const [saved, setSaved] = useState(false);
  const [name, setName] = useState("");
  const [category, setCategory] = useState("Vegetables");
  const [price, setPrice] = useState("");
  const [qty, setQty] = useState("");
  const [loc, setLoc] = useState("");
  const [desc, setDesc] = useState("");
  const [describing, setDescribing] = useState(false);
  const [describeErr, setDescribeErr] = useState("");
  const [priceSignal, setPriceSignal] = useState(null);
  const [pricing, setPricing] = useState(false);

  const generateDescription = async () => {
    setDescribeErr(""); setDescribing(true);
    try {
      const { data } = await axios.post(`${API}/ai/product-description`, {
        crop_name: name || "Fresh vegetables",
        category, location: loc || null, harvest_note: null,
      });
      setDesc(data.description || "");
    } catch (e) {
      setDescribeErr(formatErr(e.response?.data?.detail) || e.message);
    } finally { setDescribing(false); }
  };

  const checkPrice = async () => {
    if (!name.trim() || !price) return;
    setPricing(true); setPriceSignal(null);
    try {
      const { data } = await axios.post(`${API}/ai/price-suggestion`, {
        crop_name: name, proposed_price: Number(price), location: loc || null,
      });
      setPriceSignal(data);
    } catch (e) {
      setPriceSignal({ band: "fair", summary: "Couldn't reach the AI advisor. Try again.", tip: "" });
    } finally { setPricing(false); }
  };

  return (
    <Shell><main className="form-page">
      <div className="eyebrow">FARMER STUDIO · NEW LISTING</div>
      <h1>Put your harvest<br/><em>on the table.</em></h1>
      {saved ? <div className="success-inline" data-testid="listing-success"><BadgeCheck size={25}/><div><strong>Listing ready for review</strong><span>Your produce has been added to the demo marketplace.</span></div></div>
      : <div className="listing-form">
        <label>Crop name<input value={name} onChange={e=>setName(e.target.value)} placeholder="e.g. Fresh Okra" data-testid="crop-name-input"/></label>
        <label>Category<select value={category} onChange={e=>setCategory(e.target.value)} data-testid="crop-category"><option>Vegetables</option><option>Fruits</option><option>Grains</option></select></label>
        <label>Price per kg<input type="number" value={price} onChange={e=>setPrice(e.target.value)} placeholder="₹ 0" data-testid="crop-price-input"/></label>
        <label>Available quantity<input type="number" value={qty} onChange={e=>setQty(e.target.value)} placeholder="0 kg" data-testid="crop-quantity-input"/></label>
        <label className="wide">Farm location<input value={loc} onChange={e=>setLoc(e.target.value)} placeholder="City, State" data-testid="crop-location-input"/></label>
        <label className="wide">
          <span className="label-row">Short description
            <button type="button" className="ai-chip" onClick={generateDescription} disabled={describing || !name.trim()} data-testid="ai-describe-button">
              <Sparkles size={13}/> {describing ? "Writing…" : "Write with AI"}
            </button>
          </span>
          <textarea value={desc} onChange={e=>setDesc(e.target.value)} placeholder="Tell families what makes this harvest special" data-testid="crop-description-input"/>
          {describeErr && <small className="ai-error" data-testid="ai-describe-error">{describeErr}</small>}
        </label>

        <div className="ai-price-panel wide" data-testid="ai-price-panel">
          <div className="ai-price-head">
            <span><Sparkles size={15}/> AI market intelligence</span>
            <button type="button" className="ai-chip" onClick={checkPrice} disabled={pricing || !name.trim() || !price} data-testid="ai-price-button">
              {pricing ? "Checking…" : "Check fair price"}
            </button>
          </div>
          {priceSignal ? (
            <div className={"ai-price-body " + priceSignal.band} data-testid="ai-price-result">
              <strong className={"price-band " + priceSignal.band}>{priceSignal.band === "below" ? "Below market" : priceSignal.band === "above" ? "Above market" : "Fair price"}</strong>
              <p>{priceSignal.summary}</p>
              {priceSignal.tip && <small>Tip: {priceSignal.tip}</small>}
              {priceSignal.reference?.mandi && <small className="ai-ref">Mandi avg ₹{priceSignal.reference.mandi}/kg · MSP {priceSignal.reference.msp ? "₹"+priceSignal.reference.msp+"/kg" : "N/A"}</small>}
            </div>
          ) : (
            <p className="ai-price-hint">Enter a crop name and your price, then let the AI advisor compare it against mandi and MSP data.</p>
          )}
        </div>

        <button className="primary-btn wide" onClick={()=>setSaved(true)} data-testid="save-listing-button">Publish listing <ArrowRight size={17}/></button>
      </div>}
    </main></Shell>
  );
}

// ================= AI Chat Widget =================
function FarmAssistant() {
  const [open, setOpen] = useState(false);
  const [messages, setMessages] = useState([
    { role: "assistant", content: "Hi! I'm your FarmDirect assistant. Ask about seasonal produce, storage tips, or fair prices for a crop." },
  ]);
  const [input, setInput] = useState("");
  const [busy, setBusy] = useState(false);
  const [sessionId, setSessionId] = useState(() => localStorage.getItem("fd_chat_session") || "");
  const scrollRef = React.useRef(null);

  useEffect(() => {
    if (scrollRef.current) scrollRef.current.scrollTop = scrollRef.current.scrollHeight;
  }, [messages, open]);

  const send = async (e) => {
    e?.preventDefault?.();
    const text = input.trim();
    if (!text || busy) return;
    setInput("");
    setMessages(m => [...m, { role: "user", content: text }, { role: "assistant", content: "" }]);
    setBusy(true);
    try {
      const res = await fetch(`${API}/ai/chat`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ session_id: sessionId || null, message: text }),
      });
      if (!res.ok || !res.body) throw new Error("stream failed");
      const reader = res.body.getReader();
      const dec = new TextDecoder();
      let buf = "";
      // eslint-disable-next-line no-constant-condition
      while (true) {
        const { done, value } = await reader.read();
        if (done) break;
        buf += dec.decode(value, { stream: true });
        const parts = buf.split("\n\n");
        buf = parts.pop() || "";
        for (const p of parts) {
          const line = p.trim();
          if (!line.startsWith("data:")) continue;
          try {
            const payload = JSON.parse(line.slice(5).trim());
            if (payload.delta) {
              setMessages(m => {
                const copy = m.slice();
                copy[copy.length - 1] = { role: "assistant", content: (copy[copy.length - 1].content || "") + payload.delta };
                return copy;
              });
            } else if (payload.session_id && !sessionId) {
              setSessionId(payload.session_id);
              localStorage.setItem("fd_chat_session", payload.session_id);
            } else if (payload.error) {
              setMessages(m => {
                const copy = m.slice();
                copy[copy.length - 1] = { role: "assistant", content: payload.error };
                return copy;
              });
            }
          } catch {}
        }
      }
    } catch (err) {
      setMessages(m => {
        const copy = m.slice();
        copy[copy.length - 1] = { role: "assistant", content: "Sorry — the assistant is briefly unavailable. Please try again." };
        return copy;
      });
    } finally { setBusy(false); }
  };

  return (
    <>
      <button className={"chat-fab" + (open ? " hidden" : "")} onClick={() => setOpen(true)} aria-label="Open FarmDirect assistant" data-testid="chat-open-button">
        <MessageCircle size={20}/>
        <span>Ask FarmDirect</span>
      </button>
      {open && (
        <div className="chat-panel" data-testid="chat-panel">
          <header className="chat-head">
            <div><span className="chat-dot"/><strong>FarmDirect Assistant</strong><small>Powered by GPT-5.4 Mini</small></div>
            <button className="chat-close" onClick={() => setOpen(false)} aria-label="Close" data-testid="chat-close-button"><X size={16}/></button>
          </header>
          <div className="chat-scroll" ref={scrollRef} data-testid="chat-scroll">
            {messages.map((m, i) => (
              <div key={i} className={"chat-msg " + m.role} data-testid={`chat-msg-${m.role}-${i}`}>
                {m.content || <span className="chat-typing"><i/><i/><i/></span>}
              </div>
            ))}
          </div>
          <form className="chat-input" onSubmit={send}>
            <input value={input} onChange={e=>setInput(e.target.value)} placeholder="Ask about seasonal picks, storage, prices…" disabled={busy} data-testid="chat-input"/>
            <button className="chat-send" type="submit" disabled={busy || !input.trim()} data-testid="chat-send"><Send size={15}/></button>
          </form>
        </div>
      )}
    </>
  );
}

// ================= App root =================
function AppRoutes() {
  const [products, setProducts] = useState(fallbackProducts);
  const [cart, setCart] = useState([]);
  const loc = useLocation();
  useEffect(() => { axios.get(`${API}/listings`).then(r => r.data?.length && setProducts(r.data)).catch(() => {}); }, []);
  const add = (p, qty = 1) => setCart(c => { const f = c.find(x => x.id === p.id); return f ? c.map(x => x.id === p.id ? {...x, qty: x.qty + qty} : x) : [...c, {...p, qty}]; });
  const update = (id, n) => setCart(c => c.map(x => x.id === id ? {...x, qty: Math.max(1, x.qty + n)} : x));
  const remove = (id) => setCart(c => c.filter(x => x.id !== id));
  const cartCount = cart.reduce((s, x) => s + x.qty, 0);
  const hideChat = loc.pathname === "/login" || loc.pathname === "/reset-password";
  return (
    <>
      <Routes>
        <Route path="/" element={<Home products={products} add={add} cartCount={cartCount}/>}/>
        <Route path="/marketplace" element={<Marketplace products={products} add={add} cartCount={cartCount}/>}/>
        <Route path="/product/:id" element={<ProductDetail products={products} add={add} cartCount={cartCount}/>}/>
        <Route path="/market-insights" element={<Insights/>}/>
        <Route path="/impact" element={<Impact/>}/>
        <Route path="/cart" element={<Cart cart={cart} update={update} remove={remove}/>}/>
        <Route path="/checkout" element={<Checkout cart={cart} clear={()=>setCart([])}/>}/>
        <Route path="/order/:id" element={<Order/>}/>
        <Route path="/login" element={<Login/>}/>
        <Route path="/reset-password" element={<ResetPassword/>}/>
        <Route path="/profile" element={<ProtectedRoute><Profile/></ProtectedRoute>}/>
        <Route path="/farmer/add-product" element={<ProtectedRoute roles={["farmer"]}><AddProduct/></ProtectedRoute>}/>
        <Route path="/:role/dashboard" element={<ProtectedRoute><Dashboard/></ProtectedRoute>}/>
      </Routes>
      {!hideChat && <FarmAssistant/>}
    </>
  );
}

function App() {
  return (
    <BrowserRouter>
      <AuthProvider>
        <AppRoutes/>
      </AuthProvider>
    </BrowserRouter>
  );
}

export default App;
